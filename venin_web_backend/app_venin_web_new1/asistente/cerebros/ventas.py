"""Funciones de texto y respuesta para ventas por vendedor y por periodo."""
import json
import logging
import re as _re
import time
from datetime import date, datetime, timedelta

from django.db import connection

from ..audit_logger import crear_conversacion, log_query, upsert_contexto
from .periodos import (
    _MESES_NOMBRE, _anio_solicitado, _detectar_periodo_en_curso,
    _detectar_periodo_simple, _qt,
)
from .vagos import _resp_vaga

logger = logging.getLogger(__name__)


def _texto_conteo_ventas(columns: list, rows: list, inicio, fin, etiqueta: str) -> str:
    """Texto natural para '¿cuántas ventas hicimos...?': comprobantes y días reales."""
    cl = [str(c).lower() for c in (columns or [])]
    idx_comp = next((i for i, c in enumerate(cl)
                     if "comprobante" in c or "cantidad_comp" in c), -1)
    idx_total = next((i for i, c in enumerate(cl)
                      if "total" in c and "vendido" in c), -1)
    if idx_total < 0:
        idx_total = next((i for i, c in enumerate(cl) if "total" in c), -1)
    idx_dia = next((i for i, c in enumerate(cl)
                    if "fecha" in c or c in ("dia", "fecha_emision")), -1)

    def _num(v):
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0

    def _clave(v):
        s = str(v or "").strip()[:10]
        try:
            return date.fromisoformat(s).isoformat()
        except (TypeError, ValueError):
            pass
        try:
            d, m, a = s.split("/")
            return date(int(a), int(m), int(d)).isoformat()
        except (TypeError, ValueError):
            return s

    dias = {_clave(f[idx_dia]) for f in rows
            if idx_dia >= 0 and len(f) > idx_dia and _clave(f[idx_dia])}
    if idx_comp >= 0:
        n_comp = int(round(sum(_num(f[idx_comp]) for f in rows if len(f) > idx_comp)))
    else:
        n_comp = len(rows)
    total = (sum(_num(f[idx_total]) for f in rows if len(f) > idx_total)
             if idx_total >= 0 else 0.0)
    n_dias = len(dias) or len(rows)
    try:
        ini = date.fromisoformat(str(inicio)[:10])
        finv = date.fromisoformat(str(fin)[:10])
        periodo = (f"del {ini.day:02d}/{ini.month:02d}/{ini.year} "
                   f"al {finv.day:02d}/{finv.month:02d}/{finv.year}")
    except (TypeError, ValueError):
        ini = finv = None
        periodo = str(etiqueta or "el periodo consultado")
    venta_txt = "venta" if n_comp == 1 else "ventas"
    dia_txt = "día" if n_dias == 1 else "días"
    # Un solo día: texto más natural sin el "del X al X, repartidas en 1 día".
    if ini is not None and ini == finv:
        hoy = date.today()
        ayer = hoy - timedelta(days=1)
        dd_mm = f"{ini.day:02d}/{ini.month:02d}"
        if ini == hoy:
            prefijo = f"Hoy ({dd_mm})"
        elif ini == ayer:
            prefijo = f"Ayer ({dd_mm})"
        else:
            prefijo = f"El {dd_mm}/{ini.year}"
        return (f"{prefijo} hicimos **{n_comp} {venta_txt}** "
                f"por un total de **S/ {total:,.2f}**. "
                "¿Lo quieres en tabla, en gráfico o comparado con el día anterior?")

    # Mes completo: mismo formato que "ventas de <mes>" (consistente en seguimientos).
    _es_mes_completo = False
    if ini is not None and finv is not None and ini.year == finv.year and ini.month == finv.month and ini.day == 1:
        import calendar as _cal_v
        _ultimo = _cal_v.monthrange(ini.year, ini.month)[1]
        _es_mes_completo = finv.day == _ultimo
    if _es_mes_completo:
        _etq = str(etiqueta or "").strip()
        _ini_c = f"{ini.day:02d}/{ini.month:02d}"
        _fin_c = f"{finv.day:02d}/{finv.month:02d}"
        _periodo_corto = f"({_ini_c} al {_fin_c})"
        if _etq:
            return (f"En {_etq} {_periodo_corto} vendimos **S/ {total:,.2f}** "
                    f"en {n_comp} comprobantes. "
                    "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?")
        return (f"En {_periodo_corto} vendimos **S/ {total:,.2f}** "
                f"en {n_comp} comprobantes. "
                "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?")

    return (f"Hicimos **{n_comp} {venta_txt}** {periodo}, repartidas en "
            f"**{n_dias} {dia_txt} con ventas**, por un total de **S/ {total:,.2f}**. "
            "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?")


