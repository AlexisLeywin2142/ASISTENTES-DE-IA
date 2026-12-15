"""Marcas reales de productos: detección, coincidencia aproximada y consultas.

La marca existe como columna ``articulos.marca`` (VARCHAR(25)); NO hay tabla
de marcas ni se deduce del nombre del producto. Todas las consultas son SELECT
y respetan el saldo de la sucursal del usuario (suma de sucursales para admin).
"""
import re as _re
import difflib as _difflib
import json as _json_global
import logging
import time
from datetime import datetime

from django.db import connection

from ..audit_logger import log_query, upsert_contexto
from ..comun.estado import _armar_pendiente_resultado
from .periodos import _qt, _detectar_periodo_simple, _es_anio, _MESES_NOMBRE
from .helpers import serialize_cell_value, _construir_lista_ranking, _detectar_limite_pedido
from .vagos import _resp_vaga

logger = logging.getLogger(__name__)

# Palabras que nunca son una marca, aunque aparezcan cerca de "marca".
_STOP = frozenset((
    "marca", "marcas", "producto", "productos", "articulo", "articulos",
    "los", "las", "del", "de", "la", "el", "solo", "pasa", "pasame",
    "dame", "muestrame", "muestreme", "quiero", "ver", "los", "este",
    "esta", "mes", "semana", "stock", "vendimos", "vendi", "cuanto",
    "cuantos", "precio", "datos", "sus", "solo", "todo", "todos", "hay",
    "tenemos", "nombre", "nombres", "lista", "cuales", "cual", "mas",
    "vendida", "vendido", "sucursal", "mi", "mis",
))

_LISTA_PALABRAS = (
    "tenemos", "hay", "cuales", "nombres", "nombre", "lista", "dime",
    "muestrame", "muestreme", "de producto", "del producto", "que marcas",
)


def _marcas_reales():
    """Devuelve [(marca, cantidad)] ordenado por cantidad (marcas reales)."""
    sql = (
        "SELECT TRIM(a.marca) AS marca, COUNT(*) AS cantidad "
        "FROM articulos a "
        "WHERE a.marca IS NOT NULL AND TRIM(a.marca) NOT IN ('', '-') "
        "GROUP BY TRIM(a.marca) ORDER BY cantidad DESC, marca ASC"
    )
    try:
        with connection.cursor() as cur:
            cur.execute(sql)
            filas = cur.fetchall()
    except Exception:
        return []
    return [(str(r[0] or "").strip(), int(r[1] or 0)) for r in filas if r[0]]


def _productos_sin_marca():
    """Cantidad de artículos sin marca registrada (valor '-' o vacío)."""
    try:
        with connection.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM articulos "
                "WHERE marca IS NULL OR TRIM(marca) IN ('', '-')")
            return int((cur.fetchone() or [0])[0])
    except Exception:
        return 0


def _tokens(texto):
    return _re.findall(r"[a-z0-9]+", _qt(texto or "").lower())


def _buscar_marca(texto, marcas):
    """Devuelve (marca_real, approximate) tolerando mayúsculas y faltas."""
    tokens = [t for t in _tokens(texto) if len(t) >= 3 and t not in _STOP]
    if not tokens:
        return None, False
    candidatos = list(tokens)
    candidatos += [a + " " + b for a, b in zip(tokens, tokens[1:])
                   if len(a) >= 3 and len(b) >= 3]
    mejor = None
    for nombre, _cant in marcas:
        norm = _qt(nombre).lower()
        for cand in candidatos:
            if cand == norm:
                return nombre, False
            ratio = _difflib.SequenceMatcher(None, cand, norm).ratio()
            if (len(norm) <= 4 and len(cand) <= 5) or (len(norm) >= 5 and len(cand) >= 4):
                if (cand in norm or norm in cand) and len(min(cand, norm)) >= 4:
                    ratio = max(ratio, 0.86)
            if ratio >= (0.75 if len(norm) <= 4 else 0.80):
                if mejor is None or ratio > mejor[0]:
                    mejor = (ratio, nombre)
    return (mejor[1], True) if mejor else (None, False)


def _token_solicitado(texto):
    """Extrae el nombre escrito por el usuario (para 'no encontré la marca X')."""
    t = _qt(texto or "").lower()
    patrones = (
        r"(?:de\s+)?(?:la\s+|el\s+)?marcas?\s+(?:de\s+)?([a-z0-9]+)",
        r"\b(?:los|las)\s+de\s+([a-z0-9]+)",
        r"productos?\s+(?:de\s+)?(?:la\s+)?([a-z0-9]+)",
        r"(?:stock|vendimos|vendi|ventas?)\s+de\s+(?:la\s+)?([a-z0-9]+)",
    )
    for patron in patrones:
        m = _re.search(patron, t)
        if not m:
            continue
        token = m.group(1)
        if token not in _STOP and len(token) >= 2:
            return token.upper()
    return ""


