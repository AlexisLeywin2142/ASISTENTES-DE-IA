"""Deteccion de respuestas locales deterministas.

Constantes y funciones de deteccion pura que se resuelven antes de llamar
a Gemini: capacidades, listas de nombres y seguimientos. Sin acceso a BD.
"""
import re as _re

from .periodos import _qt

# ── Respuestas locales deterministas ──────────────────────────────────────────
# Se resuelven antes de llamar a Gemini: capacidades, listas de nombres y
# seguimientos sobre el mismo resultado. Así el formato no depende del modelo.
_CAPACIDADES_ITEMS = (
    ("Ventas", '"¿cómo nos fue este mes?"'),
    ("Compras", '"compras de octubre por proveedor"'),
    ("Clientes", '"clientes que más compran"'),
    ("Productos e inventario", '"productos con stock bajo"'),
    ("Cobranzas y deudas", '"¿quién nos debe?"'),
    ("Notas de crédito", '"notas de crédito de este mes"'),
    ("Proveedores", '"proveedores con más compras"'),
    ("Reportes en PDF/Excel y comparaciones", '"reporte de ventas de octubre en PDF"'),
)

# ── Ayuda general y ayuda por área ─────────────────────────────────────────────
# Preguntas que el asistente sabe responder. Se entregan como ejemplos, nunca
# como datos: no se consulta la base para mostrar esta ayuda.
_AYUDA_AREAS = (
    ("ventas", "Ventas", (
        "¿Cómo nos fue esta semana?",
        "Ventas de octubre",
        "Ventas por vendedor de octubre",
    )),
    ("compras", "Compras", (
        "Compras de octubre",
        "¿Cuánto le compramos a cada proveedor este mes?",
        "Productos más comprados de noviembre",
    )),
    ("clientes", "Clientes", (
        "¿Cuántos clientes tengo?",
        "Clientes nuevos de este mes",
        "Clientes que más compraron en noviembre",
    )),
    ("productos", "Productos e inventario", (
        "¿Qué productos tienen stock bajo?",
        "Stock de mi sucursal",
        "Productos más vendidos de noviembre",
    )),
    ("cobranzas", "Cobranzas y deudas", (
        "¿Cuánto cobramos este mes?",
        "¿Quién nos debe?",
        "Cobranzas por cliente",
    )),
    ("notas_credito", "Notas de crédito", (
        "Notas de crédito de noviembre",
        "Últimas notas de crédito",
        "Notas de crédito por cliente",
    )),
    ("reportes", "Reportes y gráficos", (
        "Hazme un reporte de ventas",
        "Reporte de ventas de octubre en PDF",
        "Quiero hacer un gráfico",
    )),
)

_AYUDA_PREGUNTAS = {
    "ventas": (
        "¿Cómo nos fue esta semana?",
        "Ventas de octubre",
        "Ventas por vendedor de octubre",
        "Productos más vendidos de noviembre",
        "Ventas al crédito pendientes de cobro",
    ),
    "compras": (
        "Compras de octubre",
        "¿Cuánto le compramos a cada proveedor este mes?",
        "Últimas compras",
        "Productos más comprados de noviembre",
        "Compras de octubre comparadas con setiembre",
    ),
    "clientes": (
        "¿Cuántos clientes tengo?",
        "Clientes nuevos de este mes",
        "Clientes que más compraron en noviembre",
        "Nombres de todos los clientes",
        "¿Quiénes hicieron más compras este mes?",
    ),
    "productos": (
        "¿Qué productos tienen stock bajo?",
        "Stock de mi sucursal",
        "Productos más vendidos de noviembre",
        "Precio del cemento",
        "Productos más comprados de noviembre",
    ),
    "cobranzas": (
        "¿Cuánto cobramos este mes?",
        "¿Quién nos debe?",
        "Últimas cobranzas",
        "Cobranzas por cliente",
        "Cobranzas de noviembre",
    ),
    "notas_credito": (
        "Notas de crédito de noviembre",
        "Últimas notas de crédito",
        "Notas de crédito por cliente",
        "Notas de crédito de octubre",
        "Resumen de notas de crédito de este mes",
    ),
    "reportes": (
        "Hazme un reporte de ventas",
        "Reporte de ventas de octubre en PDF",
        "Quiero hacer un gráfico",
        "Compara setiembre con octubre",
        "Muéstrame la tabla",
    ),
}

