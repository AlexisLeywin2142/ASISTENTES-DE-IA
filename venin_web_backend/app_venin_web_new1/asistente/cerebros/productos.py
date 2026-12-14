"""Funciones de stock, stock bajo y top de productos vendidos."""
import re as _re
import json as _json_global
import time
import logging
from datetime import date, datetime
from django.db import connection

from ..audit_logger import log_query, crear_conversacion, upsert_contexto
from ..comun.estado import _armar_pendiente_resultado
from .periodos import _detectar_periodo_simple, _MESES_NOMBRE, _qt
from .vagos import _resp_vaga, _periodo_en_respuesta_vago
from .helpers import _construir_lista_ranking, _detectar_limite_pedido

logger = logging.getLogger(__name__)


def _build_stock_bajo_sql(sucursal_id, is_admin, sucursales=None):
    """
    Construye el SQL para artículos con stock bajo, usando la columna saldoNNNNN
    correcta según la sucursal del usuario. Admin suma todas las sucursales dinámicamente.
    """
    if is_admin:
        if sucursales:
            suc_ids = [int(s["id"]) for s in sucursales if s.get("id")]
        else:
            try:
                with connection.cursor() as _cur:
                    _cur.execute("SELECT idsucursal FROM sucursal ORDER BY idsucursal")
                    suc_ids = [row[0] for row in _cur.fetchall()]
            except Exception:
                suc_ids = [1]
        if not suc_ids:
            suc_ids = [1]
        saldo_expr = "(" + " + ".join(f"a.saldo{sid:05d}" for sid in suc_ids) + ")"
    else:
        suc_int = int(sucursal_id) if sucursal_id else 1
        saldo_expr = f"a.saldo{suc_int:05d}"

    return (
        "SELECT a.codigo, a.nombre,"
        " CASE CAST(a.unidad AS UNSIGNED)"
        "  WHEN 1 THEN 'UND' WHEN 2 THEN 'BOLSA' WHEN 3 THEN 'KG'"
        "  WHEN 4 THEN 'GLN' WHEN 5 THEN 'LIT' ELSE a.unidad END AS unidad,"
        f" {saldo_expr} AS stock,"
        " COALESCE(NULLIF(a.stockmin,0), 11) AS stock_minimo,"
        f" GREATEST(COALESCE(NULLIF(a.stockmin,0), 11) - {saldo_expr}, 0) AS faltan,"
        " CASE"
        f"  WHEN {saldo_expr} <= COALESCE(NULLIF(a.stockmin,0), 11) THEN 'CRITICO'"
        "  ELSE 'ALERTA'"
        " END AS nivel_stock,"
        " COALESCE(a.ultcosto, a.valvta, 0) AS costo,"
        " a.valvta AS precio_venta"
        " FROM articulos a"
        f" WHERE {saldo_expr} > 0"
        f"  AND {saldo_expr} <= COALESCE(NULLIF(a.stockmin,0), 11) * 1.5"
        " ORDER BY"
        f"  CASE WHEN {saldo_expr} <= COALESCE(NULLIF(a.stockmin,0), 11) THEN 0 ELSE 1 END,"
        "  faltan DESC, a.codigo"
        " LIMIT 500"
    )


def _texto_stock_bajo_natural(columns: list, rows: list) -> str:
    """Texto fijo para stock bajo: 'Hay N productos con stock bajo: …'."""
    if not rows:
        return ""
    _cl = [str(c).lower() for c in columns]
    _idx = next((i for i, c in enumerate(_cl) if "nombre" in c or "producto" in c), 1)
    _nombres = []
    for _f in rows:
        try:
            _nom = str(_f[_idx] or "").strip()
        except (TypeError, ValueError, IndexError):
            _nom = ""
        if _nom and _nom not in _nombres:
            _nombres.append(_nom)
    _n = len(rows)
    _txt = f"Hay {_n} producto{'s' if _n != 1 else ''} con stock bajo"
    if _nombres:
        _txt += ": " + ", ".join(_nombres[:4])
        if len(_nombres) > 4:
            _txt += f" y {len(_nombres) - 4} más"
    return _txt + ". ¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?"


