"""Constantes de clasificacion de intencion y deteccion de categorias de reporte.

Datos puros: frozensets, tuplas, dicts y regex compilados. Sin logica de ejecucion.
"""
import re as _re
import unicodedata as _unicodedata

# ── Intent classification ─────────────────────────────────────────────────────
_AFIRMATIVAS_RESPONDIDO = frozenset({
    "sí", "si", "sip", "claro", "dale", "ok", "okay", "por favor",
    "generar", "genera", "generalo", "genéralo", "quiero", "sí quiero",
    "hazlo", "haz el reporte", "adelante", "perfecto", "hazme el reporte",
    "sí genéralo", "si genéralo", "si genera", "sí genera",
})
_AFIRMATIVAS_VISTAPREVIA = frozenset({
    "confirmo", "confirmar", "sí genéralo", "genéralo", "generar",
    "generar reporte", "genera el reporte", "sí, genera", "sí genera",
    "finalizar", "finalizarlo", "si finalizar", "sí finalizar",
    "sí", "si", "dale", "ok", "adelante", "claro",
})
_CANCELAR = frozenset({
    "no", "no gracias", "cancela", "cancelar", "no quiero", "no hace falta",
    "olvídalo", "olvidalo", "no me interesa", "no, gracias",
})
_USAR_PLANTILLA = frozenset({
    "el mismo", "igual", "mismo diseño", "mismo diseno",
    "usa la plantilla", "usar la plantilla",
    "sí", "si", "dale", "ok", "okay", "claro",
})
_NUEVO_DISENO = frozenset({
    "nuevo", "uno nuevo", "otro diseño", "otro diseno",
    "desde cero", "crear uno nuevo", "crear uno",
})

# ── Pedido explícito de reporte: se detecta en Python, sin llamar a Gemini ────
# Las claves se comparan normalizadas con _qt (sin tildes) y en minúsculas.
_REPORTE_KEYWORDS = (
    # "reporte" y variantes
    "crear reporte", "crear un reporte", "quiero crear un reporte",
    "hacer un reporte", "hazme un reporte", "necesito un reporte",
    "generar un reporte", "genera un reporte", "quiero un reporte",
    "un reporte de", "reporte de",
    # Sinónimos: registro, listado, lista, informe, documento, cuadro, resena, resumen, consolidado, relacion
    "crear un registro", "hazme un registro", "quiero un registro", "generar un registro", "genera un registro",
    "un registro de", "registro de",
    "crear un listado", "hazme un listado", "quiero un listado", "generar un listado", "genera un listado",
    "un listado de", "listado de",
    "una lista de", "lista de",
    "crear un informe", "hazme un informe", "quiero un informe", "generar un informe", "genera un informe",
    "un informe de", "informe de",
    "un documento de", "documento de",
    "un cuadro de", "cuadro de",
    "una resena de", "resena de",
    "un resumen de", "resumen de",
    "un consolidado de", "consolidado de",
    "una relacion de", "relacion de",
    # Typos comunes
    "un repirte", "hazme un repirte", "repirte de",
    "un reprote", "hazme un reprote", "reprote de",
    "un repote", "repote de",
    "un registo", "registo de",
)
_REPORTE_CATEGORIAS_SING = {
    "producto": "muéstrame los productos",
    "venta": "muéstrame las ventas",
    "compra": "muéstrame las compras",
    "cliente": "muéstrame los clientes",
    "inventario": "muéstrame el inventario",
    "boleta": "muéstrame las boletas",
    "factura": "muéstrame las facturas",
    "comprobante": "muéstrame los comprobantes",
}
_RE_REPORTE_CATEGORIA = _re.compile(
    r"^\s*(?:(?:quiero|necesito|hazme|hacer|generar|genera|crear|dame|mu[eé]strame)\s+)*"
    r"(?:(?:un|una|el|la|los|las)\s+)*"
    r"(?P<tipo>reporte|registro|listado|lista|informe|documento|cuadro|resena|resumen|consolidado|relacion"
    r"|repirte|reprote|repote|registo)\s+(?:de\s+|del\s+)"
    r"(?P<categoria>productos?|ventas?|boletas?|facturas?|comprobantes?|compras?|clientes?|inventario)\b"
    r"(?P<resto>.*)$",
    _re.IGNORECASE,
)
# Sinónimos sueltos ("dame el listado de compras", "un resumen del inventario",
# "hazme un reporte de ventas") inician la creación conversada del reporte.
_REPORTE_SINONIMOS_SUELTOS = {
    "reporte", "registro", "listado", "lista", "informe", "documento", "cuadro",
    "resena", "resumen", "consolidado", "relacion", "registo",
    "repirte", "reprote", "repote",
}
# "últimas N" / "las 10 últimas" / "últimos 3 clientes registrados".
# Se aplica sobre _qt(pregunta), por eso las palabras van sin tildes.
_RE_ULTIMAS_N = _re.compile(
    r"^\s*(?:(?:muestrame|muestra|dame|quiero|ver)\s+)?"
    r"(?:(?:las?|los?)\s+)?"
    r"(?:(?P<n_antes>\d{1,3})\s+)?"
    r"ultim[ao]s?\s+"
    r"(?:(?P<n_despues>\d{1,3})\s+)?"
    r"(?P<categoria>ventas?|compras?|clientes?|facturas?|boletas?|comprobantes?)"
    r"(?:\s+(?:registrad[ao]s?|ingresad[ao]s?|cread[ao]s?|emitid[ao]s?))?"
    r"\s*[.!,?]*\s*$",
    _re.IGNORECASE,
)
_RE_CATEGORIA_SUELTA = _re.compile(
    r"^\s*(?:(?:los|las|el|la)\s+)?"
    r"(?P<categoria>productos?|ventas?|boletas?|facturas?|comprobantes?|compras?|clientes?|inventario)"
    r"\s*[.!,]?\s*$",
    _re.IGNORECASE,
)