def _intencion_marca(texto, marcas):
    """Clasifica la intención: lista, productos, stock, ventas o top."""
    t = _qt(texto or "").lower()
    if "marca" not in t and not _buscar_marca(t, marcas)[0]:
        if not _re.search(r"\b(?:los|las)\s+de\s+[a-z]", t):
            return None
    encontrada, _aprox = _buscar_marca(t, marcas)

    # _normalizar_pregunta convierte «vendida» en «vendido»: admitir ambos.
    if "marca" in t and (
            _re.search(r"m[aá]s\s+vendid[ao]s?", t)
            or _re.search(r"m[aá]s\s+vendi[oó]", t)
            or "mayor venta" in t or "marca lider" in t):
        # Plural: "las marcas más vendidas" / "marcas más vendidas" (sin "la marca")
        _es_plural_m = bool(
            _re.search(r"\blas\s+marcas\b", t)
            or (_re.search(r"\bmarcas\b", t) and not _re.search(r"\bla\s+marca\b", t))
        )
        return {"accion": "top", "marca": encontrada, "es_plural": _es_plural_m}
    if any(k in t for k in ("cuanto", "vendi", "venta", "factur")) and (
            "marca" in t or encontrada):
        return {"accion": "ventas", "marca": encontrada}
    if "stock" in t and ("marca" in t or encontrada):
        return {"accion": "stock", "marca": encontrada}
    es_productos = bool(
        _re.search(r"(?:productos?|articulos?)\s+(?:de\s+)?(?:la\s+|el\s+)?marca\b", t)
        or _re.search(r"\b(?:los|las)\s+de\s+[a-z]", t)
        or (encontrada and ("producto" in t or "articulo" in t))
    )
    if es_productos:
        return {"accion": "productos", "marca": encontrada}
    if "marca" in t and any(k in t for k in _LISTA_PALABRAS):
        return {"accion": "lista", "marca": None}
    # Fix 6: "marcas" (sola o con "las") → ranking top marcas del mes.
    if _re.search(r"^\s*(?:las\s+)?marcas?\s*$", t):
        return {"accion": "top", "marca": None, "es_plural": True}
    return None


def _saldo_expr(context, sucursales=None):
    """Expresión SQL del stock: saldo de la sucursal (suma si es admin)."""
    if context.get("is_admin"):
        ids = [int(s["id"]) for s in (sucursales or []) if s.get("id")]
        if not ids:
            try:
                with connection.cursor() as cur:
                    cur.execute("SELECT idsucursal FROM sucursal ORDER BY idsucursal")
                    ids = [int(r[0]) for r in cur.fetchall()]
            except Exception:
                ids = [1]
        if not ids:
            ids = [1]
        return "(" + " + ".join(f"a.saldo{sid:05d}" for sid in ids) + ")"
    sid = int(context.get("sucursal_id") or 1)
    return f"a.saldo{sid:05d}"


def _filtro_sucursal(context, alias="f"):
    if not context.get("is_admin") and context.get("sucursal_id"):
        return f"  AND {alias}.idsucursal = {int(context['sucursal_id'])}"
    return ""


def _nombre_display(marca):
    return str(marca or "").strip().upper()


def _sql_productos(marca, context, sucursales=None):
    saldo = _saldo_expr(context, sucursales)
    return "\n".join([
        "SELECT a.nombre AS producto,",
        f" {saldo} AS stock,",
        " a.valvta AS precio",
        "FROM articulos a",
        "WHERE TRIM(a.marca) = %s",
        f"ORDER BY {saldo} DESC, a.nombre ASC",
        "LIMIT 50",
    ])


def _sql_stock(marca, context, sucursales=None):
    saldo = _saldo_expr(context, sucursales)
    return "\n".join([
        "SELECT a.nombre AS producto,",
        f" {saldo} AS stock",
        "FROM articulos a",
        "WHERE TRIM(a.marca) = %s",
        f"  AND {saldo} > 0",
        f"ORDER BY {saldo} DESC, a.nombre ASC",
        "LIMIT 50",
    ])