def _respuesta_top_productos_vago(context: dict, max_rows: int,
                                  start_time: float, periodo: str = "",
                                  limite: int = 10) -> dict:
    """Top de productos vendidos con SQL fijo y filtro de sucursal."""
    _hoy = date.today()
    _per = _detectar_periodo_simple(
        f"productos mas vendidos {periodo or 'este mes'}")
    if _per:
        _ini, _fin, _etq = _per[0], _per[1], _per[2]
        if _etq in ("mes pasado", "mes anterior", "ultimo mes"):
            _etq = f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
        elif _etq in ("semana pasada", "semana anterior"):
            _etq = f"semana del {_ini.day:02d}/{_ini.month:02d} al {_fin.day:02d}/{_fin.month:02d}"
        elif _etq in ("año pasado", "ano pasado"):
            _etq = f"año {_ini.year}"
    else:
        _ini, _fin = _hoy.replace(day=1), _hoy
        _etq = f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
    if _fin >= _hoy:
        _fin = _hoy
        _hasta = f" (hasta {_hoy.day:02d}/{_hoy.month:02d})"
    else:
        _hasta = ""
    _sql = "\n".join([
        "SELECT a.nombre AS producto,",
        "       SUM(df.cantidad) AS cantidad_vendida,",
        "       ROUND(SUM(df.cantidad * df.preuni), 2) AS monto_total",
        "FROM detfactu df",
        "JOIN factura f ON f.idfactura = df.idfactura",
        "JOIN articulos a ON a.idproduct = df.idproduct",
        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
        "  AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()",
        (f"  AND f.idsucursal = {int(context['sucursal_id'])}"
         if not context.get("is_admin") and context.get("sucursal_id") else ""),
        "GROUP BY a.idproduct, a.nombre",
        "ORDER BY cantidad_vendida DESC, monto_total DESC",
        f"LIMIT {max(1, min(int(limite or 10), 50))}",
    ])
    try:
        with connection.cursor() as _cur_tp:
            _cur_tp.execute(_sql, [_ini.isoformat(), _fin.isoformat()])
            _filas_tp = [list(r) for r in _cur_tp.fetchall()]
    except Exception as _e_tp:
        logger.error("top productos vago: falló la consulta: %s", _e_tp)
        return _resp_vaga("No pude obtener los productos en este momento. ¿Lo intentamos de nuevo?")
    if not _filas_tp:
        return _resp_vaga(
            f"No hay productos vendidos en {_etq}{_hasta} en tu sucursal. "
            "¿Quieres probar con otro periodo?"
        )
    _nota_tp = (f"Solo {len(_filas_tp)} disponibles" if len(_filas_tp) < (limite or 10)
                else "")
    if limite == 1 and len(_filas_tp) == 1:
        _f_tp = _filas_tp[0]
        _txt_tp = (
            f"El producto más vendido en {_etq.lower()}{_hasta}: "
            f"**{_f_tp[0]}**, con {int(round(float(_f_tp[1] or 0)))} unidades "
            f"y S/ {float(_f_tp[2] or 0):,.2f}. "
            "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?"
        )
    else:
        _txt_tp = (
            f"Los productos más vendidos en {_etq.lower()}{_hasta}: "
            + f"**{len(_filas_tp)} producto{'s' if len(_filas_tp) != 1 else ''}** con ventas. "
            + (_nota_tp + " " if _nota_tp else "")
            + "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?"
        )
    _lista_ranking_tp = _construir_lista_ranking(
        f"Productos más vendidos — {_etq}",
        ["Producto", "Unidades", "Total"],
        [[str(_f[0] or ""),
          str(int(round(float(_f[1] or 0)))),
          f"S/ {float(_f[2] or 0):,.2f}"]
         for _f in _filas_tp],
    ) if _filas_tp else None
    _log_tp = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=f"productos mas vendidos {periodo}",
        sql_generado=_sql, estado="OK", categoria="productos",
        filas_devueltas=len(_filas_tp),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    if _log_tp and _log_tp > 0:
        crear_conversacion(context["user_id"], _log_tp)
    _tarjetas_tp = [
        {"etiqueta": "Productos vendidos",
         "valor": f"{len(_filas_tp):,}", "tono": "naranja"},
        {"etiqueta": "Unidades vendidas",
         "valor": f"{int(round(sum(float(_f[1] or 0) for _f in _filas_tp))):,}",
         "tono": "verde"},
        {"etiqueta": "Total vendido",
         "valor": f"S/ {sum(float(_f[2] or 0) for _f in _filas_tp):,.2f}",
         "tono": "azul"},
    ]
    return {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt_tp,
        "titulo": "Productos más vendidos",
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": ["producto", "cantidad_vendida", "monto_total"],
        "filas": _filas_tp[:max_rows], "total_filas": len(_filas_tp),
        "totales": {}, "tiene_grafico": False, "log_id": _log_tp,
        "lista_ranking": _lista_ranking_tp,
        "tarjetas": _tarjetas_tp,
        "sql": _sql,
        "periodo": _etq, "periodo_etiqueta": _etq,
        "fecha_inicio": _ini.isoformat(), "fecha_fin": _fin.isoformat(),
    }