# [PARTE 3] Stock bajo: palabras clave que activan regla fija Python
_STOCK_BAJO_KEYS = (
    "stock bajo", "stock crítico", "stock critico", "bajo stock",
    "artículos críticos", "articulos criticos", "productos críticos", "productos criticos",
    "artículos con stock", "articulos con stock", "productos con stock",
    "stock mínimo", "stock minimo", "por debajo del mínimo", "por debajo del minimo",
    "nivel crítico", "nivel critico", "bajo el mínimo", "bajo el minimo",
    "falta stock", "sin stock", "agotados",
)

# Patrón para detectar columnas saldo en SQL generado por Gemini.
_RE_SALDO_COL = _re.compile(r'\bsaldo(\d{5})\b', _re.IGNORECASE)


def _fallback_tipo(pregunta: str, conv: dict = None) -> str:
    """
    Fallback Python para clasificar intenci\u00f3n cuando Gemini falla en ENTENDER.
    Usa las reglas fijas originales. Retorna tipo del nuevo esquema:
    'consulta' | 'generar_reporte' | 'cancelar' | 'usar_plantilla_fallback'
    """
    norm = pregunta.strip().lower().rstrip(".")
    _norm_no_acc = _unicodedata.normalize("NFD", norm)
    _norm_no_acc = "".join(c for c in _norm_no_acc if _unicodedata.category(c) != "Mn")
    if "reporte" in _norm_no_acc and any(w in _norm_no_acc for w in ("equivoque", "me confundi", "queria")):
        return "generar_reporte"
    if norm in _CANCELAR:
        return "cancelar"
    if conv:
        estado_conv = conv.get("estado", "")
        plantilla_id = conv.get("plantilla_id")
        if estado_conv == "respondido":
            if plantilla_id and norm in _USAR_PLANTILLA:
                return "usar_plantilla_fallback"
            if plantilla_id and norm in _NUEVO_DISENO:
                return "generar_reporte"
            if norm in _AFIRMATIVAS_RESPONDIDO:
                return "generar_reporte"
        if estado_conv == "vista_previa":
            if norm in _AFIRMATIVAS_VISTAPREVIA:
                return "generar_reporte"
    return "consulta"