def _sql_ventas(marca, context, inicio, fin, top=False):
    if top:
        sel = [
            "SELECT TRIM(a.marca) AS marca,",
            " ROUND(SUM(df.cantidad * df.preuni), 2) AS total_vendido,",
            " SUM(df.cantidad) AS unidades",
        ]
        group = " GROUP BY TRIM(a.marca)"
        order = " ORDER BY total_vendido DESC"
    else:
        sel = [
            "SELECT a.nombre AS producto,",
            " SUM(df.cantidad) AS cantidad_vendida,",
            " ROUND(SUM(df.cantidad * df.preuni), 2) AS monto_total",
        ]
        group = " GROUP BY a.idproduct, a.nombre"
        order = " ORDER BY monto_total DESC"
    lineas = sel + [
        "FROM detfactu df",
        "JOIN factura f ON f.idfactura = df.idfactura",
        "JOIN articulos a ON a.idproduct = df.idproduct",
        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
        "  AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()",
    ]
    lineas.append(
        "  AND a.marca IS NOT NULL AND TRIM(a.marca) NOT IN ('', '-')"
        if top else "  AND TRIM(a.marca) = %s")
    suc = _filtro_sucursal(context)
    if suc:
        lineas.append(suc)
    lineas.append(group)
    lineas.append(order)
    lineas.append("LIMIT 10" if top else "LIMIT 50")
    return "\n".join(lineas)


def _parametros_ventas(marca, inicio, fin, top=False):
    """Parámetros en el MISMO orden que los %s del SQL: fecha, fecha, marca."""
    params = [inicio.isoformat(), fin.isoformat()]
    if not top:
        params.append(marca)
    return params


def _periodo_de(pregunta):
    """Periodo de la pregunta; por defecto el mes en curso hasta hoy."""
    per = _detectar_periodo_simple(pregunta)
    if per:
        _ini_p, _fin_p, _etq_p = per[0], per[1], per[2]
        if _etq_p in ("mes pasado", "mes anterior", "ultimo mes"):
            _etq_p = f"{_MESES_NOMBRE[_ini_p.month - 1].lower()} {_ini_p.year}"
        elif _etq_p in ("semana pasada", "semana anterior"):
            _etq_p = (f"semana del {_ini_p.day:02d}/{_ini_p.month:02d}"
                      f" al {_fin_p.day:02d}/{_fin_p.month:02d}")
        elif _etq_p in ("año pasado", "ano pasado"):
            _etq_p = f"año {_ini_p.year}"
        return _ini_p, _fin_p, _etq_p
    from datetime import date as _d
    hoy = _d.today()
    if _es_anio(pregunta):
        return _d(hoy.year, 1, 1), hoy, f"año {hoy.year}"
    return hoy.replace(day=1), hoy, "este mes"


def _log_y_guardar_marcas(context: dict, pregunta: str, sql: str, filas: list,
                          resumen: str, start_time: float, categoria: str,
                          respuesta: dict, sujeto: str, tema_extra: dict | None = None,
                          pend_columnas=None, pend_filas=None):
    """Auditoría y memoria de una respuesta de marcas (sin datos confidenciales)."""
    _base_pend = dict(respuesta)
    if pend_columnas is not None:
        _base_pend["columnas"] = pend_columnas
        _base_pend["filas"] = pend_filas or []
    _pend = _armar_pendiente_resultado(
        _base_pend, ["tabla", "grafico"], sujeto=sujeto, categoria=categoria)
    _tema = {"categoria": categoria, "sujeto": sujeto, "es_marca": True}
    _tema.update(tema_extra or {})
    log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=sql, estado="OK", categoria=categoria,
        filas_devueltas=len(filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        resumen=str(resumen)[:300],
    )
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300], "resumen": str(resumen)[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_tema,
        pregunta_pendiente=(_json_global.dumps(_pend, ensure_ascii=False)
                            if _pend else None),
    )
    respuesta["pendiente_resultado"] = _pend
    return respuesta


