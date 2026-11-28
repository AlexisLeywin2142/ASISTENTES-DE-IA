"""Deteccion de acciones sobre graficos existentes (Python-first).

Constantes y funciones que deciden si el usuario quiere cambiar el tipo de
grafico, agregar/quitar comparacion, mostrar tabla, filtrar por tipo de
documento o comparar con otro periodo, todo SIN nueva consulta a BD.
"""
import re as _re

from .periodos import _qt

# ── Python-first: cambio de tipo de gráfico sin nueva consulta ───────────────
_CAMBIO_GRAFICO_RE = _re.compile(
    r'(en\s+|a\s+|de\s+|gr[áa]fico\s+de\s+|pasalo?\s+(?:a|en)\s+|ponlo?\s+(?:en|a)\s+'
    r'|grafic[aá]lo?\s+(?:en\s+)?|ahora\s+(?:en\s+)?|lo\s+puedes?\s+graficar\s+(?:en\s+)?)'
    r'(barras?(?:_h)?|l[íi]nea[ls]?|lineal?|apilad[ao]s?)',
    _re.IGNORECASE,
)
_TIPO_GRAFICO_MAP = {
    'barra': 'barras', 'barras': 'barras', 'barras_h': 'barras_h',
    'linea': 'lineas', 'lineas': 'lineas', 'línea': 'lineas', 'líneas': 'lineas',
    'lineal': 'lineas', 'linear': 'lineas',
    'apilada': 'apiladas', 'apiladas': 'apiladas', 'apilado': 'apiladas',
}
# "hazme un gráfico" INICIA un tema nuevo; "hazme el gráfico" actúa sobre el
# resultado ya mostrado. Por eso la forma con «un» NO entra en esta expresión.
_PIDE_GRAFICO_RE = _re.compile(
    r'^\s*(?:hazme?\s+el\s+gr[áa]fico|mu[eé]strame?\s+(?:el\s+)?gr[áa]fico'
    r'|grafic[aá](?:lo|me)|en\s+gr[áa]fico|con\s+(?:el\s+)?gr[áa]fico'
    r'|lo\s+quiero\s+(?:con|en)\s+gr[áa]fico'
    r'|quiero\s+(?:ver(?:lo)?\s+)?(?:con|en)\s+gr[áa]fico'
    r'|si\s+pero\s+en\s+gr[áa]fico'
    r'|(?:puedes?|podr[ií]as?)\s+(?:poner(?:le)?|agregar(?:le)?|a[ñn]adir(?:le)?)\s+(?:el\s+)?gr[áa]fico)\s*$',
    _re.IGNORECASE,
)
# Un pedido nuevo de gráfico lleva «un/otro gráfico» y NO lleva pronombre
# (lo/la/los/le/eso). Con pronombre o «agrégale/ponle» es una acción sobre lo
# que ya está en pantalla.
_PRONOMBRE_RESULTADO_RE = _re.compile(
    r'\b(?:lo|la|los|las|le|eso|este|esta|estos|estas|ese|esa|su|sus)\b',
    _re.IGNORECASE,
)
_VERBO_CREAR_GRAFICO_RE = _re.compile(
    r'\b(?:hazme|haz|hacer|crea|crear|genera|generar|arma|armar|quiero|necesito|dame)\b',
    _re.IGNORECASE,
)


def _es_pedido_nuevo_grafico(texto: str) -> bool:
    """Detecta «quiero hacer un gráfico» / «otro gráfico», sin pronombre."""
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s]+|[¿?¡!.\s]+$", "", t)
    if not t or not _re.search(r"\bgrafic\w*\b", t):
        return False
    if _PRONOMBRE_RESULTADO_RE.search(t):
        return False
    if _re.search(r"\b(?:agrega(?:le|me)?|agregarle|ponle|ponerle|a[ñn]adele)\b", t):
        return False
    if _re.match(r"^(?:un|otro)\s+gr[áa]fic\w*\b", t):
        return True
    return bool(
        _VERBO_CREAR_GRAFICO_RE.search(t)
        and _re.search(r"\b(?:un|otro)\s+gr[áa]fic\w*\b", t)
    )