def _texto_ventas_por_vendedor(pregunta: str, columns: list, rows: list) -> str:
    """Texto natural para ventas agrupadas por vendedor, sin jerga de consulta."""
    if not rows:
        return ""
    _cl = [str(c).lower() for c in columns]
    _idx_vend = next((i for i, c in enumerate(_cl) if "vendedor" in c), None)
    _idx_comp = next((i for i, c in enumerate(_cl) if "comprobante" in c), None)
    _idx_total = next(
        (i for i, c in enumerate(_cl) if c == "total_vendido"), None)
    if _idx_total is None:
        _idx_total = next(
            (i for i, c in enumerate(_cl)
             if any(k in c for k in ("total_ventas", "monto_total", "importe_total"))
             and not any(malo in c for malo in ("facturas", "boletas"))),
            None,
        )
    if _idx_total is None:
        # Evita "total_facturas"/"total_boletas": son parciales por tipo de documento.
        _idx_total = next(
            (i for i, c in enumerate(_cl)
             if any(k in c for k in ("total", "importe", "monto", "subtotal", "vendido"))
             and not any(malo in c for malo in ("facturas", "boletas"))),
            None,
        )
    if _idx_vend is None or _idx_total is None:
        return ""

    def _num(val):
        try:
            return float(val or 0)
        except (TypeError, ValueError):
            return 0.0

    _fmt = lambda n: f"S/ {n:,.2f}"
    _total = sum(_num(r[_idx_total]) for r in rows)
    if _idx_comp is not None:
        _n_comp = int(round(sum(_num(r[_idx_comp]) for r in rows)))
    else:
        _n_comp = len(rows)
    _comp_txt = "comprobante" if _n_comp == 1 else "comprobantes"

    _per = _detectar_periodo_en_curso(pregunta)
    if not _per:
        _per_simple_vend = _detectar_periodo_simple(pregunta)
        if _per_simple_vend:
            _per = {"inicio": _per_simple_vend[0].isoformat(),
                    "fin": _per_simple_vend[1].isoformat(),
                    "granularidad": _per_simple_vend[3]}
    if _per and _per.get("inicio") and _per.get("fin"):
        try:
            from datetime import date as _d_vend
            _iv = _d_vend.fromisoformat(_per["inicio"])
            _fv = _d_vend.fromisoformat(_per["fin"])
            _pref = (f"En {_MESES_NOMBRE[_iv.month - 1].capitalize()} "
                     f"({_iv.day:02d}/{_iv.month:02d} al {_fv.day:02d}/{_fv.month:02d})")
        except Exception:
            _pref = str(_per.get("label") or "En el periodo consultado")
    else:
        _pref = "En el periodo consultado"

    _pag = " ¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?"
    if len(rows) == 1:
        _vend = str(rows[0][_idx_vend] or "").strip() or "el vendedor"
        return (
            f"{_pref}, el vendedor {_vend} registró {_n_comp} {_comp_txt} "
            f"por {_fmt(_total)}." + _pag
        )

    _ordenados = sorted(rows, key=lambda r: _num(r[_idx_total]), reverse=True)
    _partes = []
    for _f in _ordenados[:3]:
        _nom = str(_f[_idx_vend] or "").strip() or "Sin nombre"
        _partes.append(f"{_nom} ({_fmt(_num(_f[_idx_total]))})")
    _enc = ("Los 3 vendedores con más ventas son"
            if len(_ordenados) > 3 else "Los vendedores con ventas son")
    return (
        f"{_pref}, se registraron {_n_comp} {_comp_txt} por {_fmt(_total)}. "
        f"{_enc}: " + ", ".join(_partes) + "." + _pag
    )


# ── Consultas de ventas resueltas en Python (sin Gemini) ──────────────────────

def _fmt_sol(valor) -> str:
    """Formato peruano de moneda: S/ 44,770.60 (nunca 44.770,60)."""
    try:
        numero = float(valor or 0)
    except (TypeError, ValueError):
        numero = 0.0
    return f"S/ {numero:,.2f}"