# ── Python-first: top productos (F2) ─────────────────────────────────────────
_TOP_PRODUCTOS_RE = _re.compile(
    r"\b(?:productos?d?\s+(?:mas|m[aá]s)\s+vendid\w*"
    r"|(?:mas|m[aá]s)\s+vendid\w*\s+(?:productos?d?|art[ií]culos?)"
    r"|top\s+(?:de\s+)?productos?d?"
    r"|productos?d?\s+top)\b",
    _re.IGNORECASE,
)


def _tema_ranking_productos(tema_activo, pregunta, periodo, limite):
    """Tema activo con la marca del ranking para encadenar seguimientos."""
    _ta = {k: v for k, v in (tema_activo or {}).items()
           if k not in ("reporte_conv", "ranking_clientes", "ranking_marcas")}
    _ta["ranking_productos"] = {
        "pregunta": str(pregunta or "")[:200],
        "periodo": str(periodo or ""),
        "limite": int(limite or 10),
    }
    return _ta


def _ranking_productos_activo(contexto_activo):
    """Marca del ranking de productos si el último tema fue ese ranking."""
    _ta = (contexto_activo or {}).get("tema_activo") or {}
    _marca = _ta.get("ranking_productos")
    if isinstance(_marca, dict) and _marca.get("pregunta"):
        return _marca
    # Compatibilidad con contextos guardados antes de esta marca.
    for h in reversed(_ta.get("temas_recientes") or []):
        if not isinstance(h, dict):
            continue
        if (str(h.get("categoria") or "") == "productos"
                and str(h.get("tipo_resultado") or "") == "ranking"):
            return h
        return None
    return None


_RE_TODOS_RANKING_PRODUCTOS = _re.compile(
    r"^\s*tod[oa]s?\s*(?:los\s+(?:productos?|art[ií]culos?))?\s*$",
    _re.IGNORECASE,
)
# Frases que piden datos nuevos o una acción y no un cambio de periodo/cantidad
# dentro del ranking de productos.
_RE_RANKING_PRODUCTOS_NO = _re.compile(
    r"\b(?:cuant[oa]s?|vendimos|comprimos|facturamos|gastamos|compar\w*|"
    r"grafic\w*|tabla|pdf|excel|documento|reporte|resumen|alert\w*)\b",
    _re.IGNORECASE,
)