def _respuesta_marcas(context: dict, pregunta: str, start_time: float,
                      max_rows: int) -> dict | None:
    """Handler Python de marcas: sin Gemini, con datos reales de articulos.marca."""
    from .. import services as _svc
    _tabla_desde_opciones = _svc._tabla_desde_opciones
    _opciones_struct = _svc._opciones_struct
    _respuesta_seguimiento_D = _svc._respuesta_seguimiento_D
    _reales = _marcas_reales()
    _int = _intencion_marca(pregunta, _reales)
    if not _int:
        return None
    _accion = _int["accion"]
    _marca = _int["marca"]
    _es_plural = _int.get("es_plural", False)

    if _accion == "lista":
        if not _reales:
            _r = _resp_vaga(
                "No hay marcas registradas en la base de datos. ¿Quieres ver el catálogo de productos?")
            _r["titulo"] = "Marcas de productos"
            return _r
        _items = [
            f"{_nombre_display(_m)} — {_n} producto"
            f"{'s' if _n != 1 else ''}" for _m, _n in _reales
        ]
        _txt = f"Tenemos **{len(_reales)} marcas**."
        _r = _resp_vaga(
            _txt,
            _tabla_desde_opciones(_items, intro=""),
            _opciones_struct(_items, intro="",
                             pregunta_final="¿Quieres ver los productos de alguna marca?"),
        )
        _r["titulo"] = "Marcas de productos"
        _r["pregunta"] = "¿Quieres ver los productos de alguna marca?"
        _sin = _productos_sin_marca()
        if _sin:
            _r["conclusion"] = f"{_sin} productos sin marca registrada en la base."
        return _log_y_guardar_marcas(
            context, pregunta,
            "SELECT TRIM(marca), COUNT(*) FROM articulos GROUP BY TRIM(marca)",
            _reales, _txt, start_time, "marcas", _r, "Marcas de productos",
            pend_columnas=["Marca", "Cantidad"],
            pend_filas=[[_m, _n] for _m, _n in _reales])

    # «Marca más vendida» no necesita una marca previa: se calcula de los datos.
    # El resto necesita una marca concreta; nunca se deduce del nombre del producto.
    if not _marca and _accion != "top":
        _escrita = _token_solicitado(pregunta)
        if not _escrita:
            return None
        _nombres = [_m for _m, _ in _reales]
        _disp = (", ".join(_nombres) if len(_nombres) <= 20
                 else ", ".join(_nombres[:20]) + f"… y {len(_nombres) - 20} más") \
            or "ninguna registrada"
        _txt = (f"No encontré la marca {_escrita}. "
                f"Las marcas disponibles son: {_disp}.")
        _r = _resp_vaga(_txt)
        _r["titulo"] = "Marcas de productos"
        _r["pregunta"] = "¿Quieres ver los productos de alguna marca?"
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="marcas",
            filas_devueltas=0,
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            resumen=_txt[:300],
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _txt[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"categoria": "marcas", "sujeto": "Marcas de productos",
                         "es_marca": True},
            pregunta_pendiente=None,
        )
        return _r

    _display = _nombre_display(_marca)
    _suc_txt = context.get("sucursal_nombre") or "tu sucursal"

    if _accion == "productos":
        _sql = _sql_productos(_marca, context)
        try:
            with connection.cursor() as _cur_m:
                _cur_m.execute(_sql, [_marca])
                _filas = [[str(r[0] or ""), serialize_cell_value(r[1]),
                           serialize_cell_value(r[2])] for r in _cur_m.fetchall()]
        except Exception as _e_m:
            logger.warning("productos por marca: %s", _e_m)
            return None
        if not _filas:
            return None
        def _fmt_producto(f):
            try:
                _precio = f"{float(f[2] or 0):,.2f}"
            except (TypeError, ValueError):
                _precio = str(f[2] or "")
            try:
                _st = f"{float(f[1] or 0):g}"
            except (TypeError, ValueError):
                _st = str(f[1] or "")
            return f"{f[0]} — Stock {_st} — S/ {_precio}"
        _items = [_fmt_producto(f) for f in _filas]
        _txt = f"Estos son los {len(_filas)} productos de {_display} en {_suc_txt}."
        _r = _resp_vaga(
            _txt,
            _tabla_desde_opciones(_items, intro=""),
            _opciones_struct(_items, intro="",
                             pregunta_final="¿Los quieres en tabla o ver cuánto se vendió este mes?"),
        )
        _r["titulo"] = f"Productos de {_display}"
        _r["pregunta"] = "¿Los quieres en tabla o ver cuánto se vendió este mes?"
        return _log_y_guardar_marcas(
            context, pregunta, _sql, _filas, _txt, start_time,
            "productos_marca", _r, f"Productos de {_display}",
            {"marca": _marca},
            pend_columnas=["Producto", "Stock", "Precio"], pend_filas=_filas)

    if _accion == "stock":
        _sql = _sql_stock(_marca, context)
        try:
            with connection.cursor() as _cur_m:
                _cur_m.execute(_sql, [_marca])
                _filas = [[str(r[0] or ""), serialize_cell_value(r[1])]
                          for r in _cur_m.fetchall()]
        except Exception as _e_m:
            logger.warning("stock por marca: %s", _e_m)
            return None
        if not _filas:
            _txt = f"No hay stock registrado de {_display} en {_suc_txt}."
            _r = _resp_vaga(_txt)
            _r["titulo"] = f"Stock de {_display}"
            return _r
        _total_st = sum(float(f[1] or 0) for f in _filas)
        _txt = (f"{_display} tiene {len(_filas)} productos con stock en {_suc_txt}, "
                f"con {_total_st:,.0f} unidades en total. "
                "¿Lo quieres en gráfico o comparado con otra marca?")
        _r = _respuesta_seguimiento_D(
            context, pregunta, f"Stock de {_display}", _txt,
            ["Producto", "Stock"], _filas, "stock_marca", start_time, None)
        return _log_y_guardar_marcas(
            context, pregunta, _sql, _filas, _txt, start_time,
            "stock_marca", _r, f"Stock de {_display}", {"marca": _marca})

    _ini, _fin, _etq = _periodo_de(pregunta)
    _rango = (f"del {_ini.day:02d}/{_ini.month:02d} al "
              f"{_fin.day:02d}/{_fin.month:02d} ({_etq})")
    _sql = _sql_ventas(
        None if _accion == "top" else _marca, context, _ini, _fin,
        top=(_accion == "top"))
    _params = _parametros_ventas(
        _marca, _ini, _fin, top=(_accion == "top"))
    try:
        with connection.cursor() as _cur_m:
            _cur_m.execute(_sql, _params)
            _filas = [[str(r[0] or ""), serialize_cell_value(r[1]),
                       serialize_cell_value(r[2])] for r in _cur_m.fetchall()]
    except Exception as _e_m:
        logger.warning("ventas por marca: %s", _e_m)
        return None
    if not _filas:
        _txt = f"No hay ventas registradas de {_display} {_rango} en {_suc_txt}."
        _r = _resp_vaga(_txt)
        _r["titulo"] = (f"Ventas de {_display}" if _accion == "ventas"
                        else "Marca más vendida")
        return _r
    # Respuesta inicial: texto + tarjetas (+ lista numerada si es ranking).
    # La tabla y el gráfico se dejan al pendiente, solo si el usuario los pide.
    if _accion == "top":
        _mejor = _filas[0]
        if _es_plural:
            _total_marcas = sum(float(f[1] or 0) for f in _filas)
            _unidades_marcas = sum(float(f[2] or 0) for f in _filas)
            _txt = (
                f"Las {len(_filas)} marcas más vendidas {_rango} generaron "
                f"**S/ {_total_marcas:,.2f}** en {_suc_txt}. "
                "¿Quieres ver los productos de alguna marca o compararlas entre sí?"
            )
            _titulo = f"Marcas más vendidas — {_etq}"
            _tarjetas = [
                {"etiqueta": f"N.º 1: {_nombre_display(_mejor[0])}",
                 "valor": f"S/ {float(_mejor[1] or 0):,.2f}", "tono": "azul",
                 "principal": True},
                {"etiqueta": f"Total (top {len(_filas)})",
                 "valor": f"S/ {_total_marcas:,.2f}", "tono": "verde"},
                {"etiqueta": "Unidades totales",
                 "valor": f"{_unidades_marcas:,.0f}", "tono": "naranja"},
            ]
        else:
            _txt = (f"La marca más vendida {_rango} es "
                    f"{_nombre_display(_mejor[0])}, con "
                    f"**S/ {float(_mejor[1] or 0):,.2f}** vendidos "
                    f"({float(_mejor[2] or 0):,.0f} unidades) en {_suc_txt}. "
                    "¿Quieres ver sus productos o compararla con el periodo anterior?")
            _titulo = "Marca más vendida"
            _tarjetas = [
                {"etiqueta": "Total vendido",
                 "valor": f"S/ {float(_mejor[1] or 0):,.2f}", "tono": "azul"},
                {"etiqueta": "Unidades",
                 "valor": f"{float(_mejor[2] or 0):,.0f}", "tono": "verde"},
            ]
        _cols, _cat = ["Marca", "Total vendido", "Unidades"], "top_marca"
        _filas_mostrar = _filas if _es_plural else _filas[:5]
        _lista_ranking = _construir_lista_ranking(
            f"Marcas más vendidas — {_etq}",
            ["Marca", "Total vendido", "Unidades"],
            [[_nombre_display(f[0]),
              f"S/ {float(f[1] or 0):,.2f}", f"{float(f[2] or 0):,.0f}"]
             for f in _filas_mostrar],
        )
    else:
        _total_v = sum(float(f[2] or 0) for f in _filas)
        _unidades_v = sum(float(f[1] or 0) for f in _filas)
        _txt = (f"Vendimos **S/ {_total_v:,.2f}** de {_display} {_rango} "
                f"en {_suc_txt}, en {len(_filas)} productos. "
                "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?")
        _titulo, _cols, _cat = (f"Ventas de {_display}",
                                ["Producto", "Cantidad", "Total"], "ventas_marca")
        _filas_mostrar = _filas
        _tarjetas = [
            {"etiqueta": "Total vendido",
             "valor": f"S/ {_total_v:,.2f}", "tono": "azul"},
            {"etiqueta": "Unidades",
             "valor": f"{_unidades_v:,.0f}", "tono": "verde"},
            {"etiqueta": "Productos",
             "valor": f"{len(_filas):,}", "tono": "naranja"},
        ]
        _lista_ranking = None
    _r = {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "categoria": _cat, "titulo": _titulo, "respuesta": _txt,
        "explicacion": _titulo, "mostrar": "texto", "mostrar_tabla": False,
        "ofrecer_reporte": False, "sugerencia": None,
        "puede_generar_reporte": False, "plantilla_disponible": None,
        "columnas": _cols, "filas": _filas_mostrar,
        "total_filas": len(_filas_mostrar), "totales": {},
        "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "opciones": None, "log_id": None,
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "tarjetas": _tarjetas,
        "lista_ranking": _lista_ranking,
    }
    _tema_extra_m = None
    if _accion == "top":
        _tema_extra_m = {
            "ranking_marcas": {"es_plural": _es_plural, "limite": len(_filas_mostrar)},
            "fecha_inicio": _ini.isoformat(),
            "fecha_fin": _fin.isoformat(),
            "periodo_etiqueta": _etq,
            "periodo": _etq,
        }
    elif _accion == "ventas" and _marca:
        # Fix 4: persistir la marca y el periodo para que seguimiento pueda
        # mostrar "SIKA en noviembre" sin perder el contexto de marca.
        _tema_extra_m = {
            "marca": _marca,
            "fecha_inicio": _ini.isoformat(),
            "fecha_fin": _fin.isoformat(),
            "periodo_etiqueta": _etq,
            "periodo": _etq,
        }
    return _log_y_guardar_marcas(
        context, pregunta, _sql, _filas_mostrar, _txt, start_time,
        _cat, _r, _titulo, tema_extra=_tema_extra_m)