# Cambios de gráfico que no llevan tipo explícito, sobre un reporte activo.
_SIN_GRAFICO_RE = _re.compile(
    r'^\s*(?:sin|quita|quitar|elimina|saca|sin\s+el|quita\s+el)\s+(?:el\s+)?gr[áa]fico(?:s)?\s*$',
    _re.IGNORECASE,
)
_CON_COMPARACION_RE = _re.compile(
    r'^\s*(?:con|agrega|agregar|a[ñn]ade|pon|poner|muestra|mostrar|quiero)\s+'
    r'(?:el\s+|la\s+|un\s+)?comparaci[oó]n\s*$',
    _re.IGNORECASE,
)
_QUITAR_COMPARACION_RE = _re.compile(
    r'^\s*(?:sin|quita|quitar|elimina|saca)\s+(?:la\s+)?comparaci[oó]n\s*$',
    _re.IGNORECASE,
)
# Python-first: "muéstrame esos" / "en tabla" / "el listado" → re-ejecutar última consulta
_MOSTRAR_ESOS_RE = _re.compile(
    r'^\s*(?:'
    # "me muestras", "muéstramelo", "muéstrame" sueltos sobre el resultado activo
    # => tabla en el chat. No acepta "reporte/informe/descargar" porque la
    # expresión está anclada al final de la frase.
    r'me\s+muestras?(?:\s+(?:lo|la|los|las|eso|esos|esas|el\s+listado|la\s+tabla|los\s+datos?))?'
    r'|mu[eé]strame(?:lo|la|los|las)?'
    r'|mu[eé]strame?\s+(?:esos?|eso|la\s+tabla|los\s+datos?|las?\s+facturas?|las?\s+boletas?|los?\s+comprobantes?)'
    r'|esos?\s*'
    r'|en\s+tabla|la\s+tabla|el\s+listado|el\s+detalle'
    r'|dame\s+la\s+lista|p[áa]samelo?\s+en\s+(?:un\s+)?registro'
    r'|mu[eé]strame?\s+(?:la\s+)?lista|mu[eé]strame?\s+el\s+detalle'
    r'|(?:le\s+)?(?:puedes?\s+)?agr[eé]g(?:ale|ale|ar(?:le)?)\s+(?:con\s+)?(?:la\s+)?tabla'
    r'|agr[eé]gale?\s+tabla'
    r'|(?:pon(?:le|er)?|a[ñn]ad(?:e|ir(?:le)?))\s+(?:la\s+)?tabla'
    r'|con\s+(?:la\s+)?tabla'
    r'|(?:y\s+)?(?:en\s+)?tabla\??'
    r'|(?:mu[eé]strame?\s+)?tambi[eé]n\s+(?:la\s+)?tabla'
    r'|quiero\s+ver\s+(?:la\s+)?tabla'
    # Tolerancia a faltas de ortografía del usuario
    r'|(?:me\s+(?:lo\s+)?)?(?:p[áa]sa(?:me|r|lo|rlo|s)?(?:lo)?)\s+(?:sen|en|un)\s+tablas?'
    r'|(?:ponlo|ponerlo|pon|mu[eé]strame)\s+(?:sen|en)\s+tablas?'
    r'|(?:en|sen)\s+tablas?'
    r'|tablas?\s+por\s+favor'
    r'|por\s+d[ií]as'
    r')\s*$',
    _re.IGNORECASE,
)
# Python-first: "solo facturas" / "solo boletas" → reemplazar filtro documen sin romper GROUP BY
_RE_SOLO_TIPO_DOC = _re.compile(
    r'^\s*(?:solo\s+(?:las?\s+)?|s[oó]lo\s+(?:las?\s+)?)(facturas?|boletas?)\s*$',
    _re.IGNORECASE,
)
# Palabras temporales que indican pregunta nueva (no cambio de gráfico puro)
_TEMPORAL_KEYS = (
    "mes", "semana", "ayer", "hoy", "año", "anio", "enero", "febrero", "marzo", "abril",
    "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    "ene", "feb", "mar", "abr", "jun", "jul", "ago", "sep", "oct", "nov", "dic",
    "pasado", "anterior", "actual", "último", "ultimo", "esta", "este",
)
# Python-first: "compáralo con X" / "comparado con X" / "vs X" → usa contexto activo
_RE_COMPARAR_CON = _re.compile(
    r'^\s*(?:'
    r'comp[áa]ral[ao]s?\s+con|comparad[ao]s?\s+con'
    # tolerancia a faltas: coparnacion / conparacion
    r'|coparnaci[oó]n\s+con|conparaci[oó]n\s+con'
    r'|(?:ahora\s+)?(?:lo\s+)?puedes?\s+hacer\s+una\s+(?:coparnaci[oó]n|comparaci[oó]n)\s+con'
    r'|(?:haz|hacer|hazme|hacerme)\s+una\s+(?:coparnaci[oó]n|comparaci[oó]n)\s+con'
    # "y ahora los puedes comparar con el mes anterior" / "ahora compáralo con..."
    r'|(?:y\s+)?ahora\s+(?:los|lo|las|la)?\s*puedes?\s+comparar\s+con'
    r'|(?:los|lo|las|la)\s+puedes?\s+comparar\s+con'
    r'|puedes?\s+comparar(?:los|lo|las|la)?\s+con'
    r'|(?:y\s+)?ahora\s+compar[áa]l[ao]s?\s+con'
    r'|(?:ahora\s+)?compar[áa]l[ao]s?\s+con'
    # "con el mes anterior" / "con el mes pasado" como frase suelta
    r'|con\s+(?=el\s+(?:mes|semana|a[ñn]o)\s+(?:anterior|pasad[ao]))'
    r'|vs\.?\s+|versus\s+|contra\s+'
    r')'
    r'(?:el\s+|la\s+|los\s+|las\s+|la\s+el\s+|el\s+la\s+)?(.+)$',
    _re.IGNORECASE,
)