def _filtro_sucursal_ventas(context: dict, alias: str = "f") -> str:
    if context.get("is_admin") or not context.get("sucursal_id"):
        return ""
    return f" AND {alias}.idsucursal = {int(context['sucursal_id'])}"


def _filas_ventas(context: dict, inicio: date, fin: date, max_rows: int = 500,
                  docs: tuple = ("FAC", "BOL")) -> list:
    """Comprobantes reales del periodo, siempre con filtro de sucursal.
    docs permite acotar a FAC, BOL o ambos (nunca datos inventados)."""
    docs = tuple(d for d in (docs or ("FAC", "BOL")) if d in ("FAC", "BOL")) or ("FAC", "BOL")
    placeholders = ", ".join(["%s"] * len(docs))
    # Columnas reales añadidas al final para no cambiar los índices que usa
    # _agg_ventas: fecha, documen, serie, numero, total, cliente, ruc/dni,
    # estado, forma de pago, igv y subtotal.
    sql = "\n".join([
        "SELECT f.fecha, f.documen, f.serie, f.numero, f.total,",
        "       TRIM(CONCAT_WS(' ', cl.nombre, cl.apellidos)) AS cliente,",
        "       COALESCE(NULLIF(TRIM(cl.ruc), ''), NULLIF(TRIM(cl.documento), ''), '') AS ruc_dni,",
        "       f.estado AS estado, f.clasepago AS forma_pago,",
        "       f.igv AS igv, f.valorvta AS subtotal",
        "FROM factura f",
        "LEFT JOIN clientes cl ON cl.idcliente = f.idcliente",
        "WHERE f.estado != 'ANU'",
        f"  AND f.documen IN ({placeholders})",
        "  AND f.fecha BETWEEN %s AND %s",
        "  AND DATE(f.fecha) <= CURDATE()" + _filtro_sucursal_ventas(context),
        "ORDER BY f.fecha, f.idfactura",
        f"LIMIT {int(max_rows)}",
    ])
    params = list(docs) + [inicio.isoformat(), fin.isoformat()]
    with connection.cursor() as cur:
        cur.execute(sql, params)
        return [list(r) for r in cur.fetchall()]


def _agg_ventas(filas: list) -> dict:
    """Totales por tipo de comprobante y por día a partir de filas reales."""
    def _num(v):
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0

    resumen = {
        "comprobantes": len(filas), "total": 0.0,
        "facturas": 0, "facturas_total": 0.0,
        "boletas": 0, "boletas_total": 0.0, "por_dia": {},
    }
    for fila in filas:
        monto = _num(fila[4] if len(fila) > 4 else 0)
        resumen["total"] += monto
        doc = str(fila[1] if len(fila) > 1 else "").upper()
        if doc == "FAC":
            resumen["facturas"] += 1
            resumen["facturas_total"] += monto
        elif doc == "BOL":
            resumen["boletas"] += 1
            resumen["boletas_total"] += monto
        try:
            dia = str(fila[0])[:10]
            resumen["por_dia"][dia] = resumen["por_dia"].get(dia, 0.0) + monto
        except Exception:
            continue
    for clave in ("total", "facturas_total", "boletas_total"):
        resumen[clave] = round(resumen[clave], 2)
    resumen["por_dia"] = {k: round(v, 2) for k, v in resumen["por_dia"].items()}
    return resumen