# ── Entrada del router: bloque de marcas movido desde flujo_principal ────────
# Solo se trasladó el código; las condiciones y el orden son los originales.

def detectar_marcas(pregunta: str, accion) -> bool:
    """True cuando la pregunta se resuelve con el handler de marcas."""
    if accion:
        return False
    return bool(_intencion_marca(pregunta, _marcas_reales()))


def responder_marcas(context: dict, pregunta: str, start_time: float,
                     max_rows: int):
    """Reutiliza el handler de marcas ya existente."""
    return _respuesta_marcas(context, pregunta, start_time, max_rows)


def _sql_ventas_top_lim(context, inicio, fin, limite):
    """SQL de ranking de marcas con límite variable (1–50)."""
    n = max(1, min(int(limite or 10), 50))
    lineas = [
        "SELECT TRIM(a.marca) AS marca,",
        " ROUND(SUM(df.cantidad * df.preuni), 2) AS total_vendido,",
        " SUM(df.cantidad) AS unidades",
        "FROM detfactu df",
        "JOIN factura f ON f.idfactura = df.idfactura",
        "JOIN articulos a ON a.idproduct = df.idproduct",
        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
        "  AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()",
        "  AND a.marca IS NOT NULL AND TRIM(a.marca) NOT IN ('', '-')",
    ]
    suc = _filtro_sucursal(context)
    if suc:
        lineas.append(suc)
    lineas += [" GROUP BY TRIM(a.marca)", " ORDER BY total_vendido DESC", f"LIMIT {n}"]
    return "\n".join(lineas)