def _tipo_cambio_grafico(texto):
    """Detecta 'en barras', 'lo puede hacer en barras', 'cámbialo a línea'."""
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if not _re.search(r"\b(?:barras?|lineas?|lineal)\b", t):
        return None
    if "compar" in t or "anterior" in t or "pasado" in t:
        return None
    tipo = "lineas" if any(k in t for k in ("linea", "lineas", "lineal")) else "barras"
    # «y en barras», «ahora en línea» también cambian el gráfico actual.
    if _re.match(r"^(?:(?:y|ahora)\s+)?(?:en|con|sen)\s+"
                 r"(?:barras?|lineas?|lineal)\b", t):
        return tipo
    if _re.search(
            r"\b(?:cambia|cambialo|cambiar|hacer|hacelo|hazlo|pon|ponlo"
            r"|puede|puedes|quiero|ver|deja|dejalo|convertir"
            r"|agrega|agregale|agregar|agrégale)\b"
            r".{0,35}?\b(?:en|a|de)\s+(?:barras?|lineas?|lineal)\b", t):
        return tipo
    return None


def _pide_agregar_grafico(texto):
    """«agrégale un gráfico», «lo quiero en gráfico», sobre el resultado actual.

    Nunca confunde un pedido nuevo («hacer un gráfico») con esta acción.
    """
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if not t or not _re.search(r"\bgrafic\w*\b", t):
        return False
    if any(k in t for k in ("compar", "anterior", "pasado")):
        return False
    if _es_pedido_nuevo_grafico(texto):
        return False
    if _re.match(r"^(?:en|con)\s+(?:el\s+)?gr[áa]fic\w*\b", t):
        return True
    _agregar = _re.search(
        r"\b(?:agrega|agregale|agregar|agregarle|anade|anadele|pon|ponle"
        r"|ponerle|muestra|muestreme|muestralo|verlo|dame|ver)\b", t)
    _pronombre = (_PRONOMBRE_RESULTADO_RE.search(t)
                  or _re.search(r"\b(?:agregale|agregarle|ponle|ponerle|anadele|muestralo|verlo)\b", t))
    if _agregar and _pronombre:
        return True
    return bool(
        _pronombre
        and _re.search(r"\b(?:quiero|haz|hacer|genera|generar|necesito)\b", t)
        and _re.search(r"\b(?:en|con)\s+gr[áa]fic\w*\b", t)
    )


# ── Utilidades para preparar series de gráfico ───────────────────────────────
_GRAFICO_FECHA_RE = _re.compile(
    r"^\s*(?:\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2})\s*$")
_GRAFICO_ETIQUETA_CLAVES = (
    "fecha", "dia", "semana", "mes", "periodo", "cliente", "apellidos",
    "razon", "nombre", "producto", "articulo", "proveedor", "vendedor",
    "descripcion", "linea", "sucursal", "categoria",
)
_GRAFICO_MONEY_CLAVES = (
    "total_vendido", "total_comprado", "total_cobrado", "monto_total",
    "total", "monto", "importe", "venta", "compra", "saldo",
)
_GRAFICO_CANT_CLAVES = (
    "stock", "cantidad", "unidades", "facturas", "boletas",
    "comprobantes", "pedidos", "ordenes",
)