def _resumen_ventas_periodo(context: dict, inicio: date, fin: date,
                            docs: tuple = ("FAC", "BOL")) -> dict:
    """Agregados REALES del periodo completo (sin límite de filas) para tarjetas/gráfico."""
    docs = tuple(d for d in (docs or ("FAC", "BOL")) if d in ("FAC", "BOL")) or ("FAC", "BOL")
    placeholders = ", ".join(["%s"] * len(docs))
    params = list(docs) + [inicio.isoformat(), fin.isoformat()]
    sql = "\n".join([
        "SELECT",
        "  COUNT(*) AS comprobantes,",
        "  COALESCE(SUM(f.total),0) AS total,",
        "  COALESCE(SUM(CASE WHEN f.documen='FAC' THEN 1 ELSE 0 END),0) AS facturas,",
        "  COALESCE(SUM(CASE WHEN f.documen='FAC' THEN f.total ELSE 0 END),0) AS facturas_total,",
        "  COALESCE(SUM(CASE WHEN f.documen='BOL' THEN 1 ELSE 0 END),0) AS boletas,",
        "  COALESCE(SUM(CASE WHEN f.documen='BOL' THEN f.total ELSE 0 END),0) AS boletas_total",
        "FROM factura f",
        "WHERE f.estado != 'ANU'",
        f"  AND f.documen IN ({placeholders})",
        "  AND f.fecha BETWEEN %s AND %s",
        "  AND DATE(f.fecha) <= CURDATE()" + _filtro_sucursal_ventas(context),
    ])
    with connection.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone() or (0, 0, 0, 0, 0, 0)

    sql_mes = "\n".join([
        "SELECT DATE_FORMAT(f.fecha, '%%Y-%%m') AS ym,",
        "       COALESCE(SUM(f.total),0) AS total",
        "FROM factura f",
        "WHERE f.estado != 'ANU'",
        f"  AND f.documen IN ({placeholders})",
        "  AND f.fecha BETWEEN %s AND %s",
        "  AND DATE(f.fecha) <= CURDATE()" + _filtro_sucursal_ventas(context),
        "GROUP BY ym ORDER BY ym ASC",
    ])
    por_mes = {}
    with connection.cursor() as cur:
        cur.execute(sql_mes, params)
        for ym, total in cur.fetchall():
            por_mes[str(ym)] = round(float(total or 0), 2)

    sql_dia = "\n".join([
        "SELECT DATE(f.fecha) AS dia, COALESCE(SUM(f.total),0) AS total",
        "FROM factura f",
        "WHERE f.estado != 'ANU'",
        f"  AND f.documen IN ({placeholders})",
        "  AND f.fecha BETWEEN %s AND %s",
        "  AND DATE(f.fecha) <= CURDATE()" + _filtro_sucursal_ventas(context),
        "GROUP BY DATE(f.fecha) ORDER BY DATE(f.fecha) ASC",
    ])
    por_dia = {}
    with connection.cursor() as cur:
        cur.execute(sql_dia, params)
        for dia, total in cur.fetchall():
            por_dia[str(dia)[:10]] = round(float(total or 0), 2)

    def _n(v):
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0
    return {
        "comprobantes": int(row[0] or 0),
        "total": round(_n(row[1]), 2),
        "facturas": int(row[2] or 0),
        "facturas_total": round(_n(row[3]), 2),
        "boletas": int(row[4] or 0),
        "boletas_total": round(_n(row[5]), 2),
        "por_dia": por_dia,
        "por_mes": por_mes,
    }


def _base_respuesta_ventas(context: dict, texto: str, pregunta: str,
                           inicio: date, fin: date, etiqueta: str,
                           categoria: str = "ventas") -> dict:
    resp = _resp_vaga(texto)
    resp.update({
        "success": True,
        "tipo_respuesta": "consulta",
        "respuesta": texto,
        "explicacion": texto,
        "mostrar": "texto",
        "mostrar_tabla": False,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
        "tiene_grafico": False,
        "sucursal": context.get("sucursal_nombre") or "",
        "fecha_inicio": inicio.isoformat(), "fecha_fin": fin.isoformat(),
        "periodo_etiqueta": etiqueta, "categoria": categoria,
        "puede_generar_reporte": False,
        "pregunta": ("¿Lo quieres en tabla, en gráfico o comparado "
                     "con el periodo anterior?"),
    })
    return resp