def responder_ranking_productos_seguimiento(context, pregunta, contexto_activo,
                                            start_time, max_rows=100):
    """«pero de noviembre», «quiero los 5», «todos» sobre el ranking activo.

    Conserva el tema (productos más vendidos) y cambia solo el periodo o la
    cantidad pedida, en lugar de abrir ventas, cobranzas o el inventario.
    """
    from .seguimiento import _RE_CONTINUACION_PERIODO, _RE_TEMA_CONSULTA
    _act = _ranking_productos_activo(contexto_activo)
    if not _act:
        return None
    _t = _qt(pregunta or "").lower().strip().rstrip(".!?¡¿ ")
    if not _t or _TOP_PRODUCTOS_RE.search(_t):
        # Nombra el tema: lo resuelve el flujo normal de productos.
        return None
    if _RE_RANKING_PRODUCTOS_NO.search(_t):
        return None
    _per = _detectar_periodo_simple(_t)
    _lim = _detectar_limite_pedido(_t)
    _es_todos = bool(_RE_TODOS_RANKING_PRODUCTOS.match(_t))
    _nombra_otro = bool(_RE_TEMA_CONSULTA.search(_t))
    _solo_periodo = bool(_per) and not _nombra_otro and (
        bool(_RE_CONTINUACION_PERIODO.match(_t)) or len(_t.split()) <= 6)
    _solo_limite = (_lim is not None and not _per and not _nombra_otro
                    and len(_t.split()) <= 5)
    if not (_solo_periodo or _solo_limite or _es_todos):
        return None
    _periodo = _per[2] if _per else str(_act.get("periodo") or "")
    if _es_todos:
        _limite = 50
    elif _lim:
        _limite = _lim
    else:
        _limite = int(_act.get("limite") or 0) or 10
    _resp = _respuesta_top_productos_vago(
        context, max_rows, start_time, _periodo, limite=_limite)
    _pend = _armar_pendiente_resultado(
        _resp, ["tabla", "grafico", "comparacion"],
        sujeto="los productos más vendidos", categoria="productos")
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300],
                     "resumen": _resp.get("respuesta", "")[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_tema_ranking_productos(
            (contexto_activo or {}).get("tema_activo"),
            pregunta, _periodo, _limite),
        pregunta_pendiente=(_json_global.dumps(_pend, ensure_ascii=False)
                            if _pend else None),
    )
    return _resp


def _responder_top_productos(context, pregunta, pregunta_original, accion, max_rows,
                              start_time, _norm_vago, _es_reporte_vago, _ta_vago):
    """F2: top de productos más vendidos (Python-first, sin Gemini)."""
    if accion or _es_reporte_vago or not _TOP_PRODUCTOS_RE.search(_norm_vago):
        return None
    _periodo_tp = _periodo_en_respuesta_vago(pregunta) or ""
    _limite_tp = _detectar_limite_pedido(pregunta_original) or 10
    _resp_tp = _respuesta_top_productos_vago(
        context, max_rows, start_time, _periodo_tp, limite=_limite_tp)
    _pend_tp = _armar_pendiente_resultado(
        _resp_tp, ["tabla", "grafico", "comparacion"],
        sujeto="los productos más vendidos", categoria="productos")
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300],
                     "resumen": _resp_tp.get("respuesta", "")[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_tema_ranking_productos(_ta_vago, pregunta_original,
                                            _periodo_tp, _limite_tp),
        pregunta_pendiente=(_json_global.dumps(_pend_tp, ensure_ascii=False)
                            if _pend_tp else None),
    )
    return _resp_tp


def detectar_productos(pregunta_original, accion, _norm_vago="",
                       _es_reporte_vago=False):
    """True si el pedido es el top de productos más vendidos (F2)."""
    return bool(not accion and not _es_reporte_vago
                and _TOP_PRODUCTOS_RE.search(_norm_vago or ""))


def responder_productos(context, pregunta, pregunta_original, accion, max_rows,
                        start_time, _norm_vago="", _es_reporte_vago=False,
                        _ta_vago=None):
    """F2 movido tal cual: top de productos más vendidos (sin Gemini)."""
    return _responder_top_productos(
        context, pregunta, pregunta_original, accion, max_rows,
        start_time, _norm_vago, _es_reporte_vago, _ta_vago or {})