def _respuesta_top_marcas_vago(context, start_time, ini, fin, etq, limite):
    """Ejecuta el ranking top de marcas con periodo y límite ya conocidos (seguimiento)."""
    _suc_txt = ("todas las sucursales" if context.get("is_admin")
                else context.get("sucursal_nombre") or "tu sucursal")
    _rango = f"en {etq}"
    _sql = _sql_ventas_top_lim(context, ini, fin, limite)
    _params = [ini.isoformat(), fin.isoformat()]
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _params)
            _filas = [[str(r[0] or ""), serialize_cell_value(r[1]),
                       serialize_cell_value(r[2])] for r in _cur.fetchall()]
    except Exception as _e:
        logger.warning("top marcas vago: %s", _e)
        return {"success": False}
    if not _filas:
        return {"success": False}
    _filas_mostrar = _filas
    _mejor = _filas_mostrar[0]
    _total_marcas = sum(float(f[1] or 0) for f in _filas_mostrar)
    _unidades_marcas = sum(float(f[2] or 0) for f in _filas_mostrar)
    _titulo = f"Marcas más vendidas — {etq}"
    _txt = (
        f"Las {len(_filas_mostrar)} marcas más vendidas {_rango} generaron "
        f"**S/ {_total_marcas:,.2f}** en {_suc_txt}. "
        "¿Quieres ver los productos de alguna marca o compararlas entre sí?"
    )
    _tarjetas = [
        {"etiqueta": f"N.º 1: {_nombre_display(_mejor[0])}",
         "valor": f"S/ {float(_mejor[1] or 0):,.2f}", "tono": "azul",
         "principal": True},
        {"etiqueta": f"Total (top {len(_filas_mostrar)})",
         "valor": f"S/ {_total_marcas:,.2f}", "tono": "verde"},
        {"etiqueta": "Unidades totales",
         "valor": f"{_unidades_marcas:,.0f}", "tono": "naranja"},
    ]
    _cols = ["Marca", "Total vendido", "Unidades"]
    _lista_ranking = _construir_lista_ranking(
        _titulo, _cols,
        [[_nombre_display(f[0]), f"S/ {float(f[1] or 0):,.2f}", f"{float(f[2] or 0):,.0f}"]
         for f in _filas_mostrar],
    )
    _r = {
        "success": True, "tipo_respuesta": "consulta", "pregunta": "",
        "categoria": "top_marca", "titulo": _titulo, "respuesta": _txt,
        "explicacion": _titulo, "mostrar": "texto", "mostrar_tabla": False,
        "ofrecer_reporte": False, "sugerencia": None,
        "puede_generar_reporte": False, "plantilla_disponible": None,
        "columnas": _cols, "filas": _filas_mostrar,
        "total_filas": len(_filas_mostrar), "totales": {},
        "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "opciones": None, "log_id": None,
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "tarjetas": _tarjetas,
        "lista_ranking": _lista_ranking,
    }
    _tema_extra = {
        "ranking_marcas": {"es_plural": True, "limite": len(_filas_mostrar)},
        "fecha_inicio": ini.isoformat(),
        "fecha_fin": fin.isoformat(),
        "periodo_etiqueta": etq,
        "periodo": etq,
    }
    return _log_y_guardar_marcas(
        context, "", _sql, _filas_mostrar, _txt, start_time,
        "top_marca", _r, "top marcas", tema_extra=_tema_extra)