_AYUDA_AREA_PALABRAS = {
    "notas_credito": ("notas de credito", "nota de credito", "notas credito"),
    "reportes": ("reporte", "informe", "grafico", "graficas", "graficos",
                 "pdf", "excel", "comparacion", "comparar"),
    "cobranzas": ("cobranzas", "cobranza", "cobros", "cobro", "deudas", "deuda"),
    "ventas": ("ventas", "venta", "facturas", "factura", "boletas", "boleta"),
    "compras": ("compras", "compra", "proveedores", "proveedor"),
    "clientes": ("clientes", "cliente", "empresas", "empresa"),
    "productos": ("productos", "producto", "articulos", "articulo", "stock",
                  "stok", "inventario"),
}
_AYUDA_GENERAL_EXACTAS = (
    "ayuda", "ayudame", "opciones", "opcion", "que opciones tienes",
    "menu", "lista de opciones", "que hay", "ayuda general",
    "en que me puedes ayudar", "en que puedes ayudarme",
    "como me puedes ayudar", "que puedo consultar",
    "que consultas puedo hacer", "que consultas hay",
)
_RE_SALUDO_INICIAL = _re.compile(
    r"^\s*(?:hola|buenas(?:\s+(?:tardes|noches|dias))?|buenos\s+dias|hey|holis)"
    r"(?:\s*,?\s*[\wÁÉÍÓÚÑáéíóúñ]+(?:\s+[\wÁÉÍÓÚÑáéíóúñ]+){0,2})?\s*[.!]?\s*",
    _re.IGNORECASE,
)


def _quitar_saludo(texto: str) -> str:
    """Evita repetir el saludo en turnos que no son el primero."""
    _limpio = _RE_SALUDO_INICIAL.sub("", (texto or "").strip(), count=1).strip()
    return _limpio if len(_limpio) >= 12 else (texto or "").strip()


def _es_capacidades(texto: str) -> bool:
    t = _re.sub(r"\s+", " ", _qt(texto or "").lower()).strip(" .!?¿¡")
    if not t:
        return False
    return any(k in t for k in (
        "que puedes hacer", "que puede hacer", "que consultar puedes hacer",
        "que puedes consultar", "que consultas puedes hacer", "que informacion tienes",
        "que informacion puedes", "en que areas", "en que area", "areas tienes",
        "areas de informacion", "que areas manejas", "que areas tienes informacion",
    ))


def _tiene_marcador_ayuda(t: str) -> bool:
    """¿La frase pide ayuda / opciones, en lugar de consultar datos?"""
    return bool(_re.search(
        r"\b(?:ayuda|ayudame|opciones|opcion|menu|menus|consultar|consultas)\b", t))


def _es_ayuda(texto: str) -> bool:
    """Detecta ayuda general o ayuda de un área, con faltas de ortografía."""
    t = _re.sub(r"\s+", " ", _qt(texto or "").lower()).strip(" .!?¿¡")
    if not t:
        return False
    if t in _AYUDA_GENERAL_EXACTAS or _es_capacidades(texto):
        return True
    return _tiene_marcador_ayuda(t) and _area_de_ayuda(t) is not None


def _area_de_ayuda(texto: str) -> "str | None":
    """Devuelve el área cuando piden ayuda de ella; si no, None."""
    t = _re.sub(r"\s+", " ", _qt(texto or "").lower()).strip(" .!?¿¡")
    if not t or not _tiene_marcador_ayuda(t):
        return None
    for area, palabras in _AYUDA_AREA_PALABRAS.items():
        if any(k in t for k in palabras):
            return area
    return None


def _es_pedido_nombres(texto: str) -> "str | None":
    """Devuelve la categoría cuando se piden NOMBRES (no un ranking)."""
    t = _re.sub(r"\s+", " ", _qt(texto or "").lower())
    _pide = any(k in t for k in (
        "nombres", "nombre de", "su nombre", "sus nombres", "como se llaman",
        "cuales son", "lista de nombres", "dime cuales", "pasas sus nombres",
        "pasame los nombres", "pasa los nombres",
    ))
    if not _pide:
        return None
    # «los clientes que más compraron» se resuelve con el top, no con la lista.
    if any(k in t for k in (
        "mas compran", "mas compra", "mejores clientes", "top ",
        "hicieron mas compras", "hizo mas compras", "mas veces",
        "que mas compraron", "mayor monto",
    )):
        return None
    if any(k in t for k in ("empresa", "compania")):
        return "empresas"
    if "cliente" in t:
        return "clientes"
    if "proveedor" in t:
        return "proveedores"
    if any(k in t for k in ("producto", "articulo")):
        return "productos"
    return None

def _es_ranking_clientes(texto: str) -> "str | None":
    """'monto' para «compró más»; 'cantidad' para «hizo más compras»."""
    t = _qt(texto or "").lower()
    if any(k in t for k in (
        "hizo mas compras", "hicieron mas compras", "hizo mas compra",
        "hicieron mas compra", "hizo la mayor cantidad de compras",
        "veces compraron", "mas veces", "numero de compras", "número de compras",
        "mayor cantidad de compras", "mas compras realizaron",
    )):
        return "cantidad"
    if any(k in t for k in (
        "mas ha comprado", "mas compraron", "mas compran", "mas compra",
        "compro mas", "mejores clientes", "cliente con mayor monto",
        "mayor monto", "top clientes",
    )):
        return "monto"
    return None


def _es_seguimiento_reporte_datos(texto: str) -> bool:
    t = _qt(texto or "").lower()
    if not any(k in t for k in ("reporte", "report", "informe", "documento")):
        return False
    return any(k in t for k in ("sus", "su ", "datos", "informacion", "esos", "ello"))