def _numero_para_grafico(valor) -> float | None:
    """Convierte un valor a número; None si no es numérico."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return round(float(valor), 2)
    s = str(valor).strip()
    if not s:
        return None
    s = s.replace("S/", "").replace("s/", "").replace(" ", "")
    if s.count(",") and s.count("."):
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif s.count(","):
        s = s.replace(",", ".")
    try:
        return round(float(s), 2)
    except (TypeError, ValueError):
        return None


def _preparar_serie_grafico(columnas, filas, tipo_pedido="", categoria=""):
    """Devuelve (columnas, filas, tipo, etiqueta, valor, aviso) dibujables.

    Las listas de nombres van en barras horizontales; las series de fechas, en
    línea. Si no hay etiqueta o valor numérico devuelve None: el asistente no
    debe afirmar que agregó un gráfico que el frontend no puede dibujar.
    """
    cols = [str(c) for c in (columnas or [])]
    rows = [list(f) for f in (filas or [])
            if isinstance(f, (list, tuple)) and len(f) == len(cols)]
    if not cols or len(rows) < 2:
        return None
    low = [_qt(c).lower() for c in cols]

    def _indice(claves):
        for key in claves:
            for i, c in enumerate(low):
                if key in c:
                    return i
        return -1

    fecha_idx = _indice(("fecha", "dia", "semana", "mes", "periodo"))
    if fecha_idx >= 0 and not any(_GRAFICO_FECHA_RE.match(str(f[fecha_idx]))
                                  for f in rows):
        fecha_idx = -1
    if fecha_idx < 0:
        for i, c in enumerate(cols):
            if any(_GRAFICO_FECHA_RE.match(str(f[i])) for f in rows[:5]):
                fecha_idx = i
                break

    if fecha_idx >= 0:
        etiqueta_idx = fecha_idx
        es_tiempo = True
    else:
        etiqueta_idx = -1
        # Preferir la columna de nombre con valores no vacíos (Cliente suele
        # estar vacío y el nombre está en Apellidos).
        for key in _GRAFICO_ETIQUETA_CLAVES:
            for i, c in enumerate(low):
                if key in c and any(str(f[i]).strip() for f in rows):
                    etiqueta_idx = i
                    break
            if etiqueta_idx >= 0:
                break
        if etiqueta_idx < 0:
            for i in range(len(cols)):
                if any(str(f[i]).strip() for f in rows):
                    etiqueta_idx = i
                    break
        if etiqueta_idx < 0:
            return None
        es_tiempo = False

    valor_idx = -1
    for claves in (_GRAFICO_MONEY_CLAVES, _GRAFICO_CANT_CLAVES):
        for key in claves:
            for i, c in enumerate(low):
                if i == etiqueta_idx:
                    continue
                if key in c and any(_numero_para_grafico(f[i]) is not None
                                    for f in rows):
                    valor_idx = i
                    break
            if valor_idx >= 0:
                break
        if valor_idx >= 0:
            break
    if valor_idx < 0:
        return None

    apell_idx = next((i for i, c in enumerate(low)
                      if "apellido" in c and i != etiqueta_idx), -1)
    agrupado = {}
    for f in rows:
        etiqueta = str(f[etiqueta_idx]).strip()
        if apell_idx >= 0 and not es_tiempo:
            _ape = str(f[apell_idx]).strip()
            if _ape:
                etiqueta = f"{etiqueta} {_ape}".strip() if etiqueta else _ape
        if not etiqueta or etiqueta.lower().startswith("total"):
            continue
        numero = _numero_para_grafico(f[valor_idx])
        if numero is None:
            continue
        agrupado[etiqueta] = agrupado.get(etiqueta, 0.0) + numero

    if len(agrupado) < 2:
        return None
    items = list(agrupado.items())
    if es_tiempo:
        def _clave(item):
            s = item[0]
            m = _re.match(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$", s)
            if m:
                return (int(m.group(3)), int(m.group(2)), int(m.group(1)))
            m = _re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
            if m:
                return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return (9999, 99, 99)
        items.sort(key=_clave)
        # En series de tiempo la línea es el default, pero el usuario puede
        # pedir barras explícitamente («lo puede hacer en barras»).
        tipo = ("barras" if str(tipo_pedido).lower().startswith("bar")
                else "lineas")
        aviso = ""
    else:
        items.sort(key=lambda it: it[1], reverse=True)
        items = items[:10]
        tipo = "barras_h"
        aviso = ("Como son nombres, lo muestro en barras horizontales "
                 "para compararlos mejor. ")

    if es_tiempo:
        etiqueta = next((k for k in ("dia", "semana", "mes", "periodo")
                         if k in low[etiqueta_idx]), "fecha")
    else:
        etiqueta = ("cliente" if "cliente" in str(categoria).lower()
                    or "cliente" in low[etiqueta_idx]
                    else low[etiqueta_idx].replace(" ", "_"))
    valor = "total" if "total" in low[valor_idx] else low[valor_idx].replace(" ", "_")
    return ([etiqueta, valor],
            [[k, v] for k, v in items], tipo, etiqueta, valor, aviso)