# ── Seguimiento del ranking de marcas (periodo o cantidad) ────────────────────

_RE_TODOS_RANKING_MARCAS = _re.compile(
    r"^\s*tod[oa]s?\s*(?:las\s+marcas?)?\s*$",
    _re.IGNORECASE,
)
_RE_RANKING_MARCAS_NO = _re.compile(
    r"\b(?:cuant[oa]s?|vendimos|compramos|facturamos|comparar|comparamos|"
    r"grafic\w*|tabla|pdf|excel|documento|reporte|resumen|alert\w*)\b",
    _re.IGNORECASE,
)


def _respuesta_ventas_marca_vago(context, start_time, marca, ini, fin, etq):
    """Ventas de una marca específica en periodo nuevo (seguimiento Fix 4)."""
    _display = _nombre_display(marca)
    _suc_txt = ("todas las sucursales" if context.get("is_admin")
                else context.get("sucursal_nombre") or "tu sucursal")
    _sql = _sql_ventas(marca, context, ini, fin, top=False)
    _params = _parametros_ventas(marca, ini, fin, top=False)
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _params)
            _filas = [[str(r[0] or ""), serialize_cell_value(r[1]),
                       serialize_cell_value(r[2])] for r in _cur.fetchall()]
    except Exception as _e:
        logger.warning("ventas marca vago: %s", _e)
        return None
    if not _filas:
        _r = _resp_vaga(f"No hay ventas de {_display} en {etq} en {_suc_txt}.")
        _r["titulo"] = f"Ventas de {_display}"
        return _r
    _total_v = sum(float(f[2] or 0) for f in _filas)
    _unidades_v = sum(float(f[1] or 0) for f in _filas)
    _txt = (f"Vendimos **S/ {_total_v:,.2f}** de {_display} en {etq} "
            f"en {_suc_txt}, en {len(_filas)} productos. "
            "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?")
    _titulo = f"Ventas de {_display}"
    _r = {
        "success": True, "tipo_respuesta": "consulta", "pregunta": "",
        "categoria": "ventas_marca", "titulo": _titulo, "respuesta": _txt,
        "explicacion": _titulo, "mostrar": "texto", "mostrar_tabla": False,
        "ofrecer_reporte": False, "sugerencia": None,
        "puede_generar_reporte": False, "plantilla_disponible": None,
        "columnas": ["Producto", "Cantidad", "Total"], "filas": _filas,
        "total_filas": len(_filas), "totales": {},
        "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "opciones": None, "log_id": None,
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [],
        "tarjetas": [
            {"etiqueta": "Total vendido", "valor": f"S/ {_total_v:,.2f}", "tono": "azul"},
            {"etiqueta": "Unidades", "valor": f"{_unidades_v:,.0f}", "tono": "verde"},
            {"etiqueta": "Productos", "valor": f"{len(_filas):,}", "tono": "naranja"},
        ],
        "lista_ranking": None,
    }
    return _log_y_guardar_marcas(
        context, "", _sql, _filas, _txt, start_time,
        "ventas_marca", _r, _titulo,
        tema_extra={"marca": marca, "fecha_inicio": ini.isoformat(),
                    "fecha_fin": fin.isoformat(), "periodo_etiqueta": etq,
                    "periodo": etq})


