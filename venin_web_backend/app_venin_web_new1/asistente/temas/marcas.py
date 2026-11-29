"""Marcas reales de productos: detección, coincidencia aproximada y consultas.

La marca existe como columna ``articulos.marca`` (VARCHAR(25)); NO hay tabla
de marcas ni se deduce del nombre del producto. Todas las consultas son SELECT
y respetan el saldo de la sucursal del usuario (suma de sucursales para admin).
"""
import re as _re
import difflib as _difflib

from django.db import connection

from .periodos import _qt, _detectar_periodo_simple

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
            _re.search(r"m[aá]s\s+vendid[ao]", t)
            or _re.search(r"m[aá]s\s+vendi[oó]", t)
            or "mayor venta" in t or "marca lider" in t):
        return {"accion": "top", "marca": encontrada}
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
        return per[0], per[1], per[2]
    from datetime import date as _d
    hoy = _d.today()
    return hoy.replace(day=1), hoy, "este mes"