def _guardar_contexto_ventas(context: dict, user_id: int, pregunta: str,
                             respuesta: dict, inicio: date, fin: date,
                             etiqueta: str, filas_tabla: list) -> None:
    try:
        upsert_contexto(
            user_id,
            nuevo_turno={"pregunta": str(pregunta)[:300],
                         "resumen": str(respuesta.get("respuesta") or "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={
                "categoria": "ventas", "granularidad": "anio"
                if str(etiqueta).startswith("año") else "mes",
                "fecha_inicio": inicio.isoformat(), "fecha_fin": fin.isoformat(),
                "periodo_etiqueta": etiqueta,
                "columnas": ["Mes", "Total"], "filas_devueltas": len(filas_tabla),
                "ventas_confirmable": True,
            },
            pregunta_pendiente=json.dumps({
                "handler": "resultado_ofrecido",
                "ofrecido": ["tabla", "grafico", "comparacion"],
                "sujeto": "ventas",
                "columnas": ["Mes", "Total"],
                "filas": filas_tabla,
                "fecha_inicio": inicio.isoformat(),
                "fecha_fin": fin.isoformat(),
                "periodo_etiqueta": etiqueta,
                "categoria": "ventas",
            }, ensure_ascii=False),
        )
    except Exception:
        logger.exception("ventas: no se pudo guardar el contexto")


def _respuesta_ventas_por_mes(context: dict, user_id: int, pregunta: str,
                              max_rows: int, start_time: float) -> dict:
    """«Cuánto vendimos por mes este año»: lista compacta, sin tabla ni futuros."""
    hoy = date.today()
    anio = _anio_solicitado(pregunta)
    fin = hoy if anio == hoy.year else date(anio, 12, 31)
    inicio = date(anio, 1, 1)

    sql = "\n".join([
        "SELECT DATE_FORMAT(f.fecha, '%m') AS mes_num,",
        "       COUNT(*) AS comprobantes,",
        "       ROUND(SUM(COALESCE(f.total, 0)), 2) AS total",
        "FROM factura f",
        "WHERE f.estado != 'ANU'",
        "  AND f.documen IN ('FAC', 'BOL')",
        f"  AND f.fecha BETWEEN '{inicio}' AND '{fin}'",
        "  AND DATE(f.fecha) <= CURDATE()" + _filtro_sucursal_ventas(context),
        "GROUP BY DATE_FORMAT(f.fecha, '%m')",
        "ORDER BY mes_num ASC",
        f"LIMIT {int(max_rows)}",
    ])
    with connection.cursor() as cur:
        cur.execute(sql)
        filas_sql = [list(r) for r in cur.fetchall()]

    por_mes = {}
    for fila in filas_sql:
        try:
            mes = int(fila[0])
        except (TypeError, ValueError):
            continue
        por_mes[mes] = (int(fila[1] or 0), round(float(fila[2] or 0), 2))

    meses = [(m, por_mes[m]) for m in sorted(por_mes) if por_mes[m][1] > 0]
    total = round(sum(v[1] for _, v in meses), 2)
    comprobantes = sum(v[0] for _, v in meses)
    if meses:
        # Bug4: excluir el mes en curso (incompleto) del ranking mejor/peor
        _hoy_vpm = date.today()
        _meses_mm = [
            (m, v) for m, v in meses
            if not (anio == _hoy_vpm.year and m == _hoy_vpm.month)
        ] or meses
        mejor = max(_meses_mm, key=lambda x: x[1][1])
        peor = min(_meses_mm, key=lambda x: x[1][1])
        mejor_txt = f"{_MESES_NOMBRE[mejor[0]-1].capitalize()} — {_fmt_sol(mejor[1][1])}"
        peor_txt = f"{_MESES_NOMBRE[peor[0]-1].capitalize()} — {_fmt_sol(peor[1][1])}"
    else:
        mejor_txt = peor_txt = "—"

    titulo = f"Ventas por mes — {anio}"
    texto = (
        f"Ventas de {anio} del 01/01 al {fin.day:02d}/{fin.month:02d}/{fin.year}: "
        f"total {_fmt_sol(total)} en {comprobantes:,} comprobantes."
    )
    lista = [
        f"{_MESES_NOMBRE[m-1].capitalize()} {anio} — {_fmt_sol(v[1])} "
        f"({v[0]:,} comprobantes)"
        for m, v in meses
    ]
    if not lista:
        lista = ["No hay ventas registradas en ese periodo para tu sucursal."]

    tabla = [
        [_MESES_NOMBRE[m-1].capitalize(), _fmt_sol(v[1])] for m, v in meses
    ]
    respuesta = _base_respuesta_ventas(
        context, texto, pregunta, inicio, fin, f"año {anio}")
    # Gráfico si el usuario lo pidió (p. ej. "por mes en grafico de lineas")
    _pide_graf = False
    _tipo_graf = "lineas"
    try:
        from .grafico import _CAMBIO_GRAFICO_RE as _cgre
        _t = str(pregunta or "")
        _m = _cgre.search(_t)
        if _m:
            _pide_graf = True
            _raw = (_m.group(2) or "").lower().strip()
            _tipo_graf = "lineas" if ("linea" in _raw or "lineal" in _raw) else ("barras_h" if "horizontal" in _raw else "barras")
        elif bool(__import__('re').search(r"\b(gr[aá]fic|barras?|l[ií]neas?|lineal)\b", _t.lower())):
            _pide_graf = True
            _tl = _t.lower()
            _tipo_graf = "lineas" if ("linea" in _tl or "línea" in _tl or "lineal" in _tl) else "barras"
    except Exception:
        _pide_graf = False
    _chart_cols, _chart_rows = [], []
    if _pide_graf and meses:
        _chart_cols = ["Mes", "Total vendido"]
        _chart_rows = [[_MESES_NOMBRE[m-1].capitalize()[:3], round(v[1], 2)] for m, v in meses]
    respuesta.update({
        "titulo": titulo,
        "lista": lista,
        "tarjetas": [
            {"etiqueta": "Total del año", "valor": _fmt_sol(total),
             "tono": "azul", "principal": True},
            {"etiqueta": "Mejor mes", "valor": mejor_txt, "tono": "verde"},
            {"etiqueta": "Peor mes", "valor": peor_txt, "tono": "naranja"},
        ],
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
    })
    if _pide_graf and _chart_rows:
        respuesta.update({
            "mostrar": "grafico",
            "mostrar_tabla": False,
            "columnas": _chart_cols,
            "filas": _chart_rows,
            "total_filas": len(_chart_rows),
            "tiene_grafico": True,
            "grafico_solicitado": True,
            "grafico_tipo": _tipo_graf,
            "grafico_etiqueta": "Mes",
            "grafico_valor": "Total vendido",
            "pregunta": "¿Lo quieres en tabla, comparado con el periodo anterior o te lo preparo como documento (PDF/Excel)?",
        })
    _elapsed = respuesta["tiempo_ms"]
    try:
        log_id = log_query(
            user_id=user_id, username=context.get("username") or "",
            sucursal_id=context.get("sucursal_id"), pregunta=str(pregunta)[:500],
            sql_generado=sql, estado="OK", categoria="ventas",
            filas_devueltas=len(meses), tiempo_ejecucion_ms=_elapsed,
            explicacion=titulo, resumen=texto[:300],
        )
        if log_id and log_id > 0:
            crear_conversacion(user_id, log_id)
        respuesta["log_id"] = log_id
    except Exception:
        logger.exception("ventas: no se pudo auditar la consulta mensual")
    _guardar_contexto_ventas(
        context, user_id, pregunta, respuesta, inicio, fin, f"año {anio}", tabla)
    return respuesta


def _respuesta_conteo_comprobantes(context: dict, user_id: int, pregunta: str,
                                   inicio: date, fin: date, etiqueta: str,
                                   max_rows: int, start_time: float) -> dict:
    """Facturas y boletas emitidas, con montos en formato peruano."""
    filas = _filas_ventas(context, inicio, fin, max_rows)
    agg = _agg_ventas(filas)
    texto = (
        f"En {etiqueta.lower()} emitimos **{agg['facturas']} facturas** por "
        f"{_fmt_sol(agg['facturas_total'])} y **{agg['boletas']} boletas** por "
        f"{_fmt_sol(agg['boletas_total'])}."
    )
    respuesta = _base_respuesta_ventas(
        context, texto, pregunta, inicio, fin, etiqueta)
    respuesta.update({
        "titulo": f"Comprobantes emitidos — {etiqueta}",
        "tarjetas": [
            {"etiqueta": "Facturas", "valor": str(agg["facturas"]),
             "tono": "azul", "principal": True},
            {"etiqueta": "Boletas", "valor": str(agg["boletas"]), "tono": "verde"},
            {"etiqueta": "Total", "valor": _fmt_sol(agg["total"]), "tono": "naranja"},
        ],
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
    })
    try:
        log_query(
            user_id=user_id, username=context.get("username") or "",
            sucursal_id=context.get("sucursal_id"), pregunta=str(pregunta)[:500],
            sql_generado="", estado="OK", categoria="ventas",
            filas_devueltas=len(filas), tiempo_ejecucion_ms=respuesta["tiempo_ms"],
            explicacion="Conteo de facturas y boletas", resumen=texto[:300],
        )
    except Exception:
        logger.exception("ventas: no se pudo auditar el conteo de comprobantes")
    _guardar_contexto_ventas(
        context, user_id, pregunta, respuesta, inicio, fin, etiqueta, [])
    return respuesta


# ── Ventas agrupadas por vendedor (Python-first, sin Gemini) ──────────────────

def _es_vendedor(texto: str) -> bool:
    """Detecta pedidos de ventas agrupadas por vendedor/personal."""
    t = _qt(texto or "").lower()
    # «agrega/quita el vendedor» es una edición de columnas del reporte, no una
    # consulta agrupada por vendedor.
    if any(k in t for k in (
            "agrega", "a\u00f1ade", "anade", "quita", "quitale", "elimina",
            "sin el vendedor", "sin vendedor", "columna", "forma de pago")):
        return False
    return any(k in t for k in (
        "por vendedor", "vendedores", "vendedor", "por personal",
        "cada vendedor", "segun vendedor",
    ))


def _respuesta_vendedor_vago(context: dict, max_rows: int, start_time: float,
                              periodo: str = "", pregunta: str = "") -> dict:
    """Ventas agrupadas por vendedor (personal.nombre), con periodo y sucursal."""
    from datetime import date as _d_vend
    hoy = _d_vend.today()
    _per = _detectar_periodo_simple(periodo) if periodo else None
    if _per:
        _ini, _fin, _etq = _per[0], _per[1], _per[2]
        if _etq in ("mes pasado", "mes anterior", "ultimo mes"):
            _etq = f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
        elif _etq in ("semana pasada", "semana anterior"):
            _etq = f"semana del {_ini.day:02d}/{_ini.month:02d} al {_fin.day:02d}/{_fin.month:02d}"
        elif _etq in ("año pasado", "ano pasado"):
            _etq = f"año {_ini.year}"
    else:
        _ini, _fin = hoy.replace(day=1), hoy
        _etq = f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
    _fin = min(_fin, hoy)
    _hasta = ""
    if _fin == hoy and _ini.month == hoy.month and _ini.year == hoy.year:
        _hasta = f" (hasta {hoy.day:02d}/{hoy.month:02d})"
    _suc = _filtro_sucursal_ventas(context)
    _sql = "\n".join([
        "SELECT TRIM(COALESCE(p.nombre, 'Sin vendedor')) AS vendedor,",
        "       COUNT(DISTINCT f.idfactura) AS comprobantes,",
        "       ROUND(SUM(COALESCE(f.total, 0)), 2) AS total_vendido",
        "FROM factura f",
        "LEFT JOIN personal p ON p.idpersonal = f.idvende",
        "WHERE f.estado != 'ANU'",
        "  AND f.documen IN ('FAC', 'BOL')",
        f"  AND f.fecha BETWEEN '{_ini.isoformat()}' AND '{_fin.isoformat()}'",
        "  AND DATE(f.fecha) <= CURDATE()" + _suc,
        "GROUP BY p.idpersonal, p.nombre",
        "ORDER BY total_vendido DESC",
        f"LIMIT {int(max_rows)}",
    ])
    try:
        with connection.cursor() as _cur_v:
            _cur_v.execute(_sql)
            _cols_v = [d[0] for d in _cur_v.description]
            _filas_v = [list(r) for r in _cur_v.fetchall()]
    except Exception as _e_v:
        logger.error("vendedor vago: falló la consulta: %s", _e_v)
        return _resp_vaga("No pude obtener las ventas por vendedor ahora. ¿Lo intentamos de nuevo?")

    # Si todas las filas tienen "Sin vendedor" el campo no está cargado en la BD.
    _todos_sin = all(str(f[0] or "").strip() in ("Sin vendedor", "")
                     for f in _filas_v) if _filas_v else True
    if not _filas_v or _todos_sin:
        return _resp_vaga(
            "Las ventas no tienen vendedor registrado; puedo agruparlas "
            "por cliente, producto o marca. ¿Cuál prefieres?"
        )

    _total_v = sum(float(f[2] or 0) for f in _filas_v)
    _n_vend = len(_filas_v)
    _mejor_v = _filas_v[0]
    _txt_v = _texto_ventas_por_vendedor(
        pregunta or periodo,
        _cols_v,
        _filas_v,
    ) or (
        f"En {_etq.lower()}{_hasta} vendimos S/ {_total_v:,.2f} entre "
        f"{_n_vend} vendedor{'es' if _n_vend != 1 else ''}. "
        f"El mejor fue {str(_mejor_v[0] or '').strip()} "
        f"con S/ {float(_mejor_v[2] or 0):,.2f}. ¿Lo quieres en tabla o gráfico?"
    )
    _titulo_v = f"Ventas por vendedor — {_etq.lower()}"
    _tarjetas_v = [
        {"etiqueta": "Total vendido",   "valor": f"S/ {_total_v:,.2f}",        "tono": "azul"},
        {"etiqueta": "Vendedores",      "valor": str(_n_vend),                 "tono": "verde"},
        {"etiqueta": "Mejor vendedor",  "valor": str(_mejor_v[0] or "").strip(), "tono": "naranja"},
    ]
    _log_v = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta or "ventas por vendedor",
        sql_generado=_sql, estado="OK", categoria="ventas",
        filas_devueltas=_n_vend,
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    if _log_v and _log_v > 0:
        crear_conversacion(context["user_id"], _log_v)
    return {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt_v,
        "titulo": _titulo_v,
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": _cols_v, "filas": _filas_v,
        "total_filas": _n_vend, "totales": {}, "tiene_grafico": False,
        "tarjetas": _tarjetas_v,
        "log_id": _log_v,
        "fecha_inicio": _ini.isoformat(), "fecha_fin": _fin.isoformat(),
        "periodo_etiqueta": _etq, "categoria": "ventas",
    }


def _responder_ventas_vendedor(context, accion, pregunta_original,
                               _es_reporte_vago, max_rows, start_time):
    """F3: ventas agrupadas por vendedor con datos reales de la sucursal."""
    if accion or _es_reporte_vago or not _es_vendedor(pregunta_original):
        return None
    from .vagos import _periodo_en_respuesta_vago
    _periodo = _periodo_en_respuesta_vago(pregunta_original) or ""
    return _respuesta_vendedor_vago(
        context, max_rows, start_time, _periodo, pregunta_original)


_RE_CONSULTA_VENTAS_MES = _re.compile(
    r"\b(?:vend\w*|ventas?)\b.*\bpor\s+mes\b|\bpor\s+mes\b.*\b(?:vend\w*|ventas?)\b",
    _re.IGNORECASE,
)


_RE_CONTEO_COMPROBANTES = _re.compile(
    r"\b(?:cuantas?|cu[Aa]ntos?)\b.*\b(?:facturas?|boletas?)\b|"
    r"\b(?:facturas?|boletas?)\b.*\bemitimos\b",
    _re.IGNORECASE,
)


# ── Entrada del router: bloques de ventas movidos desde flujo_principal ──────
# Solo se trasladó el código; las condiciones y el orden son los originales.

def detectar_ventas_por_mes(pregunta: str, accion) -> bool:
    """«cuánto vendimos por mes este año» sin reporte/pdf/excel."""
    if accion:
        return False
    _pv = _qt(str(pregunta or "")).lower()
    _es_por_mes = bool(_RE_CONSULTA_VENTAS_MES.search(_pv)) and bool(
        _re.search(r"\b(?:este|a[oó]s?|ano|20\d{2})\b", _pv))
    return bool(_es_por_mes and not any(k in _pv for k in ("reporte", "pdf", "excel")))


def responder_ventas_por_mes(context: dict, pregunta: str, max_rows: int,
                             start_time: float) -> dict:
    """Respuesta Python-first para ventas agrupadas por mes."""
    return _respuesta_ventas_por_mes(
        context, context["user_id"], pregunta, max_rows, start_time)


def detectar_conteo_comprobantes(pregunta: str, accion) -> bool:
    """«cuántas facturas y boletas emitimos…» con periodo reconocible."""
    if accion:
        return False
    _pv = _qt(str(pregunta or "")).lower()
    return bool(_RE_CONTEO_COMPROBANTES.search(_pv)
                and not any(k in _pv for k in ("reporte", "pdf", "excel"))
                and _detectar_periodo_simple(_pv))


def responder_conteo_comprobantes(context: dict, pregunta: str, max_rows: int,
                                  start_time: float):
    """Respuesta Python-first de conteo de comprobantes del periodo."""
    _per_comp = _detectar_periodo_simple(_qt(str(pregunta or "")).lower())
    if not _per_comp:
        return None
    return _respuesta_conteo_comprobantes(
        context, context["user_id"], pregunta,
        _per_comp[0], _per_comp[1], _per_comp[2],
        max_rows, start_time)


def detectar_ventas_vendedor(pregunta_original: str, accion,
                             _es_reporte_vago: bool) -> bool:
    """Ventas agrupadas por vendedor pedidas en la pregunta."""
    return bool(not accion and not _es_reporte_vago
                and _es_vendedor(pregunta_original))


def responder_ventas_vendedor(context: dict, pregunta_original: str, accion,
                              _es_reporte_vago: bool, max_rows: int,
                              start_time: float):
    """Reutiliza el respondedor F3 ya existente."""
    return _responder_ventas_vendedor(
        context, accion, pregunta_original, _es_reporte_vago,
        max_rows, start_time)