def responder_ranking_marcas_seguimiento(context, pregunta, contexto_activo,
                                         start_time, max_rows=100):
    """«quiero las 3», «todas», «pero de noviembre» sobre el ranking de marcas activo."""
    from .seguimiento import _RE_CONTINUACION_PERIODO, _RE_TEMA_CONSULTA
    _ta = (contexto_activo or {}).get("tema_activo") or {}
    _marca_m = _ta.get("ranking_marcas")
    _marca_esp = _ta.get("marca")  # marca específica (Fix 4)
    if not isinstance(_marca_m, dict) and not _marca_esp:
        return None
    _t = _qt(pregunta or "").lower().strip().rstrip(".!?¡¿ ")
    if not _t:
        return None
    if _RE_RANKING_MARCAS_NO.search(_t):
        return None
    if _intencion_marca(_t, _marcas_reales()):
        return None
    _per = _detectar_periodo_simple(_t)
    _lim = _detectar_limite_pedido(_t)
    _es_todos = bool(_RE_TODOS_RANKING_MARCAS.match(_t))
    _nombra_otro = bool(_RE_TEMA_CONSULTA.search(_t))
    _solo_periodo = (bool(_per) and not _nombra_otro
                     and (bool(_RE_CONTINUACION_PERIODO.match(_t))
                          or len(_t.split()) <= 6))
    _solo_limite = (_lim is not None and not _per and not _nombra_otro
                    and len(_t.split()) <= 5)
    if not (_solo_periodo or _solo_limite or _es_todos):
        return None
    if _per:
        _ini, _fin, _etq = _per[0], _per[1], _per[2]
        if _etq in ("mes pasado", "mes anterior", "ultimo mes"):
            _etq = f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
        elif _etq in ("semana pasada", "semana anterior"):
            _etq = (f"semana del {_ini.day:02d}/{_ini.month:02d}"
                    f" al {_fin.day:02d}/{_fin.month:02d}")
        elif _etq in ("año pasado", "ano pasado"):
            _etq = f"año {_ini.year}"
    else:
        from datetime import date as _d, datetime as _dt
        _etq = str(_ta.get("periodo_etiqueta") or _ta.get("periodo") or "este mes")
        _ini_s = _ta.get("fecha_inicio") or ""
        _fin_s = _ta.get("fecha_fin") or ""
        try:
            _ini = _dt.fromisoformat(_ini_s).date() if _ini_s else _d.today().replace(day=1)
            _fin = _dt.fromisoformat(_fin_s).date() if _fin_s else _d.today()
        except Exception:
            _ini = _d.today().replace(day=1)
            _fin = _d.today()
    # Fix 4: si hay marca específica y el usuario cambió el periodo, re-ejecutar
    # ventas de esa marca en el nuevo periodo (ej.: "y en noviembre" tras SIKA).
    # Fix 4: si hay marca especA-fica y el usuario cambiA3 el periodo, re-ejecutar
    # ventas de esa marca en el nuevo periodo (ej.: "y en noviembre" tras SIKA).
    if _marca_esp and _solo_periodo:
        _prev_ini_m = _ta.get("fecha_inicio") or ""
        _prev_fin_m = _ta.get("fecha_fin") or ""
        _prev_etq_m = str(_ta.get("periodo_etiqueta") or _ta.get("periodo") or "")
        _r = _respuesta_ventas_marca_vago(
            context, start_time, _marca_esp, _ini, _fin, _etq)
        if _r and _prev_ini_m and _prev_etq_m and _prev_etq_m != _etq:
            from ..audit_logger import get_contexto_activo as _gctx_m, upsert_contexto as _up_m
            import json as _json_m
            _ctx_post = _gctx_m(context["user_id"]) or {}
            _ta_post = (_ctx_post.get("tema_activo") or {}).copy()
            _ta_post.update({
                "periodo_anterior_inicio": _prev_ini_m,
                "periodo_anterior_fin": _prev_fin_m,
                "periodo_anterior_etq": _prev_etq_m,
            })
            _pend_raw_m = _ctx_post.get("pregunta_pendiente")
            _pend_m = None
            if _pend_raw_m:
                try:
                    _cand_m = _json_m.loads(_pend_raw_m)
                    if isinstance(_cand_m, dict):
                        _pend_m = _cand_m
                except (TypeError, ValueError):
                    _pend_m = None
            if isinstance(_pend_m, dict):
                _pend_m["periodo_anterior_inicio"] = _prev_ini_m
                _pend_m["periodo_anterior_fin"] = _prev_fin_m
                _pend_m["periodo_anterior_etq"] = _prev_etq_m
                _pend_raw_m = _json_m.dumps(_pend_m, ensure_ascii=False)
            _up_m(context["user_id"], nuevo_turno=None,
                  tema_activo=_ta_post, pregunta_pendiente=_pend_raw_m)
        return _r
    if not isinstance(_marca_m, dict):
        return None
    if _es_todos:
        _limite = 50
    elif _lim is not None:
        _limite = _lim
    else:
        _limite = int(_marca_m.get("limite") or 0) or 10
    return _respuesta_top_marcas_vago(context, start_time, _ini, _fin, _etq, _limite)
