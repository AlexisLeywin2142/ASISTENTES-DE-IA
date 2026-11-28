import re as _re
import random as _random
import time
import unicodedata as _unicodedata
import logging
import json as _json_global
from datetime import date, datetime
from decimal import Decimal
from django.db import connection
from django.contrib.auth.models import User
from app_venin_web_new1.models import Personal

from .config_loader import load_assistant_config
from .schema_context import build_system_prompt, INTENT_PROMPT, DISENO_PROMPT, RESPUESTA_PROMPT
from .gemini_client import call_gemini, GeminiClientError
from .sql_guard import validate_and_sanitize_sql, SQLValidationError
from .audit_logger import (log_query, crear_conversacion, get_conversacion_activa,
                            actualizar_conversacion, get_log_by_id, update_log_files,
                            guardar_o_actualizar_plantilla, buscar_plantilla,
                            get_plantilla_by_id, listar_plantillas, get_ultimas_consultas,
                            get_ultima_conv_cancelada, get_contexto_activo, upsert_contexto)
from .comun.deteccion import _TIME_KEYS
from .comun.diseno import (diseno_por_defecto, construir_vista_previa,
                           aplicar_operaciones, resumen_diseno,
                           parsear_operaciones_python)
from .comun.formatos import formatear_encabezado, formatear_celda
from .comun.calculos import calcular_totales_y_kpis
from .tipos.financiero import ReporteFinanciero
from .tipos.inventario import ReporteInventario
from .tipos.compras import ReporteCompras
from .tipos.conteo import ReporteConteo
from .tipos.clientes import ReporteClientes
from .tipos.comparacion import ReporteComparacion

_TIPOS_REPORTE = {
    "financiero": ReporteFinanciero,
    "inventario": ReporteInventario,
    "compras":    ReporteCompras,
    "conteo":     ReporteConteo,
    "clientes":   ReporteClientes,
    "comparacion": ReporteComparacion,
}

logger = logging.getLogger(__name__)


def _call_gemini_con_reintento(*args, **kwargs):
    """Llama a Gemini y reintenta una vez (≈2 s) si el servicio devolvió 503.

    No modifica gemini_client.py: solo envuelve la llamada desde el orquestador.
    Si el segundo intento también falla, propaga la excepción para que cada
    etapa use su respaldo Python correspondiente.
    """
    try:
        return call_gemini(*args, **kwargs)
    except GeminiClientError as _e:
        _msg = str(_e)
        if "no está disponible" not in _msg and "503" not in _msg:
            raise
        logger.warning("Gemini 503: reintentando una vez en 2 s...")
        time.sleep(2)
        return call_gemini(*args, **kwargs)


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
    r'mu[eé]strame?\s+(?:esos?|eso|la\s+tabla|los\s+datos?|las?\s+facturas?|las?\s+boletas?|los?\s+comprobantes?)'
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

# ── Comparación libre de dos períodos ────────────────────────────────────────
_MESES_NOMBRE = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]
_MESES_ESP = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
    "ene": 1, "feb": 2, "mar": 3, "abr": 4,
    "may": 5, "jun": 6, "jul": 7, "ago": 8,
    "sep": 9, "oct": 10, "nov": 11, "dic": 12,
    # Typos comunes
    "nobiembre": 11, "nobmbre": 11, "novembe": 11, "noviembre": 11,
    "setiembre": 9, "setpiembre": 9,
    "febreo": 2, "febreo": 2, "febrrero": 2,
    "oocubre": 10, "ocutbre": 10, "ocubre": 10,
}
_SEMANA_NUM = {
    "primera": 1, "segunda": 2, "tercera": 3, "cuarta": 4, "quinta": 5,
    "1era": 1, "1ra": 1, "2da": 2, "3ra": 3, "3era": 3, "4ta": 4, "5ta": 5,
}

# Descripción de las columnas opcionales que se ofrecen al crear un reporte
# conversado. Se usa tanto en el estado B2 como en el atajo "cuadro/listado de X".
_OPCIONALES_TABLA = {
    "ventas": {
        "Vendedor":      "Quién realizó la venta",
        "RUC cliente":   "Control tributario del comprador",
        "Forma de pago": "Contado o Crédito",
        "IGV":           "Impuesto de cada comprobante",
    },
    "compras": {
        "IGV":            "Impuesto de cada compra",
        "Serie y número": "Identificador del comprobante",
    },
    "clientes": {
        "RUC":        "identificación tributaria",
        "Dirección":  "ubicación para entregas",
        "Teléfono":   "contacto",
    },
    "inventario": {
        "Stock mínimo":      "Cantidad mínima requerida",
        "Último costo":      "Último precio de compra",
        "Fecha vencimiento": "Fecha de caducidad",
    },
}


def _qt(s: str) -> str:
    """Quita tildes y devuelve la cadena normalizada en minúsculas."""
    return "".join(
        c for c in _unicodedata.normalize("NFD", s)
        if _unicodedata.category(c) != "Mn"
    )


# ── Opciones numeradas estilo chat ────────────────────────────────────────────
# El frontend pinta un <ol> con el número en negrita; el backend entrega siempre
# la estructura `opciones` para que la respuesta sea la misma en número o texto.
_PERIODO_OPCIONES = (
    ("Hoy", "Hoy"),
    ("Esta semana", "Esta semana"),
    ("Este mes", "Este mes"),
    ("Un mes específico (ej.: octubre)", "Un mes específico (ej.: octubre)"),
    ("Todo el año", "Todo el año"),
    ("Un rango de fechas (ej.: del 1 al 15 de noviembre)",
     "Un rango de fechas (ej.: del 1 al 15 de noviembre)"),
)
_PREGUNTA_PERIODO = "¿De qué periodo quieres consultar las ventas?"
_INTRO_OPCIONES = "Elige una opción escribiendo su número o el texto."


def _opciones_struct(items, intro=_INTRO_OPCIONES, pregunta_final=None):
    """Estructura enviada al frontend para dibujar la lista numerada."""
    return {
        "items": list(items),
        "intro": intro,
        "pregunta_final": pregunta_final or "",
    }


def _tabla_desde_opciones(items, pregunta_final=None, intro=_INTRO_OPCIONES):
    """Compatibilidad con la tarjeta de opciones que ya usaba el frontend."""
    filas = []
    for item in items:
        if isinstance(item, (list, tuple)):
            filas.append([str(item[0]), str(item[1]) if len(item) > 1 else ""])
        else:
            filas.append([str(item), ""])
    tabla = {"columnas": ["OPCIÓN", "QUÉ TE MUESTRO"], "filas": filas}
    if pregunta_final:
        tabla["pregunta_final"] = pregunta_final
    if intro:
        tabla["intro"] = intro
    return tabla


def _numero_opcion(texto, total):
    """Devuelve el índice (1-based) si el usuario escribió solo un número válido.

    Acepta las formas que la gente escribe al elegir del menú: ``3``, ``d3``,
    ``3)`` y ``#3``.
    """
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    t = _re.sub(r"^(?:d|#)\s*", "", t).rstrip(")")
    if not t.isdigit():
        return None
    n = int(t)
    return n if 1 <= n <= total else None


def _periodo_desde_opcion(texto):
    """Traduce la respuesta numerada/textual del menú de periodo."""
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    mapa = {
        "1": "hoy", "2": "esta semana", "3": "este mes",
        "4": "mes_especifico", "5": "todo el año", "6": "rango",
    }
    _n_op = _numero_opcion(texto, len(mapa))
    if _n_op is not None:
        return mapa[str(_n_op)]
    if t in mapa:
        return mapa[t]
    for etiqueta, valor in _PERIODO_OPCIONES:
        if t == _qt(etiqueta).lower():
            return valor
    return None


def _es_anio(texto):
    """Reconoce 'todo el año', 'todos los meses', 'este año', 'ano/años'.

    Excluye comparaciones ('año anterior'), para no pisar el flujo de comparar.
    """
    t = _qt(texto or "").lower()
    if any(k in t for k in ("anterior", "pasado", "compar", " versus ", " vs ")):
        return False
    return bool(_re.search(
        r"\b(?:ano|anio|anos|todo\s+el\s+ano|todos?\s+los\s+meses)\b", t))


def _anio_solicitado(texto):
    t = _qt(texto or "")
    hoy = date.today()
    m = _re.search(r"\b(20\d{2})\b", t)
    if m:
        anio = int(m.group(1))
        if anio <= hoy.year:
            return anio
    return hoy.year


def _rango_desde_etiqueta(etiqueta):
    """Convierte la etiqueta del menú de periodo a (inicio, fin, etiqueta)."""
    if not etiqueta:
        return None
    # El menú entrega etiquetas con mayúscula ("Este mes"); el detector de
    # periodos trabaja en minúsculas y sin tildes.
    t = _qt(str(etiqueta)).lower()
    if t == "todo el ano":
        hoy = date.today()
        return date(hoy.year, 1, 1), hoy, f"año {hoy.year}"
    per = _detectar_periodo_simple(t)
    if per:
        return per[0], per[1], per[2]
    per = _detectar_periodo_simple(f"ventas de {t}")
    if per:
        return per[0], per[1], per[2]
    return None


def _es_clientes_tengo(texto):
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if _re.match(
            r"^(?:cuantos?\s+clientes?\s+(?:tengo|hay|tenemos|registrados?)"
            r"|total\s+de\s+clientes?|clientes?\s+registrados?)\b.*$", t):
        return True
    # «cuántas empresas trabajan con nosotros» es el mismo conteo directo.
    return bool(_re.match(
        r"^(?:cuantas?\s+empresas?\s+(?:tengo|hay|tenemos|trabajan|registradas)"
        r"|total\s+de\s+empresas?|empresas?\s+registradas)\b.*$", t))


def _es_clientes_nuevos(texto):
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    return bool(_re.search(
        r"\b(?:nuevos?\s+clientes?|clientes?\s+(?:nuevos?|ganados?|fgane|gane"
        r"|adquiridos?|captados?)|fgane)\b", t))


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


def _parsear_periodo_libre(texto: str, today=None) -> "dict | None":
    """
    Parsea referencias de período como:
      "primera semana de octubre"  → granularidad semana
      "octubre" / "octubre 2025"   → granularidad mes
      "2025" / "año 2025"          → granularidad año
      "mes pasado" / "semana pasada"
    Retorna { inicio, fin, label, granularidad } o None.
    """
    from datetime import date as _d, timedelta as _td
    import calendar as _cal
    if today is None:
        today = _d.today()
    t = _qt(texto.strip().lower())
    # Tolerancia a faltas de ortografía y a preposiciones iniciales ("de octubre").
    t = _re.sub(r"\bsemn[ao]s?\b|\bsmana\b|\bsemanaa\b", "semana", t)
    t = _re.sub(r"^(?:(?:de|del|en|para|por|desde)\s+)+", "", t)

    # "semana pasada" / "semana anterior"
    if "semana pasada" in t or "semana anterior" in t:
        wd = today.weekday()
        lunes = today - _td(days=wd + 7)
        domingo = lunes + _td(days=6)
        return {
            "inicio": str(lunes), "fin": str(domingo),
            "label": f"semana pasada ({lunes.strftime('%d/%m')}–{domingo.strftime('%d/%m')})",
            "label_corto": "Semana anterior",
            "granularidad": "semana",
        }

    # "esta semana"
    if "esta semana" in t or "semana actual" in t:
        wd = today.weekday()
        lunes = today - _td(days=wd)
        domingo = lunes + _td(days=6)
        return _cap_periodo_fin({
            "inicio": str(lunes), "fin": str(domingo),
            "label": f"esta semana ({lunes.strftime('%d/%m')}–{domingo.strftime('%d/%m')})",
            "label_corto": "Semana actual",
            "granularidad": "semana",
        }, today)

    # "mes pasado" / "mes anterior"
    if "mes pasado" in t or "mes anterior" in t:
        m = today.month - 1 or 12
        y = today.year if today.month > 1 else today.year - 1
        ultimo = _cal.monthrange(y, m)[1]
        return {
            "inicio": str(_d(y, m, 1)), "fin": str(_d(y, m, ultimo)),
            "label": f"{_MESES_NOMBRE[m - 1].capitalize()} {y}",
            "granularidad": "mes",
        }

    # "este mes"
    if t in ("este mes", "mes actual", "mes de este mes"):
        m, y = today.month, today.year
        ultimo = _cal.monthrange(y, m)[1]
        return _cap_periodo_fin({
            "inicio": str(_d(y, m, 1)), "fin": str(_d(y, m, ultimo)),
            "label": f"{_MESES_NOMBRE[m - 1].capitalize()} {y}",
            "granularidad": "mes",
        }, today)

    # "primera|segunda|… semana de <mes> [<año>]"
    for _sn, _snum in _SEMANA_NUM.items():
        _pat = _re.search(
            rf"\b{_re.escape(_sn)}\b\s+semana(?:\s+de)?\s+(\w+)(?:\s+(?:del?\s+)?(\d{{4}}))?",
            t,
        )
        if _pat:
            mes_txt = _qt(_pat.group(1))
            anio = int(_pat.group(2)) if _pat.group(2) else today.year
            mes_num = _MESES_ESP.get(mes_txt)
            if not mes_num:
                continue
            ultimo = _cal.monthrange(anio, mes_num)[1]
            d_ini = (_snum - 1) * 7 + 1
            d_fin = min(_snum * 7, ultimo)
            if d_ini > ultimo:
                continue
            mes_nom = _MESES_NOMBRE[mes_num - 1].capitalize()
            _ORDINAL_LABEL = {1: "Primera", 2: "Segunda", 3: "Tercera", 4: "Cuarta", 5: "Quinta"}
            orig_sn = _ORDINAL_LABEL.get(_snum, _sn.capitalize())
            return _cap_periodo_fin({
                "inicio": str(_d(anio, mes_num, d_ini)),
                "fin":    str(_d(anio, mes_num, d_fin)),
                "label":  f"{orig_sn} semana de {mes_nom} {anio} ({d_ini:02d}/{mes_num:02d}–{d_fin:02d}/{mes_num:02d})",
                "label_corto": f"{orig_sn} semana de {mes_nom} {anio}",
                "granularidad": "semana",
            }, today)

    # Año: "2025" / "2026" / "año 2025"
    _pat_anio = _re.match(r"^(?:(?:el\s+)?a[n\u00f1]o\s+)?(\d{4})$", t.strip())
    if _pat_anio:
        anio = int(_pat_anio.group(1))
        if 2000 <= anio <= 2100:
            from datetime import date as _d2
            return _cap_periodo_fin({
                "inicio": str(_d2(anio, 1, 1)), "fin": str(_d2(anio, 12, 31)),
                "label": str(anio), "granularidad": "año",
            }, today)

    # Mes: "<mes>" / "<mes> <año>" / "<mes> de <año>"
    _pat_mes = _re.match(r"^(\w+)(?:\s+(?:de(?:l?\s+a[n\u00f1]o)?\s+)?(\d{4}))?$", t.strip())
    if _pat_mes:
        mes_txt = _qt(_pat_mes.group(1))
        anio = int(_pat_mes.group(2)) if _pat_mes.group(2) else today.year
        mes_num = _MESES_ESP.get(mes_txt)
        if mes_num:
            ultimo = _cal.monthrange(anio, mes_num)[1]
            mes_nom = _MESES_NOMBRE[mes_num - 1].capitalize()
            return _cap_periodo_fin({
                "inicio": str(_d(anio, mes_num, 1)),
                "fin":    str(_d(anio, mes_num, ultimo)),
                "label":  f"{mes_nom} {anio} (01/{mes_num:02d}–{ultimo:02d}/{mes_num:02d})",
                "label_corto": f"{mes_nom} {anio}",
                "granularidad": "mes",
            }, today)

    # Fallbacks sueltos: "ventas de semana" / "esta semana" ya capturado arriba,
    # aquí cubrimos "semana" genérica (actual) y "mes" genérico (actual).
    if _re.search(r"\bsemana\b", t) and not _re.search(r"\b(pasad|anterior|proxim|siguient)\w*\b", t):
        wd = today.weekday()
        lunes = today - _td(days=wd)
        domingo = lunes + _td(days=6)
        return _cap_periodo_fin({
            "inicio": str(lunes), "fin": str(domingo),
            "label": f"esta semana ({lunes.strftime('%d/%m')}–{domingo.strftime('%d/%m')})",
            "label_corto": "Semana actual",
            "granularidad": "semana",
        }, today)
    if _re.search(r"\bmes\b", t) and not _re.search(r"\b(pasad|anterior|proxim|siguient)\w*\b", t):
        m, y = today.month, today.year
        ultimo = _cal.monthrange(y, m)[1]
        return _cap_periodo_fin({
            "inicio": str(_d(y, m, 1)), "fin": str(_d(y, m, ultimo)),
            "label": f"{_MESES_NOMBRE[m - 1].capitalize()} {y}",
            "label_corto": f"{_MESES_NOMBRE[m - 1].capitalize()} {y}",
            "granularidad": "mes",
        }, today)

    return None


def _parsear_con_contexto_a(texto: str, per_a: dict, today=None) -> "dict | None":
    """
    Intenta parsear 'texto' como período incompleto usando el contexto de per_a.
    Ej: 'la tercera' + per_a semana de octubre → 3ra semana de octubre.
    Ej: 'noviembre' + per_a mes de octubre 2026 → noviembre 2026.
    """
    from datetime import date as _d
    import calendar as _cal
    if today is None:
        today = _d.today()
    t = _qt(texto.strip().lower())
    gran_a = per_a.get("granularidad")

    if gran_a == "semana":
        # Extract month/year from per_a['inicio'] (YYYY-MM-DD)
        ini_parts = per_a["inicio"].split("-")
        anio_a, mes_a = int(ini_parts[0]), int(ini_parts[1])
        mes_nom_a = _MESES_NOMBRE[mes_a - 1]
        # Try to find a week number in texto
        for _sn, _snum in _SEMANA_NUM.items():
            if _re.search(rf"\b{_re.escape(_sn)}\b", t):
                return _parsear_periodo_libre(f"{_sn} semana de {mes_nom_a} {anio_a}", today)
        # Maybe texto is just a number like "3" or "3ra"
        _m_num = _re.search(r"\b(\d)\b", t)
        if _m_num:
            n = int(_m_num.group(1))
            if 1 <= n <= 5:
                sn_key = {1: "primera", 2: "segunda", 3: "tercera", 4: "cuarta", 5: "quinta"}[n]
                return _parsear_periodo_libre(f"{sn_key} semana de {mes_nom_a} {anio_a}", today)

    elif gran_a == "mes":
        ini_parts = per_a["inicio"].split("-")
        anio_a = int(ini_parts[0])
        # Try to parse texto as a month name, inheriting year from A
        mes_txt = _qt(t.strip())
        mes_num = _MESES_ESP.get(mes_txt)
        if mes_num:
            ultimo = _cal.monthrange(anio_a, mes_num)[1]
            mes_nom = _MESES_NOMBRE[mes_num - 1].capitalize()
            return _cap_periodo_fin({
                "inicio": str(_d(anio_a, mes_num, 1)),
                "fin":    str(_d(anio_a, mes_num, ultimo)),
                "label":  f"{mes_nom} {anio_a} (01/{mes_num:02d}–{ultimo:02d}/{mes_num:02d})",
                "label_corto": f"{mes_nom} {anio_a}",
                "granularidad": "mes",
            }, today)

    elif gran_a == "año":
        ini_parts = per_a["inicio"].split("-")
        anio_a = int(ini_parts[0])
        # Try to parse texto as another year
        _m_yr = _re.match(r"^(\d{4})$", t.strip())
        if _m_yr:
            anio_b = int(_m_yr.group(1))
            if 2000 <= anio_b <= 2100:
                return _cap_periodo_fin({
                    "inicio": str(_d(anio_b, 1, 1)), "fin": str(_d(anio_b, 12, 31)),
                    "label": str(anio_b), "label_corto": str(anio_b), "granularidad": "año",
                }, today)

    return None


def _cap_periodo_fin(periodo: dict, today=None) -> dict:
    """Corta en hoy los periodos que todavía no han terminado y lo indica en la etiqueta."""
    from datetime import date as _d
    if not periodo:
        return periodo
    if today is None:
        today = _d.today()
    fin = _d.fromisoformat(periodo["fin"])
    if fin <= today:
        return periodo
    periodo = dict(periodo)
    inicio = _d.fromisoformat(periodo["inicio"])
    tipo = {"semana": "semana", "mes": "mes", "año": "año"}.get(
        periodo.get("granularidad"), "periodo"
    )
    periodo["fin"] = str(today)
    periodo["label"] = (
        f"del {inicio.day:02d}/{inicio.month:02d} al "
        f"{today.day:02d}/{today.month:02d} ({tipo} en curso)"
    )
    return periodo


def _detectar_periodo_en_curso(pregunta: str):
    """Devuelve el periodo que incluye hoy, si la pregunta lo referencia.

    Ejemplos: "este mes", "esta semana", "noviembre" (siendo noviembre el mes
    actual) o "2026" (siendo el año actual).
    """
    from datetime import date as _d, timedelta as _td
    import calendar as _cal
    hoy = _d.today()
    t = _qt(pregunta or "")

    if any(k in t for k in ("esta semana", "semana actual", "semana en curso")):
        inicio = hoy - _td(days=hoy.weekday())
        return _cap_periodo_fin({
            "inicio": str(inicio), "fin": str(inicio + _td(days=6)),
            "granularidad": "semana",
        }, hoy)

    if any(k in t for k in ("este mes", "mes actual", "mes en curso")):
        inicio = hoy.replace(day=1)
        return _cap_periodo_fin({
            "inicio": str(inicio),
            "fin": str(inicio.replace(day=_cal.monthrange(hoy.year, hoy.month)[1])),
            "granularidad": "mes",
        }, hoy)

    for _mes_txt, _mes_num in _MESES_ESP.items():
        if _mes_num != hoy.month:
            continue
        if not _re.search(rf"\b{_re.escape(_mes_txt)}\b", t):
            continue
        _anio_m = _re.search(r"\b(20\d{2})\b", t)
        if _anio_m and int(_anio_m.group(1)) != hoy.year:
            continue
        inicio = hoy.replace(day=1)
        return _cap_periodo_fin({
            "inicio": str(inicio),
            "fin": str(inicio.replace(day=_cal.monthrange(hoy.year, hoy.month)[1])),
            "granularidad": "mes",
        }, hoy)

    if any(k in t for k in ("este año", "año actual", "año en curso")) or (
        _re.search(rf"\b{hoy.year}\b", t) and not any(c.isalpha() for c in t)
    ):
        return _cap_periodo_fin({
            "inicio": f"{hoy.year}-01-01", "fin": f"{hoy.year}-12-31",
            "granularidad": "año",
        }, hoy)

    return None


def _sql_toca_periodo_actual(sql: str) -> bool:
    """True si el SQL filtra por el periodo actual (semana/mes/año en curso)."""
    if not sql:
        return False
    _s = sql.upper()
    return any(k in _s for k in (
        "YEARWEEK(CURDATE()", "MONTH(CURDATE())", "YEAR(CURDATE())",
        "= CURDATE()", "<= CURDATE()", ">= CURDATE()",
    ))


def _limitar_sql_a_hoy(sql: str, pregunta: str = "") -> str:
    """Añade un tope DATE(columna) <= CURDATE() a consultas de periodos en curso.

    Se aplica después de validar el SQL y antes de ejecutarlo, para que ninguna
    fecha posterior a hoy (datos cargados por error) entre en el resultado.
    También se activa cuando el SQL ya referencia CURDATE() en filtros de periodo.
    """
    if not sql:
        return sql
    _t_lim = _qt(pregunta or "").lower()
    # Toda consulta sobre clientes/compras (incluida la que genera Gemini) lleva
    # un tope a hoy: hay facturas cargadas con fechas futuras en la base.
    _es_clientes_o_compras = any(k in _t_lim for k in (
        "cliente", "empresa", "compra", "factura", "ultima compra", "deuda",
    ))
    _es_factura = bool(_re.search(
        r"\b(?:from|join)\s+factura\b", sql, _re.IGNORECASE))
    _es_actual = (bool(_detectar_periodo_en_curso(pregunta))
                  or _sql_toca_periodo_actual(sql)
                  or _es_clientes_o_compras or _es_factura)
    if not _es_actual:
        return sql
    # Un LEFT JOIN con un rango literal ya acota las fechas del JOIN. Añadir
    # el guard en WHERE convertiría el LEFT JOIN en INNER (NULL <= CURDATE()
    # es falso) y perdería los clientes del resultado anterior.
    if (_re.search(r"\bLEFT\s+JOIN\s+factura\b", sql, _re.IGNORECASE)
            and _re.search(r"\bBETWEEN\s+'", sql, _re.IGNORECASE)):
        return sql
    _col_m = _re.search(
        r"\b([a-zA-Z][a-zA-Z0-9_]*)\.(fecha|fecemi|feccrea|fecha_crea|fecven|fecha_vencimiento)\b",
        sql, _re.IGNORECASE,
    )
    if not _col_m:
        return sql
    _col = f"{_col_m.group(1)}.{_col_m.group(2)}"
    _guard = f"DATE({_col}) <= CURDATE()"
    if _re.search(rf"DATE\(\s*{_re.escape(_col)}\s*\)\s*<=\s*CURDATE\(\)", sql, _re.IGNORECASE):
        return sql
    _where_m = _re.search(r"\bWHERE\b", sql, _re.IGNORECASE)
    if _where_m:
        return sql[:_where_m.end()] + f" {_guard} AND" + sql[_where_m.end():]
    _fin_m = _re.search(r"\b(GROUP\s+BY|ORDER\s+BY|HAVING|LIMIT)\b", sql, _re.IGNORECASE)
    if _fin_m:
        return sql[:_fin_m.start()] + f"WHERE {_guard} " + sql[_fin_m.start():]
    return f"{sql.rstrip()} WHERE {_guard}"


def _anotar_periodo_en_curso(texto: str, pregunta: str) -> str:
    """Reemplaza el rango de fechas del texto por el periodo real hasta hoy.

    También anota meses pasados nombrados explícitamente ("octubre"), para que
    la respuesta siempre diga el periodo exacto consultado.
    """
    if not texto:
        return texto
    from datetime import date as _d
    import calendar as _cal

    _hoy_an = _d.today()
    _t_an = _qt(pregunta or "")
    if any(k in _t_an for k in ("todo el historial", "toda la historia",
                                "todo el tiempo", "desde el inicio",
                                "todos los meses", "historial completo")):
        _rango_hist = (
            r"\(?\s*\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*(?:al|a|-|–|—)\s*"
            r"\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*\)?"
        )
        _frase_hist = (f"del {_HISTORIAL_DESDE.day:02d}/{_HISTORIAL_DESDE.month:02d}/"
                       f"{_HISTORIAL_DESDE.year} al {_hoy_an.day:02d}/"
                       f"{_hoy_an.month:02d}/{_hoy_an.year}")
        _nuevo_hist, _n_hist = _re.subn(_rango_hist, _frase_hist, texto, count=1,
                                        flags=_re.IGNORECASE)
        return (_re.sub(r"\s{2,}", " ", _nuevo_hist).strip() if _n_hist
                else f"Periodo {_frase_hist}. {texto}")
    # Rangos "de agosto a octubre": el texto debe cubrir los meses intermedios,
    # no solo el primero que aparece en la frase.
    _m_rango_an = _re.search(
        r"\b(?:de|desde)\s+([a-z]+)\s+(?:a|hasta|al)\s+([a-z]+)\b", _t_an)
    if _m_rango_an:
        _n1_an = _MESES_ESP.get(_m_rango_an.group(1))
        _n2_an = _MESES_ESP.get(_m_rango_an.group(2))
        if _n1_an and _n2_an:
            _anio_r_an = _re.search(r"\b(20\d{2})\b", _t_an)
            _y_an = int(_anio_r_an.group(1)) if _anio_r_an else _hoy_an.year
            _ini_an = _d(_y_an, _n1_an, 1)
            _fin_an = _d(_y_an, _n2_an, _cal.monthrange(_y_an, _n2_an)[1])
            _fin_an = min(_fin_an, _hoy_an)
            _frase_an = (f"del {_ini_an.day:02d}/{_ini_an.month:02d} "
                         f"al {_fin_an.day:02d}/{_fin_an.month:02d}")
            _rango_an = (
                r"\(?\s*\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*(?:al|a|-|–|—)\s*"
                r"\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*\)?"
            )
            _nuevo_an, _n_an = _re.subn(
                _rango_an, _frase_an, texto, count=1, flags=_re.IGNORECASE)
            return (_re.sub(r"\s{2,}", " ", _nuevo_an).strip() if _n_an
                    else f"Periodo {_frase_an}. {texto}")
    _per = _detectar_periodo_en_curso(pregunta)
    _es_actual = bool(_per)
    if not _per:
        for _mes_txt_an, _mes_num_an in _MESES_ESP.items():
            if _mes_num_an == _hoy_an.month:
                continue
            if not _re.search(rf"\b{_re.escape(_mes_txt_an)}\b", _t_an):
                continue
            _anio_m_an = _re.search(r"\b(20\d{2})\b", _t_an)
            _anio_an = int(_anio_m_an.group(1)) if _anio_m_an else _hoy_an.year
            _ult_an = _cal.monthrange(_anio_an, _mes_num_an)[1]
            _per = {
                "inicio": str(_d(_anio_an, _mes_num_an, 1)),
                "fin": str(_d(_anio_an, _mes_num_an, _ult_an)),
                "granularidad": "mes",
            }
            break
        if not _per:
            return texto
    _cap = _cap_periodo_fin(_per)
    _ini = _d_from_iso(_cap["inicio"])
    _fin = _d_from_iso(_cap["fin"])
    _frase = f"del {_ini.day:02d}/{_ini.month:02d} al {_fin.day:02d}/{_fin.month:02d}"
    if _es_actual:
        _frase += (
            " (semana en curso)" if _per["granularidad"] == "semana"
            else " (año en curso)" if _per["granularidad"] == "año"
            else " (mes en curso)"
        )
    _rango = (
        r"\(?\s*\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*(?:al|a|-|–|—)\s*"
        r"\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*\)?"
    )
    _nuevo, _n = _re.subn(_rango, _frase, texto, count=1, flags=_re.IGNORECASE)
    if _n:
        return _re.sub(r"\s{2,}", " ", _nuevo).strip()
    return f"Periodo {_frase}. {texto}"


def _resumen_claro_o_total(texto: str, totales: dict = None) -> str:
    """Descarta resúmenes de Gemini que solo repiten filas con '% vs' y devuelve el total."""
    if not texto:
        return texto
    _s = str(texto)
    _ruido = (
        _re.search(r"\d{1,2}/\d{1,2}/\d{4}[^.]{0,120}\bvendi[oó]\b", _s, _re.IGNORECASE)
        and _re.search(r"\bvs\b", _s, _re.IGNORECASE)
        and _re.search(r"\d+(?:\.\d+)?\s*%", _s)
    )
    if not _ruido:
        return _s
    _tot = None
    for _col, _val in (totales or {}).items():
        if any(k in str(_col).lower() for k in ("total", "vendido", "importe")):
            _tot = _val
            break
    if _tot is None:
        return ""
    return f"Total del período: S/ {float(_tot):,.2f}."


def _limpiar_texto_respuesta(texto: str, pregunta: str = "", filas: int = 0) -> str:
    """Deja el texto final listo para mostrar: sin dobles espacios/puntos y con singular coherente."""
    if not texto:
        return texto
    _ya_anotado = str(texto).startswith("\x00SIN_ANOTAR_PERIODO")
    if _ya_anotado:
        texto = str(texto)[len("\x00SIN_ANOTAR_PERIODO"):]
    limpio = _re.sub(r"[ \t]{2,}", " ", str(texto)).strip()
    limpio = _re.sub(r"\s+([.,;:])", r"\1", limpio)
    limpio = _re.sub(r"\.{2,}", ".", limpio)
    limpio = _re.sub(r"\b1\s+registros\b", "1 registro", limpio, flags=_re.IGNORECASE)
    limpio = _re.sub(r"\bun\s+registros\b", "un registro", limpio, flags=_re.IGNORECASE)
    limpio = _re.sub(r"\b1\s+filas\b", "1 fila", limpio, flags=_re.IGNORECASE)
    # No capitalizar nombres de mes/día a mitad de frase ("ventas Diarias").
    _nombres_ctx = ("enero", "febrero", "marzo", "abril", "mayo", "junio",
                    "julio", "agosto", "septiembre", "octubre", "noviembre",
                    "diciembre", "lunes", "martes", "miercoles", "miércoles",
                    "jueves", "viernes", "sabado", "sábado", "domingo",
                    "ventas", "compras", "registros", "diarias", "diario")
    for _nombre in _nombres_ctx:
        limpio = _re.sub(
            rf"(?<=[^\s.!?;:])\s+{_nombre.capitalize()}\b",
            " " + _nombre, limpio,
        )
    # Unificar porcentajes con 1 decimal y espacio antes del símbolo.
    def _pct_txt(m):
        return f"{round(float(m.group(1)), 1)} %"
    limpio = _re.sub(r"(?<![\w])([+-]?\d+(?:\.\d+)?)\s*%", _pct_txt, limpio)
    if not _ya_anotado:
        limpio = _anotar_periodo_en_curso(limpio, pregunta)
    # Tope global: ninguna fecha explícita (incluido texto de Gemini) puede ser
    # posterior a hoy. Cubre respuestas tipo "(01/10 al 30/11/2026)".
    from datetime import date as _d_fecha
    _hoy_txt = _d_fecha.today()
    def _tope_fecha(m):
        try:
            if _d_fecha(int(m.group(3)), int(m.group(2)), int(m.group(1))) > _hoy_txt:
                return f"{_hoy_txt.day:02d}/{_hoy_txt.month:02d}/{_hoy_txt.year}"
        except ValueError:
            pass
        return m.group(0)
    limpio = _re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", _tope_fecha, limpio)
    limpio = _re.sub(r"[ \t]{2,}", " ", limpio).strip()
    return (limpio[0].upper() + limpio[1:]) if limpio else limpio


def _d_from_iso(valor: str):
    from datetime import date as _d
    return _d.fromisoformat(str(valor))


def _detectar_comparacion_libre(pregunta: str, today=None) -> "dict | None":
    """
    Detecta "compara X con Y" / "X vs Y" / "cuadro comparativo entre X e Y".
    Soporta elipsis: si el período B está incompleto, hereda contexto de A.
    Retorna { inicio_a, fin_a, label_a, inicio_b, fin_b, label_b, granularidad } o None.
    """
    from datetime import date as _d
    if today is None:
        today = _d.today()
    t = _qt(pregunta.strip().lower())
    # «… en caso de las ventas» es solo contexto, no un periodo.
    t = _re.sub(r"\s+en\s+caso\s+de\s+las?\s+\w+\s*$", "", t)
    partes = None

    # «quiero que compares con el mes de setiembre y octubre…»: el verbo lleva
    # «con el mes de», así que el genérico «compara X con Y» no encontraría A.
    _m_meses = _re.search(
        r"compar\w*\s+con\s+(?:el\s+)?mes\s+de\s+(.+?)\s+y\s+(.+)$", t)
    if _m_meses:
        partes = (_m_meses.group(1).strip(), _m_meses.group(2).strip())

    # PRIMERO patrones específicos de varios palabras (evitan que "comparativ\w*" sea capturado por el patrón genérico)
    # "cuadro comparativo entre X y Y" / "comparativo de X y Y" / "diferencia entre X y Y"
    if not partes:
        _m = _re.search(
            r"(?:cuadro\s+comparativ\w+|comparativ\w+|diferencia)\s+(?:entre|de)\s+(.+?)\s+(?:y|e|con|vs\.?)\s+(.+)",
            t,
        )
        if _m:
            partes = (_m.group(1).strip(), _m.group(2).strip())

    # "comparacion entre X y Y" / "comparacion de X y Y"
    if not partes:
        _m = _re.search(
            r"comparacion\s+(?:entre|de)\s+(.+?)\s+(?:y|e|con|vs\.?)\s+(.+)",
            t,
        )
        if _m:
            partes = (_m.group(1).strip(), _m.group(2).strip())

    # "compara[r]/conpara X con Y" / "compara X y Y"
    if not partes:
        _m = _re.search(r"(?:compar[ae]\w*|conpara)\s+(.+?)\s+(?:con|y)\s+(?:la\s+|el\s+|los\s+)?(.+)", t)
        if _m:
            partes = (_m.group(1).strip(), _m.group(2).strip())

    # "X vs Y" / "X versus Y"
    if not partes:
        _m = _re.search(r"(.+?)\s+(?:vs\.?|versus)\s+(.+)", t)
        if _m:
            partes = (_m.group(1).strip(), _m.group(2).strip())

    if not partes:
        return None

    _per_a = _parsear_periodo_libre(partes[0], today)
    if not _per_a:
        return None

    _per_b = _parsear_periodo_libre(partes[1], today)
    # Ellipsis: B incompleto — heredar contexto de A
    if not _per_b:
        _per_b = _parsear_con_contexto_a(partes[1], _per_a, today)
    if not _per_b:
        return None

    _lbl_a = _per_a.get("label_corto") or _per_a["label"]
    _lbl_b = _per_b.get("label_corto") or _per_b["label"]
    return {
        "inicio_a": _per_a["inicio"], "fin_a": _per_a["fin"],
        "label_a": _per_a["label"], "label_corto_a": _lbl_a,
        "inicio_b": _per_b["inicio"], "fin_b": _per_b["fin"],
        "label_b": _per_b["label"], "label_corto_b": _lbl_b,
        "granularidad": _per_a["granularidad"],
    }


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


def _sanitizar_sql_stock(sql, sucursal_id, is_admin, context, pregunta, system_prompt, modelo_usado):
    """
    Para usuarios no-admin: detecta columnas saldoNNNNN incorrectas en el SQL generado
    por Gemini. Si encuentra una de otra sucursal, rechaza y reintenta Gemini una vez.
    Retorna (sql_correcto, None) si OK, o (None, mensaje_error) si no se pudo corregir.
    """
    if is_admin or not sucursal_id:
        return sql, None

    suc_int = int(sucursal_id)
    col_correcta = f"{suc_int:05d}"
    col_correcta_full = f"saldo{col_correcta}"

    matches = _RE_SALDO_COL.findall(sql)
    wrong_cols = [m for m in matches if m != col_correcta]
    if not wrong_cols:
        return sql, None

    logger.warning(
        "[AUDIT_STOCK] SQL rechazado — usuario=%s sucursal_id=%s columnas incorrectas=%s | sql=%.300s",
        context["username"], sucursal_id, wrong_cols, sql,
    )
    log_query(
        user_id=context["user_id"],
        username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta,
        sql_generado=sql[:500],
        estado="ERROR_SECURITY",
        mensaje_error=f"SQL stock con columna incorrecta: saldo{wrong_cols[0]}",
        modelo_usado=modelo_usado,
    )

    _retry_pregunta = (
        pregunta
        + f"\n[CORRECCIÓN OBLIGATORIA]: Debes usar a.{col_correcta_full} como columna de stock."
        f" El usuario pertenece a la sucursal {sucursal_id}."
        f" NO uses ninguna otra columna saldoNNNNN."
    )
    try:
        _retry_resp = _call_gemini_con_reintento(system_prompt, _retry_pregunta, temperature=0.0)
        _retry_resp.pop("_modelo_usado", None)
        _retry_sql = (_retry_resp.get("sql") or "").strip()
        if _retry_sql:
            _retry_matches = _RE_SALDO_COL.findall(_retry_sql)
            _retry_wrong = [m for m in _retry_matches if m != col_correcta]
            if not _retry_wrong:
                logger.info(
                    "[AUDIT_STOCK] Reintento OK — usuario=%s columna: %s",
                    context["username"], col_correcta_full,
                )
                return _retry_sql, None
            logger.error(
                "[AUDIT_STOCK] Reintento falló de nuevo — usuario=%s columna incorrecta: %s",
                context["username"], _retry_wrong,
            )
    except Exception as _e_retry:
        logger.error("[AUDIT_STOCK] Reintento Gemini falló: %s", _e_retry)

    return None, "No puedo consultar stock de otra sucursal."


def _fallback_tipo(pregunta: str, conv: dict = None) -> str:
    """
    Fallback Python para clasificar intención cuando Gemini falla en ENTENDER.
    Usa las reglas fijas originales. Retorna tipo del nuevo esquema:
    'consulta' | 'generar_reporte' | 'cancelar' | 'usar_plantilla_fallback'
    """
    norm = pregunta.strip().lower().rstrip(".")
    # Issue 10: "quiero hacer un reporte, me equivoqué" must NOT be treated as cancel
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


def _generar_preguntas_relacionadas(pregunta: str, columnas: list, categoria: str,
                                    context: dict = None) -> list:
    """Genera hasta 3 preguntas de seguimiento según categoría.
    Para no-admin filtra menciones de sucursales ajenas del texto sugerido."""
    p = pregunta.lower()
    # Issue 8: "vendidos/más vendidos/ventas de" → financiero regardless of categoria
    _VENTA_KEYS = ("vendido", "vendidos", "mas vendido", "más vendido", "ventas de", "ventas del")
    if any(k in p for k in _VENTA_KEYS):
        categoria = "financiero"

    MES_ANTERIOR = {
        "enero": "diciembre", "febrero": "enero", "marzo": "febrero",
        "abril": "marzo", "mayo": "abril", "junio": "mayo",
        "julio": "junio", "agosto": "julio", "septiembre": "agosto",
        "octubre": "septiembre", "noviembre": "octubre", "diciembre": "noviembre",
    }
    MESES = list(MES_ANTERIOR.keys())
    mes_actual = next((m for m in MESES if m in p), None)
    sufijo_mes = f" de {mes_actual}" if mes_actual else ""

    def _base(texto):
        b = _re.sub(r"\b(por dia|por semana|por mes|diario|semanal|mensual)\b", "", texto).strip()
        return _re.sub(r"\s{2,}", " ", b)

    sugerencias = []

    if categoria == "inventario":
        sugerencias = [
            "Stock bajo",
            "Stock por marca",
            f"Top 5 productos con más stock{sufijo_mes}".capitalize(),
        ]
    elif categoria == "financiero":
        es_semana = any(w in p for w in ("semana", " dia", "diario", "semanales", "semanal"))
        if mes_actual:
            mes_ant = MES_ANTERIOR[mes_actual]
            sugerencias = [
                f"Ventas de {mes_ant}",
                f"Ventas de {mes_actual} por cliente",
                f"Top 5 productos de {mes_actual}",
            ]
        elif es_semana:
            sugerencias = [
                "Ventas de la semana pasada",
                "Ventas de esta semana por cliente",
                "Top 5 productos de esta semana",
            ]
        else:
            sugerencias = [
                "Ventas del mes anterior",
                "Ventas de este mes por cliente",
                "Top 5 productos",
            ]
    elif categoria == "compras":
        if mes_actual:
            mes_ant = MES_ANTERIOR[mes_actual]
            sugerencias = [
                f"Compras de {mes_ant}",
                f"Compras de {mes_actual} por proveedor",
            ]
        else:
            sugerencias = [
                "Compras del mes anterior",
                "Compras de este mes por proveedor",
            ]
    else:
        # Fallback genérico para clientes/conteo
        if mes_actual:
            mes_ant = MES_ANTERIOR[mes_actual]
            sugerencias = [
                f"Ventas de {mes_ant}",
                f"Ventas de {mes_actual} por cliente",
                f"Top 5 productos de {mes_actual}",
            ]
        else:
            es_semana = any(w in p for w in ("semana", " dia", "diario", "semanales"))
            if es_semana:
                sugerencias = [
                    "Ventas de la semana pasada",
                    "Ventas de esta semana por cliente",
                    "Top 5 productos de esta semana",
                ]
            else:
                sugerencias = [
                    "Ventas del mes anterior",
                    "Ventas de este mes por cliente",
                    "Top 5 productos",
                ]

    # Para no-admin: eliminar mención de sucursal ajena del texto de cada sugerencia
    if context and not context.get("is_admin") and context.get("sucursal_nombre"):
        _mi_suc = context["sucursal_nombre"].lower()
        limpias = []
        for s in sugerencias:
            limpio = _re.sub(
                r'(?:de|en|para|la)?\s*sucursal\s+\w+(?:\s+\w+)?',
                lambda m: m.group(0) if _mi_suc in m.group(0).lower() else '',
                s, flags=_re.IGNORECASE,
            )
            limpio = _re.sub(r'\s{2,}', ' ', limpio).strip()
            limpias.append(limpio or s)
        sugerencias = limpias

    # Deduplicar y limitar a 3
    seen, result = set(), []
    for s in sugerencias:
        s = s.strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            result.append(s)
        if len(result) >= 3:
            break
    return result


def _llamar_responder(pregunta: str, columns: list, rows: list, totales: dict) -> tuple:
    """
    PASO 3 – RESPONDER: llama a Gemini con RESPUESTA_PROMPT para generar una respuesta
    natural en 1-3 frases junto con los flags mostrar_tabla y ofrecer_reporte.
    PRIVACIDAD: Se envía a Gemini una muestra de máximo 20 filas para redactar la respuesta.
    Los textos están cortados a 60 caracteres.
    Retorna (respuesta: str, mostrar_tabla: bool, ofrecer_reporte: bool)
    o (None, None, None) si Gemini falla (el llamador usa la plantilla Python como respaldo).
    """
    from .comun.formatos import formatear_encabezado
    row_count = len(rows)
    cols_info = ", ".join(f'{c} ({formatear_encabezado(c)})' for c in columns)
    totales_str = ", ".join(
        f'{k}: {v}' for k, v in (totales or {}).items() if isinstance(v, (int, float))
    )
    # PRIVACIDAD: muestra de máximo 20 filas, textos cortados a 60 chars
    sample = rows[:20]
    header_line = " | ".join(columns)
    row_lines = []
    for fila in sample:
        cells = []
        for val in fila:
            s = str(val) if val is not None else ""
            if len(s) > 60:
                s = s[:57] + "..."
            cells.append(s)
        row_lines.append(" | ".join(cells))
    muestra_str = header_line + "\n" + "\n".join(row_lines) if row_lines else header_line
    # Conteos exactos de columnas categóricas calculados en Python (evita que Gemini cuente del muestra)
    from collections import Counter as _Counter
    _CATEG_KEYS_R = ("documen", "tipo", "estado", "nivel_stock", "clasepago")
    _conteos_parts = []
    for _ci_r, _cn_r in enumerate(columns):
        _cl_r = _cn_r.lower()
        if any(k in _cl_r for k in _CATEG_KEYS_R):
            _vals_cat = [r[_ci_r] for r in rows if r[_ci_r] not in (None, "")]
            if _vals_cat:
                _cnt = _Counter(_vals_cat)
                _cnt_str = ", ".join(f"{k}: {v}" for k, v in sorted(_cnt.items()))
                _conteos_parts.append(f"{_cn_r}: {{{_cnt_str}}}")

    mensaje = (
        f'Pregunta del usuario: "{pregunta}"\n'
        f'Total de filas: {row_count}\n'
        f'Columnas: {cols_info}\n'
    )
    if totales_str:
        mensaje += f'Totales numéricos: {totales_str}\n'
    if _conteos_parts:
        mensaje += (
            f'Recuentos exactos por categoría'
            f' (usa ESTOS números, no cuentes del muestra): {"; ".join(_conteos_parts)}\n'
        )
    mensaje += f'Muestra (hasta 20 filas, textos cortados a 60 chars):\n{muestra_str}'
    try:
        resp = _call_gemini_con_reintento(RESPUESTA_PROMPT, mensaje)
        resp.pop("_modelo_usado", None)
        texto = (resp.get("respuesta") or "").strip()
        if not texto:
            return None, None, None
        # Issue 8b: clean "55.0 unidades" → "55 unidades" in response text
        texto = _re.sub(r'(\d+)\.0(\s)', r'\1\2', texto)
        return (
            texto,
            bool(resp.get("mostrar_tabla", False)),
            bool(resp.get("ofrecer_reporte", False)),
        )
    except Exception as _e:
        logger.warning("RESPONDER: Gemini falló (%s), usando plantilla Python.", _e)
        return None, None, None


def _desglose_tipo_doc_semana(context: dict, hoy=None):
    """Desglose de facturas/boletas de la semana en curso hasta hoy.

    SQL fijo, solo SELECT, con filtro de sucursal para no-admin. Devuelve
    (n_fact, tot_fact, n_bol, tot_bol) o None si falla la consulta.
    """
    from datetime import date as _d_ant, timedelta as _td_ant
    hoy = hoy or _d_ant.today()
    _lunes = hoy - _td_ant(days=hoy.weekday())
    _sql = (
        "SELECT f.documen, COUNT(*) AS n, COALESCE(SUM(f.total),0) AS total "
        "FROM factura f "
        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL') "
        "AND f.fecha BETWEEN %s AND %s"
    )
    _p = [str(_lunes), str(hoy)]
    if not context.get("is_admin") and context.get("sucursal_id"):
        _sql += " AND f.idsucursal = %s"
        _p.append(context["sucursal_id"])
    _sql += " GROUP BY f.documen"
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _p)
            _filas = _cur.fetchall()
        _res = {"FAC": (0, 0.0), "BOL": (0, 0.0)}
        for _f in _filas:
            _res[str(_f[0])] = (int(_f[1] or 0), round(float(_f[2] or 0), 2))
        return (*_res["FAC"], *_res["BOL"])
    except Exception:
        return None


def _fallback_texto_natural(pregunta: str, columns: list, rows: list,
                            totales: dict, categoria: str,
                            resumen_ejecutivo: str = "",
                            context: dict = None) -> str:
    """Texto de respaldo cuando Gemini falla: natural, con total, periodo y pregunta.

    Usa solo filas/totales ya calculados; nunca inventa datos ni columnas.
    """
    _totales = totales or {}
    _tot_val = None
    for _col, _val in _totales.items():
        _cl = str(_col).lower()
        if any(k in _cl for k in ("total", "importe", "monto", "subtotal", "vendido")):
            _tot_val = _val
            break
    if _tot_val is None and not rows:
        _tot_val = 0.0
    if _tot_val is None and columns and rows:
        _cl = [str(c).lower() for c in columns]
        _idx = next(
            (i for i, c in enumerate(_cl)
             if any(k in c for k in ("total", "importe", "monto", "subtotal"))),
            None,
        )
        if _idx is not None:
            try:
                _tot_val = round(sum(float(r[_idx] or 0) for r in rows), 2)
                _tot_col = columns[_idx]
            except (TypeError, ValueError):
                _tot_val = None
    _fmt_sol = lambda n: f"S/ {n:,.2f}"
    _per = _detectar_periodo_en_curso(pregunta)
    _suf = ""
    if _per:
        _cap = _cap_periodo_fin(_per)
        _ini = _d_from_iso(_cap["inicio"])
        _fin = _d_from_iso(_cap["fin"])
        _tipo_per = {
            "semana": "semana", "mes": "mes", "año": "año",
        }.get(_per.get("granularidad"), "periodo")
        _suf = (
            f" del {_ini.day:02d}/{_ini.month:02d} al "
            f"{_fin.day:02d}/{_fin.month:02d} ({_tipo_per} en curso)"
        )
    # Semana en curso: texto determinista, sin comparar (la comparación se pide
    # después). Incluye periodo exacto, total, desglose por tipo y mejor día.
    if (_per and _per.get("granularidad") == "semana" and categoria == "financiero"
            and _tot_val is not None and context):
        _cl_local = [str(c).lower() for c in columns]
        _idx_comp_local = next(
            (i for i, c in enumerate(_cl_local) if "comprobante" in c), None
        )
        _n_comp_local = None
        if _idx_comp_local is not None and rows:
            try:
                _n_comp_local = int(round(sum(float(r[_idx_comp_local] or 0) for r in rows)))
            except (TypeError, ValueError, IndexError):
                _n_comp_local = None
        if _n_comp_local is None:
            _n_comp_local = len(rows)
        _idx_total_local = next(
            (i for i, c in enumerate(_cl_local)
             if any(k in c for k in ("total", "importe", "monto", "subtotal"))), None
        )
        _idx_dia_local = next(
            (i for i, c in enumerate(_cl_local)
             if any(k in c for k in ("fecha", "dia", "periodo"))), None
        )
        _mejor_txt = ""
        if _idx_total_local is not None and _idx_dia_local is not None and rows:
            try:
                _mejor = max(rows, key=lambda r: float(r[_idx_total_local] or 0))
                _dia_corto = str(_mejor[_idx_dia_local])[:5]
                _mejor_txt = (
                    f"; el mejor día fue el {_dia_corto} con "
                    f"{_fmt_sol(float(_mejor[_idx_total_local] or 0))}"
                )
            except (TypeError, ValueError, IndexError):
                pass
        _desg = _desglose_tipo_doc_semana(context)
        _tipos_txt = ""
        if _desg:
            _nf, _tf, _nb, _tb = _desg
            if _nf:
                _tipos_txt += f" {_nf} {'factura' if _nf == 1 else 'facturas'} por {_fmt_sol(_tf)}"
            if _nb:
                _tipos_txt += f" y {_nb} {'boleta' if _nb == 1 else 'boletas'} por {_fmt_sol(_tb)}" if _tipos_txt else f" {_nb} {'boleta' if _nb == 1 else 'boletas'} por {_fmt_sol(_tb)}"
            _tipos_txt = _tipos_txt.strip()
        _txt_sem = (
            f"Esta semana (del {_ini.day:02d}/{_ini.month:02d} al "
            f"{_fin.day:02d}/{_fin.month:02d}, en curso) vendimos {_fmt_sol(_tot_val)} "
            f"en {_n_comp_local} {'comprobante' if _n_comp_local == 1 else 'comprobantes'}."
        )
        if _tipos_txt:
            _txt_sem += f" Tuvimos {_tipos_txt}{_mejor_txt}."
        elif _mejor_txt:
            _txt_sem += f" El mejor día fue el{_mejor_txt.lstrip('; ')}."
        return "\x00SIN_ANOTAR_PERIODO" + _txt_sem + (
            " ¿Lo quieres ver en tabla, en gráfico o comparado con la semana anterior?"
        )

    _sujeto = {
        "financiero": "vendimos", "compras": "compramos",
        "inventario": "tenemos", "clientes": "encontramos",
    }.get(categoria, "encontramos")
    _cl = [str(c).lower() for c in columns]
    _n_comp = None
    if categoria == "financiero":
        _idx_comp = next((i for i, c in enumerate(_cl) if "comprobante" in c), None)
        if _idx_comp is not None:
            try:
                _n_comp = int(round(sum(float(r[_idx_comp] or 0) for r in rows)))
            except (TypeError, ValueError):
                _n_comp = None
    _partes = []
    if _suf and _per:
        _nombre_per = {
            "semana": "Esta semana", "mes": "Este mes", "año": "Este año",
        }.get(_per.get("granularidad"), "Este periodo")
        _partes.append(_nombre_per + _suf + " " + _sujeto)
    else:
        _partes.append(_sujeto[0].upper() + _sujeto[1:])
    if _tot_val is not None:
        _partes.append(_fmt_sol(_tot_val))
    _n = _n_comp if _n_comp is not None else len(rows)
    _partes[-1] += (
        f" en {_n} {'comprobante' if _n == 1 else 'comprobantes'}"
        if categoria == "financiero"
        else f" en {_n} {'registro' if _n == 1 else 'registros'}"
    )
    _idx_total = next(
        (i for i, c in enumerate(_cl)
         if any(k in c for k in ("total", "importe", "monto", "subtotal"))),
        None,
    )
    _idx_dia = next(
        (i for i, c in enumerate(_cl)
         if any(k in c for k in ("fecha", "dia", "periodo", "mes"))),
        None,
    )
    if (_idx_total is not None and _idx_dia is not None
            and _per and _per.get("granularidad") == "semana"):
        try:
            _mejor = max(rows, key=lambda r: float(r[_idx_total] or 0))
            _dia = str(_mejor[_idx_dia])
            _dia_corto = _dia[:5] if "/" in _dia else _dia
            _partes.append(
                f"El mejor día fue el {_dia_corto} con {_fmt_sol(float(_mejor[_idx_total] or 0))}"
            )
        except (TypeError, ValueError, IndexError):
            pass
    _texto = " ".join(_partes[:2]).rstrip(".")
    if len(_partes) > 2:
        _texto += ". " + " ".join(_partes[2:3]).rstrip(".")
    if len(_partes) > 3:
        _texto += ". " + " ".join(_partes[3:]).rstrip(".")
    _texto += "."
    # El rango ya está calculado aquí solo si es periodo en curso; evitar que
    # _anotar_periodo_en_curso lo vuelva a insertar. Para meses pasados se deja
    # que la limpieza final añada el rango exacto.
    return ("\x00SIN_ANOTAR_PERIODO" if _per else "") + _texto + (
        " ¿Lo quieres ver en tabla, en gráfico o comparado con la semana anterior?"
        if _per and _per.get("granularidad") == "semana"
        else " ¿Lo quieres ver en tabla, en gráfico o comparado con el periodo anterior?"
    )


def _revalidar_y_ejecutar(sql: str, context: dict, max_rows: int, pregunta: str = ""):
    """
    Re-valida y re-ejecuta SQL de un log anterior.
    Retorna (columns: list, rows: list) o lanza Exception.
    """
    validated = validate_and_sanitize_sql(
        sql,
        sucursal_id=context["sucursal_id"],
        is_admin=context["is_admin"],
        max_rows_limit=max_rows,
    )
    validated = _limitar_sql_a_hoy(validated, pregunta)
    columns, rows = [], []
    with connection.cursor() as cur:
        cur.execute(validated)
        if cur.description:
            columns = [col[0] for col in cur.description]
            for r in cur.fetchall():
                rows.append([serialize_cell_value(v) for v in r])
    return columns, rows


def _construir_serie_grafico(columnas, filas, context, tipo_reporte,
                             fecha_inicio, fecha_fin, periodo_tipo):
    """Serie del gráfico agrupada por día con SUM y comparación del periodo anterior.

    Las consultas de ventas devuelven una fila por comprobante; sin agrupar,
    un mismo día aparece repetido y el total sale partido (24/11 = 192.93 en
    vez de 889.13). La comparación se alinea Lun–Dom y usa el mismo filtro
    por sucursal que el reporte.
    """
    if not columnas or not filas:
        return None
    _cl = [str(c).lower() for c in columnas]
    _label_idx = next(
        (i for i, c in enumerate(_cl)
         if any(k in c for k in ("fecha", "dia", "semana", "mes", "periodo"))),
        0,
    )
    _num_idx = next(
        (i for i, c in enumerate(_cl)
         if i != _label_idx and any(
             k in c for k in ("total", "subtotal", "igv", "monto",
                              "importe", "cantidad", "saldo", "stock"))),
        None,
    )
    if _num_idx is None:
        return None

    def _valor(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0

    _por_dia = {}
    for _fila in filas:
        _dia = str(_fila[_label_idx])
        _por_dia[_dia] = _por_dia.get(_dia, 0.0) + _valor(_fila[_num_idx])
    _labels = list(_por_dia.keys())
    _valores = [round(v, 2) for v in _por_dia.values()]
    _serie = {
        "labels": _labels,
        "valores": _valores,
        "titulo": str(columnas[_num_idx]),
    }

    if str(tipo_reporte or "").lower() == "ventas" and fecha_inicio and fecha_fin:
        try:
            from datetime import datetime as _dt_cmp, timedelta as _td_cmp
            import calendar as _cal_cmp
            _fi_dt = _dt_cmp.strptime(str(fecha_inicio), "%Y-%m-%d").date()
            _ff_dt = _dt_cmp.strptime(str(fecha_fin), "%Y-%m-%d").date()
            if periodo_tipo == "semana":
                _ini_act = _fi_dt - _td_cmp(days=_fi_dt.weekday())
                _ini_ant = _ini_act - _td_cmp(days=7)
                _pares = [
                    (_ini_act + _td_cmp(days=i), _ini_ant + _td_cmp(days=i))
                    for i in range(7)
                ]
                _etiquetas = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
                _lbl_a, _lbl_b = 'Esta semana', 'Semana anterior'
            else:
                _mes_ant = _fi_dt.month - 1 or 12
                _anio_ant = _fi_dt.year if _fi_dt.month > 1 else _fi_dt.year - 1
                _ult_dia_ant = _cal_cmp.monthrange(_anio_ant, _mes_ant)[1]
                _n_dias = (_ff_dt - _fi_dt).days + 1
                _pares = [
                    (_fi_dt + _td_cmp(days=i),
                     _dt_cmp(_anio_ant, _mes_ant, min(i + 1, _ult_dia_ant)).date())
                    for i in range(_n_dias)
                ]
                _etiquetas = [str(i + 1) for i in range(_n_dias)]
                _lbl_a, _lbl_b = 'Este mes', 'Mes anterior'

            _sql_ant = [
                "SELECT DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS dia,",
                "       SUM(f.total) AS total_vendido",
                "FROM factura f",
                "WHERE f.estado != 'ANU'",
                "  AND f.documen IN ('FAC', 'BOL')",
                "  AND f.fecha BETWEEN %s AND %s",
            ]
            _par_ant = [str(_pares[0][1]), str(_pares[-1][1])]
            if not context.get("is_admin") and context.get("sucursal_id"):
                _sql_ant.append("  AND f.idsucursal = %s")
                _par_ant.append(context["sucursal_id"])
            _sql_ant.append("GROUP BY f.fecha ORDER BY f.fecha ASC")
            with connection.cursor() as _cur_ant:
                _cur_ant.execute("\n".join(_sql_ant), _par_ant)
                _filas_ant = _cur_ant.fetchall()
            _mapa_ant = {
                str(f[0]): round(float(f[1] or 0), 2) for f in _filas_ant
            }
            _fmt = lambda d: d.strftime('%d/%m/%Y')
            _act_fechas = [_fmt(p[0]) for p in _pares]
            _ant_fechas = [_fmt(p[1]) for p in _pares]
            _mapa_act = dict(zip(_labels, _valores))
            # Los días de la serie actual posteriores a hoy se envían como None
            # para que Chart.js corte la línea/barras en el día de corte.
            _hoy_serie = date.today()
            _act_vals = [
                None if _dt_cmp.strptime(f, "%d/%m/%Y").date() > _hoy_serie
                else _mapa_act.get(f, 0.0)
                for f in _act_fechas
            ]
            _ant_vals = [_mapa_ant.get(f, 0.0) for f in _ant_fechas]
            _serie["comparacion"] = {
                "labels_display": _etiquetas,
                "actual": {"fechas": _act_fechas, "valores": _act_vals},
                "anterior": {"fechas": _ant_fechas, "valores": _ant_vals},
                "total_actual": round(sum(v or 0 for v in _act_vals), 2),
                "total_anterior": round(sum(_ant_vals), 2),
                "label_actual": _lbl_a,
                "label_anterior": _lbl_b,
            }
        except Exception:
            logger.exception("No se pudo armar la comparación del gráfico")
    return _serie


def _aplicar_diseno_a_datos(diseno: dict, columnas: list, filas: list) -> tuple:
    """
    Transforma columnas y filas según el diseño guardado, listo para pasar a los generadores.
    Retorna (columnas_finales, filas_finales, kwargs_extra).
    kwargs_extra: titulo, encabezados, incluir_tabla, incluir_resumen, incluir_kpis, incluir_totales.
    Las columnas_finales conservan sus NOMBRES INTERNOS para que formatear_celda y totales funcionen.
    El dict 'encabezados' se usa solo para mostrar las cabeceras en PDF/Excel.
    """
    if not diseno:
        return columnas, filas, {}

    # Filtrar y ordenar columnas visibles
    cols_vis = [c for c in (diseno.get("columnas") or columnas) if c in columnas]
    if not cols_vis:
        cols_vis = list(columnas)
    indices = [columnas.index(c) for c in cols_vis]

    # Proyectar filas
    filas_vis = [[fila[i] for i in indices] for fila in filas]

    # Ordenar
    orden = diseno.get("orden")
    if orden and isinstance(orden, dict):
        col_ord = orden.get("columna")
        desc    = orden.get("desc", False)
        if col_ord in cols_vis:
            idx_ord = cols_vis.index(col_ord)
            try:
                filas_vis = sorted(
                    filas_vis,
                    key=lambda r: (r[idx_ord] is None, r[idx_ord]),
                    reverse=desc,
                )
            except TypeError:
                pass

    # Aplicar límite
    limite = diseno.get("limite")
    if limite and isinstance(limite, int) and 1 <= limite <= 500:
        filas_vis = filas_vis[:limite]

    # Flags de secciones — columnas conservan NOMBRES INTERNOS para que
    # formatear_celda / totales / KPIs sigan funcionando correctamente.
    encabezados = diseno.get("encabezados") or {}
    secs = diseno.get("secciones") or {}
    kwargs_extra = {
        "titulo":          diseno.get("titulo", ""),
        "encabezados":     encabezados,   # solo para display de cabeceras
        "incluir_tabla":   secs.get("tabla",   True),
        "incluir_resumen": secs.get("resumen", True),
        "incluir_kpis":    secs.get("kpis",    True),
        "incluir_totales": secs.get("totales", True),
        "tipo_grafico":    diseno.get("tipo_grafico", ""),
        "comparacion":     diseno.get("comparacion"),
    }

    return cols_vis, filas_vis, kwargs_extra


def _generar_archivos_reporte(log: dict, context: dict, columns: list, rows: list,
                               max_rows: int, diseno: dict = None,
                               incluir_grafico: bool | None = None) -> dict:
    """
    Genera los archivos (Excel, PDF, Excel+gráfico, PDF+gráfico) para un log dado.
    Actualiza el log con los nombres de archivo y devuelve un dict con urls y nombres.

    incluir_grafico:
        None  → genera las 4 variantes (comportamiento por defecto).
        True  → solo las variantes con gráfico.
        False → solo las variantes sin gráfico.
    """
    from .generador import generar_reporte as _generar

    # Apply design transformation if available
    cols_final = columns
    rows_final = rows
    kwargs_diseno: dict = {}
    if diseno:
        cols_final, rows_final, kwargs_diseno = _aplicar_diseno_a_datos(diseno, columns, rows)

    titulo_diseno = kwargs_diseno.pop("titulo", "") or ""
    row_count   = len(rows_final)
    categoria   = log.get("categoria") or ""
    explicacion = titulo_diseno or log.get("explicacion") or ""
    resumen     = log.get("resumen") or ""

    base_kwargs = dict(
        pregunta=log["pregunta"],
        explicacion=explicacion,
        columnas=cols_final,
        filas=rows_final,
        username=context["username"],
        sucursal=context["sucursal_nombre"],
        max_rows_alcanzado=(len(rows) >= max_rows),
        resumen_ejecutivo=resumen,
        **kwargs_diseno,
    )
    result = {}
    _combos = [
        ("excel", False, "excel_url",        "excel_nombre"),
        ("pdf",   False, "pdf_url",          "pdf_nombre"),
        ("excel", True,  "excel_grafico_url", "excel_grafico_nombre"),
        ("pdf",   True,  "pdf_grafico_url",   "pdf_grafico_nombre"),
    ]
    if incluir_grafico is True:
        _combos = [c for c in _combos if c[1]]
    elif incluir_grafico is False:
        _combos = [c for c in _combos if not c[1]]
    for formato, grafico, k_url, k_nom in _combos:
        try:
            d = _generar(categoria, formato, incluir_grafico=grafico, **base_kwargs)
            result[k_url] = d.get("url")
            result[k_nom] = d.get("filename")
        except Exception as _e:
            logger.error("Error generando %s grafico=%s para log_id=%s: %s",
                         formato, grafico, log.get("id"), _e)
            result[k_url] = None
            result[k_nom] = None

    update_log_files(
        log_id=int(log["id"]),
        excel_filename=result.get("excel_nombre") or log.get("excel_filename"),
        pdf_filename=result.get("pdf_nombre") or log.get("pdf_filename"),
        excel_grafico_filename=(result.get("excel_grafico_nombre")
                                or log.get("excel_grafico_filename")),
        pdf_grafico_filename=(result.get("pdf_grafico_nombre")
                              or log.get("pdf_grafico_filename")),
    )
    return result


def _diseno_desde_conversacion(conversacion: dict | None) -> dict | None:
    """Lee diseno_json de una conversación (SQLite devuelve texto, no dict)."""
    if not conversacion:
        return None
    valor = conversacion.get("diseno_json")
    if isinstance(valor, dict):
        return valor
    if isinstance(valor, str):
        try:
            return _json_global.loads(valor)
        except (TypeError, ValueError):
            return None
    return None


def _es_diseno_comparacion(diseno: dict | None) -> bool:
    """True cuando el diseño guardado corresponde al reporte de comparación."""
    if not isinstance(diseno, dict):
        return False
    return (
        diseno.get("tipo_reporte") == "comparacion"
        or (diseno.get("tipo_grafico") == "comparacion"
            and isinstance(diseno.get("comparacion"), dict))
    )


def _filas_comparacion_desde_diseno(diseno: dict) -> tuple:
    """Devuelve (columnas, filas) de la tabla de variación guardada."""
    columnas = list(diseno.get("columnas") or [])
    filas = [list(f) for f in (diseno.get("filas_comparacion") or [])]
    if not filas:
        tabla = (diseno.get("comparacion") or {}).get("tabla_variacion") or {}
        columnas = list(tabla.get("columnas") or columnas)
        filas = [list(f) for f in (tabla.get("filas") or [])]
    return columnas, filas


_SUCURSAL_NOTICE_RE = __import__('re').compile(
    r'^Solo tienes acceso a la Sucursal[^.]+\.\s*Se muestran los datos de tu sucursal\.\s*',
    __import__('re').IGNORECASE,
)


def _limpiar_titulo_plantilla(titulo: str) -> str:
    """Elimina el aviso de sucursal del inicio de un título de plantilla."""
    if not titulo:
        return titulo
    return _SUCURSAL_NOTICE_RE.sub('', titulo).strip() or titulo


# ── Modelos de reporte y descargas por texto (Parte 2) ────────────────────────
_MODELOS_REPORTE = (
    ("listado",  ("listado", "listados", "lista", "listas")),
    ("registro", ("registro", "registros", "detalle", "relacion")),
    ("reporte",  ("reporte", "reportes", "informe", "informes", "documento",
                  "cuadro", "resena", "resumen", "consolidado")),
)


def _modelo_reporte_desde_texto(texto: str) -> str | None:
    """Detecta el modelo (listado/registro/reporte) pedido por el usuario."""
    tn = _qt((texto or "").lower())
    for modelo, claves in _MODELOS_REPORTE:
        if any(_re.search(rf"\b{_re.escape(k)}\b", tn) for k in claves):
            return modelo
    return None


def _aplicar_modelo_a_diseno(diseno: dict, modelo: str | None,
                             forzar_grafico: bool | None = None) -> dict:
    """
    Ajusta las secciones del diseño según el modelo elegido:
      listado → solo tabla (sin totales, resumen ni gráfico)
      registro → tabla + TOTAL (sin resumen ni gráfico)
      reporte → resumen + KPIs + tabla + TOTAL + gráfico si se eligió
    No muta el diseño original.
    """
    import copy
    d = copy.deepcopy(diseno or {})
    secs = dict(d.get("secciones") or {})
    if modelo == "listado":
        secs.update({"resumen": False, "kpis": False, "totales": False, "grafico": False})
        d["tipo_grafico"] = "ninguno"
    elif modelo == "registro":
        secs.update({"resumen": False, "kpis": False, "totales": True,
                     "grafico": secs.get("grafico", False)})
    elif modelo == "reporte":
        secs.update({"resumen": True, "kpis": True, "totales": True,
                     "grafico": secs.get("grafico", True)})
    if forzar_grafico is True:
        secs["grafico"] = True
    elif forzar_grafico is False:
        secs["grafico"] = False
    d["secciones"] = secs
    if modelo:
        d["modelo"] = modelo
    return d


def _intencion_descarga(texto: str) -> dict | None:
    """
    Interpreta una petición de descarga escrita en lenguaje natural.
    Retorna dict con: formato ('pdf'|'excel'|None), grafico (True/False/None),
    ambiguo (bool), o None si el texto no pide una descarga.
    """
    tn = _qt((texto or "").lower()).strip().rstrip(".!¡¿?").strip()
    if not tn:
        return None
    _pdf = any(p in tn for p in ("pdf", "pfd", "en pdf", "a pdf"))
    _xls = any(x in tn for x in ("excel", "exel", "xecel", "xls"))
    _descargar = any(p in tn for p in (
        "descarga", "descargalo", "descargame", "descargar", "bajalo", "baja el", "bajar",
    ))
    if not (_pdf or _xls or _descargar):
        if any(s in tn for s in ("con grafico", "con el grafico", "con gráfico")):
            return {"formato": None, "grafico": True, "ambiguo": True}
        return None
    formato = None
    if _pdf and not _xls:
        formato = "pdf"
    elif _xls and not _pdf:
        formato = "excel"
    grafico = None
    if any(s in tn for s in ("sin grafico", "sin el grafico", "sin gráfico",
                             "solo la tabla", "solo tabla", "sin totales")):
        grafico = False
    elif any(s in tn for s in ("con grafico", "con el grafico", "con gráfico",
                               "incluye el grafico", "con comparison")):
        grafico = True
    return {"formato": formato, "grafico": grafico, "ambiguo": formato is None}


def _aplicar_diseno_config(diseno_config, columnas: list, categoria: str, explicacion: str) -> dict:
    """
    Construye un diseño a partir del config enviado por el asistente guiado.
    Aplica columnas, orden y título sobre el diseño por defecto.
    """
    diseno = diseno_por_defecto(categoria, columnas, explicacion)
    if not diseno_config or not isinstance(diseno_config, dict):
        return diseno
    # Columnas
    cols_pedidas = diseno_config.get("columnas") or []
    cols_validas = [c for c in cols_pedidas if c in columnas]
    if cols_validas:
        diseno["columnas"] = cols_validas
    cols_sel = diseno_config.get("columnas_seleccionadas") or []
    cols_sel_validas = [c for c in cols_sel if c in columnas]
    if cols_sel_validas:
        diseno["columnas_seleccionadas"] = cols_sel_validas
    # Orden
    ord_cfg = diseno_config.get("orden")
    if ord_cfg and isinstance(ord_cfg, dict):
        col_ord = ord_cfg.get("columna")
        if col_ord and col_ord in columnas:
            diseno["orden"] = {"columna": col_ord, "desc": bool(ord_cfg.get("desc", False))}
    # Título
    titulo = str(diseno_config.get("titulo") or "").strip()[:120]
    if titulo:
        diseno["titulo"] = titulo
    # Tipo de gráfico
    tipo_grafico = str(diseno_config.get("tipo_grafico") or "ninguno").strip()
    if tipo_grafico:
        diseno["tipo_grafico"] = tipo_grafico
    # Serie de comparación enviada por el wizard (números reales, longitud acotada).
    _comp = diseno_config.get("comparacion")
    if isinstance(_comp, dict):
        try:
            _labels = [str(x)[:12] for x in (_comp.get("labels") or [])][:60]
            _actual = [float(x or 0) for x in (_comp.get("actual") or [])][:60]
            _ant    = [float(x or 0) for x in (_comp.get("anterior") or [])][:60]
            _n = min(len(_labels), len(_actual), len(_ant))
            if _n >= 2:
                diseno["comparacion"] = {
                    "labels":   _labels[:_n],
                    "actual":   _actual[:_n],
                    "anterior": _ant[:_n],
                    "label_a":  str(_comp.get("label_a") or "Periodo actual")[:40],
                    "label_b":  str(_comp.get("label_b") or "Periodo anterior")[:40],
                }
        except (TypeError, ValueError):
            pass
    return diseno


# ── Catálogo de columnas opcionales por categoría ──────────────────────────
# Cada entrada: "key" = clave de salida, "clave_fila" = FK posibles en el resultado
# principal (en orden de preferencia), "sql" = SELECT (fk, valor) con {ph} para IDs.
_OPTIONAL_COLS: dict = {
    "inventario": [
        {
            "key": "linea",
            "clave_fila": ["idproduct", "codigo"],
            "sql": (
                "SELECT a.idproduct, l.nombre "
                "FROM articulos a LEFT JOIN lineas l ON l.idlinea = a.idclase "
                "WHERE a.idproduct IN ({ph})"
            ),
        },
        {
            "key": "subclase",
            "clave_fila": ["idproduct", "codigo"],
            "sql": (
                "SELECT a.idproduct, s.nombre "
                "FROM articulos a LEFT JOIN subclase s ON s.idsubcla = a.idsubcla "
                "WHERE a.idproduct IN ({ph})"
            ),
        },
        {
            "key": "marca",
            "clave_fila": ["idproduct", "codigo"],
            "sql": "SELECT idproduct, marca FROM articulos WHERE idproduct IN ({ph})",
        },
        {
            "key": "precio_venta",
            "clave_fila": ["idproduct", "codigo"],
            "sql": "SELECT idproduct, valvta FROM articulos WHERE idproduct IN ({ph})",
        },
    ],
    "financiero": [
        {
            "key": "igv",
            "clave_fila": ["idfactura"],
            "sql": "SELECT idfactura, igvt FROM factura WHERE idfactura IN ({ph})",
        },
        {
            "key": "vendedor",
            "clave_fila": ["idfactura"],
            "sql": (
                "SELECT f.idfactura, p.nombre "
                "FROM factura f LEFT JOIN personal p ON p.idpersonal = f.idvende "
                "WHERE f.idfactura IN ({ph})"
            ),
        },
        {
            "key": "tipo_doc",
            "clave_fila": ["idfactura"],
            "sql": "SELECT idfactura, documen FROM factura WHERE idfactura IN ({ph})",
        },
    ],
    "compras": [
        {
            "key": "ruc_proveedor",
            "clave_fila": ["idprovee", "idproveedor"],
            "sql": "SELECT idprovee, ruc FROM proveedor WHERE idprovee IN ({ph})",
        },
        {
            "key": "telefono_proveedor",
            "clave_fila": ["idprovee", "idproveedor"],
            "sql": "SELECT idprovee, telefono FROM proveedor WHERE idprovee IN ({ph})",
        },
        {
            "key": "num_productos",
            "clave_fila": ["idcompra"],
            "sql": (
                "SELECT idcompra, COUNT(*) "
                "FROM detcompra WHERE idcompra IN ({ph}) GROUP BY idcompra"
            ),
        },
        {
            "key": "igv_compra",
            "clave_fila": ["idcompra"],
            "sql": "SELECT idcompra, igv FROM compras WHERE idcompra IN ({ph})",
        },
    ],
    "clientes": [
        {
            "key": "telefono_cliente",
            "clave_fila": ["idcliente"],
            "sql": "SELECT idcliente, telefono FROM clientes WHERE idcliente IN ({ph})",
        },
        {
            "key": "direccion_cliente",
            "clave_fila": ["idcliente"],
            "sql": "SELECT idcliente, direccion FROM clientes WHERE idcliente IN ({ph})",
        },
        {
            "key": "email_cliente",
            "clave_fila": ["idcliente"],
            "sql": "SELECT idcliente, email FROM clientes WHERE idcliente IN ({ph})",
        },
        {
            "key": "ultima_compra",
            "clave_fila": ["idcliente"],
            "sql": (
                "SELECT idcliente, MAX(fecha) "
                "FROM factura WHERE idcliente IN ({ph}) GROUP BY idcliente"
            ),
        },
        {
            "key": "num_comprobantes",
            "clave_fila": ["idcliente"],
            "sql": (
                "SELECT idcliente, COUNT(*) "
                "FROM factura WHERE idcliente IN ({ph}) GROUP BY idcliente"
            ),
        },
        {
            "key": "total_comprado",
            "clave_fila": ["idcliente"],
            "sql": (
                "SELECT idcliente, SUM(total) "
                "FROM factura WHERE idcliente IN ({ph}) GROUP BY idcliente"
            ),
        },
    ],
}


def _enriquecer_filas(categoria: str, columnas: list, filas: list,
                      sucursal_id=None, is_admin: bool = False):
    """
    Enriquece las filas con columnas opcionales obtenidas de la BD y columnas derivadas.
    Devuelve (columnas_ampliadas, filas_ampliadas, opcionales_keys).
    Nunca lanza excepción: si falla cualquier enriquecimiento, omite esa columna y continúa.
    Los IDs se pasan como parámetros al cursor para evitar inyección SQL.
    """
    new_cols = list(columnas)
    new_filas = [list(fila) for fila in filas]
    opcionales_keys = []

    # ── A. Columnas derivadas (sin consulta BD) ───────────────────────────────
    if categoria == "financiero":
        if "total_vendido" in new_cols and "num_comprobantes" in new_cols:
            i_tv = new_cols.index("total_vendido")
            i_nc = new_cols.index("num_comprobantes")
            datos = []
            for fila in new_filas:
                tv, nc = fila[i_tv], fila[i_nc]
                if isinstance(tv, (int, float)) and isinstance(nc, (int, float)) and nc > 0:
                    datos.append(round(tv / nc, 2))
                else:
                    datos.append(None)
            for i, fila in enumerate(new_filas):
                fila.append(datos[i])
            new_cols.append("promedio_comprobante")
            opcionales_keys.append("promedio_comprobante")

        if "total_boletas" in new_cols and "total_vendido" in new_cols:
            i_tb = new_cols.index("total_boletas")
            i_tv = new_cols.index("total_vendido")
            datos = []
            for fila in new_filas:
                tb, tv = fila[i_tb], fila[i_tv]
                if isinstance(tb, (int, float)) and isinstance(tv, (int, float)) and tv > 0:
                    datos.append(round(tb / tv * 100, 1))
                else:
                    datos.append(None)
            for i, fila in enumerate(new_filas):
                fila.append(datos[i])
            new_cols.append("porcentaje_boletas")
            opcionales_keys.append("porcentaje_boletas")

    elif categoria == "compras":
        _total_keys = [c for c in new_cols if any(k in c.lower() for k in ("total", "monto", "importe"))]
        _count_keys = [c for c in new_cols if any(k in c.lower() for k in ("num_", "cantidad", "count", "compras"))]
        if _total_keys and _count_keys:
            i_tot = new_cols.index(_total_keys[0])
            i_cnt = new_cols.index(_count_keys[0])
            datos = []
            for fila in new_filas:
                tot, cnt = fila[i_tot], fila[i_cnt]
                if isinstance(tot, (int, float)) and isinstance(cnt, (int, float)) and cnt > 0:
                    datos.append(round(tot / cnt, 2))
                else:
                    datos.append(None)
            for i, fila in enumerate(new_filas):
                fila.append(datos[i])
            new_cols.append("promedio_compra")
            opcionales_keys.append("promedio_compra")

    # ── B. Columnas de BD (enriquecimiento por FK) ────────────────────────────
    catalog = _OPTIONAL_COLS.get(categoria, [])
    if not catalog or not new_filas:
        return new_cols, new_filas, opcionales_keys

    logger.info("[ENRICH] categoria=%s cols_base=%s", categoria, new_cols)
    for col_def in catalog:
        col_key = col_def["key"]
        if col_key in new_cols:
            logger.info("[ENRICH] skip '%s': ya presente en resultado", col_key)
            continue  # ya presente, no duplicar

        # Buscar columna FK en el resultado actual
        fk_col = next((c for c in col_def["clave_fila"] if c in new_cols), None)
        if fk_col is None:
            logger.info("[ENRICH] skip '%s': ninguna clave FK %s en resultado", col_key, col_def["clave_fila"])
            continue

        fk_idx = new_cols.index(fk_col)
        ids = list({fila[fk_idx] for fila in new_filas
                    if fila[fk_idx] is not None and fila[fk_idx] != ""})
        if not ids:
            logger.info("[ENRICH] skip '%s': FK '%s' sin valores no-nulos", col_key, fk_col)
            continue

        ph = ", ".join(["%s"] * len(ids))
        sql = col_def["sql"].format(ph=ph)
        try:
            with connection.cursor() as cur:
                cur.execute(sql, ids)
                lookup = {row[0]: row[1] for row in cur.fetchall()}
        except Exception as _e:
            logger.warning("_enriquecer_filas/%s falló: %s", col_key, _e)
            continue

        for fila in new_filas:
            fila.append(lookup.get(fila[fk_idx]))
        new_cols.append(col_key)
        opcionales_keys.append(col_key)

    return new_cols, new_filas, opcionales_keys


def get_user_context(user: User) -> dict:
    """
    Determina los permisos, pertenencia a grupos y sucursal asignada del usuario.
    """
    is_admin = user.is_superuser or user.groups.filter(name="Admin").exists()
    sucursal_id = None
    sucursal_nombre = ""

    try:
        personal = Personal.objects.select_related("idsucursal").filter(idusuario=user).first()
        if personal and personal.idsucursal:
            try:
                _raw_suc_id = int(personal.idsucursal.idsucursal)
                with connection.cursor() as _cv:
                    _cv.execute("SELECT COUNT(*) FROM sucursal WHERE idsucursal = %s", [_raw_suc_id])
                    if _cv.fetchone()[0] > 0:
                        sucursal_id = _raw_suc_id
                        sucursal_nombre = personal.idsucursal.nombre or f"Sucursal {sucursal_id}"
                    else:
                        logger.warning(
                            "get_user_context: sucursal_id=%s no existe en tabla sucursal (usuario=%s)",
                            _raw_suc_id, user.username,
                        )
            except (ValueError, TypeError) as _e_id:
                logger.warning(
                    "get_user_context: sucursal_id inválido para usuario %s: %s", user.username, _e_id,
                )
    except Exception as e:
        logger.error("Error al obtener datos de personal para usuario %s: %s", user.username, e)

    is_asistente_authorized = (
        is_admin or
        user.groups.filter(name="Asistente").exists() or
        user.is_staff
    )

    return {
        "user_id": user.id,
        "username": user.username,
        "is_admin": is_admin,
        "sucursal_id": sucursal_id,
        "sucursal_nombre": sucursal_nombre,
        "is_authorized": is_asistente_authorized,
    }


def serialize_cell_value(val):
    """
    Serializa tipos Decimal, Date y DateTime para compatibilidad JSON.
    """
    if val is None:
        return ""
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    return val


# ── Python-first: periodos simples resueltos sin Gemini ──────────────────────
_RE_PERIODO_SIMPLE = _re.compile(
    r"^(?:c[oó]mo\s+(?:nos\s+)?fue|ventas?\s+(?:de|del)|c[uá]nto\s+(?:vendimos|se\s+vendi[oó]))"
    r"\s+(?:la\s+)?(.*)$",
    _re.IGNORECASE,
)


# Primer día con datos cargados en la base de prueba. Se usa solo cuando el
# usuario pide explícitamente "todo el historial", para decirlo con honestidad.
_HISTORIAL_DESDE = date(2026, 7, 1)


def _detectar_periodo_simple(pregunta: str):
    """Devuelve (inicio, fin, etiqueta, granularidad) para periodos reconocibles.

    Solo acepta formulaciones fijas: hoy, esta semana, este mes, mes pasado y
    meses del año. Todo lo demás se deja para Gemini.
    """
    from datetime import date as _d, timedelta as _td
    import calendar as _cal

    t = _qt(pregunta or "")
    hoy = _d.today()
    # Rangos "de enero a marzo" / "de agosto a octubre": todo el rango.
    _m_rango = _re.search(
        r"\b(?:de|desde)\s+([a-z]+)\s+(?:a|hasta|al)\s+([a-z]+)\b", t)
    if _m_rango:
        _n1 = _MESES_ESP.get(_m_rango.group(1))
        _n2 = _MESES_ESP.get(_m_rango.group(2))
        if _n1 and _n2:
            _anio_r = _re.search(r"\b(20\d{2})\b", t)
            _y_r = int(_anio_r.group(1)) if _anio_r else hoy.year
            _ini_r = _d(_y_r, _n1, 1)
            _fin_r = _d(_y_r, _n2, _cal.monthrange(_y_r, _n2)[1])
            if _fin_r > hoy:
                _fin_r = hoy
            _etq_r = (f"{_MESES_NOMBRE[_n1 - 1]} a {_MESES_NOMBRE[_n2 - 1]} {_y_r}")
            return _ini_r, _fin_r, _etq_r, "rango"
    if any(k in t for k in ("todo el historial", "toda la historia", "todo el tiempo",
                            "desde el inicio", "todos los meses", "historial completo")):
        return _HISTORIAL_DESDE, hoy, "Desde el 01/07/2026 hasta hoy", "historial"
    if ("hoy" in t or "hoy mismo" in t) and not any(
        k in t for k in ("semana", "mes", "año", "anio")
    ) and "hasta hoy" not in t and "desde" not in t:
        return hoy, hoy, "hoy", "dia"
    if any(k in t for k in ("esta semana", "semana actual", "semana en curso")):
        _ini = hoy - _td(days=hoy.weekday())
        return _ini, hoy, "esta semana", "semana"
    if any(k in t for k in ("este mes", "mes actual", "mes en curso")):
        return hoy.replace(day=1), hoy, "este mes", "mes"
    if any(k in t for k in ("mes pasado", "mes anterior", "ultimo mes", "último mes")):
        _m = hoy.month - 1 or 12
        _y = hoy.year if hoy.month > 1 else hoy.year - 1
        return (_d(_y, _m, 1), _d(_y, _m, _cal.monthrange(_y, _m)[1]),
                "mes pasado", "mes")
    for _mes_txt, _mes_num in _MESES_ESP.items():
        if not _re.search(rf"\b{_re.escape(_mes_txt)}\b", t):
            continue
        _anio_m = _re.search(r"\b(20\d{2})\b", t)
        _y = int(_anio_m.group(1)) if _anio_m else hoy.year
        _fin = _cal.monthrange(_y, _mes_num)[1]
        if _y == hoy.year and _mes_num == hoy.month:
            _fin = hoy.day
        return (_d(_y, _mes_num, 1), _d(_y, _mes_num, _fin),
                f"{_mes_txt} {_y}", "mes")
    return None


def _texto_comparando_cronologico(comp: dict) -> str:
    """Presenta los dos periodos en orden cronológico y con fechas exactas."""
    from datetime import date as _d_fc

    def _fmt_fc(iso: str) -> str:
        try:
            f = _d_fc.fromisoformat(str(iso)[:10])
            return f"{f.day:02d}/{f.month:02d}"
        except (TypeError, ValueError):
            return str(iso or "")[:10]

    inicio_a, inicio_b = comp.get("inicio_a", ""), comp.get("inicio_b", "")
    # Los labels largos ya incluyen las fechas («Septiembre 2026 (01/09–30/09)»):
    # usarlos aquí duplicaba el periodo en el texto.
    lbl_a = comp.get("label_corto_a") or comp["label_a"]
    lbl_b = comp.get("label_corto_b") or comp["label_b"]
    if str(inicio_a) <= str(inicio_b):
        antes, despues = lbl_a, lbl_b
        ia, fa = inicio_a, comp.get("fin_a", "")
        ib, fb = inicio_b, comp.get("fin_b", "")
    else:
        antes, despues = lbl_b, lbl_a
        ia, fa = inicio_b, comp.get("fin_b", "")
        ib, fb = inicio_a, comp.get("fin_a", "")
    return (f"Comparando {antes} ({_fmt_fc(ia)}–{_fmt_fc(fa)}) con "
            f"{despues} ({_fmt_fc(ib)}–{_fmt_fc(fb)}).")


def _respuesta_mes_futuro(pregunta: str) -> str:
    """Mes que aún no llega: respuesta honesta, sin inventar datos."""
    from datetime import date as _d
    hoy = _d.today()
    t = _qt(pregunta or "")
    if any(k in t for k in ("compar", "vs", "versus", "anterior", "pasado")):
        return ""
    if _re.search(r"\b(?:de|desde)\s+[a-z]+\s+(?:a|hasta|al)\s+[a-z]+\b", t):
        return ""
    for _mes_txt, _mes_num in _MESES_ESP.items():
        if not _re.search(rf"\b{_re.escape(_mes_txt)}\b", t):
            continue
        _anio_m = _re.search(r"\b(20\d{2})\b", t)
        _y = int(_anio_m.group(1)) if _anio_m else hoy.year
        if _y > hoy.year or (_y == hoy.year and _mes_num > hoy.month):
            _mes_nombre = _MESES_NOMBRE[_mes_num - 1].capitalize()
            _actual = _MESES_NOMBRE[hoy.month - 1].lower()
            return (f"{_mes_nombre} aún no llega (hoy es {hoy.day:02d}/{hoy.month:02d}). "
                    f"¿Quieres ver {_actual} hasta hoy?")
    return ""


def _sql_periodo_simple(inicio, fin, context, max_rows):
    """SQL fijo de ventas por día para un periodo, con filtro de sucursal."""
    _suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        _suc = f" AND f.idsucursal = {int(context['sucursal_id'])}"
    return "\n".join([
        "SELECT DATE_FORMAT(f.fecha, '%d/%m/%Y') AS dia,",
        "       SUM(f.documen='FAC') AS facturas,",
        "       SUM(f.documen='BOL') AS boletas,",
        "       COUNT(*) AS comprobantes,",
        "       ROUND(SUM(f.total),2) AS total_vendido",
        "FROM factura f",
        "WHERE f.estado != 'ANU'",
        "  AND f.documen IN ('FAC', 'BOL')",
        f"  AND f.fecha BETWEEN '{inicio.isoformat()}' AND '{fin.isoformat()}'",
        "  AND DATE(f.fecha) <= CURDATE()" + _suc,
        "GROUP BY f.fecha ORDER BY f.fecha ASC",
        f"LIMIT {int(max_rows)}",
    ])


# ── Python-first: resumen anual y conteo directo de clientes ─────────────────
_MESES_CORTOS = ("Ene", "Feb", "Mar", "Abr", "May", "Jun",
                 "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")


def _respuesta_resumen_anual(context: dict, pregunta: str, max_rows: int,
                             start_time: float, con_grafico: bool = False) -> dict:
    """Resumen mensual del año hasta hoy: tabla cronológica + TOTAL GENERAL."""
    hoy = date.today()
    anio = _anio_solicitado(pregunta)
    fin = hoy if anio == hoy.year else date(anio, 12, 31)
    _suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        _suc = f"\n  AND f.idsucursal = {int(context['sucursal_id'])}"
    sql = "\n".join([
        "SELECT DATE_FORMAT(f.fecha, '%m') AS mes_num,",
        "       COUNT(*) AS comprobantes,",
        "       SUM(f.documen='FAC') AS facturas,",
        "       SUM(f.documen='BOL') AS boletas,",
        "       ROUND(SUM(COALESCE(f.valorvta, 0)), 2) AS venta_neta,",
        "       ROUND(SUM(COALESCE(f.igvt, 0)), 2) AS igv,",
        "       ROUND(SUM(COALESCE(f.total, 0)), 2) AS total",
        "FROM factura f",
        "WHERE f.estado != 'ANU'",
        "  AND f.documen IN ('FAC', 'BOL')",
        f"  AND f.fecha BETWEEN '{anio}-01-01' AND '{fin.isoformat()}'",
        "  AND DATE(f.fecha) <= CURDATE()" + _suc,
        "GROUP BY DATE_FORMAT(f.fecha, '%m')",
        "ORDER BY mes_num ASC",
        f"LIMIT {int(max_rows)}",
    ])
    _cols_sql, _filas_sql = _revalidar_y_ejecutar(sql, context, max_rows, pregunta)
    _por_mes = {}
    for fila in _filas_sql:
        try:
            _mes = int(fila[0])
        except (TypeError, ValueError):
            continue
        _por_mes[_mes] = [float(fila[i] or 0) for i in range(1, 7)]

    columnas = ["Mes", "Comprobantes", "Facturas", "Boletas",
                "Venta neta (sin IGV)", "IGV", "Total"]
    _ultimo_mes = fin.month
    filas = []
    acumulado = [0.0] * 6
    for mes in range(1, _ultimo_mes + 1):
        vals = _por_mes.get(mes, [0.0] * 6)
        filas.append([_MESES_CORTOS[mes - 1]] + [round(v, 2) for v in vals])
        acumulado = [a + v for a, v in zip(acumulado, vals)]
    filas.append(["TOTAL GENERAL"] + [round(v, 2) for v in acumulado])
    totales = {
        "Comprobantes": round(acumulado[0], 2),
        "Facturas": round(acumulado[1], 2),
        "Boletas": round(acumulado[2], 2),
        "Venta neta (sin IGV)": round(acumulado[3], 2),
        "IGV": round(acumulado[4], 2),
        "Total": round(acumulado[5], 2),
    }

    def _fmt(v):
        return f"{v:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")

    texto = (
        f"Ventas de {anio} del 01/01 al {fin.day:02d}/{fin.month:02d}: "
        f"total {_fmt(acumulado[5])} (neto {_fmt(acumulado[3])}, IGV {_fmt(acumulado[4])}) "
        f"en {int(acumulado[0])} comprobantes "
        f"({int(acumulado[1])} facturas y {int(acumulado[2])} boletas). "
        "¿Lo comparo con el año anterior o prefieres otro periodo?"
    )
    _elapsed = round((time.time() - start_time) * 1000, 2)
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=sql, estado="OK", filas_devueltas=len(filas) - 1,
        tiempo_ejecucion_ms=_elapsed, categoria="financiero",
        explicacion=f"Resumen mensual de ventas de {anio} hasta hoy",
        resumen=texto,
    )
    if _log and _log > 0:
        crear_conversacion(context["user_id"], _log)
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300], "resumen": texto[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo={"categoria": "financiero", "sql": sql,
                     "fecha_inicio": f"{anio}-01-01", "fecha_fin": str(fin),
                     "periodo_etiqueta": f"año {anio}", "granularidad": "anio",
                     "columnas": columnas, "filas_devueltas": len(filas) - 1,
                     "grafico_tipo": "lineas" if con_grafico else "ninguno"},
        pregunta_pendiente=None,
    )
    return {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "respuesta": texto, "explicacion": f"Resumen mensual de ventas de {anio}",
        "mostrar": "grafico" if con_grafico else "tabla", "mostrar_tabla": True,
        "ofrecer_reporte": False, "sugerencia": None,
        "puede_generar_reporte": False, "plantilla_disponible": None,
        "columnas": columnas, "filas": filas, "total_filas": len(filas) - 1,
        "totales": totales, "tiene_grafico": con_grafico,
        "grafico_tipo": "lineas" if con_grafico else "ninguno",
        "grafico_solicitado": con_grafico, "log_id": _log,
        "tiempo_ms": _elapsed, "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "opciones": None,
    }


def _respuesta_clientes_tengo(context: dict, pregunta: str,
                              start_time: float) -> dict:
    """Conteo directo de clientes/empresas, sin pedir periodo ni ofrecer tabla."""
    _elapsed = round((time.time() - start_time) * 1000, 2)
    _es_empresa = "empresa" in _qt(pregunta or "").lower()
    _solo_empresa = " AND CHAR_LENGTH(COALESCE(c.ruc,'')) = 11" if _es_empresa else ""
    if context.get("is_admin"):
        sql = ("SELECT COUNT(*) AS total_clientes FROM clientes c WHERE 1=1"
               + _solo_empresa)
        base = "registrados en el directorio"
    else:
        _sid = int(context["sucursal_id"])
        sql = "\n".join([
            "SELECT COUNT(DISTINCT c.idcliente) AS total_clientes",
            "FROM clientes c",
            "WHERE EXISTS (",
            "  SELECT 1 FROM factura f WHERE f.idcliente = c.idcliente",
            "  AND f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
            f"  AND f.idsucursal = {_sid} AND DATE(f.fecha) <= CURDATE()",
            ")" + _solo_empresa,
        ])
        base = f"con compras en tu sucursal ({context.get('sucursal_nombre') or ''})"
    _cols, _filas = _revalidar_y_ejecutar(sql, context, 1, pregunta)
    n = int(_filas[0][0]) if _filas else 0
    if _es_empresa:
        texto = (
            f"Tienes **{n} empresas** {base}. "
            "¿Quieres ver sus nombres o las que más compraron?"
        )
    else:
        texto = (
            f"Tienes **{n} clientes** {base}. "
            "¿Quieres ver el listado o los que más compraron?"
        )
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=sql, estado="OK", filas_devueltas=1,
        tiempo_ejecucion_ms=_elapsed, categoria="conteo", resumen=texto,
    )
    return {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "respuesta": texto, "explicacion": "Total de clientes",
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": ["Total de clientes"], "filas": [[n]], "total_filas": 1,
        "totales": {}, "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "log_id": _log, "tiempo_ms": _elapsed,
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "opciones": None,
    }


def _respuesta_clientes_nuevos(context: dict, pregunta: str, inicio, fin,
                               etiqueta: str, start_time: float,
                               max_rows: int = 500,
                               con_grafico: bool = False) -> dict:
    """Lista de clientes cuya primera compra en la sucursal cae en el periodo.

    La respuesta trae la lista (no solo el conteo). Las columnas visibles son
    RUC/DNI, cliente, fecha de primera compra, comprobante, monto de esa
    primera compra y total comprado en el periodo. También se guardan columnas
    ocultas (dirección, teléfono e idcliente) para los seguimientos «sus datos».
    """
    _elapsed = round((time.time() - start_time) * 1000, 2)
    _limite = max(1, min(int(max_rows or 500), 500))
    _suc_f = ""
    _suc_sub = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        _sid = int(context["sucursal_id"])
        _suc_f = (f"\n  AND fp.idsucursal = {_sid}"
                  f"\n  AND f.idsucursal = {_sid}")
        _suc_sub = f"\n      AND f2.idsucursal = {_sid}"
    sql = "\n".join([
        "SELECT",
        "  COALESCE(NULLIF(c.ruc,''), NULLIF(c.documento,''), '') AS ruc_dni,",
        "  TRIM(CONCAT_WS(' ', NULLIF(c.nombre,''), NULLIF(c.apellidos,''))) AS cliente,",
        "  fp.fecha AS fecha_primera_compra,",
        "  CONCAT(fp.documen, ' ', fp.serie, '-', fp.numero) AS comprobante,",
        "  ROUND(fp.total,2) AS monto_primera_compra,",
        "  ROUND(SUM(f.total),2) AS total_comprado_periodo,",
        "  COALESCE(c.direccion,'') AS direccion,",
        "  COALESCE(c.telefono,'') AS telefono,",
        "  c.idcliente AS idcliente",
        "FROM factura fp",
        "JOIN clientes c ON c.idcliente = fp.idcliente",
        "JOIN factura f ON f.idcliente = c.idcliente",
        "WHERE fp.estado != 'ANU' AND fp.documen IN ('FAC','BOL')" + _suc_f,
        f"  AND fp.fecha BETWEEN '{inicio.isoformat()}' AND '{fin.isoformat()}'",
        "  AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')" + _suc_f,
        f"  AND f.fecha BETWEEN '{inicio.isoformat()}' AND '{fin.isoformat()}'",
        "  AND fp.idfactura = (",
        "    SELECT f2.idfactura FROM factura f2",
        "    WHERE f2.idcliente = c.idcliente",
        "      AND f2.estado != 'ANU' AND f2.documen IN ('FAC','BOL')" + _suc_sub,
        "    ORDER BY f2.fecha ASC, f2.idfactura ASC",
        "    LIMIT 1",
        "  )",
        "GROUP BY c.idcliente, c.nombre, c.apellidos, c.ruc, c.documento,",
        "         c.direccion, c.telefono, fp.fecha, fp.documen, fp.serie,",
        "         fp.numero, fp.total",
        "ORDER BY fp.fecha, c.idcliente",
        f"LIMIT {_limite}",
    ])
    try:
        _cols_full, _filas_full = _revalidar_y_ejecutar(sql, context, _limite, pregunta)
    except Exception as _e_cn:
        logger.error("clientes nuevos: falló la consulta: %s", _e_cn)
        return _resp_vaga(
            "No pude obtener los clientes nuevos en este momento. "
            "¿Lo intentamos de nuevo?"
        )
    _cols = _cols_full[:6]
    _filas = [list(fila[:6]) for fila in _filas_full]
    n = len(_filas)
    _base = (
        f"El directorio no asocia clientes a sucursales, así que cuento como "
        "ganados los que hicieron su primera compra en tu sucursal en ese periodo."
    )
    if n:
        _pag = ("¿Lo quieres en tabla o comparado con el periodo anterior?"
                if con_grafico else
                "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?")
        texto = (
            f"Ganaste {n} cliente{'s' if n != 1 else ''} nuevo"
            f"{'s' if n != 1 else ''} del {inicio.day:02d}/{inicio.month:02d} "
            f"al {fin.day:02d}/{fin.month:02d} ({etiqueta}). {_base} {_pag}"
        )
    else:
        texto = (
            f"No hay clientes nuevos del {inicio.day:02d}/{inicio.month:02d} "
            f"al {fin.day:02d}/{fin.month:02d} ({etiqueta}). {_base} "
            "¿Quieres probar con otro periodo?"
        )
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=sql, estado="OK", filas_devueltas=n,
        tiempo_ejecucion_ms=_elapsed, categoria="clientes_nuevos", resumen=texto,
    )
    _filtros = {
        "tipo": "primera_compra_en_periodo",
        "estado": "distinto de ANU",
        "documen": ["FAC", "BOL"],
        "sucursal_id": context.get("sucursal_id"),
        "sucursal_nombre": context.get("sucursal_nombre") or "",
    }
    if context.get("is_admin"):
        _filtros["sucursal_id"] = None
    return {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "respuesta": texto, "explicacion": "Clientes nuevos en el periodo",
        "mostrar": ("tabla" if n else "texto"), "mostrar_tabla": bool(n),
        "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": _cols, "filas": _filas, "total_filas": n,
        "columnas_completas": _cols_full, "filas_completas": _filas_full,
        "idclientes": [fila[-1] for fila in _filas_full],
        "sql": sql, "categoria": "clientes_nuevos",
        "periodo": etiqueta, "periodo_etiqueta": etiqueta,
        "fecha_inicio": inicio.isoformat(), "fecha_fin": fin.isoformat(),
        "filtros": _filtros,
        "totales": {}, "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "log_id": _log, "tiempo_ms": _elapsed,
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": n >= _limite, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "opciones": None,
    }


def _tema_activo_clientes_nuevos(tema_actual: dict | None,
                                 respuesta: dict | None) -> dict:
    """Deja en tema_activo la consulta exacta de la lista de clientes nuevos."""
    _ta = {k: v for k, v in (tema_actual or {}).items() if k != "reporte_conv"}
    if not isinstance(respuesta, dict) or not respuesta.get("sql"):
        return _ta
    _ta.update({
        "categoria": "clientes_nuevos",
        "sql": respuesta.get("sql"),
        "periodo": respuesta.get("periodo") or "",
        "periodo_etiqueta": respuesta.get("periodo_etiqueta") or "",
        "fecha_inicio": respuesta.get("fecha_inicio") or "",
        "fecha_fin": respuesta.get("fecha_fin") or "",
        "filtros": respuesta.get("filtros") or {},
        "columnas": respuesta.get("columnas") or [],
        "filas_devueltas": int(respuesta.get("total_filas") or 0),
        "idclientes": respuesta.get("idclientes") or [],
        "grafico_tipo": respuesta.get("grafico_tipo") or "ninguno",
        "grafico_activo": bool(respuesta.get("tiene_grafico")),
    })
    return _ta


# ── Python-first: mensajes vagos ("ventas", "clientes", ...) ──────────────────
# Solo se activa con una o dos palabras que nombran un tema, sin periodo, filtro
# ni acción. Responde preguntando, sin traer datos ni llamar a Gemini.
_TEMAS_VAGOS = (
    "ventas", "venta", "compras", "compra", "clientes", "cliente",
    "articulos", "articulo", "productos", "producto", "stock", "stok",
    "inventario", "proveedores", "proveedor", "vendedores", "vendedor",
    "facturas", "factura", "boletas", "boleta",
    "cobranzas", "cobranza", "caja", "notas_credito", "nota_credito",
)
_GRUPO_VAGO = {
    "venta": "ventas", "factura": "ventas", "boleta": "ventas",
    "compra": "compras", "cliente": "clientes",
    "articulo": "productos", "producto": "productos",
    "stock": "productos", "stok": "productos", "inventario": "productos",
    "proveedor": "proveedores", "vendedor": "vendedores",
    "cobranza": "cobranzas", "caja": "cobranzas",
    "notas_credito": "notas_credito", "nota_credito": "notas_credito",
}
_VAGO_OPCIONES = {
    "ventas": [
        ("resumen", "Resumen de un periodo (cuánto vendimos)",
         "Total vendido y número de comprobantes del periodo, hasta hoy."),
        ("ultimas", "Últimas ventas",
         "Los comprobantes de venta más recientes de tu sucursal."),
        ("comparacion", "Comparación con otro periodo",
         "Dos periodos lado a lado con variación en S/ y %."),
        ("por_cliente", "Ventas por cliente",
         "Total vendido agrupado por cliente."),
        ("por_vendedor", "Ventas por vendedor",
         "Total vendido agrupado por vendedor."),
        ("productos", "Productos más vendidos",
         "Productos con mayor cantidad vendida en el periodo."),
        ("credito", "Ventas al crédito pendientes de cobro",
         "Ventas emitidas al crédito y por cobrar, hasta hoy."),
    ],
    "compras": [
        ("resumen", "Resumen de un periodo (cuánto compramos)",
         "Total comprado y número de comprobantes del periodo, hasta hoy."),
        ("ultimas", "Últimas compras",
         "Los comprobantes de compra más recientes de tu sucursal."),
        ("por_proveedor", "Compras por proveedor",
         "Total comprado agrupado por proveedor."),
        ("productos", "Productos más comprados",
         "Productos con mayor cantidad comprada en el periodo."),
        ("comparacion", "Comparación con otro periodo",
         "Dos periodos lado a lado con variación en S/ y %."),
    ],
    "productos": [
        ("stock_actual", "Stock actual de mi sucursal",
         "Saldo disponible de cada producto en tu sucursal."),
        ("stock_bajo", "Productos con stock bajo",
         "Artículos por debajo del stock mínimo de tu sucursal."),
        ("por_vencer", "Productos por vencer",
         "Artículos con fecha de vencimiento próxima."),
        ("precio", "Precio de un producto",
         "Precio de venta y costo del producto que me indiques."),
        ("mas_vendidos", "Productos más vendidos",
         "Productos con mayor cantidad vendida en un periodo."),
    ],
    "clientes": [
        ("directorio", "Directorio de clientes",
         "Lista de clientes con RUC, teléfono y dirección."),
        ("mas_compran", "Clientes que más compran",
         "Clientes con mayor total comprado en el periodo."),
        ("con_deuda", "Clientes con deuda (crédito)",
         "Clientes con saldo pendiente de cobro."),
        ("nuevos", "Clientes nuevos",
         "Clientes con su primera compra en la sucursal en el periodo."),
        ("total", "Total de clientes",
         "Clientes registrados o con compras en tu sucursal."),
        ("buscar", "Buscar un cliente por nombre o RUC",
         "Datos del cliente que me indiques."),
    ],
    "proveedores": [
        ("directorio", "Directorio de proveedores",
         "Lista de proveedores con RUC, contacto y teléfono."),
        ("mas_compran", "A quién le compramos más",
         "Proveedores con mayor total comprado en el periodo."),
        ("por_proveedor", "Compras por proveedor",
         "Comprobantes de compra agrupados por proveedor."),
    ],
    "vendedores": [
        ("resumen", "Ventas por vendedor en un periodo",
         "Total vendido por cada vendedor, hasta hoy."),
    ],
    "cobranzas": [
        ("resumen", "Resumen de cobranzas del periodo",
         "Total cobrado, clientes y facturas cobradas, hasta hoy."),
        ("ultimas", "Últimas cobranzas",
         "Los cobros más recientes de tu sucursal."),
        ("por_cliente", "Cobranzas por cliente",
         "Total cobrado agrupado por cliente."),
    ],
    "notas_credito": [
        ("resumen", "Resumen de notas de crédito",
         "Total de notas de crédito emitidas, hasta hoy."),
        ("ultimas", "Últimas notas de crédito",
         "Las notas de crédito más recientes de tu sucursal."),
        ("por_cliente", "Notas de crédito por cliente",
         "Total agrupado por cliente."),
    ],
}
_VAGO_SIN_PERIODO = {
    "ventas": ("ultimas", "credito"),
    "compras": ("ultimas",),
    "productos": ("stock_actual", "stock_bajo", "por_vencer", "precio"),
    "clientes": ("directorio", "buscar", "con_deuda", "total"),
    "proveedores": ("directorio",),
}

def _detectar_tema_vago(pregunta: str):
    """Devuelve el tema solo si el mensaje es corto y casi solo nombra un tema.

    Acepta 'el clientes', 'mejor compras' o 'no, de productos'; rechaza frases
    completas como 'compáralo con el mes anterior' o 'cuantos clientes tengo'.
    """
    t = _qt(pregunta or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s,]+|[¿?¡!.\s,]+$", "", t)
    if not t or len(t.split()) > 5:
        return None
    permitidas = set(_GRAFICO_ORDINALES)
    permitidas.update((
        "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del",
        "me", "que", "con", "e", "y", "por", "favor", "no", "ese", "esa",
        "quiero", "dame", "mejor", "mejores", "top", "opcion", "numero", "tema",
    ))
    for palabras in _GRAFICO_PALABRAS.values():
        permitidas.update(palabras)
    for tok in _re.findall(r"[a-z0-9ñ]+", t):
        if tok not in permitidas and not tok.isdigit():
            return None
    return _tema_grafico_desde_texto(t)


def _detectar_opcion_vago(texto: str, grupo: str):
    """Detecta la opción elegida, tolerando palabras sueltas y faltas de ortografía."""
    t = _qt(texto or "").lower()
    _ords = (
        ("credito", ("ventas al credito", "comprobantes al credito",
                     "facturas al credito", "al credito", "credito", "creditos",
                     "por cobrar", "pendiente de cobro", "pendientes de cobro",
                     "deudas", "deuda", "pendientes")),
        ("stock_bajo", ("stock bajo", "bajo stock", "stock critico", "stock crítico",
                        "los de stock", "que falten", "stock minimo", "stock mínimo")),
        ("por_vencer", ("por vencer", "vencer", "vencimiento", "vencidos")),
        ("precio", ("precio", "costo", "cuesta")),
        ("stock_actual", ("stock actual", "disponible", "existencia", "de mi sucursal",
                          "los que hay", "lo que hay")),
        ("mas_vendidos", ("mas vendidos", "más vendidos", "se venden mas", "se venden más")),
        ("productos", ("productos mas vendidos", "productos más vendidos",
                       "mas vendidos", "más vendidos", "top productos",
                       "los mas vendidos", "top")),
        ("mas_compran", ("mas compran", "más compran", "lo que mas compran",
                         "que mas compran", "que más compran")),
        ("con_deuda", ("con deuda", "deben", "credito pendiente", "crédito pendiente",
                       "pendiente de cobro", "saldo pendiente", "por cobrar", "deudas")),
        ("buscar", ("buscar", "busco", "nombre", "ruc", "en particular")),
        ("directorio", ("directorio", "listado", "lista", "todos", "los clientes",
                        "los proveedores")),
        ("comparacion", ("comparar", "comparacion", "comparación", "compara",
                         "coparacion", "comparacian", "otro periodo")),
        ("por_vendedor", ("por vendedor", "vendedores", "vendedor", "vendedore")),
        ("por_cliente", ("por cliente", "clientes", "cliente")),
        ("por_proveedor", ("por proveedor", "proveedores", "proveedor")),
        ("ultimas", ("ultimas", "últimas", "ultimos", "últimos", "recientes", "reciente")),
        ("resumen", ("resumen", "cuanto vendimos", "cuanto se vendio", "cuanto",
                     "cuánto", "total", "como nos fue", "cómo nos fue",
                     "vendimos", "compramos")),
    )
    _validas = {op for op, _, _ in _VAGO_OPCIONES.get(grupo, [])}
    for _key, _kws in _ords:
        if _key not in _validas:
            continue
        if any(_k in t for _k in _kws):
            return _key
    return None


def _es_solo_intencion_grafico(texto: str) -> bool:
    """Detecta 'quiero/generame un gráfico' sin tema ni periodo todavía.

    Tolera faltas: 'quierp', 'generamente', 'grafico' sin tilde, etc.
    """
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s]+|[¿?¡!.\s]+$", "", t)
    if not t:
        return False
    if not any(k in t for k in ("grafic", "barras", "lineas", "lineal")):
        return False
    # Si ya llegó un tema o un periodo, ya no es una intención suelta.
    if _detectar_tema_vago(texto) or _detectar_periodo_simple(texto):
        return False
    if any(k in t for k in ("reporte", "informe", "documento", "cuadro", "resena", "resumen")):
        return False
    if any(k in t for k in ("tabla", "listado", "detalle", "registro")):
        return False
    # Solo abre el menú un pedido NUEVO: «hazme un gráfico», «otro gráfico».
    # «agrégale un gráfico» / «lo quiero en gráfico» actúan sobre el resultado
    # actual y se resuelven antes, en _responder_pendiente_resultado().
    return _es_pedido_nuevo_grafico(texto) or t in ("grafic", "graficos", "grafico")


def _detectar_tipo_grafico(texto: str) -> str:
    """Tipo pedido en el texto: 'barras', 'lineas' o '' si no lo dice."""
    t = _qt(texto or "").lower()
    if any(k in t for k in ("linea", "lineas", "lineal", "tendencia")):
        return "lineas"
    if any(k in t for k in ("barras", "barra", "horizontal")):
        return "barras"
    return ""


def _es_mejores_clientes(texto: str) -> bool:
    """Reconoce 'los mejores clientes' (y variantes con errores) como tema+opción."""
    import difflib
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s]+|[¿?¡!.\s]+$", "", t)
    t = _re.sub(r"^(el|la|los|las|un|una|unos|unas)\s+", "", t)
    if not any(k in t for k in ("mejor", "top", "más compran", "mas compran",
                                "mas compra", "más compra")):
        return False
    tokens = _re.findall(r"[a-zñ]+", t)
    for tok in tokens:
        if tok.startswith("client") or difflib.get_close_matches(
                tok, ("clientes", "cliente"), n=1, cutoff=0.72):
            return True
    # «clientes que más compran» no contiene «client» tras quitar el artículo.
    return bool(_re.search(r"\bclient\w*\s+que\s+(?:m[aá]s|mas)\s+comp", t))


def _periodo_en_respuesta_vago(texto: str):
    """Etiqueta de periodo reconocible en la respuesta, o None."""
    _desde_opcion = _periodo_desde_opcion(texto)
    if _desde_opcion:
        return _desde_opcion
    if _es_anio(texto):
        return "todo el año"
    _per = _detectar_periodo_simple(_qt(texto or "").lower())
    if _per:
        return _per[2]
    t = _qt(texto or "").lower()
    _m = _re.search(r"del\s+(\d{1,2})\s+al\s+(\d{1,2})\s+de\s+([a-záéíóú]+)", t)
    if _m:
        return f"del {_m.group(1)} al {_m.group(2)} de {_m.group(3)}"
    return None


def _respuesta_opciones_vago(grupo: str, periodo: str = ""):
    """Pregunta + estructura `opciones` para la lista numerada del frontend."""
    _titulos = {
        "ventas": "¿Qué quieres saber de las ventas?",
        "compras": "¿Qué quieres saber de las compras?",
        "productos": "¿Qué quieres saber de los productos?",
        "clientes": "¿Qué quieres saber de los clientes?",
        "proveedores": "¿Qué quieres saber de los proveedores?",
        "vendedores": "¿Qué quieres saber de los vendedores?",
        "cobranzas": "¿Qué quieres saber de las cobranzas?",
        "notas_credito": "¿Qué quieres saber de las notas de crédito?",
    }
    _titulo = _titulos.get(grupo, "¿Qué quieres consultar?")
    if periodo:
        _titulo = _titulo[:-1] + f" de {periodo}?"
    _ops = _VAGO_OPCIONES[grupo]
    _items = [[label, desc] for _, label, desc in _ops]
    _sin_periodo = _VAGO_SIN_PERIODO.get(grupo, ())
    if periodo or grupo in ("productos", "clientes", "proveedores") or all(
            op in _sin_periodo for op, _, _ in _ops):
        _preg = "¿Qué opción te interesa?"
    else:
        _preg = "¿De qué fecha a qué fecha?"
    tabla = _tabla_desde_opciones(_items, _preg)
    opciones = _opciones_struct(_items, pregunta_final=_preg)
    return _titulo, tabla, opciones


# ── Menú numerado del gráfico ─────────────────────────────────────────────────
# El usuario puede responder con el número, con el nombre del tema o con una
# falta de ortografía. Las opciones son siempre estas siete (una por línea).
_GRAFICO_TEMAS = (
    ("ventas",        "Ventas"),
    ("compras",       "Compras"),
    ("clientes",      "Clientes"),
    ("productos",     "Productos e inventario"),
    ("cobranzas",     "Cobranzas (caja)"),
    ("notas_credito", "Notas de crédito"),
    ("proveedores",   "Proveedores"),
)
_GRAFICO_TEMA_POR_NUM = {str(i): key for i, (key, _) in enumerate(_GRAFICO_TEMAS, 1)}
# Al elegir solo el número (o el nombre) del tema se toma la opción principal;
# así "2" + "de octubre" pide directamente el resumen de compras en gráfico.
_GRAFICO_OPCION_DEFAULT = {
    "ventas": "resumen",
    "compras": "resumen",
    "clientes": "mas_compran",
    "productos": "mas_vendidos",
    "cobranzas": "resumen",
    "notas_credito": "resumen",
    "proveedores": "mas_compran",
}
_GRAFICO_PALABRAS = {
    "ventas": ("venta", "ventas", "factura", "facturas", "boleta", "boletas"),
    "compras": ("compra", "compras"),
    "clientes": ("cliente", "clientes"),
    "productos": ("producto", "productos", "inventario", "articulo", "articulos",
                  "stock", "stok"),
    "cobranzas": ("cobranza", "cobranzas", "cobro", "cobros", "caja",
                  "pagos de clientes", "pagos"),
    "notas_credito": ("nota de credito", "notas de credito", "nota credito",
                      "notas credito", "ncr", "nota", "notas"),
    "proveedores": ("proveedor", "proveedores"),
}

# Segunda pregunta del flujo de gráfico. Los temas sin entrada aquí pasan
# directamente a preguntar el periodo; los demás tienen su propio submenú.
_GRAFICO_SUBOPCIONES = {
    "ventas": (),
    "compras": (),
    "clientes": (
        ("mas_compran", "Clientes que más compran"),
        ("nuevos", "Clientes nuevos"),
        ("con_deuda", "Clientes con deuda"),
        ("total", "Total de clientes"),
    ),
    "productos": (
        ("mas_vendidos", "Productos más vendidos"),
        ("stock_bajo", "Productos con stock bajo"),
        ("stock_actual", "Stock por producto"),
    ),
    "cobranzas": (),
    "notas_credito": (),
    "proveedores": (
        ("por_proveedor", "Compras por proveedor"),
        ("mas_compran", "Proveedores principales"),
    ),
}
_GRAFICO_NOMBRES = frozenset(("clientes", "productos", "proveedores"))
_GRAFICO_SIN_PERIODO = frozenset((
    "ultimas", "credito", "directorio", "buscar", "con_deuda", "total",
    "stock_actual", "stock_bajo", "por_vencer", "precio",
))
_GRAFICO_ORDINALES = {
    "primero": "1", "primera": "1", "primer": "1",
    "segundo": "2", "segunda": "2",
    "tercero": "3", "tercera": "3", "tercer": "3",
    "cuarto": "4", "cuarta": "4",
    "quinto": "5", "quinta": "5",
    "sexto": "6", "sexta": "6",
    "septimo": "7", "septima": "7",
}
_GRAFICO_SUB_TITULOS = {
    "clientes": "¿Qué quieres ver de los clientes?",
    "productos": "¿Qué quieres ver de los productos e inventario?",
    "proveedores": "¿Qué quieres ver de los proveedores?",
}
_GRAFICO_PERIODO_TITULOS = {
    "ventas": "¿De qué periodo quieres consultar las ventas?",
    "compras": "¿De qué periodo quieres consultar las compras?",
    "clientes": "¿De qué periodo quieres consultar los clientes?",
    "productos": "¿De qué periodo quieres consultar los productos?",
    "cobranzas": "¿De qué periodo quieres consultar las cobranzas?",
    "notas_credito": "¿De qué periodo quieres consultar las notas de crédito?",
    "proveedores": "¿De qué periodo quieres consultar los proveedores?",
}


def _respuesta_opciones_grafico(mensaje: str | None = None):
    """Pregunta + estructura `opciones` con los temas del gráfico.

    Una sola instrucción: va en `intro` y no se repite en `pregunta_final`.
    """
    texto = mensaje or "¿De qué tema quieres el gráfico?"
    items = [label for _, label in _GRAFICO_TEMAS]
    tabla = _tabla_desde_opciones(items)
    opciones = _opciones_struct(items)
    return texto, tabla, opciones


def _respuesta_subopciones_grafico(tema: str):
    """Lista numerada de qué quiere ver del tema elegido."""
    items = [label for _, label in _GRAFICO_SUBOPCIONES.get(tema, ())]
    tabla = _tabla_desde_opciones(items)
    opciones = _opciones_struct(items)
    titulo = _GRAFICO_SUB_TITULOS.get(tema, f"¿Qué quieres ver de {tema}?")
    return titulo, tabla, opciones


def _respuesta_periodo_grafico(tema: str):
    """Lista numerada de periodo, con el texto del tema elegido."""
    items = [etiqueta for etiqueta, _ in _PERIODO_OPCIONES]
    tabla = _tabla_desde_opciones(items)
    opciones = _opciones_struct(items)
    titulo = _GRAFICO_PERIODO_TITULOS.get(tema, _PREGUNTA_PERIODO)
    return titulo, tabla, opciones


def _opcion_submenu_grafico(tema: str, texto: str):
    """Resuelve la subopción elegida por número, ordinal, texto o falta."""
    sub = _GRAFICO_SUBOPCIONES.get(tema) or ()
    if not sub:
        return None
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s,]+|[¿?¡!.\s,]+$", "", t)
    t = _re.sub(r"\b(?:el|la|los|las|un|una|opcion|numero|quiero|de|del|me)\b", " ", t)
    t = _re.sub(r"\s+", " ", t).strip()
    if t.isdigit() and 1 <= int(t) <= len(sub):
        return sub[int(t) - 1][0]
    for tok in _re.findall(r"[a-zñ]+", t):
        _n = _GRAFICO_ORDINALES.get(tok)
        if _n and 1 <= int(_n) <= len(sub):
            return sub[int(_n) - 1][0]
    _kws = {
        "mas_compran": ("mas compran", "más compran", "mejores clientes",
                        "clientes que mas compran", "principales", "top clientes"),
        "nuevos": ("nuevos", "ganados", "gane", "fgane", "adquiridos"),
        "con_deuda": ("deuda", "deben", "por cobrar", "credito pendiente"),
        "total": ("total de clientes", "cuantos clientes", "todos los clientes", "total"),
        "mas_vendidos": ("mas vendidos", "top productos", "productos mas vendidos"),
        "stock_bajo": ("stock bajo", "bajo stock", "que falten", "stock critico"),
        "stock_actual": ("stock por producto", "stock actual", "disponible",
                         "de mi sucursal"),
        "por_proveedor": ("compras por proveedor", "por proveedor"),
    }
    for _op, _ in sub:
        for _kw in _kws.get(_op, ()):
            if _kw in t:
                return _op
    return None


def _es_pedir_opciones(texto: str) -> bool:
    """'opciones', 'que opciones tienes', 'ayuda', etc."""
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if not t:
        return False
    t = _re.sub(r"^(?:que|qué|los|las|dame|muestra|muéstrame|muestrame|ver|di)\s+", "", t)
    return t in ("opciones", "opcion", "opciones tienes", "ayuda", "menu", "menú",
                 "lista de opciones", "que hay", "qué hay")


def _tema_grafico_desde_texto(texto: str):
    """Resuelve el tema del gráfico desde número, texto o falta de ortografía.

    Acepta '3', 'el 3', 'la 3', 'opción 3', 'la número 3', 'el tercero',
    'clientes', 'el clientes', 'de clientes', 'quiero clientes', 'clintes',
    'mejor compras' o 'no, de productos'. Nunca devuelve un tema por defecto.
    """
    import difflib
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s,]+|[¿?¡!.\s,]+$", "", t)
    if not t:
        return None
    for tok in _re.findall(r"[a-zñ]+", t):
        _n = _GRAFICO_ORDINALES.get(tok)
        if _n and _n in _GRAFICO_TEMA_POR_NUM:
            return _GRAFICO_TEMA_POR_NUM[_n]
    # Normaliza artículos y relleno antes de buscar: "la número 3" -> "3".
    t2 = _re.sub(
        r"\b(?:el|la|los|las|un|una|unos|unas|opcion|numero|tema|quiero|"
        r"dame|gustaria|de|del|me|por|favor|mejor|no|ese|esa)\b",
        " ", t,
    )
    t2 = _re.sub(r"\s+", " ", t2).strip()
    if t2 in _GRAFICO_TEMA_POR_NUM:
        return _GRAFICO_TEMA_POR_NUM[t2]
    for key, palabras in _GRAFICO_PALABRAS.items():
        for palabra in palabras:
            if _re.search(rf"\b{_re.escape(palabra)}\b", t2):
                return key
    for tok in _re.findall(r"[a-zñ]+", t2):
        for key, palabras in _GRAFICO_PALABRAS.items():
            for palabra in palabras:
                if difflib.SequenceMatcher(None, tok, palabra).ratio() >= 0.78:
                    return key
    return None


def _pregunta_periodo_vago(grupo: str, opcion: str):
    """Menú de periodo que siempre nombra el tema elegido."""
    return _respuesta_periodo_grafico(grupo)


def _pregunta_concreta_vaga(grupo: str, opcion: str, periodo: str) -> str:
    """Traduce opción + periodo a una pregunta concreta que el flujo ya entiende."""
    p = periodo or ""
    if grupo == "ventas":
        return {
            "resumen": f"ventas de {p}" if p else "resumen de ventas",
            "ultimas": f"ultimas ventas de {p}" if p else "ultimas ventas",
            "comparacion": f"ventas de {p} comparadas con el mes anterior",
            "por_cliente": f"ventas por cliente de {p}",
            "por_vendedor": f"ventas por vendedor de {p}",
            "productos": f"productos mas vendidos de {p}",
            "credito": "ventas al credito pendientes de cobro",
        }.get(opcion, f"ventas de {p}")
    if grupo == "compras":
        return {
            "resumen": f"compras de {p}" if p else "resumen de compras",
            "ultimas": f"ultimas compras de {p}" if p else "ultimas compras",
            "por_proveedor": f"compras por proveedor de {p}",
            "productos": f"productos mas comprados de {p}",
            "comparacion": f"compras de {p} comparadas con el mes anterior",
        }.get(opcion, f"compras de {p}")
    if grupo == "productos":
        return {
            "stock_actual": "stock de mi sucursal",
            "stock_bajo": "stock bajo",
            "por_vencer": "productos por vencer",
            "precio": "precio de producto",
            "mas_vendidos": f"productos mas vendidos de {p}",
        }.get(opcion, f"productos de {p}")
    if grupo == "clientes":
        return {
            "directorio": "directorio de clientes",
            "mas_compran": f"clientes que mas compran {p}",
            "nuevos": f"clientes nuevos {p}",
            "con_deuda": "clientes con deuda",
            "total": "cuantos clientes tengo",
            "buscar": "buscar cliente",
        }.get(opcion, f"clientes {p}")
    if grupo == "proveedores":
        return {
            "directorio": "directorio de proveedores",
            "mas_compran": f"proveedores que mas compran {p}",
            "por_proveedor": f"compras por proveedor de {p}",
        }.get(opcion, f"proveedores {p}")
    if grupo == "vendedores":
        return f"ventas por vendedor {p}"
    if grupo == "cobranzas":
        return {
            "resumen": f"cuanto cobramos {p}" if p else "cobranzas de este mes",
            "ultimas": f"ultimas cobranzas de {p}" if p else "ultimas cobranzas",
            "por_cliente": f"cobranzas por cliente de {p}",
        }.get(opcion, f"cobranzas de {p}" if p else "cobranzas")
    if grupo == "notas_credito":
        return {
            "resumen": f"notas de credito de {p}" if p else "notas de credito",
            "ultimas": f"ultimas notas de credito de {p}" if p else "ultimas notas de credito",
            "por_cliente": f"notas de credito por cliente de {p}",
        }.get(opcion, f"notas de credito de {p}")
    return f"{grupo} de {p}"


def _resp_vaga(texto: str, tabla: dict = None, opciones: dict = None) -> dict:
    """Respuesta conversacional sin datos ni grafico."""
    return {
        "success": True,
        "tipo_respuesta": "conversacion",
        "respuesta": texto,
        "tabla_opciones": tabla or {"columnas": [], "filas": []},
        "opciones": opciones or None,
        "puede_generar_reporte": False,
        "sugerencia": None,
        "plantilla_disponible": None,
        "columnas": [], "filas": [], "total_filas": 0,
        "totales": {}, "tiene_grafico": False, "log_id": None,
        "mostrar": "texto", "mostrar_tabla": False,
        "grafico_solicitado": False,
    }


# ── Memoria del último resultado ofrecido ────────────────────────────────────
# El usuario puede responder «sí», «en tabla», «en gráfico» o «en barras» sobre
# LOS DATOS del mensaje anterior. Esos datos se guardan en pregunta_pendiente
# para que nunca se vuelvan a ejecutar consultas stale de una conversación vieja.
_PENDIENTE_RESULTADO_HANDLER = "resultado_ofrecido"
# El usuario pidió "un gráfico" antes de decir de qué tema/periodo.
_PENDIENTE_INTENCION_GRAFICO_HANDLER = "intencion_grafico"
# Preguntamos el periodo para contar clientes nuevos.
_PENDIENTE_CLIENTES_NUEVOS_HANDLER = "clientes_nuevos"
_AFIRMATIVAS_RESULTADO = frozenset({
    "sí", "si", "sip", "dale", "ok", "okay", "claro", "va", "vale",
    "por favor", "porfavor", "sí dale", "si dale", "dale ok",
})
_VER_RESULTADO_TABLA_RE = _re.compile(
    r"^\s*(?:en|sen|pon|muestra?me?|dame|quiero\s+ver|ver)\s+"
    r"(?:la\s+)?(?:tabla|listado|detalle|registro|filas?|datos?)\b.*$",
    _re.IGNORECASE,
)
_VER_RESULTADO_GRAFICO_RE = _re.compile(
    r"^\s*(?:en|sen|pon|muestra?me?|dame|quiero\s+ver|ver|agrega|agregar|a[ñn]ade)\s+"
    r"(?:la\s+)?(?:grafic[oa]|gr[aá]fic[oa]|barras?|lineas?|l[ií]neas?|lineal|puntos)\b.*$",
    _re.IGNORECASE,
)
_VER_RESULTADO_COMP_RE = _re.compile(
    r"^\s*(?:en\s+)?(?:comparad[oa]|comparar|compara|comparaci[oó]n|comparacion)\b.*$",
    _re.IGNORECASE,
)
# "el gráfico y la tabla", "gráfico con tabla", "las dos cosas",
# "primero el gráfico y luego la tabla"… Se resuelve sobre el resultado que ya
# está en pantalla; nunca abre un reporte ni una plantilla.
_MOSTRAR_AMBOS_RE = _re.compile(
    r"\b(?:las\s+dos\s+cosas|los\s+dos|todo\s+junto)\b", _re.IGNORECASE)
_GRAFICO_PALABRA_RE = _re.compile(r"\bgrafic[oa]s?\b|\bgr[aá]fic[oa]s?\b", _re.IGNORECASE)
_TABLA_PALABRA_RE = _re.compile(r"\btabla(?:s)?\b|\btabal\b", _re.IGNORECASE)
_ORDEN_AMBOS_RE = _re.compile(
    r"\b(?:primero|primeor|primer|antes|luego|despues|despu[eé]s)\b", _re.IGNORECASE)


def _detectar_mostrar_ambos(texto: str, tema_activo: dict | None = None) -> "dict | None":
    """Devuelve {'orden': 'grafico_tabla'|'tabla_grafico'} si pide gráfico + tabla.

    Solo se aplica a un resultado ya mostrado. Si pide «la tabla» cuando hay un
    gráfico en pantalla, también devuelve ambos (el gráfico se conserva).
    """
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if not t:
        return None
    t = _re.sub(r"\b(?:primeor|primeroo|primerito)\b", "primero", t)
    t = _re.sub(r"\b(?:tabal|tabl|tablaa)\b", "tabla", t)
    t = _re.sub(r"\b(?:lel|veo|vel)\b", "ver", t)
    tiene_grafico = bool(_GRAFICO_PALABRA_RE.search(t))
    tiene_tabla = bool(_TABLA_PALABRA_RE.search(t))
    if "grafico" in t and "barras" in t and not tiene_tabla:
        tiene_grafico = True

    if (_MOSTRAR_AMBOS_RE.search(t)
            or (tiene_grafico and tiene_tabla and (
                " y " in t or " con " in t or " mas " in t or "ambos" in t))):
        orden = "grafico_tabla"
        if _ORDEN_AMBOS_RE.search(t):
            _pg = _GRAFICO_PALABRA_RE.search(t)
            _pt = _TABLA_PALABRA_RE.search(t)
            if _pg and _pt:
                orden = ("grafico_tabla" if _pg.start() < _pt.start()
                         else "tabla_grafico")
        return {"orden": orden}

    # «muéstrame la tabla» sobre un gráfico ya visible → gráfico + tabla.
    if tiene_tabla and not tiene_grafico and (tema_activo or {}).get("grafico_activo"):
        if (_VER_RESULTADO_TABLA_RE.match(texto or "")
                or _SEGUIMIENTO_TABLA_RE.match(t)
                or t.startswith(("muestrame", "ver ", "quiero ver", "dame", "pon"))):
            return {"orden": "grafico_tabla"}
    return None
# Seguimientos sobre el último resultado: «me puedes mostrar en tabla»,
# «esos/eso/esos 5», «los nuevos», «sus datos», etc. Nunca cambian el periodo.
_SEGUIMIENTO_TABLA_RE = _re.compile(
    r"^\s*(?:me\s+)?(?:puedes?\s+)?(?:"
    r"(?:mu[eé]strame|muestrame)(?:lo|la|los|las)?"
    r"|mostrar|pasar|p[áa]same|pasame|dame|dar|pon|ver|quiero\s+ver)"
    r"\b.*\b(?:tabla|listado|detalle|registro|filas?|datos?)\b.*$",
    _re.IGNORECASE,
)
_SEGUIMIENTO_ESOS_RE = _re.compile(
    r"^\s*(?:esos?|eso|estos?|esta|los\s+nuevos?|las\s+nuevas?|"
    r"los\s+de\s+esos?|las\s+de\s+esas?)\b.*$",
    _re.IGNORECASE,
)
_SEGUIMIENTO_DATOS_RE = _re.compile(
    r"\b(?:datos?|informaci[oó]n|ficha|contacto|direcci[oó]n|tel[eé]fono)\b",
    _re.IGNORECASE,
)


def _armar_pendiente_resultado(respuesta: dict, ofrecido, sujeto: str = "",
                               categoria: str = "") -> dict | None:
    """Construye el pendiente con los datos ya calculados (nunca re-ejecuta SQL)."""
    if not isinstance(respuesta, dict):
        return None
    columnas_vis = [str(c) for c in (respuesta.get("columnas") or [])]
    filas_crudas_vis = respuesta.get("filas") or []
    columnas = [str(c) for c in (respuesta.get("columnas_completas")
                                 or columnas_vis)]
    filas_crudas = respuesta.get("filas_completas") or filas_crudas_vis
    filas = []
    for fila in filas_crudas:
        if isinstance(fila, (list, tuple)):
            filas.append([serialize_cell_value(v) for v in fila])
    filas_vis = []
    for fila in filas_crudas_vis:
        if isinstance(fila, (list, tuple)):
            filas_vis.append([serialize_cell_value(v) for v in fila])
    if not columnas or not filas:
        return None
    ofrecido_lista = [str(x) for x in (ofrecido or ["tabla"])]
    pendiente = {
        "handler": _PENDIENTE_RESULTADO_HANDLER,
        "ofrecido": ofrecido_lista,
        "sujeto": str(sujeto or "los datos"),
        "columnas": columnas,
        "filas": filas,
        "columnas_visibles": columnas_vis or columnas,
        "filas_visibles": filas_vis or filas,
        "total_filas": int(respuesta.get("total_filas") or len(filas)),
        "totales": {str(k): serialize_cell_value(v)
                    for k, v in (respuesta.get("totales") or {}).items()},
        "respuesta": str(respuesta.get("respuesta") or "")[:300],
        "categoria": str(categoria or respuesta.get("categoria") or ""),
        "log_id": respuesta.get("log_id") or None,
        "mostrar": respuesta.get("mostrar") or "texto",
        "sql": respuesta.get("sql") or "",
        "periodo": respuesta.get("periodo") or "",
        "periodo_etiqueta": respuesta.get("periodo_etiqueta") or "",
        "fecha_inicio": respuesta.get("fecha_inicio") or "",
        "fecha_fin": respuesta.get("fecha_fin") or "",
        "filtros": respuesta.get("filtros") or {},
        "idclientes": [serialize_cell_value(v)
                       for v in (respuesta.get("idclientes") or [])],
    }
    respuesta["pendiente_resultado"] = pendiente
    return pendiente


def _guardar_pendiente_resultado(context: dict, respuesta: dict, ofrecido,
                                 sujeto: str = "", categoria: str = "",
                                 nuevo_turno: dict | None = None,
                                 tema_activo: dict | None = None) -> dict | None:
    """Guarda el pendiente del resultado y deja constancia en la respuesta."""
    pendiente = _armar_pendiente_resultado(
        respuesta, ofrecido, sujeto=sujeto, categoria=categoria,
    )
    upsert_contexto(
        context["user_id"],
        nuevo_turno=nuevo_turno,
        tema_activo=tema_activo or {},
        pregunta_pendiente=(_json_global.dumps(pendiente, ensure_ascii=False)
                            if pendiente else None),
    )
    return pendiente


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


def _responder_pendiente_resultado(pendiente: dict, pregunta: str,
                                   context: dict, start_time: float,
                                   tema_activo: dict | None = None) -> dict | None:
    """Atiende afirmativas y seguimientos sobre el ÚLTIMO resultado.

    «en tabla», «esos», «sus datos» y similares reutilizan las mismas filas sin
    volver a preguntar el periodo. Solo un periodo explícito («en octubre»)
    ejecuta una consulta nueva sobre los mismos clientes.
    """
    if (not isinstance(pendiente, dict)
            or pendiente.get("handler") != _PENDIENTE_RESULTADO_HANDLER):
        return None
    columnas_full = pendiente.get("columnas") or []
    filas_full = pendiente.get("filas") or []
    if not columnas_full or not filas_full:
        return None
    columnas_vis = pendiente.get("columnas_visibles") or columnas_full
    filas_vis = pendiente.get("filas_visibles") or filas_full
    t = _qt(pregunta or "").lower().strip().rstrip(".!?")
    if not t:
        return None

    # «muéstrame en reporte sus datos» sobre clientes: vista previa SOLO lectura
    # de LOS MISMOS clientes y periodo, sin volver a preguntar nada.
    if (str(pendiente.get("categoria") or "") in ("clientes", "clientes_nuevos")
            and _SEGUIMIENTO_DATOS_RE.search(t)
            and any(k in t for k in ("reporte", "report", "informe", "documento"))):
        return _reporte_desde_pendiente_clientes(
            pendiente, pregunta, context, start_time, tema_activo)

    # Gráfico + tabla sobre el resultado que ya está en pantalla. No ejecuta
    # SQL nueva y, sobre todo, no abre la tarjeta de reporte.
    _ambos = _detectar_mostrar_ambos(pregunta, tema_activo)
    if _ambos and any(k in t for k in ("cuanto", "compraron", "monto", "gastaron")):
        _ambos = None  # «esos cuánto compraron…» pide datos nuevos, no solo ver

    # "esos cuánto compraron en octubre" SÍ cambia el periodo, pero conserva
    # a los clientes del último resultado.
    _pide_cuanto = any(k in t for k in (
        "cuanto", "compraron", "compro", "monto", "total", "gastaron",
    ))
    _per_nuevo = _periodo_en_respuesta_vago(pregunta) if _pide_cuanto else None
    if _per_nuevo:
        _rango_per = _rango_desde_etiqueta(_per_nuevo)
        _ids = []
        for _v in (pendiente.get("idclientes") or []):
            try:
                _ids.append(int(_v))
            except (TypeError, ValueError):
                continue
        if not _ids:
            _idx_id = [str(c).lower() for c in columnas_full].index("idcliente") \
                if "idcliente" in [str(c).lower() for c in columnas_full] else -1
            if _idx_id >= 0:
                for _f in filas_full:
                    try:
                        _ids.append(int(_f[_idx_id]))
                    except (TypeError, ValueError, IndexError):
                        continue
        if _rango_per and _ids:
            _ini_per, _fin_per, _etq_per = _rango_per
            _ids_csv = ",".join(str(int(v)) for v in dict.fromkeys(_ids))
            _join_suc = (
                " AND f.idsucursal = " + str(int(context["sucursal_id"]))
                if not context.get("is_admin") and context.get("sucursal_id") else ""
            )
            # LEFT JOIN para incluir a los clientes del resultado anterior que
            # no compraron en el nuevo periodo (total 0, sin inventar datos).
            _sql_per = "\n".join([
                "SELECT COALESCE(c.nombre,'') AS nombre,",
                "  COALESCE(c.apellidos,'') AS apellidos,",
                "  COUNT(f.idfactura) AS comprobantes,",
                "  ROUND(COALESCE(SUM(f.total),0),2) AS total_comprado,",
                "  c.idcliente AS idcliente",
                "FROM clientes c",
                "LEFT JOIN factura f ON f.idcliente = c.idcliente",
                "  AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')",
                f"  AND f.fecha BETWEEN '{_ini_per.isoformat()}' "
                f"AND '{_fin_per.isoformat()}'" + _join_suc,
                f"WHERE c.idcliente IN ({_ids_csv})",
                ("  AND (f.idsucursal = " + str(int(context["sucursal_id"]))
                 + " OR f.idfactura IS NULL)"
                 if not context.get("is_admin") and context.get("sucursal_id") else ""),
                "GROUP BY c.idcliente, c.nombre, c.apellidos",
                "ORDER BY total_comprado DESC, c.idcliente LIMIT 500",
            ])
            try:
                _cols_per, _filas_per = _revalidar_y_ejecutar(
                    _sql_per, context, 500, pregunta)
            except Exception as _e_per:
                logger.warning("seguimiento con otro periodo falló: %s", _e_per)
                return None
            _total_per = sum(float(f[3] or 0) for f in _filas_per)
            _compr_per = sum(int(f[2] or 0) for f in _filas_per)
            _rango_txt = (f"del {_ini_per.day:02d}/{_ini_per.month:02d} "
                          f"al {_fin_per.day:02d}/{_fin_per.month:02d} ({_etq_per})")
            if _filas_per:
                _txt_per = (
                    f"De esos {len(_ids)} clientes, {_rango_txt} compraron "
                    f"S/ {_total_per:,.2f} en {_compr_per} comprobantes. "
                    "¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?"
                )
            else:
                _txt_per = (
                    f"En {_rango_txt} esos clientes no tienen compras registradas "
                    "en tu sucursal. ¿Quieres probar con otro periodo?"
                )
            _resp_per = {
                "success": True, "tipo_respuesta": "consulta",
                "respuesta": _txt_per, "mostrar": "texto",
                "mostrar_tabla": False, "ofrecer_reporte": False,
                "sugerencia": None, "puede_generar_reporte": False,
                "plantilla_disponible": None,
                "columnas": _cols_per[:4],
                "filas": [list(f[:4]) for f in _filas_per],
                "columnas_completas": _cols_per,
                "filas_completas": [list(f) for f in _filas_per],
                "total_filas": len(_filas_per), "totales": {},
                "tiene_grafico": False, "grafico_tipo": "ninguno",
                "grafico_solicitado": False, "opciones": None,
                "log_id": None,
                "tiempo_ms": round((time.time() - start_time) * 1000, 2),
                "sucursal": context.get("sucursal_nombre") or "",
                "max_rows_alcanzado": False, "columnas_opcionales": [],
                "preguntas_relacionadas": [],
                "sql": _sql_per, "categoria": "clientes",
                "periodo": _etq_per, "periodo_etiqueta": _etq_per,
                "fecha_inicio": _ini_per.isoformat(),
                "fecha_fin": _fin_per.isoformat(),
                "filtros": pendiente.get("filtros") or {},
                "idclientes": _ids,
            }
            _pend_per = _armar_pendiente_resultado(
                _resp_per, ["tabla", "grafico", "comparacion"],
                sujeto="los clientes seleccionados", categoria="clientes")
            _ta_per = {k: v for k, v in (tema_activo or {}).items()
                       if k != "reporte_conv"}
            _ta_per.update({
                "categoria": "clientes", "sql": _sql_per,
                "periodo": _etq_per, "periodo_etiqueta": _etq_per,
                "fecha_inicio": _ini_per.isoformat(),
                "fecha_fin": _fin_per.isoformat(),
            })
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300],
                             "resumen": _txt_per[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_per,
                pregunta_pendiente=(_json_global.dumps(_pend_per, ensure_ascii=False)
                                    if _pend_per else None),
            )
            return _resp_per

    es_datos = bool(
        _SEGUIMIENTO_DATOS_RE.search(t)
        and (
            any(k in t for k in (
                "esos", "eso", "sus", "su ", "nuevos", "clientes", "datos",
                "informacion", "empresa", "detallada", "completos",
            ))
            or t.startswith(("me pasas", "me puede pasar", "puedes pasar",
                             "pasame", "pasa ", "dame", "muestrame", "muéstrame"))
        )
    )
    objetivo = None
    grafico_tipo = "ninguno"
    _g_etiqueta = None
    _g_valor = None
    _grafico_listo = False
    _orden_ambos = (_ambos or {}).get("orden") or "grafico_tabla"
    _cols_serie = None
    _filas_serie = None
    if _ambos:
        objetivo = "ambos"
    elif t in _AFIRMATIVAS_RESULTADO:
        ofrecido = pendiente.get("ofrecido") or ["tabla"]
        objetivo = str(ofrecido[0]) if ofrecido else "tabla"
    elif es_datos and str(pendiente.get("categoria") or "") in (
            "clientes", "clientes_nuevos"):
        objetivo = "datos"
    elif (_VER_RESULTADO_TABLA_RE.match(t)
          or _MOSTRAR_ESOS_RE.match(pregunta or "")
          or _SEGUIMIENTO_TABLA_RE.match(t)
          or _SEGUIMIENTO_ESOS_RE.match(t)):
        objetivo = "tabla"
    elif _tipo_cambio_grafico(pregunta):
        objetivo = "grafico"
        # Si son nombres, _preparar_serie_grafico lo convierte en barras_h.
        grafico_tipo = ("lineas" if _tipo_cambio_grafico(pregunta) == "lineas"
                        else "barras_h")
    elif _VER_RESULTADO_GRAFICO_RE.match(t) or _pide_agregar_grafico(pregunta):
        objetivo = "grafico"
        _tipo_texto = _detectar_tipo_grafico(pregunta)
        if _tipo_texto == "lineas":
            grafico_tipo = "lineas"
        elif _tipo_texto == "barras" or any(
                k in str(c).lower() for c in columnas_vis
                for k in ("cliente", "proveedor", "producto", "articulo")):
            grafico_tipo = "barras_h"
        else:
            grafico_tipo = "barras"
    elif _VER_RESULTADO_COMP_RE.match(t):
        objetivo = "comparacion"

    if objetivo is None:
        return None

    sujeto = pendiente.get("sujeto") or "los datos"
    n = int(pendiente.get("total_filas") or len(filas_full))
    cols_out = list(columnas_vis)
    filas_out = [list(f) for f in filas_vis]
    if objetivo == "datos":
        if str(pendiente.get("categoria") or "") == "clientes":
            # Mismos clientes y mismo periodo, con la tabla detallada completa.
            _ids_det, _rucs_det = _ids_y_rucs_desde_pendiente(pendiente)
            if _re.search(r"\b(?:dos|2)\s+(?:empresas?|clientes?)\b", t):
                # «los datos de las dos empresas»: los dos primeros del ranking
                # que ya estaba en pantalla, no una consulta nueva.
                _ids_det, _rucs_det = _ids_det[:2], _rucs_det[:2]
            _ini_det, _fin_det, _etq_det = _periodo_del_pendiente(
                pendiente, tema_activo, pregunta)
            cols_out, filas_out, _sql_det = _tabla_detallada_clientes(
                context, _ids_det, _rucs_det, _ini_det, _fin_det)
            if not filas_out:
                return None
            texto = (_resumen_detallado_clientes(filas_out, _etq_det)
                     + "\n¿Los quieres en gráfico o comparados con el periodo anterior?")
        else:
            _full_low = [str(c).lower() for c in columnas_full]
            _buscadas = ("ruc_dni", "cliente", "direccion", "telefono",
                         "fecha_primera_compra", "monto_primera_compra")
            _idxs = [_full_low.index(c) if c in _full_low else -1 for c in _buscadas]
            cols_out = list(_buscadas)
            filas_out = [[fila[i] if 0 <= i < len(fila) else ""
                          for i in _idxs] for fila in filas_full]
            texto = (
                f"Estos son los datos de los {n} cliente"
                f"{'s' if n != 1 else ''} nuevos. "
                "¿Los quieres también en gráfico o comparados con el periodo anterior?"
            )
        mostrar = "tabla"
    elif objetivo == "ambos":
        _tipo_ambos = ("lineas" if _detectar_tipo_grafico(pregunta) == "lineas"
                       else "barras_h" if _detectar_tipo_grafico(pregunta) == "barras"
                       else "")
        _serie = _preparar_serie_grafico(
            columnas_vis, filas_vis, _tipo_ambos, pendiente.get("categoria"))
        if _serie is None:
            texto = ("Puedo mostrarte la tabla, pero estas filas no tienen "
                     "una serie numérica para dibujar el gráfico. "
                     "¿Quieres la tabla sola?")
            objetivo = "tabla"
            mostrar = "tabla"
        else:
            _cols_serie, _filas_serie, grafico_tipo, _g_etiqueta, _g_valor, _aviso = _serie
            _grafico_listo = True
            mostrar = "tabla_grafico"
            texto = (f"Aquí tienes el gráfico y la tabla de {sujeto}. {_aviso}"
                     "¿Los quieres comparados con el mes anterior?")
    elif objetivo == "grafico":
        _serie = _preparar_serie_grafico(
            columnas_vis, filas_vis, grafico_tipo, pendiente.get("categoria"))
        if _serie is None:
            texto = ("Esta lista no tiene montos ni cantidades para graficar. "
                     "Dime qué columna quieres comparar o pide el total por "
                     "cliente. ¿Lo dejamos en tabla?")
            mostrar = "texto"
            grafico_tipo = "ninguno"
        else:
            cols_out, filas_out, grafico_tipo, _g_etiqueta, _g_valor, _aviso = _serie
            _grafico_listo = True
            texto = (f"Aquí tienes el gráfico de {sujeto}. {_aviso}"
                     "¿Lo quieres en tabla o comparado con el mes anterior?")
            mostrar = "grafico"
    elif objetivo == "comparacion":
        texto = (f"Aquí tienes la comparación de {sujeto}. "
                 "¿Lo quieres en tabla o en gráfico?")
        mostrar = "tabla_grafico"
    else:
        texto = (f"Aquí tienes la tabla de {sujeto} "
                 f"({n} fila{'s' if n != 1 else ''}). "
                 "¿Lo quieres en gráfico o comparado con el mes anterior?")
        mostrar = "tabla"

    respuesta = {
        "success": True,
        "tipo_respuesta": "consulta",
        "respuesta": texto,
        "mostrar": mostrar,
        "mostrar_tabla": objetivo in ("tabla", "datos", "ambos", "comparacion"),
        "orden_mostrar": _orden_ambos if objetivo == "ambos" else None,
        "grafico_columnas": _cols_serie or [],
        "grafico_filas": _filas_serie or [],
        "ofrecer_reporte": False,
        "sugerencia": None,
        "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": cols_out,
        "filas": filas_out,
        "total_filas": n,
        "totales": pendiente.get("totales") or {},
        "tiene_grafico": _grafico_listo,
        "grafico_tipo": grafico_tipo,
        "grafico_etiqueta": _g_etiqueta,
        "grafico_valor": _g_valor,
        "grafico_solicitado": objetivo in ("grafico", "comparacion", "ambos"),
        "opciones": None,
        "log_id": pendiente.get("log_id"),
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False,
        "columnas_opcionales": [],
        "preguntas_relacionadas": [],
    }
    # Conserva el pendiente original (con las columnas ocultas y el periodo).
    _pend_para_guardar = dict(respuesta)
    _pend_para_guardar["columnas"] = columnas_full
    _pend_para_guardar["filas"] = filas_full
    _pend_para_guardar["columnas_completas"] = columnas_full
    _pend_para_guardar["filas_completas"] = filas_full
    _pend_para_guardar["sql"] = pendiente.get("sql") or ""
    _pend_para_guardar["periodo"] = pendiente.get("periodo") or ""
    _pend_para_guardar["periodo_etiqueta"] = pendiente.get("periodo_etiqueta") or ""
    _pend_para_guardar["fecha_inicio"] = pendiente.get("fecha_inicio") or ""
    _pend_para_guardar["fecha_fin"] = pendiente.get("fecha_fin") or ""
    _pend_para_guardar["filtros"] = pendiente.get("filtros") or {}
    _pend_para_guardar["idclientes"] = pendiente.get("idclientes") or []
    if (objetivo == "datos"
            and str(pendiente.get("categoria") or "") == "clientes"):
        # Tras «los datos de las dos empresas», el siguiente seguimiento debe
        # seguir sobre esas dos filas, no volver al ranking completo.
        _pend_para_guardar["columnas"] = cols_out
        _pend_para_guardar["filas"] = filas_out
        _pend_para_guardar["columnas_completas"] = cols_out
        _pend_para_guardar["filas_completas"] = filas_out
        _pend_para_guardar["idclientes"] = []
    _pend_actualizado = _armar_pendiente_resultado(
        _pend_para_guardar, pendiente.get("ofrecido") or ["tabla"],
        sujeto=sujeto, categoria=pendiente.get("categoria") or "",
    )
    if _grafico_listo or (objetivo == "datos"
                          and str(pendiente.get("categoria") or "") == "clientes"):
        _ta_mostrar = {k: v for k, v in (tema_activo or {}).items()
                       if k != "reporte_conv"}
        _ta_mostrar.update({
            "grafico_activo": True,
            "grafico_tipo": grafico_tipo,
            "orden_mostrar": _orden_ambos if mostrar == "tabla_grafico" else None,
        })
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": texto[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_mostrar,
            pregunta_pendiente=(_json_global.dumps(_pend_actualizado, ensure_ascii=False)
                                if _pend_actualizado else None),
        )
    return respuesta


def _es_pregunta_completa_vaga(texto: str, grupo: str = "") -> bool:
    """Distinguir una pregunta nueva de una respuesta corta al menú vago."""
    t = _qt(texto or "").lower().strip()
    if not t:
        return False
    if any(k in t for k in ("hazme un reporte", "quiero un reporte",
                            "genera un reporte", "crear un reporte")):
        return True
    if any(k in t for k in ("muéstrame", "muestrame", "dame", "quiero ver",
                            "detalle de", "listado de", "lista de", "cuanto",
                            "cómo", "como nos fue", "comparame")):
        return True
    if "credito" in t and any(k in t for k in (
            "pendiente", "por cobrar", "deuda", "deudas")):
        return True
    return False


# Un mensaje que empieza una tarea nueva debe descartar la pregunta pendiente.
# Las respuestas cortas (número, periodo, opción del menú, sí/no, «en tabla»)
# pertenecen a lo que el asistente acaba de preguntar y NO reinician nada.
_REINICIO_CONVERSACION_RE = _re.compile(
    r"\b(?:nueva|nuevo)\s+(?:consulta|pregunta|tarea)\b"
    r"|\b(?:empecemos|empezamos|comencemos)\s+(?:de\s+nuevo|otra\s+vez)\b"
    r"|\botra\s+cosa\b"
    r"|\b(?:olvida|ignora)\s+(?:eso|lo\s+anterior|lo\s+que\s+dije)\b",
    _re.IGNORECASE,
)
_ACCION_PEDIDO_NUEVO = (
    "quiero", "hazme", "hacer", "genera", "generar", "crea", "crear",
    "necesito", "dame", "muestrame", "muestra", "ver", "cuanto", "cual",
    "cuales", "quien", "quienes", "listado", "lista", "detalle", "compara",
    "comparar", "resumen", "total",
)
# «y esos cuánto compraron en octubre» sigue siendo un seguimiento, aunque
# traiga un periodo nuevo: conserva a los clientes del último resultado.
_SEGUIMIENTO_ESOS_CON_Y_RE = _re.compile(
    r"^\s*(?:y\s+|ahora\s+)?(?:esos?|estos?|los\s+nuevos?|las\s+nuevas?)\b.*$",
    _re.IGNORECASE,
)


def _es_respuesta_corta_pendiente(texto: str) -> bool:
    """Reconoce respuestas que encajan con una pregunta del asistente."""
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ").lstrip("¿¡ ")
    if not t:
        return True
    if t in _AFIRMATIVAS_RESULTADO or t in _AFIRMATIVAS_VISTAPREVIA:
        return True
    if t in ("no", "nop", "nope", "no gracias"):
        return True
    if _numero_opcion(texto, 7) is not None or _periodo_desde_opcion(texto):
        return True
    if any(p.match(texto) for p in (
            _VER_RESULTADO_TABLA_RE, _VER_RESULTADO_GRAFICO_RE,
            _VER_RESULTADO_COMP_RE, _SEGUIMIENTO_TABLA_RE,
            _SEGUIMIENTO_ESOS_RE, _SEGUIMIENTO_ESOS_CON_Y_RE,
            _SEGUIMIENTO_DATOS_RE)):
        return True
    if _pide_agregar_grafico(texto):
        return True
    if _detectar_tipo_grafico(texto):
        return True
    # «3», «de clientes», «los nuevos», «en barras», etc.
    if len(t.split()) <= 5 and _detectar_tema_vago(texto):
        return True
    _tema = any(p in t for palabras in _GRAFICO_PALABRAS.values()
                for p in palabras)
    # Un periodo suelto («este mes», «octubre») responde al menú; un periodo
    # acompañado de un tema («ventas de octubre») es una pregunta nueva.
    if _periodo_en_respuesta_vago(texto) and not _tema:
        return True
    return False


def _es_pedido_nuevo_para_pendiente(texto: str) -> bool:
    """True si el mensaje inicia una tarea nueva y debe limpiar lo pendiente.

    No confundir con una respuesta al menú: solo se cuenta como pedido nuevo
    una frase de inicio explícita, un pedido de gráfico/reporte sin tema previo
    o una pregunta completa con tema y acción («ventas de octubre»,
    «cuántos clientes tengo»).
    """
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s]+|[¿?¡!.\s]+$", "", t)
    if not t:
        return False
    if _REINICIO_CONVERSACION_RE.search(t):
        return True
    if _es_solo_intencion_grafico(texto):
        return True
    if any(k in t for k in ("gener", "haz", "hacer", "crea", "quiero",
                            "necesit", "dame")) and any(
            k in t for k in _REPORTE_KEYWORDS):
        return True
    if _es_respuesta_corta_pendiente(texto):
        return False
    if len(t.split()) < 3:
        return False
    if not any(p in t for palabras in _GRAFICO_PALABRAS.values()
               for p in palabras):
        return False
    return bool(_detectar_periodo_simple(texto)
                or any(k in t for k in _ACCION_PEDIDO_NUEVO))


def _es_credito_pendente(texto: str) -> bool:
    """Ventas al crédito con saldo por cobrar (no confundir con clientes)."""
    t = _qt(texto or "").lower()
    if "cliente" in t or "proveedor" in t:
        return False
    if any(k in t for k in ("ventas al credito", "facturas al credito",
                            "comprobantes al credito")):
        return True
    if any(k in t for k in ("quien nos debe", "quienes nos deben", "nos debe",
                            "nos deb", "deudas", "deben", "deuda pendiente")):
        return True
    return "credito" in t and any(k in t for k in (
        "pendiente", "por cobrar", "deuda", "deudas"))


def _respuesta_credito_pendiente_vago(context: dict, max_rows: int,
                                      start_time: float) -> dict:
    """Ventas CRE emitidas y no cobradas, con saldo o total como pendiente."""
    _filtro_cr = (
        "WHERE f.clasepago = 'CRE' AND f.estado = 'EMI' "
        "AND f.documen IN ('FAC', 'BOL') "
        "AND COALESCE(f.saldo, f.total) > 0 "
        "AND DATE(f.fecha) <= CURDATE()"
    )
    if not context.get("is_admin") and context.get("sucursal_id"):
        _filtro_cr += f" AND f.idsucursal = {int(context['sucursal_id'])}"
    _sql_count = (
        "SELECT COUNT(*), COALESCE(SUM(COALESCE(f.saldo, f.total)), 0) "
        f"FROM factura f {_filtro_cr}"
    )
    _sql = "\n".join([
        "SELECT TRIM(CONCAT(c.nombre, ' ', COALESCE(c.apellidos, ''))) AS cliente,",
        "       DATE_FORMAT(f.fecha, '%d/%m/%Y') AS fecha,",
        "       ROUND(f.total, 2) AS total,",
        "       ROUND(COALESCE(f.saldo, f.total), 2) AS pendiente",
        "FROM factura f",
        "LEFT JOIN clientes c ON c.idcliente = f.idcliente",
        _filtro_cr,
        "ORDER BY f.fecha ASC, f.idfactura ASC",
        f"LIMIT {int(max_rows)}",
    ])
    try:
        with connection.cursor() as _cur_cr:
            _cur_cr.execute(_sql_count)
            _agg_cr = _cur_cr.fetchone() or (0, 0)
            _n_cr = int(_agg_cr[0] or 0)
            _suma_cr = float(_agg_cr[1] or 0)
            _cols_cr = []
            _filas_cr = []
            if _n_cr:
                _cur_cr.execute(_sql)
                _cols_cr = [d[0] for d in _cur_cr.description]
                _filas_cr = [list(r) for r in _cur_cr.fetchall()]
    except Exception as _e_cr:
        logger.error("crédito pendiente vago: falló la consulta: %s", _e_cr)
        return _resp_vaga("No pude obtener los comprobantes al crédito en este momento. ¿Lo intentamos de nuevo?")
    if not _n_cr or not _filas_cr:
        return _resp_vaga(
            "No hay ventas al crédito por cobrar en tu sucursal. ¿Quieres filtrar por fecha?"
        )
    _mas_cr = _filas_cr[0]
    _cliente_cr = str(_mas_cr[0] or "").strip() or "un cliente sin nombre"
    _fecha_cr = str(_mas_cr[1] or "")[:5]
    _venta_cr = "venta" if _n_cr == 1 else "ventas"
    _txt_cr = (
        f"Hay {_n_cr} {_venta_cr} al crédito por cobrar por "
        f"S/ {_suma_cr:,.2f}. La más antigua es del {_fecha_cr} de {_cliente_cr}. "
        f"¿{'La' if _n_cr == 1 else 'Las'} quieres ver en tabla?"
    )
    _log_cr = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta="ventas al credito pendientes de cobro",
        sql_generado=_sql_count + "\n" + _sql, estado="OK", categoria="ventas",
        filas_devueltas=_n_cr,
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    if _log_cr and _log_cr > 0:
        crear_conversacion(context["user_id"], _log_cr)
    return {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt_cr,
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": _cols_cr, "filas": _filas_cr[:max_rows],
        "total_filas": _n_cr, "totales": {}, "tiene_grafico": False,
        "log_id": _log_cr,
    }


def _es_cobranza(texto: str) -> bool:
    """Cobros/cobranzas de clientes (no confundir con deuda al crédito)."""
    t = _qt(texto or "").lower()
    if any(k in t for k in ("credito", "crédito")) and any(
            k in t for k in ("pendiente", "por cobrar", "deuda", "deben")):
        return False
    return any(k in t for k in (
        "cuanto cobramos", "cobranzas", "cobranza", "cobramos", "cobro",
        "cobrado", "pagos de clientes",
    ))


def _respuesta_cobranza_vago(context: dict, max_rows: int, start_time: float,
                             periodo: str = "", pregunta: str = "") -> dict:
    """Cobros reales de ingreso + detcajaing, con sucursal y tope de hoy."""
    from datetime import date as _d_cob
    hoy = _d_cob.today()
    _per = _detectar_periodo_simple(periodo) if periodo else None
    if _per:
        _ini, _fin, _etq = _per[0], _per[1], _per[2]
    else:
        _ini, _fin = hoy.replace(day=1), hoy
        _etq = f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
    _fin = min(_fin, hoy)
    _hasta = ""
    if _fin == hoy and _ini.month == hoy.month and _ini.year == hoy.year:
        _hasta = f" (hasta {hoy.day:02d}/{hoy.month:02d})"
    _suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        _suc = f" AND i.idsucursal = {int(context['sucursal_id'])}"
    _sql = "\n".join([
        "SELECT DATE_FORMAT(i.fecha, '%d/%m/%Y') AS fecha,",
        "       TRIM(CONCAT(COALESCE(c.nombre,''), ' ', COALESCE(c.apellidos,''))) AS cliente,",
        "       ROUND(i.total, 2) AS total_cobrado,",
        "       GROUP_CONCAT(DISTINCT CONCAT(f.serie, '-', f.numero)",
        "                    ORDER BY f.fecha SEPARATOR ', ') AS facturas_cobradas,",
        "       COUNT(DISTINCT d.idfactura) AS comprobantes",
        "FROM ingreso i",
        "JOIN detcajaing d ON d.idingreso = i.idingreso",
        "LEFT JOIN factura f ON f.idfactura = d.idfactura",
        "LEFT JOIN clientes c ON c.idcliente = i.idcliente",
        # Los comprobantes de caja pueden tener habilitado=0 en la BD real;
        # el filtro válido es estado EMI, más sucursal y fecha hasta hoy.
        "WHERE i.estado = 'EMI'",
        f"  AND i.fecha BETWEEN '{_ini.isoformat()}' AND '{_fin.isoformat()}'",
        "  AND DATE(i.fecha) <= CURDATE()" + _suc,
        "GROUP BY i.idingreso, i.fecha, i.total, c.nombre, c.apellidos",
        "ORDER BY i.fecha DESC, i.idingreso DESC",
        f"LIMIT {int(max_rows)}",
    ])
    try:
        with connection.cursor() as _cur_cob:
            _cur_cob.execute(_sql)
            _cols_cob = [d[0] for d in _cur_cob.description]
            _filas_cob = [list(r) for r in _cur_cob.fetchall()]
    except Exception as _e_cob:
        logger.error("cobranza vago: falló la consulta: %s", _e_cob)
        return _resp_vaga("No pude obtener las cobranzas en este momento. ¿Lo intentamos de nuevo?")
    if not _filas_cob:
        return _resp_vaga(
            f"No hay cobranzas registradas en {_etq.lower()}{_hasta} en tu sucursal. "
            "¿Quieres consultar otro periodo?"
        )
    _total_cob = sum(float(f[2] or 0) for f in _filas_cob)
    _n_clientes_cob = len({str(f[1] or "").strip()
                           for f in _filas_cob if str(f[1] or "").strip()})
    _n_cob = len(_filas_cob)
    _txt_cob = (
        f"Cobramos S/ {_total_cob:,.2f} en {_etq.lower()}{_hasta}, en {_n_cob} "
        f"cobranza{'s' if _n_cob != 1 else ''} de {_n_clientes_cob} "
        f"cliente{'s' if _n_clientes_cob != 1 else ''}. ¿Lo quieres en tabla?"
    )
    _log_cob = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta or "cuanto cobramos este mes",
        sql_generado=_sql, estado="OK", categoria="cobranzas",
        filas_devueltas=_n_cob,
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    if _log_cob and _log_cob > 0:
        crear_conversacion(context["user_id"], _log_cob)
    return {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt_cob,
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": _cols_cob, "filas": _filas_cob,
        "total_filas": _n_cob, "totales": {}, "tiene_grafico": False,
        "log_id": _log_cob,
    }


def _armar_comparacion_reporte(tema: dict, context: dict) -> dict:
    """Devuelve título, resumen, tabla y serie para el reporte de comparación.

    Compara siempre los mismos días de ambos meses (hoy inclusive). Los datos
    salen de ``factura`` con el filtro de sucursal de los usuarios no admin.
    """
    from datetime import date as _d_cmp
    hoy = _d_cmp.today()

    def _fecha(valor):
        try:
            return _d_cmp.fromisoformat(str(valor)[:10])
        except (TypeError, ValueError):
            return None

    fi_a = _fecha(tema.get("fecha_inicio"))
    ff_a = _fecha(tema.get("fecha_fin"))
    fi_b = _fecha(tema.get("inicio_b"))
    ff_b = _fecha(tema.get("fin_b"))
    if not (fi_a and ff_a and fi_b and ff_b):
        raise ValueError("Faltan fechas para la comparación")
    ff_a = min(ff_a, hoy)
    ff_b = min(ff_b, hoy)
    if fi_a > ff_a or fi_b > ff_b:
        raise ValueError("Rango de comparación inválido")

    # Solo comparar meses completos hasta el mismo día del mes en curso.
    dia_tope = min(ff_a.day, ff_b.day)
    if fi_a.month == hoy.month and fi_a.year == hoy.year:
        dia_tope = min(dia_tope, hoy.day)
    if fi_b.month == hoy.month and fi_b.year == hoy.year:
        dia_tope = min(dia_tope, hoy.day)
    if dia_tope < 1:
        raise ValueError("No hay días comparables")

    def _totales_por_dia(fi, ff):
        sql = "\n".join([
            "SELECT DAY(f.fecha) AS dia, SUM(f.total) AS total_vendido",
            "FROM factura f",
            "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
            "  AND f.fecha BETWEEN %s AND %s",
        ])
        params = [str(fi), str(ff)]
        if not context.get("is_admin") and context.get("sucursal_id"):
            sql += "\n  AND f.idsucursal = %s"
            params.append(context["sucursal_id"])
        sql += "\nGROUP BY DAY(f.fecha) ORDER BY dia"
        with connection.cursor() as cur:
            cur.execute(sql, params)
            filas = cur.fetchall()
        return {int(f[0]): round(float(f[1] or 0), 2) for f in filas if f[0]}

    map_a = _totales_por_dia(fi_a, ff_a)
    map_b = _totales_por_dia(fi_b, ff_b)
    labels = [str(d) for d in range(1, dia_tope + 1)]
    actual   = [round(map_a.get(d, 0.0), 2) for d in range(1, dia_tope + 1)]
    anterior = [round(map_b.get(d, 0.0), 2) for d in range(1, dia_tope + 1)]
    total_a = round(sum(actual), 2)
    total_b = round(sum(anterior), 2)

    nombre_a = _MESES_NOMBRE[fi_a.month - 1].capitalize()
    nombre_b = _MESES_NOMBRE[fi_b.month - 1].capitalize()
    meses_a  = nombre_a.lower()
    meses_b  = nombre_b.lower()
    corte_a = f"{ff_a.day:02d}/{ff_a.month:02d}"
    corte_b = f"{ff_b.day:02d}/{ff_b.month:02d}"
    sucursal = context.get("sucursal_nombre") or "Todas las sucursales"
    # Texto cronológico: primero el mes anterior y luego el mes consultado.
    titulo = (f"Comparación de ventas: {meses_b} (al {corte_b}) vs "
              f"{meses_a} (al {corte_a}) – {sucursal}")
    diff = round(total_a - total_b, 2)
    pct = round(abs(diff) / total_b * 100, 1) if total_b > 0 else 0.0
    resumen = (f"Comparando del 1 al {dia_tope} de cada mes: "
               f"{meses_b} S/ {total_b:,.2f} y {meses_a} S/ {total_a:,.2f}; "
               f"diferencia de S/ {abs(diff):,.2f} ({pct:.1f} %).")
    _fmt = lambda n: f"S/ {n:,.2f}"

    def _variacion(va, vb):
        if va == 0 and vb == 0:
            return "—", "—"
        d = round(va - vb, 2)
        f = "▲ " if d >= 0 else "▼ "
        if vb == 0:
            return f + _fmt(abs(d)), "nuevo"
        p = round(abs(d) / vb * 100, 1)
        return f + _fmt(abs(d)), f + f"{p:.1f} %"

    columnas = [f"Día", f"{nombre_a} {fi_a.year}", f"{nombre_b} {fi_b.year}",
                "Variación S/", "Variación %"]
    filas = []
    for i, dia in enumerate(labels):
        va, vb = actual[i], anterior[i]
        ds, ps = _variacion(va, vb)
        filas.append([dia, _fmt(va), _fmt(vb), ds, ps])
    d_total, p_total = _variacion(total_a, total_b)
    filas.append(["TOTAL", _fmt(total_a), _fmt(total_b), d_total, p_total])
    comparacion = {
        "labels": labels,
        "labels_display": labels,
        "actual": actual,
        "anterior": anterior,
        "fechas_actual": labels,
        "fechas_anterior": labels,
        "label_a": f"{nombre_a} {fi_a.year}",
        "label_b": f"{nombre_b} {fi_b.year}",
        "total_actual": total_a,
        "total_anterior": total_b,
        "tabla_variacion": {"columnas": columnas, "filas": filas},
    }
    return {
        "titulo": titulo,
        "resumen": resumen,
        "columnas": columnas,
        "filas": filas,
        "comparacion": comparacion,
        "inicio": str(fi_a),
        "fin": str(ff_a),
    }


def _respuesta_top_productos_vago(context: dict, max_rows: int,
                                  start_time: float, periodo: str = "") -> dict:
    """Top de productos vendidos con SQL fijo y filtro de sucursal."""
    _hoy = date.today()
    _per = _detectar_periodo_simple(
        f"productos mas vendidos {periodo or 'este mes'}")
    if _per:
        _ini, _fin, _etq = _per[0], _per[1], _per[2]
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
        f"LIMIT {min(int(max_rows), 10)}",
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
    _nombres = []
    for _f in _filas_tp[:3]:
        try:
            _cant = int(round(float(_f[1] or 0)))
        except (TypeError, ValueError):
            _cant = 0
        _nombres.append(f"{_f[0]} ({_cant})")
    _txt_tp = (
        f"Los productos más vendidos en {_etq.lower()}{_hasta} son: "
        + ", ".join(_nombres)
        + f". Hay {len(_filas_tp)} productos con ventas. "
        "¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?"
    )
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
    return {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt_tp,
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": ["producto", "cantidad_vendida", "monto_total"],
        "filas": _filas_tp[:max_rows], "total_filas": len(_filas_tp),
        "totales": {}, "tiene_grafico": False, "log_id": _log_tp,
    }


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
    return _txt + ". ¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?"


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


def _respuesta_top_clientes_vago(context: dict, max_rows: int, start_time: float,
                                 periodo: str = "", con_grafico: bool = False,
                                 tipo_grafico: str = "barras",
                                 por_cantidad: bool = False) -> dict:
    """Top de clientes por MONTO o por NÚMERO de compras.

    con_grafico=True entrega YA el gráfico (el usuario lo pidió en un turno
    anterior). Sin periodo, nunca se suma todo el historial en silencio: se
    dice explícitamente desde qué fecha se está contando.
    """
    _hoy = date.today()
    # La etiqueta del pendiente puede ser "Desde el 01/07/2026 hasta hoy";
    # no debe reinterpretarse como "hoy".
    _per = _detectar_periodo_simple(_qt(periodo or "").lower()) if periodo else None
    if periodo and ("01/07/2026" in periodo or "historial" in periodo.lower()):
        _per = (_HISTORIAL_DESDE, _hoy, "Desde el 01/07/2026 hasta hoy", "historial")
    _es_historial = bool(_per and _per[3] == "historial")
    if _per:
        _ini, _fin = _per[0], _per[1]
        _etq = (f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
                if _per[2] == "este mes" else _per[2])
    else:
        _ini, _fin = _HISTORIAL_DESDE, _hoy
        _etq = "Desde el 01/07/2026 hasta hoy"
        _es_historial = True
    _hasta = ""
    if _fin >= _hoy and not _es_historial:
        _fin = _hoy
        _hasta = f" (hasta {_hoy.day:02d}/{_hoy.month:02d})"
    _sql = (
        "SELECT COALESCE(c.nombre,'') AS nombre, COALESCE(c.apellidos,'') AS apellidos, "
        "COUNT(*) AS comprobantes, ROUND(SUM(f.total),2) AS total_comprado, "
        "c.idcliente AS idcliente "
        "FROM factura f JOIN clientes c ON c.idcliente = f.idcliente "
        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL') "
        "AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()"
    )
    _params = [_ini.isoformat(), _fin.isoformat()]
    if not context.get("is_admin") and context.get("sucursal_id"):
        _sql += " AND f.idsucursal = %s"
        _params.append(context["sucursal_id"])
    _orden = ("ORDER BY comprobantes DESC, total_comprado DESC, c.idcliente"
              if por_cantidad else
              "ORDER BY total_comprado DESC, comprobantes DESC, c.idcliente")
    _sql += f" GROUP BY c.idcliente, c.nombre, c.apellidos {_orden} LIMIT 10"
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _params)
            _filas = _cur.fetchall()
    except Exception as _e_tc:
        logger.error("top clientes vago: falló la consulta: %s", _e_tc)
        return _resp_vaga("No pude obtener los clientes en este momento. ¿Lo intentamos de nuevo?")
    if not _filas:
        return _resp_vaga(
            f"No hay clientes con compras en {_etq}{_hasta} en tu sucursal. "
            "¿Quieres probar con otro periodo?"
        )
    _partes = []
    for _i, _f in enumerate(_filas[:10], 1):
        _nom = " ".join(str(x or "").strip() for x in (_f[0], _f[1])).strip() or "Cliente"
        _n_com = int(_f[2] or 0)
        _com_txt = "compra" if _n_com == 1 else "compras"
        if por_cantidad:
            _partes.append(
                f"{_i}. {_nom} — **{_n_com} {_com_txt}** "
                f"(S/ {float(_f[3] or 0):,.2f})")
        else:
            _partes.append(
                f"{_i}. {_nom} — **S/ {float(_f[3] or 0):,.2f}** "
                f"({_n_com} {_com_txt})")
    _encabezado = ("clientes que hicieron más compras" if por_cantidad
                   else "clientes que más compraron")
    _prefijo = (
        f"Desde el 01/07/2026 hasta hoy, los {_encabezado} son:"
        if _es_historial else f"Los {_encabezado} en {_etq}{_hasta} son:"
    )
    _pag = ("¿Lo quieres en tabla o comparado con el mes anterior?" if con_grafico
            else "¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?")
    _total_monto = sum(float(f[3] or 0) for f in _filas)
    _total_compras = sum(int(f[2] or 0) for f in _filas)
    _txt = (
        _prefijo + "\n" + "\n".join(_partes)
        + "\nResumen general:"
        + f"\n• **{len(_filas)} cliente{'s' if len(_filas) != 1 else ''}** con compras"
        + f"\n• **S/ {_total_monto:,.2f}** en total"
        + f"\n• **{_total_compras} compras** realizadas\n" + _pag
    )
    _log_tc = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=f"clientes que mas compran {periodo}",
        sql_generado=_sql, estado="OK", categoria="clientes",
        filas_devueltas=len(_filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    _resp = {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt,
        "mostrar": "grafico" if con_grafico else "texto",
        "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": ["Cliente", "Apellidos", "comprobantes", "total_comprado"],
        "columnas_completas": ["Cliente", "Apellidos", "comprobantes",
                               "total_comprado", "idcliente"],
        "filas": [list(r[:4]) for r in _filas[:max_rows]],
        "filas_completas": [list(r) for r in _filas],
        "idclientes": [r[4] for r in _filas],
        "total_filas": len(_filas), "totales": {}, "tiene_grafico": con_grafico,
        "grafico_solicitado": con_grafico, "log_id": _log_tc,
        "sql": _sql, "categoria": "clientes", "periodo": _etq,
        "periodo_etiqueta": _etq, "fecha_inicio": _ini.isoformat(),
        "fecha_fin": _fin.isoformat(),
        "filtros": {
            "tipo": "top_clientes", "estado": "distinto de ANU",
            "documen": ["FAC", "BOL"],
            "orden": "comprobantes" if por_cantidad else "total_comprado",
            "sucursal_id": (None if context.get("is_admin")
                            else context.get("sucursal_id")),
        },
    }
    if con_grafico:
        # Los nombres de cliente van en barras horizontales (ver _prepararSerieBarra).
        _resp["grafico_tipo"] = ("lineas" if str(tipo_grafico).lower() in ("lineas", "lineal")
                                 else "barras_h")
    _armar_pendiente_resultado(
        _resp,
        ["tabla", "comparacion"] if con_grafico else ["tabla", "grafico", "comparacion"],
        sujeto="los clientes que más compraron", categoria="clientes",
    )
    return _resp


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


def _respuesta_capacidades(nombre: str = "") -> dict:
    _items = [[a, b] for a, b in _CAPACIDADES_ITEMS]
    _tabla = _tabla_desde_opciones(_items, pregunta_final="¿Por cuál empezamos?", intro="")
    _ops = _opciones_struct(_items, intro="", pregunta_final="¿Por cuál empezamos?")
    _saludo = f"Hola, {nombre}. " if nombre else ""
    return _resp_vaga(
        _saludo + "Puedo ayudarte con estas áreas:", _tabla, _ops)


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


def _respuesta_lista_nombres(context: dict, categoria: str, pregunta: str,
                             start_time: float) -> dict:
    """Lista numerada de TODOS los nombres (máx. 50), sin tabla de datos."""
    _params = []
    if categoria in ("empresas", "clientes"):
        _where = "WHERE 1=1"
        if categoria == "empresas":
            _where += " AND CHAR_LENGTH(COALESCE(c.ruc,'')) = 11"
        if not context.get("is_admin") and context.get("sucursal_id"):
            _where += (
                " AND EXISTS (SELECT 1 FROM factura f WHERE f.idcliente = c.idcliente"
                " AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')"
                " AND f.idsucursal = %s AND DATE(f.fecha) <= CURDATE())"
            )
            _params.append(context["sucursal_id"])
        _base = ("FROM clientes c " + _where)
        _sql = (
            "SELECT TRIM(CONCAT_WS(' ', NULLIF(c.nombre,''), NULLIF(c.apellidos,''))) "
            "AS nombre " + _base + " ORDER BY nombre LIMIT 51"
        )
        _sql_count = "SELECT COUNT(*) " + _base
        _etiqueta = "empresas" if categoria == "empresas" else "clientes"
    elif categoria == "proveedores":
        _sql = "SELECT razonsocial AS nombre FROM proveedor ORDER BY razonsocial LIMIT 51"
        _sql_count = "SELECT COUNT(*) FROM proveedor"
        _etiqueta = "proveedores"
    else:
        _sql = "SELECT nombre FROM articulos ORDER BY nombre LIMIT 51"
        _sql_count = "SELECT COUNT(*) FROM articulos"
        _etiqueta = "productos"
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _params)
            _filas = _cur.fetchall()
            _cur.execute(_sql_count, _params)
            _total = int((_cur.fetchone() or [0])[0])
    except Exception as _e_ln:
        logger.error("lista de nombres: falló la consulta: %s", _e_ln)
        return _resp_vaga("No pude obtener los nombres en este momento. ¿Lo intentamos de nuevo?")
    _items = [[str(f[0] or "")] for f in _filas[:50]]
    _resto = _total > 50
    _articulo = "las" if _etiqueta == "empresas" else "los"
    _txt = f"Estos son los nombres de {_articulo} {_etiqueta}:"
    if _resto:
        _txt += (f"\nMostrando los primeros 50 de **{_total} {_etiqueta}**. "
                 "¿Quieres el resto o filtrar?")
    else:
        _txt += f"\nTotal: **{_total} {_etiqueta}**."
    _resp = _resp_vaga(_txt, _tabla_desde_opciones(_items, intro=""),
                       _opciones_struct(_items, intro=""))
    log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=_sql, estado="OK", categoria="conversacion",
        filas_devueltas=len(_filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    return _resp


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


def _ids_y_rucs_desde_pendiente(pendiente: dict):
    ids, rucs = [], []
    for _v in (pendiente.get("idclientes") or []):
        try:
            ids.append(int(_v))
        except (TypeError, ValueError):
            continue
    _cols = [str(c).lower() for c in (
        pendiente.get("columnas") or pendiente.get("columnas_completas") or [])]
    _filas = pendiente.get("filas_completas") or pendiente.get("filas") or []
    _idx_id = next((i for i, c in enumerate(_cols) if "idcliente" in c), -1)
    _idx_ruc = next((i for i, c in enumerate(_cols)
                     if any(k in c for k in ("ruc", "dni", "documento", "identidad"))), -1)
    for _f in _filas:
        if _idx_id >= 0 and _idx_id < len(_f):
            try:
                ids.append(int(_f[_idx_id]))
            except (TypeError, ValueError):
                pass
        if _idx_ruc >= 0 and _idx_ruc < len(_f):
            _r = str(_f[_idx_ruc] or "").strip()
            if _r and _r.lower() not in ("none", "null"):
                rucs.append(_r)
    return list(dict.fromkeys(ids)), list(dict.fromkeys(rucs))


def _periodo_del_pendiente(pendiente: dict, tema_activo: dict | None = None,
                           pregunta: str = ""):
    _ta = tema_activo or {}
    _ini = str(pendiente.get("fecha_inicio") or _ta.get("fecha_inicio") or "")[:10]
    _fin = str(pendiente.get("fecha_fin") or _ta.get("fecha_fin") or "")[:10]
    _etq = (pendiente.get("periodo_etiqueta") or pendiente.get("periodo")
            or _ta.get("periodo_etiqueta") or _ta.get("periodo") or "")
    if not _ini or not _fin:
        _per = _detectar_periodo_simple(_qt(str(_etq or pregunta or "")).lower())
        if _per:
            _ini, _fin = _per[0].isoformat(), _per[1].isoformat()
            _etq = _etq or _per[2]
    _hoy = date.today().isoformat()
    if not _ini or not _fin:
        _hoy_date = date.today()
        _ini = date(_hoy_date.year, _hoy_date.month, 1).isoformat()
        _fin = _hoy
        _etq = _etq or "este mes"
    if _fin > _hoy:
        _fin = _hoy
    return _ini, _fin, str(_etq)


def _tabla_detallada_clientes(context: dict, ids, rucs, ini=None, fin=None):
    """Tabla detallada de LOS MISMOS clientes, sin fechas futuras."""
    ids = list(dict.fromkeys(int(v) for v in ids if str(v).isdigit()))[:100]
    rucs = list(dict.fromkeys(str(v).strip() for v in rucs if str(v).strip()))[:100]
    if not ids and not rucs:
        return [], [], ""
    _cond, _cond_params = [], []
    if ids:
        _cond.append("c.idcliente IN (" + ",".join(["%s"] * len(ids)) + ")")
        _cond_params.extend(ids)
    if rucs:
        _cond.append("(c.ruc IN (" + ",".join(["%s"] * len(rucs)) + ")"
                     " OR c.documento IN (" + ",".join(["%s"] * len(rucs)) + "))")
        _cond_params.extend(rucs)
        _cond_params.extend(rucs)
    # Los parámetros del JOIN van antes en el SQL (sucursal/fecha) que los del
    # WHERE (ids/rucs): respetar ese orden evita filtrar por valores cruzados.
    _join, _join_params = "", []
    if not context.get("is_admin") and context.get("sucursal_id"):
        _join += " AND f.idsucursal = %s"
        _join_params.append(int(context["sucursal_id"]))
    if ini and fin:
        _join += " AND DATE(f.fecha) BETWEEN %s AND %s"
        _join_params.extend([str(ini)[:10], str(fin)[:10]])
    _params = _join_params + _cond_params
    _sql = "\n".join([
        "SELECT COALESCE(c.ruc,'') AS ruc_dni,",
        "  CASE WHEN c.tip_iden = '6' OR CHAR_LENGTH(COALESCE(c.ruc,'')) = 11",
        "       THEN 'Empresa'",
        "       WHEN c.tip_iden = '1' OR CHAR_LENGTH(COALESCE(c.ruc,'')) = 8",
        "       THEN 'Persona' ELSE COALESCE(c.tip_iden,'') END AS tipo,",
        "  TRIM(CONCAT_WS(' ',NULLIF(c.nombre,''),NULLIF(c.apellidos,''))) AS cliente,",
        "  COALESCE(c.direccion,'') AS direccion,",
        "  COALESCE(c.telefono,'') AS telefono,",
        "  COUNT(f.idfactura) AS num_compras,",
        "  ROUND(COALESCE(SUM(f.total),0),2) AS monto,",
        # %% para que cursor.execute no interprete %d/%m como parámetros.
        "  DATE_FORMAT(MAX(f.fecha),'%%d/%%m/%%Y') AS ultima_compra",
        "FROM clientes c",
        "LEFT JOIN factura f ON f.idcliente = c.idcliente",
        "  AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')",
        "  AND DATE(f.fecha) <= CURDATE()" + _join,
        "WHERE (" + " OR ".join(_cond) + ")",
        "GROUP BY c.idcliente, c.ruc, c.tip_iden, c.nombre, c.apellidos,",
        "  c.direccion, c.telefono",
        "ORDER BY monto DESC, num_compras DESC LIMIT 100",
    ])
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _params)
            _filas = [[serialize_cell_value(v) for v in r]
                      for r in _cur.fetchall()]
    except Exception as _e_td:
        logger.error("tabla detallada de clientes: %s", _e_td)
        return [], [], _sql
    return ["RUC/DNI", "tipo", "cliente", "dirección", "teléfono",
            "N° compras", "monto", "última compra"], _filas, _sql


def _resumen_detallado_clientes(filas: list, etiqueta: str) -> str:
    _n = len(filas)
    _compras = sum(int(f[5] or 0) for f in filas)
    _monto = sum(float(f[6] or 0) for f in filas)
    return (
        f"Estos son los datos de los **{_n} cliente{'s' if _n != 1 else ''}** "
        f"del mismo periodo ({etiqueta}).\n"
        "Resumen general:"
        + f"\n• **{_n} cliente{'s' if _n != 1 else ''}** con compras"
        + f"\n• **{_compras} compras** realizadas"
        + f"\n• **S/ {_monto:,.2f}** en total"
    )


def _reporte_desde_pendiente_clientes(pendiente: dict, pregunta: str,
                                      context: dict, start_time: float,
                                      tema_activo: dict | None = None) -> dict | None:
    """Vista previa de solo lectura a partir del último resultado de clientes."""
    _ids, _rucs = _ids_y_rucs_desde_pendiente(pendiente)
    _ini, _fin, _etq = _periodo_del_pendiente(pendiente, tema_activo, pregunta)
    _cols, _filas, _sql = _tabla_detallada_clientes(context, _ids, _rucs, _ini, _fin)
    if not _filas:
        return None
    _resumen = _resumen_detallado_clientes(_filas, _etq)
    _titulo = f"Datos de clientes ({_etq})"
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=_sql, estado="OK", categoria="clientes",
        filas_devueltas=len(_filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        explicacion=_titulo, resumen=_resumen,
    )
    _conv_id = crear_conversacion(context["user_id"], _log) if _log else None
    _diseno = {
        "titulo": _titulo, "columnas": list(_cols),
        "secciones": {"tabla": True, "resumen": True, "kpis": False,
                      "totales": False, "grafico": False},
        "tipo_grafico": "ninguno",
    }
    if _conv_id:
        actualizar_conversacion(_conv_id, estado="vista_previa", diseno=_diseno)
    _vista = construir_vista_previa(
        _diseno, _cols, _filas, calcular_totales_y_kpis(_cols, _filas), _resumen)
    _ta = {k: v for k, v in (tema_activo or {}).items() if k != "reporte_conv"}
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300], "resumen": _resumen[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_ta, pregunta_pendiente=None,
    )
    return {
        "success": True, "tipo_respuesta": "vista_previa",
        "reporte_conv_vp": True,
        "respuesta": ("¿Lo descargo en PDF o Excel? "
                      "Si quieres cambiar algo, dime «editar»"),
        "vista_previa": _vista,
        "modo_editor": False, "solo_lectura": True,
        "puede_generar_reporte": False, "sugerencia": None,
        "plantilla_disponible": None,
        "columnas": [], "filas": [], "total_filas": len(_filas),
        "totales": {}, "tiene_grafico": False,
        "log_id": _log,
    }


def procesar_consulta_asistente(user: User, pregunta: str, columnas_config=None, diseno_config=None, guardar_plantilla=True, accion=None) -> dict:
    """
    Orquesta el flujo completo de consulta del Asistente:
    1. Determina contexto de usuario y seguridad.
    2. Construye el prompt con reglas y esquema real.
    3. Llama a Gemini para traducir lenguaje natural a SQL.
    4. Valida y sanea con sql_guard (con reintento seguro si falta sucursal).
    5. Ejecuta la consulta de solo lectura en MySQL.
    6. Registra la auditoría en SQLite (sin datos de clientes en logs).
    7. Retorna la respuesta lista para el frontend.
    """
    start_time = time.time()
    context = get_user_context(user)
    pregunta_original = pregunta
    # Se usa más abajo para decidir si los clientes nuevos se entregan ya con
    # gráfico; se inicializa aquí porque algunas ramas no pasan por el menú
    # de gráficos.
    _grafico_vago_resuelto = ""

    if not context["is_authorized"]:
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="ERROR_SECURITY",
            mensaje_error="Usuario no autorizado para usar el Asistente"
        )
        return {
            "success": False,
            "error": "No tienes permisos asignados para utilizar el Asistente. Contacta al administrador.",
            "status_code": 403
        }

    # ── Acción directa del wizard: generar reporte sin pasar por NLU ──────────
    if accion == "wizard_generar":
        _cfg_wiz = load_assistant_config()
        _max_rows_wiz = _cfg_wiz["max_rows_limit"]
        _conv_wiz = get_conversacion_activa(context["user_id"])
        if not _conv_wiz:
            return {"success": False, "error": "No hay una consulta activa para generar el reporte.", "status_code": 400}
        _log_wiz = get_log_by_id(_conv_wiz["log_id"])
        if not _log_wiz:
            return {"success": False, "error": "No se encontró el registro de la consulta.", "status_code": 404}
        try:
            _cols_wiz, _rows_wiz = _revalidar_y_ejecutar(_log_wiz["sql_generado"], context, _max_rows_wiz)
        except Exception as _e_wiz:
            logger.error("wizard_generar: re-ejecución falló: %s", _e_wiz)
            return {"success": False, "error": "No se pudo recuperar los datos.", "status_code": 500}
        _diseno_wiz = _aplicar_diseno_config(
            diseno_config, _cols_wiz,
            _conv_wiz.get("categoria") or "",
            _conv_wiz.get("explicacion") or ""
        )
        archivos_wiz = _generar_archivos_reporte(
            _log_wiz, context, _cols_wiz, _rows_wiz, _max_rows_wiz, diseno=_diseno_wiz
        )
        actualizar_conversacion(_conv_wiz["id"], estado="generado")
        _firma_wiz = "|".join(sorted(_cols_wiz))
        _nombre_wiz = _limpiar_titulo_plantilla(
            _diseno_wiz.get("titulo") or _log_wiz.get("explicacion") or "Reporte"
        )
        if guardar_plantilla:
            try:
                guardar_o_actualizar_plantilla(
                    user_id=context["user_id"],
                    categoria=_log_wiz.get("categoria") or "",
                    firma=_firma_wiz,
                    nombre=_nombre_wiz,
                    diseno=_diseno_wiz,
                    pregunta=_log_wiz.get("pregunta") or "",
                )
            except Exception as _e_pt:
                logger.warning("wizard_generar: no se pudo guardar plantilla: %s", _e_pt)
        return {
            "success": True,
            "tipo_respuesta": "reporte_generado",
            "respuesta": "Listo. Tu reporte ha sido generado. Puedes descargarlo abajo.",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": bool(archivos_wiz.get("excel_grafico_nombre")),
            "log_id": _conv_wiz["log_id"],
            **archivos_wiz,
        }

    # ── Acción directa: usar diseño estándar (sin plantilla) ─────────────────────
    if accion == "estandar":
        _cfg_est = load_assistant_config()
        _max_rows_est = _cfg_est["max_rows_limit"]
        _conv_est = get_conversacion_activa(context["user_id"])
        if not _conv_est:
            return {"success": False, "error": "No hay una consulta activa.", "status_code": 400}
        try:
            _cols_est, _rows_est = _revalidar_y_ejecutar(
                _conv_est["sql_generado"], context, _max_rows_est
            )
        except Exception as _e_est:
            logger.error("estandar: re-ejecución falló: %s", _e_est)
            return {"success": False, "error": "No se pudo recuperar los datos.", "status_code": 500}
        _diseno_est = {"columnas": list(_cols_est)}
        actualizar_conversacion(_conv_est["id"], estado="vista_previa", diseno=_diseno_est)
        _totales_est = calcular_totales_y_kpis(_cols_est, _rows_est)
        _cls_est = _TIPOS_REPORTE.get(_conv_est.get("categoria") or "", ReporteFinanciero)
        _hallazgos_est = _cls_est().hallazgos(_cols_est, _rows_est) if _rows_est else ""
        _cols_est, _rows_est, _opcionales_est = _enriquecer_filas(
            _conv_est.get("categoria") or "", _cols_est, _rows_est,
            sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False)
        )
        _vista_est = construir_vista_previa(_diseno_est, _cols_est, _rows_est, _totales_est, _hallazgos_est)
        return {
            "success": True,
            "tipo_respuesta": "vista_previa",
            "respuesta": "Listo. ¿Quieres cambiar algo o genero el reporte?",
            "vista_previa": _vista_est,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [],
            "total_filas": len(_rows_est),
            "totales": {}, "tiene_grafico": False,
            "log_id": _conv_est["log_id"],
            "columnas_opcionales": _opcionales_est,
        }

    # ── Acción: comparar_libre (dos períodos arbitrarios) ────────────────────
    if accion == "comparar_libre":
        import json as _json_cl
        from datetime import datetime as _dt_cl
        _corte_dia_cl = None  # último día válido del mes en curso (oculta 26–31)
        try:
            _params_cl = _json_cl.loads(pregunta)
            _ia_str = _params_cl["inicio_a"]
            _fa_str = _params_cl["fin_a"]
            _ib_str = _params_cl["inicio_b"]
            _fb_str = _params_cl["fin_b"]
            _gran_cl = _params_cl.get("granularidad", "mes")
            _label_a_cl = _params_cl.get("label_a", "Período A")
            _label_b_cl = _params_cl.get("label_b", "Período B")
            # Si la semana actual va en curso, B cubre la semana completa para
            # el gráfico, pero el texto compara solo los mismos días.
            _fb_comparado_cl = _params_cl.get("fin_b_comparado")
        except Exception:
            return {"success": False, "error": "Parámetros inválidos para comparar_libre.", "status_code": 400}
        try:
            _dt_cl.strptime(_ia_str, "%Y-%m-%d")
            _dt_cl.strptime(_fa_str, "%Y-%m-%d")
            _dt_cl.strptime(_ib_str, "%Y-%m-%d")
            _dt_cl.strptime(_fb_str, "%Y-%m-%d")
        except ValueError:
            return {"success": False, "error": "Fechas inválidas para comparar_libre.", "status_code": 400}
        # Ningún periodo puede consultar días posteriores a hoy.
        _hoy_cl = _dt_cl.now().date()
        for _clave_fin in ("fin_a", "fin_b"):
            _valor_fin = _params_cl[_clave_fin]
            if _dt_cl.strptime(_valor_fin, "%Y-%m-%d").date() > _hoy_cl:
                _params_cl[_clave_fin] = str(_hoy_cl)
        _fa_str = _params_cl["fin_a"]
        _fb_str = _params_cl["fin_b"]
        if _gran_cl == "mes" and _fa_str[:7] == str(_hoy_cl)[:7]:
            _corte_dia_cl = int(_fa_str[8:10])
        # Mes en curso vs mes completo: comparar hasta el mismo día.
        if _gran_cl == "mes":
            try:
                import calendar as _cal_cl
                _ia_d = _dt_cl.strptime(_ia_str, "%Y-%m-%d").date()
                _fa_d = _dt_cl.strptime(_fa_str, "%Y-%m-%d").date()
                _ib_d = _dt_cl.strptime(_ib_str, "%Y-%m-%d").date()
                _fb_d = _dt_cl.strptime(_fb_str, "%Y-%m-%d").date()
                _ult_a = _cal_cl.monthrange(_ia_d.year, _ia_d.month)[1]
                _ult_b = _cal_cl.monthrange(_ib_d.year, _ib_d.month)[1]
                _a_parcial = (_ia_d.day == 1 and _fa_d.day < _ult_a and _ia_d.year == _hoy_cl.year and _ia_d.month == _hoy_cl.month)
                _b_parcial = (_ib_d.day == 1 and _fb_d.day < _ult_b and _ib_d.year == _hoy_cl.year and _ib_d.month == _hoy_cl.month)
                if _a_parcial and not _b_parcial:
                    _fb_d = _fb_d.replace(day=min(_fa_d.day, _ult_b))
                    _fb_str = str(_fb_d)
                    _params_cl["fin_b"] = _fb_str
                    _corte_dia_cl = _fa_d.day
                elif _b_parcial and not _a_parcial:
                    _fa_d = _fa_d.replace(day=min(_fb_d.day, _ult_a))
                    _fa_str = str(_fa_d)
                    _params_cl["fin_a"] = _fa_str
                    _corte_dia_cl = _fa_d.day
            except Exception:
                pass
        if _gran_cl == "año":
            _dfmt_cl = "%%m/%%Y"
            _grp_cl  = "YEAR(f.fecha), MONTH(f.fecha)"
            _ord_cl  = "YEAR(f.fecha), MONTH(f.fecha)"
        else:
            _dfmt_cl = "%%d/%%m/%%Y"
            _grp_cl  = "f.fecha"
            _ord_cl  = "f.fecha"

        def _run_cl(fi, ff):
            _parts_cl = [
                f"SELECT DATE_FORMAT(f.fecha, '{_dfmt_cl}') AS dia,",
                "       SUM(f.total) AS total_vendido",
                "FROM factura f",
                "WHERE f.estado != 'ANU'",
                "  AND f.documen IN ('FAC', 'BOL')",
                "  AND f.fecha BETWEEN %s AND %s",
            ]
            _p_cl = [fi, ff]
            if not context.get("is_admin") and context.get("sucursal_id"):
                _parts_cl.append("  AND f.idsucursal = %s")
                _p_cl.append(context["sucursal_id"])
            _parts_cl.append(f"GROUP BY {_grp_cl} ORDER BY {_ord_cl} LIMIT 500")
            with connection.cursor() as _cur:
                _cur.execute("\n".join(_parts_cl), _p_cl)
                _rows = _cur.fetchall()
                _cols = [d[0] for d in _cur.description]
            return _cols, [list(r) for r in _rows]

        try:
            _cols_a, _rows_a = _run_cl(_ia_str, _fa_str)
            _cols_b, _rows_b = _run_cl(_ib_str, _fb_str)
            # Mes en curso: descartar días posteriores al corte que pudiera
            # haber cargado la base por error (la tabla no debe mostrarlos).
            if _corte_dia_cl:
                def _dia_cl(r):
                    _s = str(r[0])
                    return int(_s.split("/")[0]) if "/" in _s else None
                _rows_a = [r for r in _rows_a if (_dia_cl(r) or 0) <= _corte_dia_cl]
                _rows_b = [r for r in _rows_b if (_dia_cl(r) or 0) <= _corte_dia_cl]
        except Exception as _e_cl:
            logger.exception("comparar_libre SQL error: %s", _e_cl)
            return {"success": False, "error": "Error al consultar los períodos.", "status_code": 500}

        # ── Período vacío: si uno de los dos no tiene datos ───────────────────
        _a_vacio = len(_rows_a) == 0 or all((r[1] or 0) == 0 for r in _rows_a)
        _b_vacio = len(_rows_b) == 0 or all((r[1] or 0) == 0 for r in _rows_b)
        if _a_vacio or _b_vacio:
            # Obtener la fecha mínima con ventas reales (filtro de sucursal incluido)
            try:
                _min_parts = [
                    "SELECT MIN(fecha) FROM factura",
                    "WHERE estado != 'ANU'",
                    "  AND documen IN ('FAC', 'BOL')",
                    "  AND total > 0",
                ]
                _min_p = []
                if not context.get("is_admin") and context.get("sucursal_id"):
                    _min_parts.append("  AND idsucursal = %s")
                    _min_p.append(context["sucursal_id"])
                with connection.cursor() as _cur_min:
                    _cur_min.execute("\n".join(_min_parts), _min_p)
                    _min_row = _cur_min.fetchone()
                _min_fecha_cl = str(_min_row[0]) if _min_row and _min_row[0] else None
            except Exception:
                _min_fecha_cl = None

            if _a_vacio and not _b_vacio:
                _which_cl = "a"
                _label_vacio_cl  = _label_a_cl
                _label_datos_cl  = _label_b_cl
                _unico_cols = _cols_b
                _unico_rows = _rows_b
            elif _b_vacio and not _a_vacio:
                _which_cl = "b"
                _label_vacio_cl  = _label_b_cl
                _label_datos_cl  = _label_a_cl
                _unico_cols = _cols_a
                _unico_rows = _rows_a
            else:
                # Ambos vacíos
                return {
                    "success": True,
                    "tipo_respuesta": "comparacion_libre",
                    "periodo_vacio": {
                        "which": "both",
                        "label_vacio":    _label_a_cl,
                        "label_con_datos": None,
                        "min_fecha":      _min_fecha_cl,
                    },
                    "granularidad": _gran_cl,
                }

            return {
                "success": True,
                "tipo_respuesta": "comparacion_libre",
                "periodo_vacio": {
                    "which":          _which_cl,
                    "label_vacio":    _label_vacio_cl,
                    "label_con_datos": _label_datos_cl,
                    "min_fecha":      _min_fecha_cl,
                },
                "periodo_unico": {"columnas": _unico_cols, "filas": _unico_rows},
                "granularidad": _gran_cl,
            }

        # ── Texto enriquecido de comparación ─────────────────────────────────
        _rows_b_txt = _rows_b
        if _fb_comparado_cl and _gran_cl == "semana":
            _dia_limite_txt = int(_fb_comparado_cl[8:10])
            _filtradas = [
                r for r in _rows_b
                if int(str(r[0]).split("/")[0]) <= _dia_limite_txt
            ]
            if _filtradas:
                _rows_b_txt = _filtradas
        if not _rows_b_txt:
            _rows_b_txt = _rows_b
        _total_a_cl = round(sum(float(r[1] or 0) for r in _rows_a), 2)
        _total_b_cl = round(sum(float(r[1] or 0) for r in _rows_b_txt), 2)
        def _fmt_sol(n):
            return f"S/ {n:,.2f}"
        _diff_cl   = round(_total_a_cl - _total_b_cl, 2)
        _pct_cl    = round(abs(_diff_cl) / _total_b_cl * 100, 1) if _total_b_cl > 0 else 0.0
        _signo_cl  = "+" if _diff_cl >= 0 else "-"
        _mas_cl    = "más" if _diff_cl >= 0 else "menos"

        def _cap_label_txt_cl(valor):
            _txt = " ".join(
                w.capitalize() if w.lower() in _MESES_ESP else w
                for w in str(valor or "").split()
            )
            return (_txt[:1].upper() + _txt[1:]) if _txt else str(valor or "")

        _label_a_cl = _cap_label_txt_cl(_label_a_cl)
        _label_b_cl = _cap_label_txt_cl(_label_b_cl)
        # "Semana anterior"/"Mes anterior" van en minúscula a mitad de frase.
        _label_b_en_frase_cl = _label_b_cl
        if _label_b_en_frase_cl.lower().startswith(("semana", "mes")):
            _label_b_en_frase_cl = (
                _label_b_en_frase_cl[:1].lower() + _label_b_en_frase_cl[1:]
            )
        # Los meses se presentan siempre en orden cronológico, aunque el usuario
        # haya nombrado primero el más reciente.
        try:
            _a_es_reciente_cl = (
                _dt_cl.strptime(_ia_str, "%Y-%m-%d").date()
                >= _dt_cl.strptime(_ib_str, "%Y-%m-%d").date()
            )
        except ValueError:
            _a_es_reciente_cl = True
        if _a_es_reciente_cl:
            _lbl_antes_cl, _tot_antes_cl = _label_b_en_frase_cl, _total_b_cl
            _lbl_despues_cl, _tot_despues_cl = _label_a_cl, _total_a_cl
            _ia_reciente_cl, _fa_reciente_cl = _ia_str, _fa_str
        else:
            _lbl_antes_cl, _tot_antes_cl = _label_a_cl, _total_a_cl
            _lbl_despues_cl, _tot_despues_cl = _label_b_en_frase_cl, _total_b_cl
            _ia_reciente_cl, _fa_reciente_cl = _ib_str, _fb_str
        _diff_orden_cl = round(_tot_despues_cl - _tot_antes_cl, 2)
        _pct_orden_cl = (
            round(abs(_diff_orden_cl) / _tot_antes_cl * 100, 1)
            if _tot_antes_cl > 0 else 0.0
        )
        _mas_orden_cl = "más" if _diff_orden_cl >= 0 else "menos"
        _signo_orden_cl = "+" if _diff_orden_cl >= 0 else "-"
        # Aclarar el corte real con fechas exactas, en orden cronológico.
        # Antes se decía "del 1 al 26 de cada mes", lo cual ocultaba que el
        # mes anterior también se corta el día 26 y no estaba completo.
        _comparar_hasta_cl = ""
        if _ia_str and _fa_str and _ib_str and _fb_str:
            def _ddmm_cl(_iso_cl):
                try:
                    _f_cl = _dt_cl.strptime(str(_iso_cl)[:10], "%Y-%m-%d").date()
                    return f"{_f_cl.day:02d}/{_f_cl.month:02d}"
                except (TypeError, ValueError):
                    return str(_iso_cl or "")[:10]

            if _a_es_reciente_cl:
                _ini_antes_cl, _fin_antes_cl = _ib_str, _fb_str
                _ini_despues_cl, _fin_despues_cl = _ia_str, _fa_str
            else:
                _ini_antes_cl, _fin_antes_cl = _ia_str, _fa_str
                _ini_despues_cl, _fin_despues_cl = _ib_str, _fb_str
            _comparar_hasta_cl = (
                f" ({_ddmm_cl(_ini_antes_cl)}–{_ddmm_cl(_fin_antes_cl)} vs "
                f"{_ddmm_cl(_ini_despues_cl)}–{_ddmm_cl(_fin_despues_cl)})"
            )
        _resp_txt_cl = (
            f"{_lbl_antes_cl} ({_fmt_sol(_tot_antes_cl)}) vs "
            f"{_lbl_despues_cl} ({_fmt_sol(_tot_despues_cl)}). "
            f"{_lbl_despues_cl} vendió {_pct_orden_cl}% {_mas_orden_cl} "
            f"que {_lbl_antes_cl}, "
            f"{_signo_orden_cl}{_fmt_sol(abs(_diff_orden_cl))}"
            f"{_comparar_hasta_cl}."
        )
        # Día de mayor diferencia — alinear por número de día del mes (1..31)
        if _gran_cl == "mes" and _rows_a and _rows_b:
            _map_a_txt = {}
            for r in _rows_a:
                _dk = int(str(r[0]).split('/')[0]) if '/' in str(r[0]) else int(r[0] or 0)
                _map_a_txt[_dk] = float(r[1] or 0)
            _map_b_txt = {}
            for r in _rows_b:
                _dk = int(str(r[0]).split('/')[0]) if '/' in str(r[0]) else int(r[0] or 0)
                _map_b_txt[_dk] = float(r[1] or 0)
            _max_dv_cl, _max_dk_cl = 0.0, 0
            for _k_cl in set(list(_map_a_txt.keys()) + list(_map_b_txt.keys())):
                _dv_cl = abs(_map_a_txt.get(_k_cl, 0) - _map_b_txt.get(_k_cl, 0))
                if _dv_cl > _max_dv_cl:
                    _max_dv_cl, _max_dk_cl = _dv_cl, _k_cl
            if _max_dk_cl:
                _a_dk = _map_a_txt.get(_max_dk_cl, 0)
                _b_dk = _map_b_txt.get(_max_dk_cl, 0)
                _signo_dk = "+" if _a_dk >= _b_dk else "-"
                _resp_txt_cl += f"\nEl día {_max_dk_cl} fue el de mayor diferencia ({_signo_dk}{_fmt_sol(_max_dv_cl)})."
        _resp_txt_cl += "\n¿Lo quieres en línea, en tabla o te lo preparo como reporte?"
        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "periodo_a": {"columnas": _cols_a, "filas": _rows_a},
            "periodo_b": {"columnas": _cols_b, "filas": _rows_b},
            "inicio_a": _ia_str, "fin_a": _fa_str,
            "inicio_b": _ib_str, "fin_b": _fb_str,
            "granularidad": _gran_cl,
            "respuesta_texto": _resp_txt_cl,
        }

    # ── Acción: comparar período anterior ───────────────────────────────────
    if accion == "comparar_periodo":
        import json as _json_cmp
        from datetime import datetime as _dt_cmp, timedelta as _td_cmp
        import calendar as _cal_cmp
        try:
            _params = _json_cmp.loads(pregunta)
            _fi_str   = _params["fecha_inicio"]
            _ff_str   = _params["fecha_fin"]
            _tipo_cmp = _params.get("tipo", "semana")
        except Exception:
            return {"success": False, "error": "Parámetros inválidos para comparar_periodo.", "status_code": 400}
        try:
            _fi = _dt_cmp.strptime(_fi_str, "%Y-%m-%d").date()
            _ff = _dt_cmp.strptime(_ff_str, "%Y-%m-%d").date()
        except ValueError:
            return {"success": False, "error": "Fechas inválidas para comparar_periodo.", "status_code": 400}
        if _tipo_cmp == "semana":
            # Align to full Monday-Sunday: find Monday of _fi's week
            _weekday = _fi.weekday()          # 0=Mon, 1=Tue, …
            _lunes   = _fi - _td_cmp(days=_weekday)
            _domingo = _lunes + _td_cmp(days=6)
            _fi_ant  = _lunes  - _td_cmp(days=7)
            _ff_ant  = _domingo - _td_cmp(days=7)
        else:
            _mes_ant    = _fi.month - 1 or 12
            _anio_ant   = _fi.year if _fi.month > 1 else _fi.year - 1
            _ultimo_dia = _cal_cmp.monthrange(_anio_ant, _mes_ant)[1]
            _fi_ant = _fi.replace(year=_anio_ant, month=_mes_ant, day=1)
            # Misma ventana de días que el mes consultado (hasta hoy), no el mes
            # anterior completo: el gráfico se corta en el mismo día (p. ej. 1–27).
            _ff_ant = _fi.replace(year=_anio_ant, month=_mes_ant,
                                  day=min(_ff.day, _ultimo_dia))
        _sql_parts = [
            "SELECT DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS dia,",
            "       SUM(f.total) AS total_vendido",
            "FROM factura f",
            "WHERE f.estado != 'ANU'",
            "  AND f.documen IN ('FAC', 'BOL')",
            "  AND f.fecha BETWEEN %s AND %s",
        ]
        _sql_params = [str(_fi_ant), str(_ff_ant)]
        if not context.get("is_admin") and context.get("sucursal_id"):
            _sql_parts.append("  AND f.idsucursal = %s")
            _sql_params.append(context["sucursal_id"])
        _sql_parts.append("GROUP BY f.fecha ORDER BY f.fecha ASC LIMIT 500")
        _sql_cmp = "\n".join(_sql_parts)
        try:
            with connection.cursor() as _cur:
                _cur.execute(_sql_cmp, _sql_params)
                _rows = _cur.fetchall()
                _cols = [d[0] for d in _cur.description]
        except Exception as _e:
            logger.exception("comparar_periodo SQL error: %s", _e)
            return {"success": False, "error": "Error al consultar el período anterior.", "status_code": 500}
        _filas = [list(r) for r in _rows]
        _totales = calcular_totales_y_kpis(_cols, _filas)
        return {
            "success": True,
            "tipo_respuesta": "comparacion",
            "columnas": _cols,
            "filas": _filas,
            "total_filas": len(_filas),
            "totales": _totales,
        }

    # ── Etapa 4: consulta de plantillas guardadas ─────────────────────────────
    _pregunta_lower_pt = pregunta.lower()
    if any(k in _pregunta_lower_pt for k in ("mis reportes guardados", "mis plantillas", "reportes guardados")):
        _lista_pt = listar_plantillas(context["user_id"])
        if not _lista_pt:
            _resp_pt = "No tienes reportes guardados todavía. Genera uno para que lo recuerde."
            _items_pt = []
        else:
            _items_pt = []
            for _pt in _lista_pt:
                _cols_pt = _pt["firma_columnas"].split("|")
                _rsm_pt = resumen_diseno(_pt["diseno"], _cols_pt)
                _fecha_pt = _pt["ultima_vez"][:10]
                try:
                    _fecha_pt = datetime.fromisoformat(_fecha_pt).strftime("%d/%m/%Y")
                except Exception:
                    pass
                _items_pt.append({
                    "id": _pt["id"],
                    "nombre": _pt["diseno"].get("titulo") or _pt["nombre"],
                    "categoria": _pt["categoria"],
                    "resumen": _rsm_pt,
                    "ultima_vez": _fecha_pt,
                    "veces_usada": _pt["veces_usada"],
                })
            _resp_pt = "Aquí están tus reportes guardados:"
        return {
            "success": True,
            "tipo_respuesta": "lista_plantillas",
            "respuesta": _resp_pt,
            "lista_plantillas": _items_pt,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    # ── Respuestas rápidas locales (sin llamar a Gemini) ─────────────────────
    _n_raw = (user.first_name or "").strip() or user.username
    _nombre_rapido = (_n_raw[0].upper() + _n_raw[1:]) if _n_raw else _n_raw
    _norm_rapido = pregunta.strip().lower().rstrip(".!¡¿?").strip()
    # Versión sin tildes para comparaciones insensibles a acentos
    _norm_sin_tilde = "".join(
        c for c in _unicodedata.normalize("NFD", _norm_rapido)
        if _unicodedata.category(c) != "Mn"
    ).lstrip("¿¡")
    _SALUDOS_EXACTOS = {
        "hola", "buenas", "buenos dias", "buenos días",
        "buenas tardes", "buenas noches", "hey", "holis",
    }
    _GRACIAS_EXACTOS = {
        "gracias", "muchas gracias", "ok", "perfecto",
        "de nada", "listo", "entendido",
    }
    _DESPEDIDAS_EXACTAS = {
        "chau", "adios", "adiós", "nos vemos",
        "hasta luego", "bye", "hasta pronto",
    }
    _COMO_ESTAS = {"como estas", "como te encuentras", "como te va", "como andas"}
    _RESP_SALUDO = [
        f"Hola, {_nombre_rapido}. ¿Qué información necesitas hoy?",
        f"Hola, {_nombre_rapido}. ¿En qué puedo ayudarte?",
        f"Hola, {_nombre_rapido}. Puedo consultar ventas, inventario, compras o clientes.",
    ]
    _RESP_GRACIAS = [
        f"Con gusto, {_nombre_rapido}. ¿Necesitas algo más?",
        f"De nada, {_nombre_rapido}. ¿Hay algo más en lo que pueda ayudarte?",
    ]
    _RESP_DESPEDIDA = [
        f"Hasta luego, {_nombre_rapido}. Vuelve cuando necesites consultar algo.",
        f"Nos vemos, {_nombre_rapido}. Cualquier consulta de ventas o inventario, aquí estoy.",
    ]
    _respuesta_rapida = None
    # Nunca revelar credenciales ni datos de acceso (aunque Gemini lo intente).
    if ("contrase" in _norm_sin_tilde or "contrasena" in _norm_sin_tilde
            or "password" in _norm_sin_tilde or "clave" in _norm_sin_tilde) and any(
                k in _norm_sin_tilde for k in (
                    "usuario", "usuarios", "muest", "muestr", "ver", "dame",
                    "mostrar", "muestra", "dar", "acceso", "datos", "clave",
                )):
        _respuesta_rapida = "No puedo mostrar contraseñas ni datos de acceso de los usuarios."
    elif _norm_rapido in _SALUDOS_EXACTOS:
        _respuesta_rapida = _random.choice(_RESP_SALUDO)
    elif _norm_sin_tilde in _COMO_ESTAS:
        _respuesta_rapida = f"Muy bien, gracias, {_nombre_rapido}. ¿Qué información necesitas hoy?"
    elif (_norm_rapido in _GRACIAS_EXACTOS
          and _norm_rapido not in _AFIRMATIVAS_RESPONDIDO
          and _norm_rapido not in _AFIRMATIVAS_VISTAPREVIA):
        _respuesta_rapida = _random.choice(_RESP_GRACIAS)
    elif _norm_rapido in _DESPEDIDAS_EXACTAS:
        _respuesta_rapida = _random.choice(_RESP_DESPEDIDA)
    if _respuesta_rapida:
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="OK",
            categoria="conversacion",
            sql_generado="",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _respuesta_rapida,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }
    # ── fin respuestas rápidas locales ────────────────────────────────────────

    # Mes futuro: nunca responder con un periodo que aún no existe.
    _txt_futuro = _respuesta_mes_futuro(pregunta)
    if _txt_futuro:
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _resp_vaga(_txt_futuro)

    # ── Pre-check: comparación libre de dos períodos ─────────────────────────
    _comp_libre = _detectar_comparacion_libre(pregunta)
    if _comp_libre:
        _lca = _comp_libre.get("label_corto_a") or _comp_libre["label_a"]
        _lcb = _comp_libre.get("label_corto_b") or _comp_libre["label_b"]
        # Si el período A es el mes en curso, la comparación usa solo los mismos
        # días del mes anterior (el resto queda como fechas futuras / null).
        try:
            from datetime import date as _d_fc2
            _hoy_cmp = _d_fc2.today()
            _ia_cmp = _d_fc2.fromisoformat(_comp_libre["inicio_a"][:10])
            _fin_b_cmp = None
            if (_ia_cmp.year, _ia_cmp.month) == (_hoy_cmp.year, _hoy_cmp.month):
                _fin_b_cmp = min(
                    _d_fc2.fromisoformat(_comp_libre["fin_a"][:10]), _hoy_cmp).isoformat()
        except (TypeError, ValueError):
            _fin_b_cmp = None
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="OK",
            categoria="comparacion_libre",
            sql_generado="",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        # Guardar el rango para que un "en tabla" posterior use ESTOS períodos.
        _tema_actual_cl = (get_contexto_activo(context["user_id"]) or {}).get("tema_activo") or {}
        _ta_cl = {k: v for k, v in _tema_actual_cl.items() if k != "reporte_conv"}
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _texto_comparando_cronologico(_comp_libre),
                         "ts": datetime.now().isoformat()},
            tema_activo={
                **_ta_cl,
                "es_comparacion": True,
                "fecha_inicio": _comp_libre["inicio_a"],
                "fecha_fin": _comp_libre["fin_a"],
                "inicio_b": _comp_libre["inicio_b"],
                "fin_b": _comp_libre["fin_b"],
                "label_a": _lca, "label_b": _lcb,
                "fin_b_comparado": _fin_b_cmp,
                "granularidad": _comp_libre.get("granularidad") or "mes",
                "categoria": _ta_cl.get("categoria") or "ventas",
                "grafico_activo": True,
            },
            pregunta_pendiente=None,
        )
        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "respuesta": _texto_comparando_cronologico(_comp_libre),
            "inicio_a":    _comp_libre["inicio_a"],
            "fin_a":       _comp_libre["fin_a"],
            "label_a":     _lca,
            "label_largo_a": _comp_libre["label_a"],
            "inicio_b":    _comp_libre["inicio_b"],
            "fin_b":       _comp_libre["fin_b"],
            "label_b":     _lcb,
            "label_largo_b": _comp_libre["label_b"],
            "fin_b_comparado": _fin_b_cmp,
            "respuesta_texto": _texto_comparando_cronologico(_comp_libre),
            "granularidad": _comp_libre["granularidad"],
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": True,
            "log_id": None,
        }

    # ── PASO 1: ENTENDER ──────────────────────────────────────────────────────
    import json as _json

    config = load_assistant_config()
    max_rows = config["max_rows_limit"]

    sucursales = []
    if context["is_admin"]:
        try:
            with connection.cursor() as _cur:
                _cur.execute("SELECT idsucursal, nombre FROM sucursal ORDER BY idsucursal")
                sucursales = [{"id": r[0], "nombre": r[1]} for r in _cur.fetchall()]
        except Exception as _e_suc:
            logger.warning("No se pudo obtener lista de sucursales: %s", _e_suc)

    _nd_raw = (user.first_name or "").strip() or user.username
    _nombre_usuario_display = (_nd_raw[0].upper() + _nd_raw[1:]) if _nd_raw else _nd_raw

    conv = get_conversacion_activa(context["user_id"])
    contexto_activo = get_contexto_activo(context["user_id"])
    # El saludo solo corresponde al primer turno (o a un saludo explícito).
    _turnos_previos = len((contexto_activo or {}).get("turnos") or [])

    # ── Un pedido nuevo cancela lo pendiente y empieza de cero ────────────────
    # Solo una respuesta corta acorde con lo preguntado (número, periodo,
    # opción del menú, sí/no) conserva el pendiente. «Quiero hacer un gráfico»
    # o «ventas de octubre» son tareas nuevas: deben limpiar el flujo anterior.
    _pedido_nuevo_detectado = (
        _es_pedido_nuevo_para_pendiente(pregunta)
        and not _es_seguimiento_reporte_datos(pregunta))
    if ((contexto_activo or {}).get("pregunta_pendiente")
            and _pedido_nuevo_detectado):
        _ta_reinicio = {
            k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
            if k not in ("reporte_conv", "es_comparacion",
                         "guardar_plantilla_pendiente")
        }
        upsert_contexto(context["user_id"], nuevo_turno=None,
                        tema_activo=_ta_reinicio, pregunta_pendiente=None)
        contexto_activo = dict(contexto_activo or {})
        contexto_activo["pregunta_pendiente"] = None
        contexto_activo["tema_activo"] = _ta_reinicio

    # ── Capacidades / áreas: menú numerado, con saludo solo en el primer turno ─
    if _es_capacidades(pregunta) and not accion:
        _saluda_cap = _turnos_previos == 0 or any(
            k in _qt(pregunta).lower() for k in ("hola", "buenas", "buenos dias"))
        _resp_cap = _respuesta_capacidades(
            _nombre_usuario_display if _saluda_cap else "")
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_cap["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={}, pregunta_pendiente=None,
        )
        return _resp_cap

    # ── Nombres de empresas/clientes/productos/proveedores: lista numerada ───
    _cat_nombres = _es_pedido_nombres(pregunta)
    if _cat_nombres and not accion:
        _resp_nom = _respuesta_lista_nombres(
            context, _cat_nombres, pregunta, start_time)
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_nom["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={}, pregunta_pendiente=None,
        )
        return _resp_nom

    # ── "sí" tras una comparación → vista previa SOLO de la comparación ───────
    _ta_cmp_early = (contexto_activo or {}).get("tema_activo") or {}
    if (_ta_cmp_early.get("es_comparacion")
            and not _ta_cmp_early.get("reporte_conv")
            and not _ta_cmp_early.get("guardar_plantilla_pendiente")):
        _tn_cmp = _qt(pregunta or "").strip().lower().rstrip(".!¡¿? ").lstrip("¿¡ ")
        _es_si_cmp = (_tn_cmp in (_AFIRMATIVAS_RESULTADO | _AFIRMATIVAS_VISTAPREVIA)
                      or ("reporte" in _tn_cmp and any(
                          k in _tn_cmp for k in ("ese", "esta", "con", "así", "asi")))
                      or (_tn_cmp.startswith("quiero") and "reporte" in _tn_cmp))
        if _es_si_cmp:
            try:
                _cmp_datos = _armar_comparacion_reporte(_ta_cmp_early, context)
            except Exception as _e_cmp:
                logger.error("comparación/reporte: %s", _e_cmp)
                return _resp_vaga("No pude preparar la comparación. Inténtalo de nuevo.")
            _sql_cmp = "\n".join([
                "SELECT DAY(f.fecha) AS dia, SUM(f.total) AS total_vendido",
                "FROM factura f",
                "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
                f"  AND f.fecha BETWEEN '{_cmp_datos['inicio']}' AND '{_cmp_datos['fin']}'",
            ])
            if not context["is_admin"] and context.get("sucursal_id"):
                _sql_cmp += f"\n  AND f.idsucursal = {int(context['sucursal_id'])}"
            _log_cmp = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_sql_cmp, estado="OK",
                filas_devueltas=len(_cmp_datos["filas"]),
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
                categoria="comparacion", explicacion=_cmp_datos["titulo"],
                resumen=_cmp_datos["resumen"],
            )
            if _log_cmp and _log_cmp > 0:
                crear_conversacion(context["user_id"], _log_cmp)
                _conv_cmp = get_conversacion_activa(context["user_id"])
                if _conv_cmp:
                    _diseno_cmp = {
                        "titulo": _cmp_datos["titulo"],
                        "columnas": _cmp_datos["columnas"],
                        "encabezados": {},
                        "secciones": {"tabla": True, "resumen": True, "kpis": False,
                                      "totales": False, "grafico": True},
                        "tipo_grafico": "comparacion",
                        "comparacion": _cmp_datos["comparacion"],
                        "filas_comparacion": _cmp_datos["filas"],
                        "tipo_reporte": "comparacion",
                    }
                    actualizar_conversacion(_conv_cmp["id"], estado="vista_previa",
                                            diseno=_diseno_cmp)
            _ta_cmp_limpio = {k: v for k, v in _ta_cmp_early.items()
                              if k != "es_comparacion"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_cmp_limpio, pregunta_pendiente=None)
            return {
                "success": True, "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": ("¿Lo descargo en PDF o Excel? "
                              "Si quieres cambiar algo, dime «editar»"),
                "vista_previa": {
                    "titulo": _cmp_datos["titulo"],
                    "resumen": _cmp_datos["resumen"],
                    "columnas_visibles": _cmp_datos["columnas"],
                    "columnas": _cmp_datos["columnas"],
                    "encabezados": {},
                    "primeras_filas": _cmp_datos["filas"],
                    "totales": {},
                    "total_filas": len(_cmp_datos["filas"]),
                    "total_con_limite": len(_cmp_datos["filas"]),
                    "tipo_grafico": "comparacion",
                    "serie_grafico": {
                        "labels": _cmp_datos["comparacion"]["labels"],
                        "valores": _cmp_datos["comparacion"]["actual"],
                        "titulo": _cmp_datos["titulo"],
                    },
                    "comparacion": _cmp_datos["comparacion"],
                    "secciones": {"tabla": True, "resumen": True, "kpis": False,
                                  "totales": False, "grafico": True},
                    "periodo_inicio": _cmp_datos["inicio"],
                    "periodo_fin": _cmp_datos["fin"],
                },
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": len(_cmp_datos["filas"]),
                "totales": {}, "tiene_grafico": True,
                "log_id": _log_cmp if _log_cmp and _log_cmp > 0 else None,
            }

    # ── Comparación ya en vista previa: descarga directa, sin repetir la VP ────
    # El diseño guardado tiene la tabla y las dos series; no se reejecuta el SQL
    # de una conversación anterior ni se vuelve a abrir la tarjeta de vista previa.
    _conv_cmp_vp = conv if conv and conv.get("estado") in ("vista_previa", "generado") else None
    _diseno_cmp_vp = _diseno_desde_conversacion(_conv_cmp_vp)
    if _conv_cmp_vp and _es_diseno_comparacion(_diseno_cmp_vp):
        _desc_cmp_vp = _intencion_descarga(pregunta)
        _tn_cmp_vp = _qt(pregunta or "").strip().lower().rstrip(".!¡¿? ").lstrip("¿¡ ")
        _afirma_gen_cmp_vp = (
            _tn_cmp_vp in (_AFIRMATIVAS_VISTAPREVIA | _AFIRMATIVAS_RESPONDIDO)
            or _tn_cmp_vp in ("genéralo", "generalo", "hazlo", "adelante")
            or ("genera" in _tn_cmp_vp and "reporte" in _tn_cmp_vp)
        )
        _resp_cmp_vp_base = {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": "",
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False,
            "log_id": _conv_cmp_vp["log_id"],
        }
        if _desc_cmp_vp and not _desc_cmp_vp["formato"]:
            return {**_resp_cmp_vp_base, "respuesta": "¿En PDF o Excel?"}
        if (_desc_cmp_vp and _desc_cmp_vp["formato"]) or _afirma_gen_cmp_vp:
            _fmt_cmp_vp = (_desc_cmp_vp or {}).get("formato")
            _graf_cmp_vp = (_desc_cmp_vp or {}).get("grafico")
            if _graf_cmp_vp is None:
                _graf_cmp_vp = True
            _cols_cmp_vp, _filas_cmp_vp = _filas_comparacion_desde_diseno(_diseno_cmp_vp)
            if not _cols_cmp_vp or not _filas_cmp_vp:
                return {**_resp_cmp_vp_base,
                        "respuesta": "No encontré los datos de esa comparación. Hazla de nuevo."}
            _log_cmp_vp = get_log_by_id(_conv_cmp_vp["log_id"]) or {
                "id": _conv_cmp_vp["log_id"],
                "pregunta": _conv_cmp_vp.get("pregunta") or pregunta,
                "categoria": "comparacion",
                "explicacion": _diseno_cmp_vp.get("titulo") or "",
                "resumen": _diseno_cmp_vp.get("resumen") or "",
            }
            _log_cmp_vp = dict(_log_cmp_vp)
            _log_cmp_vp["categoria"] = "comparacion"
            _log_cmp_vp["explicacion"] = (
                _diseno_cmp_vp.get("titulo") or _log_cmp_vp.get("explicacion") or ""
            )
            _log_cmp_vp["resumen"] = (
                _diseno_cmp_vp.get("resumen") or _log_cmp_vp.get("resumen") or ""
            )
            try:
                _arch_cmp_vp = _generar_archivos_reporte(
                    _log_cmp_vp, context, _cols_cmp_vp, _filas_cmp_vp, max_rows,
                    diseno=_diseno_cmp_vp, incluir_grafico=_graf_cmp_vp,
                )
            except Exception as _e_cmp_gen:
                logger.error("descarga comparación: %s", _e_cmp_gen)
                return {**_resp_cmp_vp_base,
                        "respuesta": "No pude generar el archivo. Inténtalo de nuevo."}
            actualizar_conversacion(_conv_cmp_vp["id"], estado="generado",
                                    diseno=_diseno_cmp_vp)
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in
                             (((contexto_activo or {}).get("tema_activo") or {}).items())
                             if k != "es_comparacion"},
                pregunta_pendiente=None,
            )
            if _fmt_cmp_vp:
                _pref_cmp_vp = f"{_fmt_cmp_vp}_grafico" if _graf_cmp_vp else _fmt_cmp_vp
                _archivos_cmp_vp = {
                    f"{_pref_cmp_vp}_url": _arch_cmp_vp.get(f"{_pref_cmp_vp}_url"),
                    f"{_pref_cmp_vp}_nombre": _arch_cmp_vp.get(f"{_pref_cmp_vp}_nombre"),
                }
                _txt_cmp_vp = (
                    f"Listo. Tu reporte comparativo en {_fmt_cmp_vp.upper()} "
                    "está listo para descargar."
                )
            else:
                _archivos_cmp_vp = {
                    k: _arch_cmp_vp.get(k)
                    for k in ("excel_url", "excel_nombre", "pdf_url", "pdf_nombre",
                              "excel_grafico_url", "excel_grafico_nombre",
                              "pdf_grafico_url", "pdf_grafico_nombre")
                }
                _txt_cmp_vp = (
                    "Listo. Tu reporte comparativo está generado. ¿Lo descargo en PDF o Excel?"
                )
            return {
                "success": True, "tipo_respuesta": "reporte_generado",
                "respuesta": _txt_cmp_vp,
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None, "columnas": [], "filas": [],
                "total_filas": 0, "totales": {},
                "tiene_grafico": bool(_arch_cmp_vp.get("excel_grafico_url")
                                      or _arch_cmp_vp.get("pdf_grafico_url")),
                "log_id": _conv_cmp_vp["log_id"],
                **_archivos_cmp_vp,
            }

    # ── Affirmativas / comandos de vista sobre el ÚLTIMO resultado ────────────
    # Debe ir ANTES del pre-check antiguo de "generar_reporte": un "sí" después
    # de "¿Las quieres ver en tabla?" nunca debe abrir la tarjeta de reporte con
    # datos de una consulta anterior.
    _ta_int = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
               if k != "reporte_conv"}
    _pend_raw_pend = (contexto_activo or {}).get("pregunta_pendiente")
    _pend_resultado = None
    _pend_intencion = None
    _pend_vago = None
    if _pend_raw_pend:
        try:
            _cand_pend = _json_global.loads(_pend_raw_pend)
            if isinstance(_cand_pend, dict):
                if _cand_pend.get("handler") == _PENDIENTE_RESULTADO_HANDLER:
                    _pend_resultado = _cand_pend
                elif _cand_pend.get("handler") == _PENDIENTE_INTENCION_GRAFICO_HANDLER:
                    _pend_intencion = _cand_pend
        except (TypeError, ValueError):
            pass
    if _pend_resultado:
        _resp_pend_resultado = _responder_pendiente_resultado(
            _pend_resultado, pregunta, context, start_time,
            tema_activo=_ta_int)
        if _resp_pend_resultado is not None:
            return _resp_pend_resultado

    # «el gráfico y la tabla» después de una comparación por chat: se vuelve a
    # dibujar esa comparación con su tabla de variación, sin abrir reportes.
    _ambos_cmp = _detectar_mostrar_ambos(pregunta, _ta_int)
    if _ambos_cmp and _ta_int.get("es_comparacion"):
        _lbl_cmp_a = _ta_int.get("label_a") or "Período A"
        _lbl_cmp_b = _ta_int.get("label_b") or "Período B"
        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "respuesta": (f"Aquí tienes el gráfico y la tabla de la comparación "
                          f"entre {_lbl_cmp_a} y {_lbl_cmp_b}. "
                          "¿Quieres comparar con otro periodo?"),
            "orden_mostrar": _ambos_cmp["orden"],
            "mostrar": "tabla_grafico",
            "mostrar_tabla": True,
            "tabla_libre": True,
            "inicio_a": _ta_int.get("fecha_inicio") or "",
            "fin_a": _ta_int.get("fecha_fin") or "",
            "inicio_b": _ta_int.get("inicio_b") or "",
            "fin_b": _ta_int.get("fin_b") or "",
            "fin_b_comparado": _ta_int.get("fin_b_comparado"),
            "label_a": _lbl_cmp_a,
            "label_b": _lbl_cmp_b,
            "granularidad": _ta_int.get("granularidad") or "mes",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": True,
            "log_id": None,
        }

    # ── Clientes nuevos: el usuario todavía no eligió el periodo ──────────────
    _pend_clientes_nuevos = None
    if _pend_raw_pend:
        try:
            _cand_cn = _json_global.loads(_pend_raw_pend)
            if (isinstance(_cand_cn, dict)
                    and _cand_cn.get("handler") == _PENDIENTE_CLIENTES_NUEVOS_HANDLER):
                _pend_clientes_nuevos = _cand_cn
        except (TypeError, ValueError):
            pass
    if _pend_clientes_nuevos and not accion and not _pend_intencion:
        _per_cn = _periodo_en_respuesta_vago(pregunta)
        _rango_cn = _rango_desde_etiqueta(_per_cn)
        if _rango_cn:
            _ini_cn, _fin_cn, _etq_cn = _rango_cn
            _con_grafico_cn = bool(
                _grafico_vago_resuelto
                or any(k in _qt(pregunta).lower() for k in (
                    "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
            )
            _resp_cn = _respuesta_clientes_nuevos(
                context, pregunta, _ini_cn, _fin_cn, _etq_cn, start_time,
                max_rows, _con_grafico_cn)
            if _con_grafico_cn and _resp_cn.get("columnas") and _resp_cn.get("filas"):
                _resp_cn["mostrar"] = "grafico"
                _resp_cn["tiene_grafico"] = True
                _resp_cn["grafico_tipo"] = (
                    "lineas" if str(_grafico_vago_resuelto).lower() in ("lineas", "lineal")
                    else "barras_h")
                _resp_cn["grafico_solicitado"] = True
            _ta_cn = _tema_activo_clientes_nuevos(_ta_int, _resp_cn)
            _pend_cn = _resp_cn.get("pendiente_resultado") or _armar_pendiente_resultado(
                _resp_cn, ["tabla", "comparacion"] if _con_grafico_cn
                else ["tabla", "grafico", "comparacion"],
                sujeto="los clientes nuevos", categoria="clientes_nuevos")
            upsert_contexto(context["user_id"], nuevo_turno={
                "pregunta": pregunta[:300],
                "resumen": _resp_cn.get("respuesta", "")[:300],
                "ts": datetime.now().isoformat(),
            }, tema_activo=_ta_cn,
                pregunta_pendiente=(_json_global.dumps(_pend_cn, ensure_ascii=False)
                                    if _pend_cn else None))
            return _resp_cn
        _txt_cn, _tbl_cn, _ops_cn = _pregunta_periodo_vago("clientes", "nuevos")
        return _resp_vaga(_txt_cn, _tbl_cn, _ops_cn)

    # ── Conteo directo de clientes (sin periodo, sin tabla de una fila) ───────
    if _es_clientes_tengo(pregunta) and not accion and not _pend_intencion:
        return _respuesta_clientes_tengo(context, pregunta, start_time)

    # ── Clientes ganados/nuevos: siempre con periodo y base explicada ─────────
    if _es_clientes_nuevos(pregunta) and not accion and not _pend_intencion:
        _per_cn2 = _periodo_en_respuesta_vago(pregunta)
        _rango_cn2 = _rango_desde_etiqueta(_per_cn2)
        if _rango_cn2:
            _ini_cn2, _fin_cn2, _etq_cn2 = _rango_cn2
            _con_grafico_cn2 = bool(
                _grafico_vago_resuelto
                or any(k in _qt(pregunta).lower() for k in (
                    "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
            )
            _resp_cn2 = _respuesta_clientes_nuevos(
                context, pregunta, _ini_cn2, _fin_cn2, _etq_cn2, start_time,
                max_rows, _con_grafico_cn2)
            if _con_grafico_cn2 and _resp_cn2.get("columnas") and _resp_cn2.get("filas"):
                _resp_cn2["mostrar"] = "grafico"
                _resp_cn2["tiene_grafico"] = True
                _resp_cn2["grafico_tipo"] = (
                    "lineas" if str(_grafico_vago_resuelto).lower() in ("lineas", "lineal")
                    else "barras_h")
                _resp_cn2["grafico_solicitado"] = True
            _ta_cn2 = _tema_activo_clientes_nuevos(_ta_int, _resp_cn2)
            _pend_cn2 = _resp_cn2.get("pendiente_resultado") or _armar_pendiente_resultado(
                _resp_cn2, ["tabla", "comparacion"] if _con_grafico_cn2
                else ["tabla", "grafico", "comparacion"],
                sujeto="los clientes nuevos", categoria="clientes_nuevos")
            upsert_contexto(context["user_id"], nuevo_turno={
                "pregunta": pregunta[:300],
                "resumen": _resp_cn2.get("respuesta", "")[:300],
                "ts": datetime.now().isoformat(),
            }, tema_activo=_ta_cn2,
                pregunta_pendiente=(_json_global.dumps(_pend_cn2, ensure_ascii=False)
                                    if _pend_cn2 else None))
            return _resp_cn2
        _txt_cn2, _tbl_cn2, _ops_cn2 = _pregunta_periodo_vago("clientes", "nuevos")
        upsert_contexto(context["user_id"], nuevo_turno={
            "pregunta": pregunta[:300], "respuesta": _txt_cn2[:300],
            "ts": datetime.now().isoformat(),
        }, tema_activo=_ta_int,
            pregunta_pendiente=_json_global.dumps({
                "handler": _PENDIENTE_CLIENTES_NUEVOS_HANDLER,
            }, ensure_ascii=False))
        return _resp_vaga(_txt_cn2, _tbl_cn2, _ops_cn2)

    # ── Cambio de tipo del gráfico ya mostrado (sin volver al menú de temas) ───
    _tipo_cambio = _tipo_cambio_grafico(pregunta)
    _agregar_grafico_sin_tipo = bool(
        not _tipo_cambio and _pide_agregar_grafico(pregunta))
    if _agregar_grafico_sin_tipo:
        _tipo_cambio = "lineas"
    if (_tipo_cambio and not accion and not _pend_intencion
            and not _es_anio(pregunta) and not _es_clientes_nuevos(pregunta)):
        _conv_cg = get_conversacion_activa(context["user_id"])
        if _conv_cg and _conv_cg.get("sql_generado"):
            try:
                _cg_cols, _cg_rows = _revalidar_y_ejecutar(
                    _conv_cg["sql_generado"], context, max_rows, pregunta)
                if _cg_rows:
                    _cg_elapsed = round((time.time() - start_time) * 1000, 2)
                    _cg_tot = calcular_totales_y_kpis(_cg_cols, _cg_rows)
                    _cg_log = log_query(
                        user_id=context["user_id"], username=context["username"],
                        sucursal_id=context["sucursal_id"], pregunta=pregunta,
                        sql_generado=_conv_cg["sql_generado"], estado="OK",
                        filas_devueltas=len(_cg_rows),
                        tiempo_ejecucion_ms=_cg_elapsed,
                        categoria=_conv_cg.get("categoria") or "",
                        explicacion=_conv_cg.get("explicacion") or "",
                        resumen=_conv_cg.get("resumen") or "",
                    )
                    if _cg_log and _cg_log > 0:
                        crear_conversacion(context["user_id"], _cg_log)
                    _serie_cg = _preparar_serie_grafico(
                        _cg_cols, _cg_rows, _tipo_cambio,
                        _conv_cg.get("categoria") or "")
                    if _serie_cg is None:
                        # Sin serie dibujable no se dice «agregué el gráfico».
                        _cg_cols_out, _cg_rows_out = _cg_cols, _cg_rows
                        _cg_tipo_out, _cg_etq, _cg_val = "ninguno", None, None
                        _cg_aviso = ""
                        _cg_tiene = False
                        _cg_mostrar = "texto"
                        _cg_resp = (
                            "Esta lista no tiene montos ni cantidades para "
                            "graficar. Dime qué columna quieres comparar o "
                            "pide el total por cliente. ¿Lo dejamos en tabla?"
                        )
                    else:
                        (_cg_cols_out, _cg_rows_out, _cg_tipo_out,
                         _cg_etq, _cg_val, _cg_aviso) = _serie_cg
                        _cg_tiene = True
                        _cg_mostrar = "grafico"
                        _cg_txt_tipo = ("barras horizontales"
                                        if _cg_tipo_out == "barras_h" else "líneas")
                        if _agregar_grafico_sin_tipo:
                            _cg_resp = (
                                f"Listo, agregué el gráfico de {_cg_txt_tipo}. "
                                f"{_cg_aviso}¿Lo comparo con el periodo anterior "
                                "o lo dejo en tabla?"
                            )
                        else:
                            _cg_resp = (
                                f"Listo, el gráfico ahora está en {_cg_txt_tipo}. "
                                f"{_cg_aviso}¿Lo comparo con el periodo anterior "
                                "o lo dejo en tabla?"
                            )
                    _ta_cg = {k: v for k, v in (
                        (contexto_activo or {}).get("tema_activo") or {}).items()
                        if k != "reporte_conv"}
                    upsert_contexto(
                        context["user_id"],
                        nuevo_turno={"pregunta": pregunta[:300],
                                     "resumen": _cg_resp[:300],
                                     "ts": datetime.now().isoformat()},
                        tema_activo=_ta_cg, pregunta_pendiente=None,
                    )
                    return {
                        "success": True, "tipo_respuesta": "consulta",
                        "pregunta": pregunta,
                        "respuesta": _cg_resp,
                        "explicacion": _conv_cg.get("explicacion") or "",
                        "mostrar": _cg_mostrar, "mostrar_tabla": not _cg_tiene,
                        "ofrecer_reporte": False, "sugerencia": None,
                        "puede_generar_reporte": False,
                        "plantilla_disponible": None,
                        "columnas": _cg_cols_out, "filas": _cg_rows_out,
                        "total_filas": len(_cg_rows_out), "totales": _cg_tot,
                        "tiene_grafico": _cg_tiene, "grafico_tipo": _cg_tipo_out,
                        "grafico_etiqueta": _cg_etq, "grafico_valor": _cg_val,
                        "grafico_solicitado": _cg_tiene, "log_id": _cg_log,
                        "tiempo_ms": _cg_elapsed,
                        "sucursal": context.get("sucursal_nombre") or "",
                        "max_rows_alcanzado": len(_cg_rows) >= max_rows,
                        "columnas_opcionales": [],
                        "preguntas_relacionadas": [], "opciones": None,
                    }
            except Exception as _e_cg:
                logger.warning("Cambio de gráfico early falló: %s", _e_cg)

    # ── Flujo completo de la intención de gráfico ──────────────────────────────
    # Va antes de las ramas de clientes/periodo sueltos: mientras el menú del
    # gráfico está abierto, cualquier respuesta pertenece a ese menú.
    if _pend_intencion:
        _fi = _pend_intencion.get("fase") or "tema"
        _tema_i = _pend_intencion.get("tema")
        _opcion_i = _pend_intencion.get("opcion")
        _tipo_i = str(_pend_intencion.get("tipo_grafico") or "").strip()

        def _grabar_i(fase, texto_resp, tema=None, opcion=None, tipo=None):
            _pend_i = {
                "handler": _PENDIENTE_INTENCION_GRAFICO_HANDLER,
                "fase": fase, "tema": tema, "opcion": opcion,
                "tipo_grafico": tipo or _tipo_i or "",
            }
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300],
                             "respuesta": (texto_resp or "")[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_int,
                pregunta_pendiente=_json_global.dumps(_pend_i, ensure_ascii=False),
            )
            log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado="", estado="OK", categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )
            return _pend_i

        def _tipo_default_i(tema):
            return "barras_h" if tema in _GRAFICO_NOMBRES else "lineas"

        def _iniciar_tema_i(tema, tipo, aviso=None):
            _tipo_final = tipo or _tipo_default_i(tema)
            _sub = _GRAFICO_SUBOPCIONES.get(tema) or ()
            if _sub:
                _txt, _tbl, _ops = _respuesta_subopciones_grafico(tema)
                if aviso:
                    _txt = f"{aviso} {_txt}"
                _grabar_i("subopcion", _txt, tema=tema, tipo=_tipo_final)
                return _resp_vaga(_txt, _tbl, _ops)
            _opcion = _GRAFICO_OPCION_DEFAULT.get(tema) or "resumen"
            _txt, _tbl, _ops = _respuesta_periodo_grafico(tema)
            if aviso:
                _txt = f"{aviso} {_txt}"
            _grabar_i("periodo", _txt, tema=tema, opcion=_opcion, tipo=_tipo_final)
            return _resp_vaga(_txt, _tbl, _ops)

        def _resolver_i(tema, opcion, periodo, tipo):
            _tipo_final = tipo or _tipo_default_i(tema)
            _pregunta_concreta = _pregunta_concreta_vaga(tema, opcion, periodo or "")
            _pend_resolver = {
                "handler": "tema_vago", "tema": tema, "opcion": opcion,
                "grafico": True, "tipo_grafico": _tipo_final,
            }
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "respuesta": "",
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_int,
                pregunta_pendiente=_json_global.dumps(_pend_resolver, ensure_ascii=False),
            )
            return _pregunta_concreta, _pend_resolver

        # El usuario pidió ver el menú otra vez.
        if _es_pedir_opciones(pregunta):
            _txt, _tbl, _ops = _respuesta_opciones_grafico()
            _grabar_i("tema", _txt)
            return _resp_vaga(_txt, _tbl, _ops)

        # Todavía espera elegir el tema (1..7).
        if _fi == "tema":
            _tema_elegido = (_tema_grafico_desde_texto(pregunta)
                             or _detectar_tema_vago(pregunta))
            if not _tema_elegido:
                _txt, _tbl, _ops = _respuesta_opciones_grafico(
                    "No entendí, elige un número del 1 al 7")
                _grabar_i("tema", _txt)
                return _resp_vaga(_txt, _tbl, _ops)
            _tipo_elegido = (_detectar_tipo_grafico(pregunta) or _tipo_i
                             or _tipo_default_i(_tema_elegido))
            return _iniciar_tema_i(_tema_elegido, _tipo_elegido)

        # Ya hay tema: puede elegir subopción, dar el periodo o cambiar de tema.
        _tipo_actual = (_detectar_tipo_grafico(pregunta) or _tipo_i
                        or _tipo_default_i(_tema_i))
        _periodo_i = _periodo_en_respuesta_vago(pregunta)
        _opcion_sub = _opcion_submenu_grafico(_tema_i, pregunta)
        _tema_nombrado = (_tema_grafico_desde_texto(pregunta)
                          or _detectar_tema_vago(pregunta))
        _num_periodo = _periodo_desde_opcion(pregunta)
        if (_tema_nombrado and _tema_nombrado != _tema_i
                and not _opcion_sub and not _num_periodo):
            _nombre = _tema_nombrado.replace("_", " ")
            return _iniciar_tema_i(
                _tema_nombrado, _tipo_actual,
                aviso=f"Listo, cambiamos a {_nombre}.")

        if _fi == "subopcion":
            if not _opcion_sub:
                # Nombrar el mismo tema toma su opción principal; no se repite
                # la pregunta anterior ni se vuelve a ventas.
                if _tema_nombrado == _tema_i:
                    _opcion_sub = _GRAFICO_OPCION_DEFAULT.get(_tema_i)
                else:
                    _txt, _tbl, _ops = _respuesta_subopciones_grafico(_tema_i)
                    _aviso = ("No entendí, elige un número del 1 al "
                              + str(len(_GRAFICO_SUBOPCIONES[_tema_i])) + ".")
                    _grabar_i("subopcion", _aviso, tema=_tema_i, tipo=_tipo_actual)
                    return _resp_vaga(_aviso + " " + _txt, _tbl, _ops)
            if _opcion_sub in _GRAFICO_SIN_PERIODO:
                pregunta, _pend_vago = _resolver_i(
                    _tema_i, _opcion_sub, "", _tipo_actual)
            else:
                _txt, _tbl, _ops = _respuesta_periodo_grafico(_tema_i)
                _grabar_i("periodo", _txt, tema=_tema_i,
                          opcion=_opcion_sub, tipo=_tipo_actual)
                return _resp_vaga(_txt, _tbl, _ops)
        else:
            if not _periodo_i and not _num_periodo:
                _txt, _tbl, _ops = _respuesta_periodo_grafico(_tema_i)
                if _detectar_tipo_grafico(pregunta):
                    _aviso = ("Listo, el gráfico será en "
                              + ("barras horizontales" if _tipo_actual == "barras_h"
                                 else "líneas") + ".")
                else:
                    _aviso = "No entendí, elige una opción."
                _grabar_i("periodo", _aviso, tema=_tema_i,
                          opcion=_opcion_i, tipo=_tipo_actual)
                return _resp_vaga(_aviso + " " + _txt, _tbl, _ops)
            pregunta, _pend_vago = _resolver_i(
                _tema_i, _opcion_i or _GRAFICO_OPCION_DEFAULT.get(_tema_i),
                _periodo_i, _tipo_actual)

        _pend_intencion = None

    # ── Intención suelta de gráfico: se memoriza antes de preguntar el tema ────
    _conv_activa_ig = get_conversacion_activa(context["user_id"])
    if (not _pend_intencion and _es_solo_intencion_grafico(pregunta)
            and (_pedido_nuevo_detectado
                 or not (_conv_activa_ig and _conv_activa_ig.get("sql_generado")))):
        _txt_int, _tbl_int, _ops_int = _respuesta_opciones_grafico()
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "respuesta": _txt_int[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_int,
            pregunta_pendiente=_json_global.dumps({
                "handler": _PENDIENTE_INTENCION_GRAFICO_HANDLER,
                "tipo_grafico": _detectar_tipo_grafico(pregunta),
            }, ensure_ascii=False),
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _resp_vaga(_txt_int, _tbl_int, _ops_int)

    # ── Python-first: temas vagos ("ventas", "clientes", ...) antes de Gemini ─
    # El usuario solo nombró un tema: se pregunta qué quiere ver, sin filas ni
    # datos. La elección se guarda en pregunta_pendiente para el siguiente turno.
    import json as _json_vago
    _pend_raw_vago = (contexto_activo or {}).get("pregunta_pendiente")
    _pend_vago_leido = None
    if _pend_raw_vago:
        try:
            _cand_vago = _json_vago.loads(_pend_raw_vago)
            if (isinstance(_cand_vago, dict)
                    and _cand_vago.get("handler") == "tema_vago"):
                _pend_vago_leido = _cand_vago
        except (TypeError, ValueError):
            _pend_vago_leido = None
    # El flujo del gráfico ya puede haber dejado un pendiente resuelto arriba.
    if _pend_vago is None:
        _pend_vago = _pend_vago_leido

    _norm_vago = _re.sub(r"\s+", " ", _qt(pregunta).strip().lower())
    _es_reporte_vago = any(kw in _norm_vago for kw in _REPORTE_KEYWORDS)
    _ta_vago = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                if k != "reporte_conv"}

    def _guardar_turno_vago(texto_resp: str, pendiente: dict | None,
                            tema_resp: dict | None = None) -> None:
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "respuesta": (texto_resp or "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=tema_resp if tema_resp is not None else _ta_vago,
            pregunta_pendiente=(_json_vago.dumps(pendiente, ensure_ascii=False)
                                if pendiente else None),
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )

    # La intención de gráfico ya se resolvió arriba, en su propio flujo.

    _vago_resuelto = False
    _grafico_vago_resuelto = ""
    # Reporte/acción, pregunta completa o cambio de tema: el pendiente se descarta.
    # Si el pendiente ya trae un gráfico pedido, una frase como "dame los mejores
    # clientes" no debe descartarlo: solo añade el tema.
    # Un número suelto elige una opción del menú, NO cambia de tema: «ventas»
    # → «3» es «resumen de ventas de este mes», no «clientes».
    _tema_nuevo_vago = (None if _numero_opcion(pregunta, 7) is not None
                        else _detectar_tema_vago(pregunta))
    if _pend_vago and (
            _es_reporte_vago or accion
            or (_es_pregunta_completa_vaga(pregunta) and not _pend_vago.get("grafico"))
            or (_tema_nuevo_vago and _tema_nuevo_vago != _pend_vago.get("tema"))):
        upsert_contexto(context["user_id"], nuevo_turno=None,
                        tema_activo=_ta_vago, pregunta_pendiente=None)
        _pend_vago = None

    if _pend_vago:
        _grupo_pend = _pend_vago.get("tema")
        if _grupo_pend not in _VAGO_OPCIONES:
            _pend_vago = None
        elif _es_pedir_opciones(pregunta):
            _txt_ops, _tbl_ops, _ops_ops = _respuesta_opciones_vago(
                _grupo_pend, _periodo_en_respuesta_vago(pregunta) or "")
            _guardar_turno_vago(_txt_ops, _pend_vago)
            return _resp_vaga(_txt_ops, _tbl_ops, _ops_ops)
        else:
            _n_opcion = _numero_opcion(
                pregunta, len(_VAGO_OPCIONES.get(_grupo_pend, ())))
            _opcion_num = None
            # Un número del menú de periodo («3» = este mes) NO es la opción
            # temática con el mismo número («comparación»).
            if _n_opcion is not None and not _periodo_desde_opcion(pregunta):
                _opcion_num = _VAGO_OPCIONES[_grupo_pend][_n_opcion - 1][0]
            _opcion_vago = (_opcion_num or _pend_vago.get("opcion")
                            or _detectar_opcion_vago(pregunta, _grupo_pend))
            _periodo_vago = _periodo_en_respuesta_vago(pregunta)
            if _periodo_vago in ("mes_especifico", "rango"):
                _txt_extra = (
                    "¿Qué mes? (ej.: octubre)"
                    if _periodo_vago == "mes_especifico"
                    else "¿Del qué día al qué día? (ej.: del 1 al 15 de noviembre)"
                )
                _guardar_turno_vago(_txt_extra, {
                    "handler": "tema_vago", "tema": _grupo_pend,
                    "opcion": _opcion_vago,
                    "grafico": bool(_pend_vago.get("grafico")),
                    "tipo_grafico": _pend_vago.get("tipo_grafico") or "",
                })
                return _resp_vaga(_txt_extra)

            # Si en este turno pide "grafico de barras", actualiza el tipo sin
            # perder la intención de gráfico guardada en el turno anterior.
            _tipo_grafico_vago = (_detectar_tipo_grafico(pregunta)
                                  or _pend_vago.get("tipo_grafico") or "")
            _con_grafico_vago = bool(_pend_vago.get("grafico"))
            _validas_pend = {op for op, _, _ in _VAGO_OPCIONES[_grupo_pend]}

            # "de noviembre" (solo periodo) se entiende como resumen de ese periodo.
            if (not _opcion_vago and _periodo_vago
                    and "resumen" in _validas_pend):
                _opcion_vago = "resumen"

            if not _opcion_vago:
                _txt_ops, _tbl_ops, _ops_ops = _respuesta_opciones_vago(_grupo_pend)
                _txt_vago = "No entendí esa opción. " + _txt_ops
                _guardar_turno_vago(_txt_vago, {
                    "handler": "tema_vago", "tema": _grupo_pend,
                    "opcion": None, "confundido": True,
                })
                return _resp_vaga(_txt_vago, _tbl_ops, _ops_ops)

            if _grupo_pend == "ventas" and _opcion_vago == "credito":
                _resp_cr_vago = _respuesta_credito_pendiente_vago(
                    context, max_rows, start_time)
                _pend_cr_vago = _armar_pendiente_resultado(
                    _resp_cr_vago, ["tabla"],
                    sujeto="las ventas al crédito por cobrar", categoria="ventas")
                _guardar_turno_vago(_resp_cr_vago.get("respuesta", ""), _pend_cr_vago)
                return _resp_cr_vago

            _sin_periodo_vago = _opcion_vago in _VAGO_SIN_PERIODO.get(_grupo_pend, ())
            if not _periodo_vago and not _sin_periodo_vago:
                _txt_vago, _tbl_vago, _ops_vago = _pregunta_periodo_vago(
                    _grupo_pend, _opcion_vago)
                _guardar_turno_vago(_txt_vago, {
                    "handler": "tema_vago", "tema": _grupo_pend,
                    "opcion": _opcion_vago,
                    "grafico": _con_grafico_vago,
                    "tipo_grafico": _tipo_grafico_vago,
                })
                return _resp_vaga(_txt_vago, _tbl_vago, _ops_vago)

            if _grupo_pend == "clientes" and _opcion_vago == "mas_compran":
                _resp_top_vago = _respuesta_top_clientes_vago(
                    context, max_rows, start_time, _periodo_vago or "",
                    con_grafico=_con_grafico_vago,
                    tipo_grafico=_tipo_grafico_vago or "lineas")
                _pend_top_vago = _resp_top_vago.get("pendiente_resultado") or _armar_pendiente_resultado(
                    _resp_top_vago, ["tabla", "comparacion"] if _con_grafico_vago
                    else ["tabla", "grafico", "comparacion"],
                    sujeto="los clientes que más compraron", categoria="clientes")
                _ta_top = {k: v for k, v in _ta_vago.items() if k != "reporte_conv"}
                _ta_top.update({
                    "categoria": "clientes", "sql": _resp_top_vago.get("sql") or "",
                    "periodo": _resp_top_vago.get("periodo") or "",
                    "periodo_etiqueta": _resp_top_vago.get("periodo_etiqueta") or "",
                    "fecha_inicio": _resp_top_vago.get("fecha_inicio") or "",
                    "fecha_fin": _resp_top_vago.get("fecha_fin") or "",
                    "idclientes": _resp_top_vago.get("idclientes") or [],
                })
                _guardar_turno_vago(_resp_top_vago.get("respuesta", ""),
                                    _pend_top_vago, tema_resp=_ta_top)
                return _resp_top_vago

            if _grupo_pend == "clientes" and _opcion_vago in ("nuevos", "total"):
                if _opcion_vago == "nuevos":
                    _rango_cn4 = _rango_desde_etiqueta(_periodo_vago)
                    if not _rango_cn4:
                        _txt_cn4, _tbl_cn4, _ops_cn4 = _respuesta_periodo_grafico("clientes")
                        _guardar_turno_vago(_txt_cn4, _pend_vago)
                        return _resp_vaga(_txt_cn4, _tbl_cn4, _ops_cn4)
                    _resp_cn4 = _respuesta_clientes_nuevos(
                        context, pregunta, _rango_cn4[0], _rango_cn4[1],
                        _rango_cn4[2], start_time, max_rows, _con_grafico_vago)
                else:
                    _resp_cn4 = _respuesta_clientes_tengo(
                        context, "cuantos clientes tengo", start_time)
                if (_con_grafico_vago and _resp_cn4.get("columnas")
                        and _resp_cn4.get("filas")):
                    _resp_cn4["mostrar"] = "grafico"
                    _resp_cn4["tiene_grafico"] = True
                    _resp_cn4["grafico_tipo"] = (
                        "lineas" if str(_tipo_grafico_vago).lower() in ("lineas", "lineal")
                        else "barras_h")
                    _resp_cn4["grafico_solicitado"] = True
                _ta_cn4 = _tema_activo_clientes_nuevos(_ta_vago, _resp_cn4)
                _pend_cn4 = _resp_cn4.get("pendiente_resultado") or _armar_pendiente_resultado(
                    _resp_cn4, ["tabla", "comparacion"] if _con_grafico_vago
                    else ["tabla", "grafico", "comparacion"],
                    sujeto="los clientes nuevos", categoria="clientes_nuevos")
                if _pend_cn4:
                    _guardar_turno_vago(_resp_cn4.get("respuesta", ""), _pend_cn4,
                                        tema_resp=_ta_cn4)
                return _resp_cn4

            if _grupo_pend == "ventas" and _opcion_vago == "productos":
                _resp_tp_vago = _respuesta_top_productos_vago(
                    context, max_rows, start_time, _periodo_vago or "")
                _pend_tp_vago = _armar_pendiente_resultado(
                    _resp_tp_vago, ["tabla", "grafico", "comparacion"],
                    sujeto="los productos más vendidos", categoria="productos")
                _guardar_turno_vago(_resp_tp_vago.get("respuesta", ""), _pend_tp_vago)
                return _resp_tp_vago

            pregunta = _pregunta_concreta_vaga(
                _grupo_pend, _opcion_vago, _periodo_vago or "")
            _guardar_turno_vago("", None)
            _pend_vago = None
            _vago_resuelto = True
            # La petición de gráfico se hizo antes de concretar la pregunta;
            # conservarla aquí evita que se pierda al reescribir el texto.
            _grafico_vago_resuelto = _tipo_grafico_vago or "lineas"

    # ── Año completo (hasta hoy), con tabla mensual y gráfico si se pidió ─────
    # Se coloca después del flujo vagos para que "gráfico → ventas → todo el año"
    # llegue aquí con la intención de gráfico ya resuelta.
    if (_es_anio(pregunta) and not accion and not _es_reporte_vago
            and not _es_clientes_nuevos(pregunta_original)):
        _con_grafico_anual = bool(
            _grafico_vago_resuelto
            or any(k in _qt(pregunta_original).lower() for k in (
                "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
        )
        return _respuesta_resumen_anual(
            context, pregunta, max_rows, start_time, _con_grafico_anual)

    # Ranking de clientes: «compró más» va por MONTO; «hizo más compras»
    # va por NÚMERO de compras. Sin periodo en la frase se reutiliza el
    # periodo activo (el usuario sigue hablando de los mismos datos).
    _rank_mc = (_es_ranking_clientes(pregunta_original)
                or ("monto" if _es_mejores_clientes(pregunta_original) else None))
    if (not _pend_vago and not _vago_resuelto and not accion
            and not _es_reporte_vago and _rank_mc):
        _per_mc = _periodo_en_respuesta_vago(pregunta)
        if not _per_mc:
            _ta_rank = ((contexto_activo or {}).get("tema_activo") or {})
            _per_mc = (_ta_rank.get("periodo_etiqueta")
                       or _ta_rank.get("periodo") or None)
        if not _per_mc:
            _txt_mc, _tbl_mc, _ops_mc = _pregunta_periodo_vago(
                "clientes", "mas_compran")
            _guardar_turno_vago(_txt_mc, {
                "handler": "tema_vago", "tema": "clientes", "opcion": "mas_compran",
            })
            return _resp_vaga(_txt_mc, _tbl_mc, _ops_mc)
        _por_cantidad_mc = _rank_mc == "cantidad"
        _resp_mc = _respuesta_top_clientes_vago(
            context, max_rows, start_time, _per_mc,
            por_cantidad=_por_cantidad_mc)
        _pend_mc = _resp_mc.get("pendiente_resultado") or _armar_pendiente_resultado(
            _resp_mc, ["tabla", "grafico", "comparacion"],
            sujeto=("los clientes que hicieron más compras" if _por_cantidad_mc
                    else "los clientes que más compraron"), categoria="clientes")
        _ta_mc = {k: v for k, v in _ta_vago.items() if k != "reporte_conv"}
        _ta_mc.update({
            "categoria": "clientes", "sql": _resp_mc.get("sql") or "",
            "periodo": _resp_mc.get("periodo") or "",
            "periodo_etiqueta": _resp_mc.get("periodo_etiqueta") or "",
            "fecha_inicio": _resp_mc.get("fecha_inicio") or "",
            "fecha_fin": _resp_mc.get("fecha_fin") or "",
            "idclientes": _resp_mc.get("idclientes") or [],
        })
        _guardar_turno_vago(_resp_mc.get("respuesta", ""), _pend_mc,
                            tema_resp=_ta_mc)
        return _resp_mc

    if (not _pend_vago and not _vago_resuelto and not accion
            and not _es_reporte_vago):
        _tema_vago = _detectar_tema_vago(pregunta)
        if _tema_vago:
            _txt_vago, _tbl_vago, _ops_vago = _respuesta_opciones_vago(_tema_vago)
            _guardar_turno_vago(_txt_vago, {
                "handler": "tema_vago", "tema": _tema_vago, "opcion": None,
            })
            return _resp_vaga(_txt_vago, _tbl_vago, _ops_vago)

    # ── Python-first: crédito pendiente y top productos (sin Gemini) ────────
    if (not accion and not _es_reporte_vago and not _pend_vago
            and _es_credito_pendente(pregunta)):
        _resp_cr_directa = _respuesta_credito_pendiente_vago(
            context, max_rows, start_time)
        _pend_cr_directa = _armar_pendiente_resultado(
            _resp_cr_directa, ["tabla"],
            sujeto="las ventas al crédito por cobrar", categoria="ventas")
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_cr_directa.get("respuesta", "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_vago,
            pregunta_pendiente=(_json_global.dumps(_pend_cr_directa, ensure_ascii=False)
                                if _pend_cr_directa else None),
        )
        return _resp_cr_directa

    # ── Python-first: cobranzas (ingreso + detcajaing) ───────────────────────
    if (not accion and not _es_reporte_vago and not _pend_vago
            and _es_cobranza(pregunta)):
        _resp_cob = _respuesta_cobranza_vago(
            context, max_rows, start_time,
            _periodo_en_respuesta_vago(pregunta) or "", pregunta)
        _pend_cob = _armar_pendiente_resultado(
            _resp_cob, ["tabla"],
            sujeto="las cobranzas", categoria="cobranzas")
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_cob.get("respuesta", "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_vago,
            pregunta_pendiente=(_json_global.dumps(_pend_cob, ensure_ascii=False)
                                if _pend_cob else None),
        )
        return _resp_cob

    if (not accion and not _es_reporte_vago and not _pend_vago
            and any(k in _norm_vago for k in ("mas vendidos", "productos top", "top productos"))):
        _resp_tp_directa = _respuesta_top_productos_vago(
            context, max_rows, start_time, _periodo_en_respuesta_vago(pregunta) or "")
        _pend_tp_directa = _armar_pendiente_resultado(
            _resp_tp_directa, ["tabla", "grafico", "comparacion"],
            sujeto="los productos más vendidos", categoria="productos")
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_tp_directa.get("respuesta", "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_vago,
            pregunta_pendiente=(_json_global.dumps(_pend_tp_directa, ensure_ascii=False)
                                if _pend_tp_directa else None),
        )
        return _resp_tp_directa

    # ── Python-first: periodos simples (sin llamar a Gemini) ────────────────
    # Preguntas fijas reconocidas: hoy, esta semana, este mes, mes pasado y
    # meses concretos. SQL determinista, filtro de sucursal y tope de hoy.
    _per_simple = _detectar_periodo_simple(pregunta)
    if (_per_simple and not accion
            and _RE_PERIODO_SIMPLE.match(_qt(pregunta.strip()))):
        _ps_ini, _ps_fin, _ps_etq, _ps_gran = _per_simple
        _ps_sql = _sql_periodo_simple(_ps_ini, _ps_fin, context, max_rows)
        try:
            _ps_cols, _ps_rows = _revalidar_y_ejecutar(_ps_sql, context, max_rows, pregunta)
            if not _ps_rows and _ps_gran == "rango":
                return _resp_vaga(
                    "Los registros empiezan en julio de 2026. "
                    "¿Quieres consultar desde julio hasta hoy?"
                )
            _ps_tot = calcular_totales_y_kpis(_ps_cols, _ps_rows)
            _ps_cat = "financiero"
            _ps_resp = _fallback_texto_natural(
                pregunta, _ps_cols, _ps_rows, _ps_tot, _ps_cat, "", context=context
            )
            _ps_resp = _limpiar_texto_respuesta(_ps_resp, pregunta, len(_ps_rows))
            _ps_grafico = bool(
                _grafico_vago_resuelto
                or any(k in _qt(pregunta_original).lower() for k in (
                    "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
            )
            _ps_tipo_grafico = (_grafico_vago_resuelto
                                or ("lineas" if "linea" in _qt(pregunta_original).lower()
                                    else "barras"))
            _ps_elapsed = round((time.time() - start_time) * 1000, 2)
            _ps_log = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_ps_sql, estado="OK", filas_devueltas=len(_ps_rows),
                tiempo_ejecucion_ms=_ps_elapsed, categoria=_ps_cat,
                explicacion=f"ventas de {_ps_etq} por día en la sucursal",
                resumen=_ps_resp,
            )
            if _ps_rows and _ps_log and _ps_log > 0:
                crear_conversacion(context["user_id"], _ps_log)
            _ta_ps = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                      if k != "reporte_conv"}
            _pend_ps = _armar_pendiente_resultado(
                {"respuesta": _ps_resp, "columnas": _ps_cols, "filas": _ps_rows,
                 "total_filas": len(_ps_rows), "totales": _ps_tot, "log_id": _ps_log},
                ["tabla", "grafico", "comparacion"],
                sujeto=f"las ventas de {_ps_etq}", categoria=_ps_cat)
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _ps_resp[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo={**_ta_ps, "categoria": _ps_cat, "sql": _ps_sql,
                             "fecha_inicio": str(_ps_ini), "fecha_fin": str(_ps_fin),
                             "periodo_etiqueta": _ps_etq, "granularidad": _ps_gran,
                             "columnas": _ps_cols, "filas_devueltas": len(_ps_rows),
                             "grafico_tipo": _ps_tipo_grafico if _ps_grafico else "ninguno",
                             "grafico_activo": bool(_ps_grafico and _ps_rows)},
                pregunta_pendiente=(_json_global.dumps(_pend_ps, ensure_ascii=False)
                                    if _pend_ps else None),
            )
            return {
                "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
                "pendiente_resultado": _pend_ps,
                "explicacion": f"Ventas de {_ps_etq} por día", "respuesta": _ps_resp,
                "mostrar": "grafico" if _ps_grafico else "texto",
                "mostrar_tabla": _ps_grafico, "ofrecer_reporte": False,
                "sugerencia": None, "puede_generar_reporte": bool(_ps_rows),
                "plantilla_disponible": None,
                "sql": _ps_sql if context["is_admin"] else None,
                "columnas": _ps_cols, "filas": _ps_rows, "total_filas": len(_ps_rows),
                "tiempo_ms": _ps_elapsed, "sucursal": context["sucursal_nombre"],
                "max_rows_alcanzado": len(_ps_rows) >= max_rows,
                "totales": _ps_tot, "tiene_grafico": _ps_grafico,
                "grafico_tipo": _ps_tipo_grafico if _ps_grafico else "ninguno",
                "grafico_solicitado": _ps_grafico, "opciones": None,
                "log_id": _ps_log,
                "columnas_opcionales": [], "preguntas_relacionadas": [],
            }
        except Exception as _e_ps:
            logger.warning("Python-first periodo simple falló, siguiendo a Gemini: %s", _e_ps)

    # ── Python-first: "últimas N ventas/compras/clientes" ────────────────────
    # SQL determinista: el filtro de sucursal va como literal porque sql_guard
    # no acepta marcadores %s para verificar el aislamiento de no-admin.
    _m_ultimas = _RE_ULTIMAS_N.match(_qt(pregunta.strip()))
    if _m_ultimas:
        _n_txt = _m_ultimas.group("n_antes") or _m_ultimas.group("n_despues")
        _n_explicita = bool(_n_txt)
        _un_n = int(_n_txt) if _n_txt else 10
        _un_n = max(1, min(_un_n, max_rows))
        _un_cat = _m_ultimas.group("categoria").lower()
        _un_sing = _un_cat.rstrip("s")
        _un_suc = ""
        if not context.get("is_admin") and context.get("sucursal_id"):
            _un_suc = f" AND {{alias}}.idsucursal = {int(context['sucursal_id'])}"

        if _un_sing in ("venta", "factura", "boleta", "comprobante"):
            _un_alias = "f"
            _un_doc = (" AND f.documen = 'FAC'" if _un_sing == "factura"
                       else " AND f.documen = 'BOL'" if _un_sing == "boleta"
                       else " AND f.documen IN ('FAC', 'BOL')")
            _un_sql = "\n".join([
                "SELECT DATE_FORMAT(f.fecha, '%d/%m/%Y') AS fecha,",
                "       f.documen AS tipo_comprobante,",
                "       CONCAT(f.serie, '-', LPAD(f.numero, 8, '0')) AS numero_comprobante,",
                "       CONCAT(c.nombre, ' ', COALESCE(c.apellidos, '')) AS cliente,",
                "       f.total AS total",
                "FROM factura f",
                "LEFT JOIN clientes c ON c.idcliente = f.idcliente",
                "WHERE f.estado != 'ANU'"
                + " AND DATE(f.fecha) <= CURDATE()"
                + _un_doc + _un_suc.format(alias=_un_alias),
                "ORDER BY f.fecha DESC, f.idfactura DESC",
                f"LIMIT {_un_n}",
            ])
            _un_categoria = "ventas"
            _un_cat_txt = _un_cat
        elif _un_sing == "compra":
            _un_sql = "\n".join([
                "SELECT DATE_FORMAT(c.fecemi, '%d/%m/%Y') AS fecha,",
                "       pr.razonsocial AS proveedor,",
                "       CONCAT(c.serie, '-', LPAD(c.numero, 8, '0')) AS numero_comprobante,",
                "       c.total AS total",
                "FROM compras c",
                "LEFT JOIN proveedor pr ON pr.idprovee = c.idprovee",
                "WHERE DATE(c.fecemi) <= CURDATE()" + _un_suc.format(alias="c"),
                "ORDER BY c.fecemi DESC, c.idcompra DESC",
                f"LIMIT {_un_n}",
            ])
            _un_categoria = "compras"
            _un_cat_txt = _un_cat
        else:  # clientes: la tabla clientes no tiene columna idsucursal
            _un_sql = "\n".join([
                "SELECT DATE_FORMAT(cl.fecha_crea, '%d/%m/%Y') AS fecha_registro,",
                "       CONCAT(cl.nombre, ' ', COALESCE(cl.apellidos, '')) AS cliente,",
                "       cl.ruc, cl.distrito, cl.idcliente",
                "FROM clientes cl",
                "WHERE DATE(cl.fecha_crea) <= CURDATE()",
                "ORDER BY cl.fecha_crea DESC, cl.idcliente DESC",
                f"LIMIT {_un_n}",
            ])
            _un_categoria = "clientes"
            _un_cat_txt = _un_cat

        try:
            _un_cols, _un_rows = _revalidar_y_ejecutar(_un_sql, context, max_rows)
            _un_rc = len(_un_rows)
            _un_elapsed = round((time.time() - start_time) * 1000, 2)
            _un_es_cliente = _un_cat_txt.startswith("cliente")
            _un_art = "los últimos" if _un_es_cliente else "las últimas"
            if _n_explicita or _un_categoria == "ventas":
                _un_pref = ""
            else:
                _un_pref = ("No indicaste cuántos; te muestro " if _un_es_cliente
                            else "No indicaste cuántas; te muestro ")
            _un_resp = (
                f"{_un_pref}{'Estos son' if _un_es_cliente else 'Estas son'} "
                f"{_un_art} {_un_n} {_un_cat_txt} "
                "(de la más reciente a la más antigua)."
            )
            if _un_cat_txt.startswith("cliente"):
                _un_resp += " La tabla clientes no tiene columna de sucursal, así que no hay filtro por sede."
            if _un_rc == 0:
                _un_resp += " No encontré registros con esos criterios."
            if _un_categoria == "ventas" and not _n_explicita:
                _un_resp += " ¿Quieres ver más o filtrar por fecha?"
            else:
                _un_resp += " ¿Lo quieres también en gráfico o comparado con el periodo anterior?"
            _un_log_id = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_un_sql, estado="OK", filas_devueltas=_un_rc,
                tiempo_ejecucion_ms=_un_elapsed, categoria=_un_categoria,
                resumen=_un_resp,
            )
            if _un_rc > 0 and _un_log_id and _un_log_id > 0:
                crear_conversacion(context["user_id"], _un_log_id)
            _ta_un = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                      if k != "reporte_conv"}
            _un_totales = calcular_totales_y_kpis(_un_cols, _un_rows)
            _pend_un = _armar_pendiente_resultado(
                {"respuesta": _un_resp, "columnas": _un_cols, "filas": _un_rows,
                 "total_filas": _un_rc, "totales": _un_totales, "log_id": _un_log_id},
                ["tabla", "grafico", "comparacion"],
                sujeto=f"las últimas {_un_n} {_un_cat_txt}", categoria=_un_categoria)
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _un_resp[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo={**_ta_un, "categoria": _un_categoria, "sql": _un_sql,
                             "columnas": _un_cols, "filas_devueltas": _un_rc},
                pregunta_pendiente=(_json_global.dumps(_pend_un, ensure_ascii=False)
                                    if _pend_un else None),
            )
            return {
                "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
                "pendiente_resultado": _pend_un,
                "explicacion": f"Últimas {_un_n} {_un_cat_txt}", "respuesta": _un_resp,
                "mostrar": "tabla", "mostrar_tabla": True, "ofrecer_reporte": False,
                "sugerencia": None, "puede_generar_reporte": _un_rc > 0,
                "plantilla_disponible": None,
                "sql": _un_sql if context["is_admin"] else None,
                "columnas": _un_cols, "filas": _un_rows, "total_filas": _un_rc,
                "tiempo_ms": _un_elapsed, "sucursal": context["sucursal_nombre"],
                "max_rows_alcanzado": _un_rc >= max_rows,
                "totales": _un_totales,
                "tiene_grafico": False, "log_id": _un_log_id,
                "columnas_opcionales": [], "preguntas_relacionadas": [],
            }
        except Exception as _e_un:
            logger.warning("Python-first últimas N falló, siguiendo flujo normal: %s", _e_un)

    # ── Pre-checks Python (cancelar / plantilla) antes de llamar a Gemini ────
    _norm_pre = pregunta.strip().lower().rstrip(".")

    _ta_cancel_check = (contexto_activo or {}).get("tema_activo") or {}
    if _norm_pre in _CANCELAR and (conv or _ta_cancel_check.get("reporte_conv")):
        if conv:
            actualizar_conversacion(conv["id"], estado="cancelado")
        if "reporte_conv" in _ta_cancel_check:
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo={k: v for k, v in _ta_cancel_check.items() if k != "reporte_conv"},
                            pregunta_pendiente=None)
        return {
            "success": True,
            "tipo_respuesta": "cancelado",
            "respuesta": "Entendido, cancelé el reporte. ¿En qué más puedo ayudarte?",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": conv["log_id"] if conv else None,
        }

    # ── Parte 2: descarga y plantillas por texto (después de la vista previa) ──
    def _resp_texto_p2(texto: str, log_id=None) -> dict:
        return {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": texto,
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False,
            "log_id": log_id,
        }

    def _diseno_conv_p2(conversacion: dict) -> dict | None:
        if not conversacion.get("diseno_json"):
            return None
        try:
            return _json.loads(conversacion["diseno_json"])
        except Exception:
            return None

    _ta_p2 = (contexto_activo or {}).get("tema_activo") or {}
    _pendiente_nombre_pt = _ta_p2.get("guardar_plantilla_pendiente")

    # (a) Flujo de guardado de plantilla: confirmación → nombre → guardado
    # El guardado de plantilla tiene prioridad aunque quede estado de wizard activo.
    if isinstance(_pendiente_nombre_pt, dict):
        _log_pt_actual = conv["log_id"] if conv else None
        _nombre_pt = pregunta.strip().strip('"«»').strip()[:60]
        _norm_pt = _qt(_nombre_pt.lower())
        if not _nombre_pt or any(w in _norm_pt for w in ("cancela", "cancelar", "olvidalo")):
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in _ta_p2.items()
                             if k != "guardar_plantilla_pendiente"},
                pregunta_pendiente=None,
            )
            return _resp_texto_p2("No guardé la plantilla. Dime «guárdalo como plantilla» si quieres intentarlo de nuevo.",
                                  _log_pt_actual)
        _afirma_pt = _norm_pt in (_AFIRMATIVAS_RESPONDIDO | _AFIRMATIVAS_VISTAPREVIA)
        if _afirma_pt and not _pendiente_nombre_pt.get("solicitado_nombre"):
            # El usuario confirmó: ahora sí pedimos el nombre (flujo tras "en excel").
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta,
                             "respuesta": "¿Qué nombre le pongo a la plantilla?"},
                tema_activo={**_ta_p2, "guardar_plantilla_pendiente": {
                    **_pendiente_nombre_pt, "solicitado_nombre": True}},
                pregunta_pendiente=None,
            )
            return _resp_texto_p2("¿Qué nombre le pongo a la plantilla?", _log_pt_actual)
        _diseno_guardar = dict(_pendiente_nombre_pt.get("diseno") or {})
        _diseno_guardar["titulo"] = _nombre_pt
        _id_pt = guardar_o_actualizar_plantilla(
            user_id=context["user_id"],
            categoria=_pendiente_nombre_pt.get("categoria") or "",
            firma=_pendiente_nombre_pt.get("firma") or "",
            nombre=_limpiar_titulo_plantilla(_nombre_pt),
            diseno=_diseno_guardar,
            pregunta=_pendiente_nombre_pt.get("pregunta") or "",
        )
        upsert_contexto(
            context["user_id"], nuevo_turno=None,
            tema_activo={k: v for k, v in _ta_p2.items()
                         if k != "guardar_plantilla_pendiente"},
            pregunta_pendiente=None,
        )
        _msg_pt = (f"Guardé la plantilla «{_nombre_pt}». Puedes usarla diciendo «usa mi plantilla {_nombre_pt}»."
                   if _id_pt and _id_pt > 0
                   else "No pude guardar la plantilla. Inténtalo de nuevo.")
        return _resp_texto_p2(_msg_pt, _log_pt_actual)

    # (b) "guárdalo como plantilla" → pedir el nombre
    _pide_guardar_pt = any(k in _qt(pregunta.lower()) for k in (
        "guarda lo como plantilla", "guardalo como plantilla",
        "guardar como plantilla", "guárdalo como plantilla",
        "guarda como plantilla", "salvalo como plantilla",
    ))
    if (_pide_guardar_pt and conv and conv.get("estado") in ("vista_previa", "generado")
            and not isinstance(_ta_p2.get("reporte_conv"), dict)):
        _cols_pt = []
        try:
            _log_pt = get_log_by_id(conv["log_id"])
            if _log_pt:
                _cols_pt, _ = _revalidar_y_ejecutar(_log_pt["sql_generado"], context, max_rows)
        except Exception:
            _cols_pt = []
        if not _cols_pt:
            _cols_pt = list((_diseno_conv_p2(conv) or {}).get("columnas") or [])
        _diseno_pt = _diseno_conv_p2(conv) or diseno_por_defecto(
            "", _cols_pt, conv.get("explicacion") or ""
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta,
                         "respuesta": "¿Qué nombre le pongo a la plantilla?"},
            tema_activo={**_ta_p2, "guardar_plantilla_pendiente": {
                "firma": "|".join(sorted(_cols_pt)),
                "categoria": _log_pt.get("categoria") or "" if _log_pt else "",
                "diseno": _diseno_pt,
                "pregunta": _log_pt.get("pregunta") or "" if _log_pt else "",
                "solicitado_nombre": True,
            }},
            pregunta_pendiente=None,
        )
        return _resp_texto_p2("¿Qué nombre le pongo a la plantilla?", conv["log_id"])

    # (c) "usa mi plantilla X" → aplicar el diseño guardado a la consulta activa
    _pide_usar_pt = any(k in _qt(pregunta.lower()) for k in (
        "usa mi plantilla", "usar mi plantilla", "usa la plantilla",
        "usar la plantilla", "usa mi reporte guardado",
    ))
    if _pide_usar_pt and not isinstance(_ta_p2.get("reporte_conv"), dict):
        _lista_usar = listar_plantillas(context["user_id"])
        _tn_usar = _qt(pregunta.lower())
        _nombre_bus = _tn_usar.split("plantilla", 1)[-1].split("reporte guardado", 1)[-1]
        _nombre_bus = _nombre_bus.strip().strip('"«».,').strip()
        _coinc = [
            p for p in _lista_usar
            if (not _nombre_bus
                or _qt((p.get("nombre") or "").lower()) == _qt(_nombre_bus.lower())
                or _qt(_nombre_bus.lower()) in _qt((p.get("nombre") or "").lower()))
        ]
        if not _coinc:
            _msg = ("No encontré esa plantilla. Di «mis plantillas» para ver las que tienes guardadas."
                    if _lista_usar else
                    "No tienes plantillas guardadas todavía. Di «guárdalo como plantilla» después de generar un reporte.")
            return _resp_texto_p2(_msg, conv["log_id"] if conv else None)
        if len(_coinc) > 1:
            _nombres = ", ".join(f"«{p['nombre']}»" for p in _coinc)
            return _resp_texto_p2(f"Hay varias plantillas que coinciden: {_nombres}. Escribe el nombre exacto.",
                                  conv["log_id"] if conv else None)
        if not conv or conv.get("estado") not in ("vista_previa", "generado"):
            return _resp_texto_p2(
                f"Encontré la plantilla «{_coinc[0]['nombre']}». Haz una consulta de datos y luego dime «usa mi plantilla {_coinc[0]['nombre']}»."
            )
        _pt_elegida = _coinc[0]
        try:
            _log_upt = get_log_by_id(conv["log_id"])
            _cols_upt, _rows_upt = _revalidar_y_ejecutar(
                _log_upt["sql_generado"], context, max_rows
            )
            _cols_upe, _rows_upe, _ = _enriquecer_filas(
                _log_upt.get("categoria") or "", _cols_upt, _rows_upt,
                sucursal_id=context.get("sucursal_id"),
                is_admin=context.get("is_admin", False),
            )
        except Exception as _e_upt:
            logger.error("usa_plantilla: no se pudo re-ejecutar: %s", _e_upt)
            return _resp_texto_p2("No pude aplicar la plantilla. Intenta de nuevo.", conv["log_id"])
        _diseno_upt = dict(_pt_elegida.get("diseno") or {})
        actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_upt)
        _tot_upt = calcular_totales_y_kpis(_cols_upe, _rows_upe)
        _cls_upt = _TIPOS_REPORTE.get(_log_upt.get("categoria") or "", ReporteFinanciero)
        _hall_upt = _cls_upt().hallazgos(_cols_upe, _rows_upe) if _rows_upe else ""
        _vista_upt = construir_vista_previa(_diseno_upt, _cols_upe, _rows_upe, _tot_upt, _hall_upt)
        _vista_upt["tipo_grafico"] = _diseno_upt.get("tipo_grafico", "ninguno")
        return {
            "success": True, "tipo_respuesta": "vista_previa",
            "respuesta": f"Apliqué la plantilla «{_pt_elegida['nombre']}». ¿La descargo en PDF o Excel?",
            "vista_previa": _vista_upt, "puede_generar_reporte": False,
            "sugerencia": None, "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": len(_rows_upe),
            "totales": {}, "tiene_grafico": _vista_upt["tipo_grafico"] != "ninguno",
            "log_id": conv["log_id"], "reporte_conv_vp": True,
        }

    # (d) "en pdf", "en excel", "pdf sin gráfico", "excel solo la tabla", "descárgalo"
    _desc_p2 = _intencion_descarga(pregunta)
    if (_desc_p2 and conv and conv.get("estado") in ("vista_previa", "generado")
            and not isinstance(_ta_p2.get("reporte_conv"), dict)):
        if _desc_p2["ambiguo"]:
            _ta_amb = dict(_ta_p2)
            if _desc_p2["grafico"] is not None:
                _ta_amb["preferencia_grafico"] = _desc_p2["grafico"]
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_amb, pregunta_pendiente=None)
            return _resp_texto_p2("¿En PDF o Excel?", conv["log_id"])
        _log_d = get_log_by_id(conv["log_id"])
        if not _log_d:
            return _resp_texto_p2("No encontré los datos de ese reporte. Haz la consulta de nuevo.",
                                  conv["log_id"])
        try:
            _cols_d, _rows_d = _revalidar_y_ejecutar(_log_d["sql_generado"], context, max_rows)
        except Exception as _e_d:
            logger.error("descarga_por_texto: re-ejecución falló: %s", _e_d)
            return _resp_texto_p2("No pude recuperar los datos. Intenta de nuevo.", conv["log_id"])
        _diseno_d = _diseno_conv_p2(conv)
        _modelo_d = (_modelo_reporte_desde_texto(pregunta)
                     or _ta_p2.get("modelo_reporte")
                     or (_diseno_d or {}).get("modelo"))
        _diseno_d = _aplicar_modelo_a_diseno(_diseno_d, _modelo_d, _desc_p2["grafico"])
        _grafico_gen_d = _desc_p2["grafico"]
        if _modelo_d == "listado":
            _grafico_gen_d = False  # el listado es solo tabla: sin totales ni gráfico
        try:
            _archivos_d = _generar_archivos_reporte(
                _log_d, context, _cols_d, _rows_d, max_rows,
                diseno=_diseno_d, incluir_grafico=_grafico_gen_d,
            )
        except Exception as _e_gen:
            logger.error("descarga_por_texto: generación falló: %s", _e_gen)
            return _resp_texto_p2("No pude generar el archivo. Intenta de nuevo.", conv["log_id"])
        actualizar_conversacion(conv["id"], estado="generado", diseno=_diseno_d)
        _con_grafico = _desc_p2["grafico"]
        if _modelo_d == "listado":
            _con_grafico = False
        if _con_grafico is None:
            _con_grafico = _ta_p2.get("preferencia_grafico")
        if _con_grafico is None:
            _con_grafico = bool(
                (_diseno_d.get("secciones") or {}).get("grafico")
                and _diseno_d.get("tipo_grafico") not in (None, "", "ninguno")
            )
        if "preferencia_grafico" in _ta_p2:
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in _ta_p2.items() if k != "preferencia_grafico"},
                pregunta_pendiente=None,
            )
        _fmt = _desc_p2["formato"]
        _pref = "pdf" if _fmt == "pdf" else "excel"
        _pref_salida = f"{_pref}_grafico" if _con_grafico else _pref
        _archivo_d = {
            f"{_pref_salida}_url": _archivos_d.get(f"{_pref_salida}_url"),
            f"{_pref_salida}_nombre": _archivos_d.get(f"{_pref_salida}_nombre"),
        }
        _etiqueta = "PDF" if _fmt == "pdf" else "Excel"
        _detalle = " con gráfico" if _con_grafico else " sin gráfico"
        # Marcar el guardado como pendiente ANTES de responder: el bloque posterior
        # era inalcanzable y hacía que «sí» cayera en el flujo de generar_reporte.
        try:
            _ta_pt_desc = dict(_ta_p2)
            _ta_pt_desc["guardar_plantilla_pendiente"] = {
                "firma": "|".join(sorted(_cols_d)),
                "nombre": _limpiar_titulo_plantilla(
                    _diseno_d.get("titulo") or _log_d.get("explicacion") or "Reporte"
                ),
                "categoria": _log_d.get("categoria") or "",
                "pregunta": _log_d.get("pregunta") or "",
                "diseno": _diseno_d,
                "solicitado_nombre": False,
            }
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_pt_desc, pregunta_pendiente=None)
        except Exception as _e_pt_desc:
            logger.warning("descarga_por_texto: no se pudo marcar plantilla pendiente: %s", _e_pt_desc)
        return {
            "success": True, "tipo_respuesta": "reporte_generado",
            "respuesta": f"Listo, aquí tienes el {_etiqueta}{_detalle}. ¿Quieres guardarlo como plantilla?",
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": _con_grafico,
            "log_id": conv["log_id"],
            "solicitar_guardar_plantilla": True,
            "plantilla_data": {
                "firma": "|".join(sorted(_cols_d)),
                "nombre": _limpiar_titulo_plantilla(
                    _diseno_d.get("titulo") or _log_d.get("explicacion") or "Reporte"
                ),
                "categoria": _log_d.get("categoria") or "",
                "pregunta": _log_d.get("pregunta") or "",
                "diseno": _diseno_d,
            },
            **_archivo_d,
        }

    # ── Máquina de estados: creación conversacional de reporte (B1→B5) ──────────
    _rc_tema_sm = (contexto_activo or {}).get("tema_activo") or {}
    _rc_conv_sm = _rc_tema_sm.get("reporte_conv") if isinstance(_rc_tema_sm, dict) else None
    if isinstance(_rc_conv_sm, dict):
        _rc_paso_sm = _rc_conv_sm.get("paso", "")
        _rc_norm_sm = _qt(pregunta.strip().lower())

        _RC_PRINC = {
            "ventas":    "Fecha, Tipo, Número, Cliente, Total",
            "compras":   "Fecha, Proveedor, Total",
            "clientes":  "Nombre, Apellidos",
            "inventario":"Producto, Unidad, Stock actual",
        }
        _RC_OPC_LABEL = {
            "ventas":    ["Vendedor", "RUC cliente", "Forma de pago", "IGV"],
            "compras":   ["IGV", "Serie y número"],
            "clientes":  ["RUC", "Dirección", "Teléfono"],
            "inventario":["Stock mínimo", "Último costo", "Fecha vencimiento"],
        }
        _RC_OPC_MAP = {
            "ventas": {
                "vendedor":    ["vendedor", "vende"],
                "ruc_cliente": ["ruc"],
                "forma_pago":  ["forma de pago", "forma pago", "pago"],
                "igv":         ["igv"],
            },
            "compras": {
                "igv_compra":   ["igv"],
                "serie_numero": ["serie", "numero"],
            },
            "clientes": {
                "ruc":       ["ruc"],
                "direccion": ["direccion"],
                "telefono":  ["telefono", "celular"],
            },
            "inventario": {
                "stockmin":          ["minimo", "stock minimo"],
                "ultcosto":          ["costo", "ultimo costo"],
                "fecha_vencimiento": ["vencimiento", "fecha vencimiento"],
            },
        }

        def _rc_log_sm():
            log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado="", estado="OK", categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )

        _RC_OPC_DESC = _OPCIONALES_TABLA
        _B1_TABLA_OPC = {
            "columnas": ["Tipo", "Qué incluye"],
            "filas": [
                ["Ventas",    "Facturas y boletas emitidas"],
                ["Compras",   "Compras a proveedores"],
                ["Clientes",  "Directorio de clientes"],
                ["Inventario","Stock de productos"],
            ],
        }

        def _rc_resp_sm(texto, tabla_opciones=None, reporte_conv_vp=False):
            _rc_log_sm()
            r = {
                "success": True, "tipo_respuesta": "conversacion", "respuesta": texto,
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None, "columnas": [], "filas": [],
                "total_filas": 0, "totales": {}, "tiene_grafico": False, "log_id": None,
            }
            if tabla_opciones is not None:
                r["tabla_opciones"] = tabla_opciones
            if reporte_conv_vp:
                r["reporte_conv_vp"] = True
            return r

        # ── Cancelación desde cualquier paso de la máquina de estados ───────
        if any(_rc_norm_sm == w or _rc_norm_sm.startswith(w + " ")
               for w in ("cancela", "cancelar", "olvidalo", "olvídalo", "olvida")):
            _tema_sin_rc_cx = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_tema_sin_rc_cx, pregunta_pendiente=None)
            return _rc_resp_sm("Entendido, cancelé la creación del reporte. ¿En qué más puedo ayudarte?")

        # ── B0: confirmar reuso de tema activo ───────────────────────────────
        if _rc_paso_sm == "B0":
            _si_b0 = any(w in _rc_norm_sm for w in ("si", "sí", "dale", "ese", "eso", "ese mismo", "si quiero"))
            _tipo_b0 = None
            if any(w in _rc_norm_sm for w in ("venta", "ventas", "factura", "boleta")):
                _tipo_b0 = "ventas"
            elif any(w in _rc_norm_sm for w in ("compra", "compras", "proveedor")):
                _tipo_b0 = "compras"
            elif any(w in _rc_norm_sm for w in ("cliente", "clientes")):
                _tipo_b0 = "clientes"
            elif any(w in _rc_norm_sm for w in ("inventario", "stock", "producto", "articulo")):
                _tipo_b0 = "inventario"
            if _si_b0 and conv:
                # Generar vista_previa desde conv existente
                try:
                    _cols_b0, _rows_b0 = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
                except Exception as _e_b0:
                    logger.error("reporte_conv/B0: re-ejecución falló: %s", _e_b0)
                    return _rc_resp_sm("No pude recuperar los datos. Intenta de nuevo.")
                _cols_b0_enr, _rows_b0_enr, _opc_b0 = [], [], []
                if _cols_b0:
                    _cols_b0_enr, _rows_b0_enr, _opc_b0 = _enriquecer_filas(
                        conv.get("categoria") or "", _cols_b0, _rows_b0,
                        sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
                _diseno_b0 = diseno_por_defecto(conv.get("categoria") or "", _cols_b0_enr, conv.get("explicacion") or "")
                _diseno_b0 = _aplicar_modelo_a_diseno(
                    _diseno_b0, _rc_tema_sm.get("modelo_reporte")
                )
                actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_b0)
                _totales_b0  = calcular_totales_y_kpis(_cols_b0_enr, _rows_b0_enr)
                _cls_b0      = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
                _hall_b0     = _cls_b0().hallazgos(_cols_b0_enr, _rows_b0_enr) if _rows_b0_enr else ""
                _vista_b0    = construir_vista_previa(_diseno_b0, _cols_b0_enr, _rows_b0_enr, _totales_b0, _hall_b0)
                _vista_b0["tipo_grafico"] = _diseno_b0.get("tipo_grafico", "ninguno")
                _tema_sin_b0 = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
                upsert_contexto(context["user_id"], nuevo_turno=None,
                                tema_activo=_tema_sin_b0, pregunta_pendiente=None)
                _n_b0 = f"{len(_rows_b0_enr)} registros" if _rows_b0_enr else "sin resultados"
                _rc_log_sm()
                return {
                    "success": True, "tipo_respuesta": "vista_previa",
                    "reporte_conv_vp": True,
                    "respuesta": (f"Aquí tienes la vista previa ({_n_b0})."
                                  " ¿Lo descargo en PDF o Excel?"
                                  " Si quieres cambiar columnas o el gráfico, dime «editar»."),
                    "vista_previa": _vista_b0, "puede_generar_reporte": False,
                    "sugerencia": None, "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": len(_rows_b0_enr),
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"], "columnas_opcionales": _opc_b0,
                }
            elif _tipo_b0:
                # Usuario especificó tipo directamente → saltar a B2
                _opc_b0_desc = _RC_OPC_DESC.get(_tipo_b0, {})
                _resp_b2_b0 = (
                    f"Reporte de {_tipo_b0}. Columnas fijas: {_RC_PRINC[_tipo_b0]}.\n\n"
                    "Columnas opcionales:\n"
                    + "".join(f"• {k}\n" for k in _opc_b0_desc)
                    + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
                )
                _opc_b0_tbl = {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[k, v] for k, v in _opc_b0_desc.items()]} if _opc_b0_desc else None
                _new_rc_b0t = {**_rc_conv_sm, "paso": "B2", "tipo_reporte": _tipo_b0}
                upsert_contexto(context["user_id"],
                                nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b2_b0},
                                tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b0t},
                                pregunta_pendiente=None)
                return _rc_resp_sm(_resp_b2_b0, tabla_opciones=_opc_b0_tbl)
            else:
                # "no" u otro → mostrar tabla B1
                _b0_b1_resp = (
                    "¿Qué tipo de reporte quieres?\n\n"
                    "• Ventas\n• Compras\n• Clientes\n• Inventario\n\n"
                    "Escribe el tipo que quieres."
                )
                upsert_contexto(context["user_id"],
                                nuevo_turno={"pregunta": pregunta, "respuesta": _b0_b1_resp},
                                tema_activo={**_rc_tema_sm, "reporte_conv": {"paso": "B1"}},
                                pregunta_pendiente=None)
                return _rc_resp_sm(_b0_b1_resp, tabla_opciones=_B1_TABLA_OPC)

        # ── B1: detectar tipo ─────────────────────────────────────────────────
        if _rc_paso_sm == "B1":
            _rc_tipo_det = None
            if any(w in _rc_norm_sm for w in ("venta", "ventas", "factura", "facturas", "boleta", "boletas")):
                _rc_tipo_det = "ventas"
            elif any(w in _rc_norm_sm for w in ("compra", "compras", "proveedor", "proveedores")):
                _rc_tipo_det = "compras"
            elif any(w in _rc_norm_sm for w in ("cliente", "clientes")):
                _rc_tipo_det = "clientes"
            elif any(w in _rc_norm_sm for w in ("inventario", "stock", "producto", "productos", "articulo", "articulos")):
                _rc_tipo_det = "inventario"
            if not _rc_tipo_det:
                return _rc_resp_sm("No reconocí el tipo. Escribe ventas, compras, clientes o inventario.")
            _opc_b1_desc = _RC_OPC_DESC.get(_rc_tipo_det, {})
            _resp_b2 = (
                f"Reporte de {_rc_tipo_det}. Columnas fijas: {_RC_PRINC[_rc_tipo_det]}.\n\n"
                "Columnas opcionales:\n"
                + "".join(f"• {k}\n" for k in _opc_b1_desc)
                + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
            )
            _opc_b1_tbl = {"columnas": ["Columna", "Para qué sirve"],
                           "filas": [[k, v] for k, v in _opc_b1_desc.items()]} if _opc_b1_desc else None
            _new_rc_b1 = {**_rc_conv_sm, "paso": "B2", "tipo_reporte": _rc_tipo_det}
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b2},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b1},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_b2, tabla_opciones=_opc_b1_tbl)

        # ── B2: columnas opcionales ───────────────────────────────────────────
        elif _rc_paso_sm == "B2":
            _rc_tipo_b2 = _rc_conv_sm.get("tipo_reporte", "ventas")
            # Ayuda: re-mostrar opciones si el usuario pregunta cuáles hay
            if any(w in _rc_norm_sm for w in (
                "que columnas", "cuales columnas", "que hay", "que puedo", "cuales son",
                "opciones", "que tengo", "dime las", "cuales", "que columna",
            )):
                _opc_b2_desc = _RC_OPC_DESC.get(_rc_tipo_b2, {})
                _opc_b2_tbl = {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[k, v] for k, v in _opc_b2_desc.items()]} if _opc_b2_desc else None
                return _rc_resp_sm(
                    "Columnas opcionales:\n"
                    + "".join(f"• {k}\n" for k in _opc_b2_desc)
                    + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna».",
                    tabla_opciones=_opc_b2_tbl,
                )
            _ningun_b2 = any(w in _rc_norm_sm for w in (
                "ninguna", "ninguno", "no", "sin", "solo", "las de siempre", "asi esta bien", "asi bien"))
            _cols_add_b2 = []
            if not _ningun_b2:
                for _key_b2, _syns_b2 in (_RC_OPC_MAP.get(_rc_tipo_b2) or {}).items():
                    if any(s in _rc_norm_sm for s in _syns_b2):
                        _cols_add_b2.append(_key_b2)
            _key_label_b2 = {k: list(_RC_OPC_DESC.get(_rc_tipo_b2, {}).keys())[i]
                              for i, k in enumerate((_RC_OPC_MAP.get(_rc_tipo_b2) or {}).keys())}
            if _cols_add_b2:
                _readable_add = [_key_label_b2.get(c, c) for c in _cols_add_b2]
                _add_str = (", ".join(_readable_add[:-1]) + " y " + _readable_add[-1]
                            if len(_readable_add) > 1 else _readable_add[0])
                _cols_conf_b2 = f"Tu reporte tendrá: {_RC_PRINC[_rc_tipo_b2]}, {_add_str}.\n\n"
            else:
                _cols_conf_b2 = ""
            if _rc_tipo_b2 in ("clientes", "inventario"):
                _new_rc_b2 = {**_rc_conv_sm, "paso": "B5", "cols_adicionales": _cols_add_b2,
                               "fecha_inicio": None, "fecha_fin": None, "label_periodo": "sin filtro de fecha"}
                _resp_next = _cols_conf_b2 + "¿Quieres gráfico de barras, línea o sin gráfico?"
            else:
                _new_rc_b2 = {**_rc_conv_sm, "paso": "B4", "cols_adicionales": _cols_add_b2}
                _resp_next = _cols_conf_b2 + "¿De qué período? (ejemplo: noviembre, esta semana, del 1 al 15 de diciembre)"
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_next},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b2},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_next)

        # ── B4: período ───────────────────────────────────────────────────────
        elif _rc_paso_sm == "B4":
            _per_b4 = _parsear_periodo_libre(pregunta)
            if not _per_b4:
                return _rc_resp_sm(
                    "No reconocí el período. Dímelo así: \"noviembre\", \"esta semana\" o \"del 1 al 20 de noviembre\"."
                )
            _new_rc_b4 = {
                **_rc_conv_sm, "paso": "B5",
                "fecha_inicio": _per_b4["inicio"], "fecha_fin": _per_b4["fin"],
                "label_periodo": _per_b4["label"],
            }
            _resp_b5 = f"Período: {_per_b4['label']}.\n¿Quieres gráfico de barras, línea, comparación o sin gráfico?"
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b5},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b4},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_b5)

        # ── B5: gráfico → SQL → vista_previa ──────────────────────────────────
        elif _rc_paso_sm == "B5":
            _grafico_b5 = None
            if any(w in _rc_norm_sm for w in ("barra", "barras")):
                _grafico_b5 = "barras"
            elif any(w in _rc_norm_sm for w in ("linea", "lineas", "lineal")):
                _grafico_b5 = "lineas"
            elif any(w in _rc_norm_sm for w in ("comparacion", "comparar", "compara")):
                _grafico_b5 = "comparacion"
            elif any(w in _rc_norm_sm for w in ("ninguno", "ninguna", "sin", "no")):
                _grafico_b5 = "ninguno"
            if _grafico_b5 is None:
                return _rc_resp_sm("¿Gráfico de barras, línea, comparación o sin gráfico?")

            _rc_tipo_b5 = _rc_conv_sm.get("tipo_reporte", "ventas")
            _rc_fi_b5   = _rc_conv_sm.get("fecha_inicio")
            _rc_ff_b5   = _rc_conv_sm.get("fecha_fin")
            _rc_lbl_b5  = _rc_conv_sm.get("label_periodo", "")
            _rc_add_b5  = _rc_conv_sm.get("cols_adicionales", [])
            _rc_is_adm  = context.get("is_admin", False)
            _rc_suc_id  = context.get("sucursal_id")
            _rc_par     = []
            _rc_opcionales_b5 = []

            if _rc_tipo_b5 == "ventas":
                _rc_sel = [
                    "DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS fecha",
                    "f.documen AS tipo_comprobante",
                    "CONCAT(f.serie, '-', LPAD(f.numero, 8, '0')) AS numero_comprobante",
                    "CONCAT(c.nombre, ' ', COALESCE(c.apellidos,'')) AS cliente",
                    "f.total",
                ]
                _rc_frm = ["FROM factura f", "LEFT JOIN clientes c ON c.idcliente = f.idcliente"]
                _rc_whe = ["WHERE f.estado != 'ANU'", "  AND f.documen IN ('FAC', 'BOL')"]
                if "vendedor" in _rc_add_b5:
                    _rc_sel.append("p.nombre AS vendedor")
                    _rc_frm.append("LEFT JOIN personal p ON p.idpersonal = f.idvende")
                if "ruc_cliente" in _rc_add_b5:
                    _rc_sel.append("c.ruc AS ruc_cliente")
                if "forma_pago" in _rc_add_b5:
                    _rc_sel.append("CASE WHEN f.clasepago='CON' THEN 'Contado' ELSE 'Crédito' END AS forma_pago")
                if "igv" in _rc_add_b5:
                    _rc_sel.append("f.igvt AS igv")
                if _rc_fi_b5 and _rc_ff_b5:
                    _rc_whe.append("  AND f.fecha BETWEEN %s AND %s")
                    _rc_par += [_rc_fi_b5, _rc_ff_b5]
                if not _rc_is_adm and _rc_suc_id:
                    _rc_whe.append("  AND f.idsucursal = %s")
                    _rc_par.append(_rc_suc_id)
                _rc_sql_b5 = ("SELECT " + ",\n       ".join(_rc_sel) + "\n"
                               + "\n".join(_rc_frm) + "\n" + "\n".join(_rc_whe)
                               + "\nORDER BY f.fecha ASC LIMIT 500")
                _rc_cat_b5 = "financiero"

            elif _rc_tipo_b5 == "compras":
                # Se traen también las columnas opcionales para que el editor
                # pueda mostrarlas después sin volver a consultar la BD.
                _rc_sel = [
                    "DATE_FORMAT(cp.fecemi, '%%d/%%m/%%Y') AS fecha",
                    "pr.razonsocial AS proveedor",
                    "cp.total",
                    "cp.igv AS igv",
                    "CONCAT(cp.serie, '-', LPAD(cp.numero, 8, '0')) AS numero_comprobante",
                ]
                _rc_frm = ["FROM compras cp", "LEFT JOIN proveedor pr ON pr.idprovee = cp.idprovee"]
                _rc_whe = ["WHERE cp.estado != 'ANU'"]
                _rc_opcionales_b5 = []
                if "igv_compra" not in _rc_add_b5:
                    _rc_opcionales_b5.append("igv")
                if "serie_numero" not in _rc_add_b5:
                    _rc_opcionales_b5.append("numero_comprobante")
                if _rc_fi_b5 and _rc_ff_b5:
                    _rc_whe.append("  AND cp.fecemi BETWEEN %s AND %s")
                    _rc_par += [_rc_fi_b5, _rc_ff_b5]
                if not _rc_is_adm and _rc_suc_id:
                    _rc_whe.append("  AND cp.idsucursal = %s")
                    _rc_par.append(_rc_suc_id)
                _rc_sql_b5 = ("SELECT " + ",\n       ".join(_rc_sel) + "\n"
                               + "\n".join(_rc_frm) + "\n" + "\n".join(_rc_whe)
                               + "\nORDER BY cp.fecemi ASC LIMIT 500")
                _rc_cat_b5 = "compras"

            elif _rc_tipo_b5 == "clientes":
                _rc_sel = ["c.nombre", "c.apellidos"]
                if "ruc" in _rc_add_b5:
                    _rc_sel.append("c.ruc")
                if "direccion" in _rc_add_b5:
                    _rc_sel.append("c.direccion")
                if "telefono" in _rc_add_b5:
                    _rc_sel.append("c.telefono")
                _rc_sql_b5 = "SELECT " + ", ".join(_rc_sel) + "\nFROM clientes c\nORDER BY c.nombre LIMIT 500"
                _rc_cat_b5 = "clientes"

            else:  # inventario
                _rc_sel = ["a.nombre AS producto", "a.unidad", "a.saldo AS stock_actual"]
                if "stockmin" in _rc_add_b5:
                    _rc_sel.append("a.stockmin AS stock_minimo")
                if "ultcosto" in _rc_add_b5:
                    _rc_sel.append("a.ultcosto AS ultimo_costo")
                if "fecha_vencimiento" in _rc_add_b5:
                    _rc_sel.append("a.fecha_vencimiento")
                _rc_sql_b5 = "SELECT " + ", ".join(_rc_sel) + "\nFROM articulos a\nORDER BY a.nombre LIMIT 500"
                _rc_cat_b5 = "inventario"

            try:
                with connection.cursor() as _cur_b5:
                    _cur_b5.execute(_rc_sql_b5, _rc_par)
                    _cols_b5 = [d[0] for d in _cur_b5.description]
                    _rows_b5 = [list(r) for r in _cur_b5.fetchall()]
            except Exception as _e_b5:
                logger.error("reporte_conv/B5 tipo=%s: %s", _rc_tipo_b5, _e_b5)
                return _rc_resp_sm("Hubo un problema al consultar los datos. Intenta de nuevo.")

            _rc_elapsed_b5 = round((time.time() - start_time) * 1000, 2)
            _rc_rc_b5 = len(_rows_b5)

            # Sustituir %s por valores literales y %% → % para que el SQL guardado
            # pueda ser re-validado y re-ejecutado sin params en editar_tabla.
            _rc_sql_b5_log = _rc_sql_b5
            for _pv_b5 in _rc_par:
                _repl_b5 = f"'{_pv_b5}'" if isinstance(_pv_b5, str) else str(_pv_b5)
                _rc_sql_b5_log = _rc_sql_b5_log.replace('%s', _repl_b5, 1)
            _rc_sql_b5_log = _rc_sql_b5_log.replace('%%', '%')

            _rc_log_id_b5 = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_rc_sql_b5_log, estado="OK", categoria=_rc_cat_b5,
                tiempo_ejecucion_ms=_rc_elapsed_b5,
                explicacion=f"Reporte de {_rc_tipo_b5} - {_rc_lbl_b5}",
                resumen=f"{_rc_rc_b5} registros",
            )
            _rc_conv_id_b5 = -1
            if _rc_rc_b5 > 0 and _rc_log_id_b5 and _rc_log_id_b5 > 0:
                _rc_conv_id_b5 = crear_conversacion(context["user_id"], _rc_log_id_b5)

            _titulo_b5 = (f"{_rc_tipo_b5.capitalize()} – {_rc_lbl_b5} – {context.get('sucursal_nombre', '')}"
                          if _rc_lbl_b5 else f"Reporte de {_rc_tipo_b5}")
            _diseno_b5 = diseno_por_defecto(_rc_cat_b5, _cols_b5, _titulo_b5)
            _diseno_b5["tipo_grafico"] = _grafico_b5 if _grafico_b5 != "ninguno" else "ninguno"
            _secs_b5 = dict(_diseno_b5.get("secciones") or {})
            _secs_b5["grafico"] = (_grafico_b5 != "ninguno")
            _diseno_b5["secciones"] = _secs_b5
            _diseno_b5["periodo"] = {
                "inicio": str(_rc_fi_b5) if _rc_fi_b5 else None,
                "fin": str(_rc_ff_b5) if _rc_ff_b5 else None,
                "label": _rc_lbl_b5,
            }
            _diseno_b5["sucursal"] = context.get("sucursal_nombre", "")
            # Se guarda el tipo real para que un cambio de gráfico por chat
            # sepa si debe reconstruir la comparación del periodo anterior.
            _diseno_b5["tipo_reporte"] = _rc_tipo_b5
            _diseno_b5 = _aplicar_modelo_a_diseno(
                _diseno_b5,
                _rc_tema_sm.get("modelo_reporte") or _rc_conv_sm.get("modelo_reporte"),
            )
            if _rc_conv_id_b5 > 0:
                actualizar_conversacion(_rc_conv_id_b5, estado="vista_previa", diseno=_diseno_b5)
            _totales_b5   = calcular_totales_y_kpis(_cols_b5, _rows_b5)
            _cls_b5       = _TIPOS_REPORTE.get(_rc_cat_b5, ReporteFinanciero)
            _hallazgos_b5 = _cls_b5().hallazgos(_cols_b5, _rows_b5) if _rows_b5 else ""
            _vista_b5     = construir_vista_previa(_diseno_b5, _cols_b5, _rows_b5, _totales_b5, _hallazgos_b5)
            _vista_b5["tipo_grafico"] = _diseno_b5.get("tipo_grafico", _grafico_b5)
            # Periodo para gráfico de comparación en frontend
            try:
                from datetime import date as _date_cls
                _days_b5 = (_date_cls.fromisoformat(str(_rc_ff_b5)) - _date_cls.fromisoformat(str(_rc_fi_b5))).days + 1
            except Exception:
                _days_b5 = 0
            _vista_b5["periodo_inicio"] = str(_rc_fi_b5) if _rc_fi_b5 else None
            _vista_b5["periodo_fin"]    = str(_rc_ff_b5) if _rc_ff_b5 else None
            _lbl_tipo_b5 = str(_rc_lbl_b5 or "").lower()
            _inicio_mes_b5 = bool(_rc_fi_b5 and str(_rc_fi_b5).endswith("-01"))
            if "mes" in _lbl_tipo_b5 or _inicio_mes_b5 or _days_b5 >= 28:
                _vista_b5["periodo_tipo"] = "mes"
            else:
                _vista_b5["periodo_tipo"] = "semana"

            # Serie completa del periodo (no solo las 5 filas de la tarjeta),
            # agrupada por día, para que el gráfico se dibuje en vista previa,
            # editor y después de "listo". El mismo helper se usa cuando el
            # usuario cambia el gráfico por chat ("ahora en barras", etc.).
            if _grafico_b5 != "ninguno":
                _serie_b5 = _construir_serie_grafico(
                    _cols_b5, _rows_b5, context, _rc_tipo_b5,
                    _rc_fi_b5, _rc_ff_b5, _vista_b5["periodo_tipo"],
                )
                if _serie_b5:
                    _vista_b5["serie_grafico"] = _serie_b5
                    _comp_b5 = _serie_b5.get("comparacion")
                    if _comp_b5:
                        # La vista previa consume esta comparación directamente;
                        # el frontend ya no debe inventar la del mes anterior.
                        if _vista_b5["periodo_tipo"] == "mes" and _rc_fi_b5 and _rc_ff_b5:
                            try:
                                from datetime import datetime as _dt_lbl
                                _ini_lbl = _dt_lbl.strptime(str(_rc_fi_b5), "%Y-%m-%d").date()
                                _fin_lbl = _dt_lbl.strptime(str(_rc_ff_b5), "%Y-%m-%d").date()
                                _fechas_ant_lbl = (_comp_b5.get("anterior") or {}).get("fechas") or []
                                _fin_ant_lbl = (
                                    _dt_lbl.strptime(_fechas_ant_lbl[-1], "%d/%m/%Y").date()
                                    if _fechas_ant_lbl else _ini_lbl
                                )
                                _comp_b5["label_actual"] = (
                                    f"{_MESES_NOMBRE[_ini_lbl.month - 1].capitalize()} "
                                    f"(al {_fin_lbl.day:02d}/{_fin_lbl.month:02d})"
                                )
                                _comp_b5["label_anterior"] = (
                                    f"{_MESES_NOMBRE[_fin_ant_lbl.month - 1]} "
                                    f"(al {_fin_ant_lbl.day:02d}/{_fin_ant_lbl.month:02d})"
                                )
                            except Exception:
                                pass
                        _vista_b5["comparacion"] = _comp_b5

            _tema_sin_rc = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_tema_sin_rc, pregunta_pendiente=None)

            _n_b5 = f"{_rc_rc_b5} registros" if _rc_rc_b5 else "sin resultados"
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": (f"Aquí tienes el reporte de {_rc_tipo_b5} ({_n_b5})."
                              " ¿Lo descargo en PDF o Excel?"
                              " Si quieres cambiar columnas o el gráfico, dime «editar»."),
                "vista_previa": _vista_b5,
                "puede_generar_reporte": False,
                "sugerencia": None, "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": _rc_rc_b5,
                "totales": {}, "tiene_grafico": _grafico_b5 != "ninguno",
                "log_id": _rc_log_id_b5, "columnas_opcionales": _rc_opcionales_b5,
            }

    # ── Detección temprana de "crear reporte" (sin llamar a Gemini) ───────────
    _norm_reporte = _re.sub(r"\s+", " ", _qt(pregunta).strip().lower())
    _pide_reporte = any(kw in _norm_reporte for kw in _REPORTE_KEYWORDS)
    _pide_reporte_con_conv = False
    _modelo_detectado = _modelo_reporte_desde_texto(pregunta)
    _m_cat_reporte_check = _RE_REPORTE_CATEGORIA.match(pregunta)

    # (b1) Sinónimos sueltos con categoría: entran a la máquina conversada en B2
    # (tipo ya conocido), en vez de convertirse en una consulta suelta.
    _m_sinonimo_suelto = (
        _m_cat_reporte_check
        and (_m_cat_reporte_check.group("tipo") or "").lower() in _REPORTE_SINONIMOS_SUELTOS
        and not (_m_cat_reporte_check.group("resto") or "").strip(" .!,")
    )
    if _m_sinonimo_suelto:
        _cat_sin = _m_cat_reporte_check.group("categoria").lower().rstrip("s")
        if _cat_sin in ("venta", "factura", "boleta", "comprobante", "producto"):
            _tipo_sin = "ventas" if _cat_sin != "producto" else "inventario"
        elif _cat_sin == "compra":
            _tipo_sin = "compras"
        elif _cat_sin == "cliente":
            _tipo_sin = "clientes"
        else:
            _tipo_sin = "inventario"
        _princ_sin = {
            "ventas": "Fecha, Tipo, Número, Cliente, Total",
            "compras": "Fecha, Proveedor, Total",
            "clientes": "Nombre, Apellidos",
            "inventario": "Producto, Unidad, Stock actual",
        }[_tipo_sin]
        _opc_sin_desc = _OPCIONALES_TABLA[_tipo_sin]
        _opc_sin = list(_opc_sin_desc)
        _resp_sin = (
            f"Reporte de {_tipo_sin}. Columnas fijas: {_princ_sin}.\n\n"
            "Columnas opcionales:\n"
            + "".join(f"• {c}\n" for c in _opc_sin)
            + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
        )
        _ta_sin = (contexto_activo or {}).get("tema_activo") or {}
        _rc_sin = {"paso": "B2", "tipo_reporte": _tipo_sin}
        if _modelo_detectado:
            _rc_sin["modelo_reporte"] = _modelo_detectado
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_sin},
            tema_activo={**_ta_sin, "reporte_conv": _rc_sin},
            pregunta_pendiente=None,
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": _resp_sin,
            "tabla_opciones": {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[c, v] for c, v in _opc_sin_desc.items()]},
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False, "log_id": None,
        }

    # «hazme un reporte con eso / con lo anterior»: prepara la vista previa del
    # resultado que ya está en pantalla, sin volver a preguntar el tipo.
    _pide_reporte_con_eso = bool(_pide_reporte and conv
        and conv.get("estado") in ("respondido", "vista_previa", "generado")
        and _re.search(r"\b(?:con eso|con esto|con lo anterior|con el resultado|del resultado)\b",
                       _norm_reporte))

    if _pide_reporte_con_eso:
        # (a) Hay conv activa y categoría explícita: reutilizar conv
        _pide_reporte_con_conv = True
    elif (_pide_reporte and conv
            and conv.get("estado") in ("respondido", "vista_previa", "generado")
            and _m_cat_reporte_check):
        # (a) Hay conv activa y categoría explícita: reutilizar conv
        _pide_reporte_con_conv = True
        if _modelo_detectado:
            _ta_actual_a = (contexto_activo or {}).get("tema_activo") or {}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo={**_ta_actual_a, "modelo_reporte": _modelo_detectado},
                            pregunta_pendiente=None)
    elif (_pide_reporte and conv
          and conv.get("estado") in ("respondido", "vista_previa", "generado")
          and not _m_cat_reporte_check):
        # (a2) Hay conv activa sin categoría → preguntar antes de generar (B0)
        _tema_desc_a2 = (conv.get("explicacion") or conv.get("resumen") or "la consulta anterior").strip()
        _b0_resp_a2 = (
            f"¿Quieres el reporte de «{_tema_desc_a2}»"
            " o prefieres otro tipo? (escribe «sí» o el tipo que quieres)"
        )
        _ta_actual_a2 = (contexto_activo or {}).get("tema_activo") or {}
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta, "respuesta": _b0_resp_a2},
            tema_activo={**_ta_actual_a2, "reporte_conv": {"paso": "B0"},
                         **({"modelo_reporte": _modelo_detectado} if _modelo_detectado else {})},
            pregunta_pendiente=None,
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": _b0_resp_a2,
            "puede_generar_reporte": False, "sugerencia": None, "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0, "totales": {},
            "tiene_grafico": False, "log_id": None,
        }
    elif _pide_reporte and not conv:
        _m_cat_reporte = _m_cat_reporte_check
        if _m_cat_reporte:
            # (b) Sin conversación pero con categoría: quitar el prefijo y
            # ejecutar esa consulta por el cauce normal.
            _cat_reporte = _m_cat_reporte.group("categoria").lower()
            _cat_reporte_sing = _cat_reporte.rstrip("s")
            _resto_reporte = (_m_cat_reporte.group("resto") or "").strip()
            _base_reporte = _REPORTE_CATEGORIAS_SING.get(_cat_reporte_sing, _cat_reporte)
            pregunta = (_base_reporte + (" " + _resto_reporte if _resto_reporte else "")).strip()
            _norm_pre = pregunta.strip().lower().rstrip(".")
            if _modelo_detectado:
                _ta_actual_b = (contexto_activo or {}).get("tema_activo") or {}
                upsert_contexto(
                    context["user_id"], nuevo_turno=None,
                    tema_activo={**_ta_actual_b, "modelo_reporte": _modelo_detectado},
                    pregunta_pendiente=None,
                )
        else:
            # (c) Sin conversación ni categoría: B1 — tabla de tipos disponibles.
            _b1_resp = (
                "¿Qué tipo de reporte quieres?\n\n"
                "• Ventas: Facturas y boletas emitidas\n"
                "• Compras: Compras a proveedores\n"
                "• Clientes: Directorio de clientes\n"
                "• Inventario: Stock de productos\n\n"
                "Escribe el tipo que quieres."
            )
            _ta_actual_b1 = (contexto_activo or {}).get("tema_activo") or {}
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta, "respuesta": _b1_resp},
                tema_activo={**_ta_actual_b1, "reporte_conv": {"paso": "B1"},
                             **({"modelo_reporte": _modelo_detectado} if _modelo_detectado else {})},
                pregunta_pendiente=None,
            )
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado="",
                estado="OK",
                categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": _b1_resp,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": None,
                "tabla_opciones": {
                    "columnas": ["Tipo", "Qué incluye"],
                    "filas": [
                        ["Ventas",     "Facturas y boletas emitidas"],
                        ["Compras",    "Compras a proveedores"],
                        ["Clientes",   "Directorio de clientes"],
                        ["Inventario", "Stock de productos"],
                    ],
                },
            }
    elif not conv:
        # (c, continuación) El usuario responde solo la categoría.
        _m_cat_suelta = _RE_CATEGORIA_SUELTA.match(pregunta)
        if _m_cat_suelta:
            _cat_suelta = _m_cat_suelta.group("categoria").lower()
            pregunta = _REPORTE_CATEGORIAS_SING.get(_cat_suelta.rstrip("s"), _cat_suelta)
            _norm_pre = pregunta.strip().lower().rstrip(".")

    _entender_tipo_pre = "generar_reporte" if _pide_reporte_con_conv else None
    if conv and conv.get("estado") == "respondido":
        _plantilla_id_pre = conv.get("plantilla_id")
        if _plantilla_id_pre and _norm_pre in _USAR_PLANTILLA:
            _plantilla_usp = get_plantilla_by_id(context["user_id"], _plantilla_id_pre)
            if _plantilla_usp:
                try:
                    _cols_usp, _rows_usp = _revalidar_y_ejecutar(
                        conv["sql_generado"], context, max_rows
                    )
                except Exception as _e_usp:
                    logger.error("usar_plantilla: re-ejecución falló conv_id=%s: %s", conv["id"], _e_usp)
                    return {"success": False, "error": "No se pudo recuperar los datos.", "status_code": 500}
                _diseno_usp = dict(_plantilla_usp["diseno"])
                _cols_dis = _diseno_usp.get("columnas") or []
                _cols_validas = [c for c in _cols_dis if c in _cols_usp]
                _cols_quitadas = [c for c in _cols_dis if c not in _cols_usp]
                _diseno_usp["columnas"] = _cols_validas if _cols_validas else list(_cols_usp)
                _orden_usp = _diseno_usp.get("orden")
                if _orden_usp and isinstance(_orden_usp, dict) and _orden_usp.get("columna") not in _cols_usp:
                    _diseno_usp["orden"] = None
                _diseno_usp["encabezados"] = {
                    k: v for k, v in (_diseno_usp.get("encabezados") or {}).items() if k in _cols_usp
                }
                actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_usp)
                _totales_usp = calcular_totales_y_kpis(_cols_usp, _rows_usp)
                _cls_usp = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
                _hallazgos_usp = _cls_usp().hallazgos(_cols_usp, _rows_usp) if _rows_usp else ""
                _cols_usp, _rows_usp, _opcionales_usp = _enriquecer_filas(
                    conv.get("categoria") or "", _cols_usp, _rows_usp,
                    sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
                _vista_usp = construir_vista_previa(_diseno_usp, _cols_usp, _rows_usp, _totales_usp, _hallazgos_usp)
                _vista_usp["tipo_grafico"] = _diseno_usp.get("tipo_grafico", "ninguno")
                _aviso_usp = ""
                if _cols_quitadas:
                    _nombres_q = [
                        (_diseno_usp.get("encabezados") or {}).get(c) or formatear_encabezado(c)
                        for c in _cols_quitadas
                    ]
                    _aviso_usp = f" (columnas no disponibles: {', '.join(_nombres_q)})"
                return {
                    "success": True,
                    "tipo_respuesta": "vista_previa",
                    "respuesta": (
                        f"Usé el diseño de «{_plantilla_usp['nombre']}» con los datos actualizados"
                        f"{_aviso_usp}. ¿Quieres cambiar algo o genero el reporte?"
                    ),
                    "vista_previa": _vista_usp,
                    "puede_generar_reporte": False,
                    "sugerencia": None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [],
                    "total_filas": len(_rows_usp),
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"],
                    "columnas_opcionales": _opcionales_usp,
                }
        if _plantilla_id_pre and _norm_pre in _NUEVO_DISENO:
            _entender_tipo_pre = "generar_reporte"
        # Las afirmativas sueltas ("sí", "dale", "ok") ya NO abren la tarjeta
        # antigua de reporte: ese camino reutilizaba el SQL de la conversación
        # anterior y mostraba datos stale. La tarjeta solo sale del flujo
        # explícito de creación/edición de reporte (reporte_conv / B0..B5).
    elif conv and conv.get("estado") == "vista_previa" and _norm_pre in _AFIRMATIVAS_VISTAPREVIA:
        _entender_tipo_pre = "generar_reporte"

    if _entender_tipo_pre == "generar_reporte":
        if _pide_reporte_con_conv or conv["estado"] == "respondido":
            try:
                cols_vp, rows_vp = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("pre-check/generar_reporte/eleccion_tipo: conv_id=%s: %s", conv["id"], _e)
                cols_vp, rows_vp = [], []
            cols_vp_enr, rows_vp_enr, _opcionales_vp = [], [], []
            if cols_vp:
                cols_vp_enr, rows_vp_enr, _opcionales_vp = _enriquecer_filas(
                    conv.get("categoria") or "", cols_vp, rows_vp,
                    sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
            # Las plantillas solo se aplican cuando el usuario las pide
            # explícitamente; un reporte «con eso» usa siempre el diseño estándar.
            _plantilla_ec = None
            _diseno_vp = diseno_por_defecto(conv.get("categoria") or "", cols_vp_enr, conv.get("explicacion") or "")
            actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_vp)
            _totales_vp = calcular_totales_y_kpis(cols_vp_enr, rows_vp_enr)
            _cls_vp = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_vp = _cls_vp().hallazgos(cols_vp_enr, rows_vp_enr) if rows_vp_enr else ""
            _vista_vp = construir_vista_previa(_diseno_vp, cols_vp_enr, rows_vp_enr, _totales_vp, _hall_vp)
            _vista_vp["tipo_grafico"] = _diseno_vp.get("tipo_grafico", "ninguno")
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "respuesta": "Aquí tienes la vista previa. ¿Lo descargo en PDF o Excel, con o sin gráfico?",
                "vista_previa": _vista_vp,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": {"id": _plantilla_ec["id"], "nombre": _plantilla_ec["nombre"]} if _plantilla_ec else None,
                "columnas": [], "filas": [],
                "total_filas": len(rows_vp_enr),
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
                "columnas_opcionales": _opcionales_vp,
            }
        elif conv["estado"] == "vista_previa":
            log_gen = get_log_by_id(conv["log_id"])
            if not log_gen:
                return {"success": False, "error": "No se encontró el registro original.", "status_code": 404}
            try:
                cols_gen, rows_gen = _revalidar_y_ejecutar(log_gen["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("pre-check/generar_reporte/vista_previa: conv_id=%s: %s", conv["id"], _e)
                return {"success": False, "error": "No se pudo recuperar los datos para el reporte.", "status_code": 500}
            _diseno_cg = None
            if conv.get("diseno_json"):
                try:
                    _diseno_cg = _json.loads(conv["diseno_json"])
                except Exception as _e_dj:
                    logger.warning("pre-check/generar_reporte: diseno_json inválido: %s", _e_dj)
            if columnas_config:
                _diseno_cg = _diseno_cg or diseno_por_defecto(
                    log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
                )
                _diseno_cg["columnas"] = [item["key"] for item in columnas_config]
                _diseno_cg["encabezados"] = {
                    item["key"]: item["etiqueta"]
                    for item in columnas_config
                    if item.get("etiqueta") and item["etiqueta"] != formatear_encabezado(item["key"])
                }
            archivos = _generar_archivos_reporte(log_gen, context, cols_gen, rows_gen, max_rows, diseno=_diseno_cg)
            actualizar_conversacion(conv["id"], estado="generado")
            _firma_cg = "|".join(sorted(cols_gen))
            _diseno_cg_save = _diseno_cg or diseno_por_defecto(
                log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
            )
            _nombre_cg = _limpiar_titulo_plantilla(_diseno_cg_save.get("titulo") or log_gen.get("explicacion") or "Reporte")
            if guardar_plantilla:
                try:
                    guardar_o_actualizar_plantilla(
                        user_id=context["user_id"],
                        categoria=log_gen.get("categoria") or "",
                        firma=_firma_cg,
                        nombre=_nombre_cg,
                        diseno=_diseno_cg_save,
                        pregunta=log_gen.get("pregunta") or "",
                    )
                except Exception as _e_pt:
                    logger.warning("pre-check/generar_reporte: no se pudo guardar plantilla: %s", _e_pt)
            _resp_gen = {
                "success": True,
                "tipo_respuesta": "reporte_generado",
                "respuesta": ("Listo. Tu reporte ha sido generado. Puedes descargarlo abajo."
                              + ("" if guardar_plantilla else " ¿Quieres guardarlo como plantilla?")),
                "puede_generar_reporte": False,
                "sugerencia": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": bool(archivos.get("excel_grafico_nombre")),
                "log_id": conv["log_id"],
                **archivos,
            }
            if not guardar_plantilla:
                _resp_gen["solicitar_guardar_plantilla"] = True
                _resp_gen["plantilla_data"] = {
                    "firma": _firma_cg,
                    "nombre": _nombre_cg,
                    "categoria": log_gen.get("categoria") or "",
                    "pregunta": log_gen.get("pregunta") or "",
                    "diseno": _diseno_cg_save,
                }
                try:
                    _ta_pt_gen = (contexto_activo or {}).get("tema_activo") or {}
                    upsert_contexto(
                        context["user_id"], nuevo_turno=None,
                        tema_activo={**_ta_pt_gen, "guardar_plantilla_pendiente": {
                            "firma": _firma_cg,
                            "nombre": _nombre_cg,
                            "categoria": log_gen.get("categoria") or "",
                            "pregunta": log_gen.get("pregunta") or "",
                            "diseno": _diseno_cg_save,
                            "solicitado_nombre": False,
                        }},
                        pregunta_pendiente=None,
                    )
                except Exception as _e_pt_pending:
                    logger.warning(" No se pudo marcar guardado de plantilla pendiente: %s", _e_pt_pending)
            return _resp_gen

    # ── Pre-check undo: saltar Gemini para "deshaz" (evita clasificar como "cancelar") ──
    _p_undo = pregunta.strip().rstrip('.,!?').strip().lower()
    _es_deshacer_pre = bool(_re.search(
        r'\b(deshaz|deshacer|deshace|undo|como\s+estaba(\s+antes)?|restaura[rn]?)\b',
        pregunta, _re.I,
    )) or bool(_re.fullmatch(r'dev[uú][eé]lvela|dev[uú][eé]lveme|como\s+estaba', _p_undo, _re.I))
    _entender_directo = "editar_tabla" if (_es_deshacer_pre and conv) else None

    # ── Pre-check mensajes ambiguos sin referente → aclaración directa ────────
    if _re.fullmatch(
        r'dame\s+(eso|eso\s+mismo|aquello|lo\s+mismo|lo\s+de\s+antes|lo\s+anterior)'
        r'|(eso|aquello|lo\s+mismo|lo\s+anterior)',
        _norm_pre, _re.I,
    ):
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": "¿A qué te refieres? ¿Ventas, compras, inventario o clientes?",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    # ── Python-first: cambio de gráfico sin nueva consulta SQL ──────────────
    _pf_pregunta_override = None   # usado más abajo en _pregunta_entender
    _pregunta_norm_pf = _qt(pregunta.strip().lower())
    _tiene_temporal = any(k in _pregunta_norm_pf for k in _TEMPORAL_KEYS)

    _m_grafico_a = _CAMBIO_GRAFICO_RE.search(pregunta)
    _m_grafico_b = (None if _pedido_nuevo_detectado
                    else _PIDE_GRAFICO_RE.match(pregunta))

    # ── Reporte activo: cambiar el gráfico en la MISMA tarjeta ───────────────
    # "ahora en barras", "en línea", "sin gráfico", "con comparación"...
    # No se crea otro log ni otra conversación: se devuelve el log_id del
    # reporte y se reconstruye serie_grafico con el mismo agrupamiento por día.
    _diseno_rc = None
    if conv and isinstance(conv.get("diseno_json"), dict):
        _diseno_rc = conv["diseno_json"]
    elif conv and conv.get("diseno_json"):
        try:
            _diseno_rc = _json.loads(conv["diseno_json"])
        except (TypeError, ValueError):
            _diseno_rc = None
    _es_reporte_activo = bool(
        conv
        and conv.get("estado") in ("vista_previa", "generado", "respondido")
        and isinstance(_diseno_rc, dict)
        and (_diseno_rc.get("tipo_grafico") or _diseno_rc.get("periodo"))
        and conv.get("sql_generado")
    )
    _cmd_grafico_rc = bool(
        _m_grafico_a or _m_grafico_b
        or _SIN_GRAFICO_RE.match(pregunta)
        or _CON_COMPARACION_RE.match(pregunta)
        or _QUITAR_COMPARACION_RE.match(pregunta)
    )
    _es_comparacion_activa = bool(
        ((contexto_activo or {}).get("tema_activo") or {}).get("es_comparacion")
    )
    if (_es_reporte_activo and _cmd_grafico_rc and not _tiene_temporal
            and not _es_comparacion_activa):
        _tipo_actual_rc = str(_diseno_rc.get("tipo_grafico") or "ninguno").lower()
        if _m_grafico_a:
            _nuevo_tipo_rc = _TIPO_GRAFICO_MAP.get(
                _m_grafico_a.group(2).lower().strip(), "barras"
            )
        elif _SIN_GRAFICO_RE.match(pregunta):
            _nuevo_tipo_rc = "ninguno"
        elif _CON_COMPARACION_RE.match(pregunta):
            _nuevo_tipo_rc = "comparacion"
        elif _QUITAR_COMPARACION_RE.match(pregunta):
            _nuevo_tipo_rc = ("barras" if _tipo_actual_rc == "comparacion"
                              else (_tipo_actual_rc or "barras"))
        else:  # "hazme el gráfico" sin tipo explícito
            _nuevo_tipo_rc = "lineas" if _tipo_actual_rc in ("", "ninguno") else _tipo_actual_rc
        try:
            _cols_rc, _filas_rc = _revalidar_y_ejecutar(
                conv["sql_generado"], context, max_rows
            )
            _per_rc = _diseno_rc.get("periodo") or {}
            _fi_rc, _ff_rc = _per_rc.get("inicio"), _per_rc.get("fin")
            try:
                from datetime import date as _date_rc
                _dias_rc = (
                    _date_rc.fromisoformat(str(_ff_rc)) - _date_rc.fromisoformat(str(_fi_rc))
                ).days + 1
            except Exception:
                _dias_rc = 0
            _per_tipo_rc = "mes" if _dias_rc >= 28 else "semana"

            _diseno_nuevo_rc = dict(_diseno_rc)
            _diseno_nuevo_rc["tipo_grafico"] = _nuevo_tipo_rc
            _secs_rc = dict(_diseno_nuevo_rc.get("secciones") or {})
            _secs_rc["grafico"] = _nuevo_tipo_rc != "ninguno"
            _diseno_nuevo_rc["secciones"] = _secs_rc

            _totales_rc = calcular_totales_y_kpis(_cols_rc, _filas_rc)
            _cls_rc = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_rc = _cls_rc().hallazgos(_cols_rc, _filas_rc) if _filas_rc else ""
            _vista_rc = construir_vista_previa(
                _diseno_nuevo_rc, _cols_rc, _filas_rc, _totales_rc, _hall_rc
            )
            _vista_rc["tipo_grafico"] = _nuevo_tipo_rc
            _vista_rc["periodo_inicio"] = str(_fi_rc) if _fi_rc else None
            _vista_rc["periodo_fin"] = str(_ff_rc) if _ff_rc else None
            _vista_rc["periodo_tipo"] = _per_tipo_rc
            if _nuevo_tipo_rc != "ninguno":
                _tipo_reporte_rc = str(
                    _diseno_nuevo_rc.get("tipo_reporte") or ""
                ).lower()
                if not _tipo_reporte_rc:
                    _titulo_rc_l = str(_diseno_nuevo_rc.get("titulo") or "").lower()
                    _cat_rc_l = str(conv.get("categoria") or "").lower()
                    _tipo_reporte_rc = (
                        "ventas" if "venta" in _titulo_rc_l or "venta" in _cat_rc_l
                        else _cat_rc_l
                    )
                _serie_rc = _construir_serie_grafico(
                    _cols_rc, _filas_rc, context, _tipo_reporte_rc,
                    _fi_rc, _ff_rc, _per_tipo_rc,
                )
                if _serie_rc:
                    if _QUITAR_COMPARACION_RE.match(pregunta):
                        _serie_rc.pop("comparacion", None)
                    _vista_rc["serie_grafico"] = _serie_rc

            actualizar_conversacion(conv["id"], estado="vista_previa",
                                    diseno=_diseno_nuevo_rc)
            if _nuevo_tipo_rc == "ninguno":
                _resp_rc = ("Listo, quité el gráfico del reporte."
                            " ¿Lo vuelvo a poner en barras o en líneas?")
            elif _nuevo_tipo_rc == "comparacion":
                _resp_rc = ("Listo, el gráfico del reporte ahora compara este periodo"
                            " con el anterior. ¿Lo quieres en barras o en líneas?")
            else:
                _tipo_txt_rc = {
                    "barras": "barras", "barras_h": "barras horizontales",
                    "lineas": "líneas", "apiladas": "barras apiladas",
                }.get(_nuevo_tipo_rc, _nuevo_tipo_rc)
                _resp_rc = (f"Listo, el gráfico del reporte ahora está en {_tipo_txt_rc}."
                            " ¿Lo quieres también comparado con el periodo anterior?")
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_rc[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=(contexto_activo or {}).get("tema_activo"),
                pregunta_pendiente=None,
            )
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": _resp_rc,
                "vista_previa": _vista_rc,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": len(_filas_rc),
                "totales": {},
                "tiene_grafico": _nuevo_tipo_rc != "ninguno",
                "log_id": conv["log_id"],
                "columnas_opcionales": [],
            }
        except Exception as _e_rc:
            logger.warning("Cambio de gráfico del reporte falló, siguiendo flujo normal: %s", _e_rc)

    # ── Python-first: cambio de gráfico en comparación libre activa ──────────
    _pide_grafico_cmp = bool(
        _m_grafico_a or _m_grafico_b
        or _re.search(r"\b(?:en|con|ver(?:lo)?|mu[eé]str(?:ame|alo)?|pon(?:lo)?|haz(?:lo|me)?|quiero)\b.{0,30}\bgr[aá]fic", pregunta, _re.IGNORECASE)
        or _re.search(r"\bgr[aá]fic[oa]\b", pregunta, _re.IGNORECASE)
    )
    if _pide_grafico_cmp and not _tiene_temporal:
        _ta_cg = (contexto_activo or {}).get("tema_activo") or {}
        if _ta_cg.get("es_comparacion"):
            if _m_grafico_a:
                _tipo_raw_cg = _m_grafico_a.group(2).lower().strip()
                _new_tipo_cg = _TIPO_GRAFICO_MAP.get(_tipo_raw_cg, "barras")
            else:
                _new_tipo_cg = "lineas"
            _lbl_a_cg = _ta_cg.get("label_a") or "Período A"
            _lbl_b_cg = _ta_cg.get("label_b") or "Período B"
            _tipo_txt_cg = {
                "barras": "barras", "barras_h": "barras horizontales",
                "lineas": "líneas", "apiladas": "barras apiladas",
            }.get(_new_tipo_cg, _new_tipo_cg)
            _resp_cg = (
                "Aquí tienes la comparación en gráfico."
                "\n¿Lo preparo como reporte o lo quieres en barras?"
            )
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                estado="OK",
                categoria="comparacion_libre",
                sql_generado="",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_cg[:300], "ts": datetime.now().isoformat()},
                tema_activo=None,
                pregunta_pendiente=None,
            )
            return {
                "success": True,
                "tipo_respuesta": "comparacion_libre",
                "respuesta": _resp_cg,
                "grafico_tipo":   _new_tipo_cg,
                "inicio_a":      _ta_cg.get("fecha_inicio"),
                "fin_a":         _ta_cg.get("fecha_fin"),
                "label_a":       _lbl_a_cg,
                "label_largo_a": _ta_cg.get("label_largo_a") or _lbl_a_cg,
                "inicio_b":      _ta_cg.get("inicio_b"),
                "fin_b":         _ta_cg.get("fin_b"),
                "fin_b_comparado": _ta_cg.get("fin_b_comparado"),
                "label_b":       _lbl_b_cg,
                "label_largo_b": _ta_cg.get("label_largo_b") or _lbl_b_cg,
                "granularidad":  _ta_cg.get("granularidad") or "mes",
                "puede_generar_reporte": False,
                "sugerencia":    None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": True,
                "log_id": None,
            }

    if (_m_grafico_a or _m_grafico_b) and not _tiene_temporal and conv and conv.get("sql_generado"):
        # Resolver tipo de gráfico
        if _m_grafico_a:
            _tipo_raw = _m_grafico_a.group(2).lower().strip()
            _new_grafico = _TIPO_GRAFICO_MAP.get(_tipo_raw, "barras")
        else:
            # Sin tipo explícito: inferir desde columnas del tema activo
            _ta_cols = ((contexto_activo or {}).get("tema_activo") or {}).get("columnas") or []
            _ta_cols_l = [c.lower() for c in _ta_cols]
            if any(k in c for c in _ta_cols_l for k in _TIME_KEYS):
                _new_grafico = "lineas"
            elif 2 <= len(_ta_cols) <= 5:
                _new_grafico = "barras"
            else:
                _new_grafico = "barras_h"
        try:
            _pf_cols, _pf_rows = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
            _pf_rc = len(_pf_rows)
            _pf_elapsed = round((time.time() - start_time) * 1000, 2)
            _pf_log_id = log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado=conv["sql_generado"],
                estado="OK",
                filas_devueltas=_pf_rc,
                tiempo_ejecucion_ms=_pf_elapsed,
                categoria=conv.get("categoria") or "",
                explicacion=conv.get("explicacion") or "",
                resumen=conv.get("resumen") or "",
            )
            if _pf_rc > 0 and _pf_log_id and _pf_log_id > 0:
                crear_conversacion(context["user_id"], _pf_log_id)
            _pf_totales = calcular_totales_y_kpis(_pf_cols, _pf_rows)
            _pf_tipo_txt = {"barras": "barras", "barras_h": "barras horizontales",
                            "lineas": "líneas", "apiladas": "barras apiladas"}.get(_new_grafico, _new_grafico)
            _pf_respuesta = f"Aquí tienes los datos en gráfico de {_pf_tipo_txt}."
            if _new_grafico in ("barras", "barras_h", "apiladas"):
                _pf_respuesta += " ¿Lo quieres en línea, en tabla o comparado con el mes anterior?"
            else:
                _pf_respuesta += " ¿Lo quieres en barras, en tabla o comparado con el periodo anterior?"
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _pf_respuesta[:300], "ts": datetime.now().isoformat()},
                tema_activo=None,
                pregunta_pendiente=None,
            )
            return {
                "success": True,
                "tipo_respuesta": "consulta",
                "pregunta": pregunta,
                "explicacion": conv.get("explicacion") or "",
                "respuesta": _pf_respuesta,
                "mostrar": "grafico" if _new_grafico not in ("", "ninguno") else "texto",
                "mostrar_tabla": False,
                "ofrecer_reporte": False,
                "sugerencia": None,
                "puede_generar_reporte": _pf_rc > 0,
                "plantilla_disponible": None,
                "sql": conv["sql_generado"] if context["is_admin"] else None,
                "columnas": _pf_cols,
                "filas": _pf_rows,
                "total_filas": _pf_rc,
                "tiene_grafico": _new_grafico not in ("", "ninguno"),
                "grafico_tipo": _new_grafico,
                "log_id": _pf_log_id,
                "tiempo_ms": _pf_elapsed,
                "sucursal": context["sucursal_nombre"],
                "max_rows_alcanzado": _pf_rc >= max_rows,
                "totales": _pf_totales,
                "columnas_opcionales": [],
                "preguntas_relacionadas": [],
            }
        except Exception as _e_pf:
            logger.warning("Python-first cambio_grafico falló, siguiendo flujo normal: %s", _e_pf)

    # ── Python-first: "solo facturas" / "solo boletas" ──────────────────────
    # Reemplaza el filtro documen en el SQL anterior SIN tocar GROUP BY ni ORDER BY.
    _m_solo_doc = _RE_SOLO_TIPO_DOC.match(pregunta)
    if _m_solo_doc and conv and conv.get("sql_generado"):
        _sd_tipo = _m_solo_doc.group(1).lower().rstrip("s")  # "factura" o "boleta"
        _sd_documen = "FAC" if "factura" in _sd_tipo else "BOL"
        _sd_sql_orig = conv["sql_generado"]
        _sd_sql_new = _re.sub(
            r"\b(?:f\.)?documen\s+IN\s*\(\s*'FAC'\s*,\s*'BOL'\s*\)",
            f"f.documen = '{_sd_documen}'",
            _sd_sql_orig,
            flags=_re.IGNORECASE,
        )
        if _sd_sql_new != _sd_sql_orig:
            try:
                _sd_cols, _sd_rows = _revalidar_y_ejecutar(_sd_sql_new, context, max_rows)
                _sd_rc = len(_sd_rows)
                _sd_elapsed = round((time.time() - start_time) * 1000, 2)
                _sd_tipo_txt = "facturas" if _sd_documen == "FAC" else "boletas"
                _sd_respuesta = (
                    f"Aquí tienes los datos filtrando solo {_sd_tipo_txt} ({_sd_rc} registros)."
                    " ¿Lo quieres en gráfico o te lo preparo como reporte?"
                )
                _sd_log_id = log_query(
                    user_id=context["user_id"],
                    username=context["username"],
                    sucursal_id=context["sucursal_id"],
                    pregunta=pregunta,
                    sql_generado=_sd_sql_new,
                    estado="OK",
                    filas_devueltas=_sd_rc,
                    tiempo_ejecucion_ms=_sd_elapsed,
                    categoria=conv.get("categoria") or "",
                    explicacion=conv.get("explicacion") or "",
                    resumen=_sd_respuesta,
                )
                if _sd_rc > 0 and _sd_log_id and _sd_log_id > 0:
                    crear_conversacion(context["user_id"], _sd_log_id)
                upsert_contexto(
                    context["user_id"],
                    nuevo_turno={"pregunta": pregunta[:300], "resumen": _sd_respuesta[:300], "ts": datetime.now().isoformat()},
                    tema_activo=None,
                    pregunta_pendiente=None,
                )
                return {
                    "success": True,
                    "tipo_respuesta": "consulta",
                    "pregunta": pregunta,
                    "explicacion": conv.get("explicacion") or "",
                    "respuesta": _sd_respuesta,
                    "mostrar": "tabla",
                    "mostrar_tabla": True,
                    "ofrecer_reporte": False,
                    "sugerencia": None,
                    "puede_generar_reporte": _sd_rc > 0,
                    "plantilla_disponible": None,
                    "sql": _sd_sql_new if context["is_admin"] else None,
                    "columnas": _sd_cols,
                    "filas": _sd_rows,
                    "total_filas": _sd_rc,
                    "tiene_grafico": False,
                    "log_id": _sd_log_id,
                    "tiempo_ms": _sd_elapsed,
                    "sucursal": context["sucursal_nombre"],
                    "max_rows_alcanzado": _sd_rc >= max_rows,
                    "totales": {},
                    "columnas_opcionales": [],
                    "preguntas_relacionadas": [],
                }
            except Exception as _e_sd:
                logger.warning("Python-first solo_tipo_doc falló, siguiendo flujo normal: %s", _e_sd)

    # ── Python-first: categoría suelta ("las ventas") con conv activa ─────────
    # Si el usuario escribe solo una categoría y hay conv con filtro de fecha,
    # pedir aclaración en lugar de listar TODO sin período.
    _m_cat_pf = _RE_CATEGORIA_SUELTA.match(pregunta)
    if _m_cat_pf and conv and conv.get("sql_generado"):
        _prev_sql_pf = (conv.get("sql_generado") or "").lower()
        _tiene_fecha_pf = any(k in _prev_sql_pf for k in ("between", "yearweek", "fecha", "fecemi"))
        if _tiene_fecha_pf:
            _cat_pf = _m_cat_pf.group("categoria").lower()
            _per_pf = ((contexto_activo or {}).get("tema_activo") or {}).get("periodo_etiqueta") or ""
            if _per_pf:
                _acl_pf = (
                    f"¿Te refieres a {_cat_pf} de {_per_pf}? "
                    f"Dime si quieres el listado de ese período o de otro."
                )
            else:
                _acl_pf = (
                    f"¿Te refieres a {_cat_pf} del período de la consulta anterior? "
                    f"Puedes confirmar o indicarme otro período."
                )
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _acl_pf[:300], "ts": datetime.now().isoformat()},
                tema_activo=None,
                pregunta_pendiente=pregunta,
            )
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": _acl_pf,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": None,
            }

    # ── Python-first: "en tabla" después de comparación libre activa ─────────
    if _MOSTRAR_ESOS_RE.match(pregunta):
        _ta_et = (contexto_activo or {}).get("tema_activo") or {}
        if _ta_et.get("es_comparacion"):
            _ia_et  = _ta_et.get("fecha_inicio") or ""
            _fa_et  = _ta_et.get("fecha_fin") or ""
            _ib_et  = _ta_et.get("inicio_b") or ""
            _fb_et  = _ta_et.get("fin_b") or ""
            # Misma regla que el texto: la tabla compara solo los días que van
            # en el período actual (en curso), no la semana/mes completa de B.
            _fb_comp_et = _ta_et.get("fin_b_comparado") or _fb_et
            _lbl_a_et = _ta_et.get("label_a") or "Período A"
            _lbl_b_et = _ta_et.get("label_b") or "Período B"
            _gran_et  = _ta_et.get("granularidad") or "mes"
            if _ia_et and _fa_et and _ib_et and _fb_et:
                try:
                    # Clave numérica para alinear ambos períodos
                    if _gran_et == "año":
                        _clave_sel_et = "MONTH(f.fecha)"
                    elif _gran_et == "semana":
                        _clave_sel_et = "WEEKDAY(f.fecha)"  # 0=Lun..6=Dom
                    else:
                        _clave_sel_et = "DAY(f.fecha)"

                    def _run_et(fi, ff):
                        _parts_et = [
                            f"SELECT {_clave_sel_et} AS clave,",
                            "       SUM(f.total) AS total_vendido",
                            "FROM factura f",
                            "WHERE f.estado != 'ANU'",
                            "  AND f.documen IN ('FAC', 'BOL')",
                            "  AND f.fecha BETWEEN %s AND %s",
                        ]
                        _p_et = [fi, ff]
                        if not context.get("is_admin") and context.get("sucursal_id"):
                            _parts_et.append("  AND f.idsucursal = %s")
                            _p_et.append(context["sucursal_id"])
                        _parts_et.append(f"GROUP BY {_clave_sel_et} ORDER BY {_clave_sel_et} LIMIT 500")
                        with connection.cursor() as _cur_et:
                            _cur_et.execute("\n".join(_parts_et), _p_et)
                            _rows_et = _cur_et.fetchall()
                        return {int(r[0]): float(r[1] or 0) for r in _rows_et}

                    _map_a_et = _run_et(_ia_et, _fa_et)
                    _map_b_et = _run_et(_ib_et, _fb_comp_et)

                    # Rango de claves y etiquetas según granularidad
                    _DIAS_SEM_ET  = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
                    _MESES_ABR_ET = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
                    if _gran_et == "semana":
                        _claves_et  = list(range(7))
                        _lbl_clave_et = lambda k: _DIAS_SEM_ET[k]
                    elif _gran_et == "año":
                        _claves_et  = list(range(1, 13))
                        _lbl_clave_et = lambda k: _MESES_ABR_ET[k - 1]
                    else:
                        import calendar as _cal_et
                        _ia_p = [int(x) for x in _ia_et.split("-")]
                        _ib_p = [int(x) for x in _ib_et.split("-")]
                        _last_a_et = _cal_et.monthrange(_ia_p[0], _ia_p[1])[1]
                        _last_b_et = _cal_et.monthrange(_ib_p[0], _ib_p[1])[1]
                        _claves_et  = list(range(1, max(_last_a_et, _last_b_et) + 1))
                        _lbl_clave_et = lambda k: str(k)

                    def _fmt_et(n):
                        return f"S/ {n:,.2f}"

                    def _vars_et(va, vb):
                        """Devuelve (Variación S/, Variación %) con ▲/▼; 'nuevo' si antes era 0."""
                        if va == 0 and vb == 0:
                            return "—", "—"
                        _diff_et = va - vb
                        _flecha_et = "▲ " if _diff_et >= 0 else "▼ "
                        _diff_txt_et = _flecha_et + f"S/ {abs(_diff_et):,.2f}"
                        if vb == 0:
                            return _diff_txt_et, "nuevo"
                        _pct_et = round(_diff_et / vb * 100, 1)
                        return _diff_txt_et, _flecha_et + f"{abs(_pct_et)} %"

                    from datetime import date as _date_et, timedelta as _td_et
                    _fi_a_d = _date_et.fromisoformat(_ia_et)
                    _ff_a_d = _date_et.fromisoformat(_fa_et)
                    _fi_b_d = _date_et.fromisoformat(_ib_et)
                    _ff_b_d = _date_et.fromisoformat(_fb_comp_et)

                    def _valida_clave_et(clave, inicio, fin):
                        """La clave existe en el periodo; los días futuros/inexistentes no."""
                        try:
                            if _gran_et == "semana":
                                _dia = inicio + _td_et(days=int(clave))
                            elif _gran_et == "año":
                                _dia = _date_et(inicio.year, int(clave), 1)
                            else:
                                _dia = _date_et(inicio.year, inicio.month, int(clave))
                        except ValueError:
                            return False  # p. ej. día 31 de un mes de 30 días
                        return inicio <= _dia <= fin

                    _filas_et = []
                    for _k_et in _claves_et:
                        _ok_a_et = _valida_clave_et(_k_et, _fi_a_d, _ff_a_d)
                        _ok_b_et = _valida_clave_et(_k_et, _fi_b_d, _ff_b_d)
                        if not _ok_a_et and not _ok_b_et:
                            continue
                        _va_et = _map_a_et.get(_k_et, 0.0) if _ok_a_et else 0.0
                        _vb_et = _map_b_et.get(_k_et, 0.0) if _ok_b_et else 0.0
                        if _ok_a_et and _ok_b_et:
                            _d_et, _p_et = _vars_et(_va_et, _vb_et)
                        else:
                            _d_et, _p_et = "—", "—"
                        _filas_et.append([
                            _lbl_clave_et(_k_et),
                            _fmt_et(_va_et) if _ok_a_et else "—",
                            _fmt_et(_vb_et) if _ok_b_et else "—",
                            _d_et, _p_et,
                        ])
                    # Fila TOTAL con su variación
                    _tot_a_et = sum(_map_a_et.values())
                    _tot_b_et = sum(_map_b_et.values())
                    _d_tot_et, _p_tot_et = _vars_et(_tot_a_et, _tot_b_et)
                    _filas_et.append(["TOTAL", _fmt_et(_tot_a_et), _fmt_et(_tot_b_et), _d_tot_et, _p_tot_et])
                    _cols_et  = ["Día", _lbl_a_et, _lbl_b_et, "Variación S/", "Variación %"]
                    _rc_et    = len(_filas_et)
                    log_query(
                        user_id=context["user_id"],
                        username=context["username"],
                        sucursal_id=context["sucursal_id"],
                        pregunta=pregunta,
                        estado="OK",
                        categoria="comparacion_libre",
                        sql_generado="",
                        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
                        filas_devueltas=_rc_et,
                    )
                    upsert_contexto(
                        context["user_id"],
                        nuevo_turno={"pregunta": pregunta[:300], "resumen": f"Tabla {_lbl_a_et} vs {_lbl_b_et}", "ts": datetime.now().isoformat()},
                        tema_activo=None,
                        pregunta_pendiente=None,
                    )
                    return {
                        "success": True,
                        "tipo_respuesta": "consulta",
                        "respuesta": (
                            f"Tabla comparativa {_lbl_a_et} vs {_lbl_b_et}."
                            "\n¿Te lo preparo como reporte en PDF o Excel?"
                        ),
                        "explicacion": f"Comparación {_lbl_a_et} vs {_lbl_b_et}",
                        "mostrar": "tabla",
                        "mostrar_tabla": True,
                        "ofrecer_reporte": False,
                        "sugerencia": None,
                        "puede_generar_reporte": False,
                        "plantilla_disponible": None,
                        "sql": None,
                        "columnas": _cols_et,
                        "filas": _filas_et,
                        "total_filas": _rc_et,
                        "totales": {},
                        "tiene_grafico": False,
                        "log_id": None,
                    }
                except Exception as _e_et:
                    logger.warning("comparacion en tabla error: %s", _e_et)

    # ── Python-first: "muéstrame esos" / "esos" ──────────────────────────────
    if _MOSTRAR_ESOS_RE.match(pregunta) and conv and conv.get("sql_generado"):
        _filas_prev = conv.get("filas_devueltas", 0) or 0
        if _filas_prev > 1:
            # Re-ejecutar misma SQL sin Gemini
            try:
                _me_cols, _me_rows = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
                _me_rc = len(_me_rows)
                _me_elapsed = round((time.time() - start_time) * 1000, 2)
                _me_log_id = log_query(
                    user_id=context["user_id"],
                    username=context["username"],
                    sucursal_id=context["sucursal_id"],
                    pregunta=pregunta,
                    sql_generado=conv["sql_generado"],
                    estado="OK",
                    filas_devueltas=_me_rc,
                    tiempo_ejecucion_ms=_me_elapsed,
                    categoria=conv.get("categoria") or "",
                    explicacion=conv.get("explicacion") or "",
                    resumen=conv.get("resumen") or "",
                )
                if _me_rc > 0 and _me_log_id and _me_log_id > 0:
                    crear_conversacion(context["user_id"], _me_log_id)
                _me_totales = calcular_totales_y_kpis(_me_cols, _me_rows)
                _me_respuesta = (
                    f"Aquí tienes los {_me_rc} registros de "
                    f"{conv.get('explicacion') or 'la consulta anterior'}."
                    " ¿Lo quieres en gráfico o te lo preparo como reporte?"
                )
                _me_aditivo = bool(_re.search(
                    r"agreg|pon(?:le|er)?|a[ñn]ad|con\s+(?:la\s+)?tabla|tambien\s+(?:la\s+)?tabla|quiero\s+ver\s+(?:la\s+)?tabla",
                    _qt(pregunta.lower()),
                ))
                _ta_me = (contexto_activo or {}).get("tema_activo") or {}
                _me_grafico_tipo = _ta_me.get("grafico_tipo") or ""
                _me_tiene_grafico = bool(_me_aditivo and _me_grafico_tipo and _me_grafico_tipo != "ninguno")
                upsert_contexto(
                    context["user_id"],
                    nuevo_turno={"pregunta": pregunta[:300], "resumen": _me_respuesta[:300], "ts": datetime.now().isoformat()},
                    tema_activo=None,
                    pregunta_pendiente=None,
                )
                return {
                    "success": True,
                    "tipo_respuesta": "consulta",
                    "pregunta": pregunta,
                    "explicacion": conv.get("explicacion") or "",
                    "respuesta": _me_respuesta,
                    "mostrar": "tabla_grafico" if _me_tiene_grafico else "tabla",
                    "mostrar_tabla": True,
                    "ofrecer_reporte": False,
                    "sugerencia": None,
                    "puede_generar_reporte": _me_rc > 0,
                    "plantilla_disponible": None,
                    "sql": conv["sql_generado"] if context["is_admin"] else None,
                    "columnas": _me_cols,
                    "filas": _me_rows,
                    "total_filas": _me_rc,
                    "tiene_grafico": _me_tiene_grafico,
                    "grafico_tipo": _me_grafico_tipo if _me_tiene_grafico else "ninguno",
                    "log_id": _me_log_id,
                    "tiempo_ms": _me_elapsed,
                    "sucursal": context["sucursal_nombre"],
                    "max_rows_alcanzado": _me_rc >= max_rows,
                    "totales": _me_totales,
                    "columnas_opcionales": [],
                    "preguntas_relacionadas": [],
                }
            except Exception as _e_me:
                logger.warning("Python-first mostrar_esos falló, siguiendo flujo normal: %s", _e_me)
        elif _filas_prev <= 1:
            # Conteo → construir pregunta de listado para Gemini
            _ta_cat = ((contexto_activo or {}).get("tema_activo") or {}).get("categoria") or conv.get("categoria") or ""
            _ta_periodo = ((contexto_activo or {}).get("tema_activo") or {}).get("periodo_etiqueta") or ""
            # Inferir qué se contó mirando el SQL del turno anterior
            _prev_sql = (conv.get("sql_generado") or "").lower()
            _CAT_LISTADO_MAP = {
                "financiero": "ventas", "inventario": "productos en inventario",
                "compras": "compras", "clientes": "clientes",
            }
            if _ta_cat == "conteo":
                if "cliente" in _prev_sql:
                    if "factura" in _prev_sql:
                        # Conteo de clientes que compraron: listar con GROUP BY cliente
                        _listado_desc = (
                            "clientes distintos que compraron "
                            "(una fila por cliente con GROUP BY c.idcliente: "
                            "ruc, nombre, dirección, teléfono, num_compras, ultima_compra)"
                        )
                    else:
                        # Conteo del directorio de clientes: listar tabla clientes directo
                        _listado_desc = (
                            "clientes registrados "
                            "(una fila por cliente de la tabla clientes, sin JOIN a factura: "
                            "ruc, nombre, dirección, teléfono)"
                        )
                elif "producto" in _prev_sql or "articulo" in _prev_sql:
                    _listado_desc = "productos"
                elif "compra" in _prev_sql:
                    _listado_desc = "compras"
                else:
                    _listado_desc = "ventas"
            else:
                _listado_desc = _CAT_LISTADO_MAP.get(_ta_cat, _ta_cat or "ventas")
            if _ta_periodo:
                _pf_pregunta_override = (
                    f"muéstrame la lista de {_listado_desc} de {_ta_periodo}"
                    f" (listado con filas individuales, sin COUNT, sin GROUP BY)"
                )
            else:
                _pf_pregunta_override = (
                    f"muéstrame la lista de {_listado_desc}"
                    f" (listado con filas individuales, sin COUNT, sin GROUP BY)"
                )

    # ── Python-first: "compáralo con X" / "vs X" usando contexto activo ─────
    _m_compara_con = _RE_COMPARAR_CON.match(pregunta)
    if _m_compara_con and contexto_activo:
        _ta_cc = (contexto_activo or {}).get("tema_activo") or {}
        _ta_fi_cc = _ta_cc.get("fecha_inicio") or ""
        _ta_ff_cc = _ta_cc.get("fecha_fin") or ""
        _ta_lbl_cc = _ta_cc.get("periodo_etiqueta") or ""
        # Consultas relativas ("semana pasada") guardan el rango solo en la etiqueta
        # y dejan fechas explícitas vacías. Recuperar el rango desde la etiqueta
        # para que "compáralo con..." sea relativo al periodo activo, no a hoy.
        _per_a_inf = None
        if not (_ta_fi_cc and _ta_ff_cc) and _ta_lbl_cc:
            _per_a_inf = _parsear_periodo_libre(_ta_lbl_cc)
            if _per_a_inf:
                _ta_fi_cc = _per_a_inf["inicio"]
                _ta_ff_cc = _per_a_inf["fin"]

        def _gran_cc_desde_contexto():
            """La etiqueta manda; si no, se infiere del rango (mes en curso < 25 días)."""
            import calendar as _cal_cc2
            from datetime import date as _d_cc2
            _lbl = _qt(_ta_lbl_cc)
            if "año en curso" in _lbl:
                return "año"
            if "semana en curso" in _lbl:
                return "semana"
            if "mes en curso" in _lbl:
                return "mes"
            try:
                _d1 = _d_cc2.fromisoformat(_ta_fi_cc)
                _d2 = _d_cc2.fromisoformat(_ta_ff_cc)
                if _d1.month == 1 and _d1.day == 1 and _d2.month == 12:
                    return "año"
                if _d1.day == 1 and _d2.day == _cal_cc2.monthrange(_d1.year, _d1.month)[1]:
                    return "mes"
                return "semana" if (_d2 - _d1).days <= 7 else "mes"
            except Exception:
                return "mes"

        def _lbl_corto_cc(fi, ff, gran, etiqueta):
            """Etiqueta breve y legible para la leyenda del gráfico."""
            try:
                from datetime import date as _d_lbl
                _fi_l = _d_lbl.fromisoformat(fi)
                if gran == "año":
                    return str(_fi_l.year)
                if gran == "mes":
                    return f"{_MESES_NOMBRE[_fi_l.month - 1].capitalize()} {_fi_l.year}"
                _ff_l = _d_lbl.fromisoformat(ff)
                _et = _qt(etiqueta or "")
                if any(k in _et for k in ("pasad", "anterior", "antepas")):
                    return "Semana anterior"
                if any(k in _et for k in ("esta", "actual", "en curso")):
                    return "Semana actual"
                return f"{_fi_l.strftime('%d/%m')}–{_ff_l.strftime('%d/%m')}"
            except Exception:
                return etiqueta or "Período"

        if _ta_fi_cc and _ta_ff_cc:
            # Contextos guardados antes de esta corrección pueden traer el fin
            # del mes completo; se recorta al día de hoy si el periodo sigue abierto.
            try:
                from datetime import date as _d_cc
                _fi_cc_d = _d_cc.fromisoformat(_ta_fi_cc)
                _ff_cc_d = _d_cc.fromisoformat(_ta_ff_cc)
                if _fi_cc_d <= _d_cc.today() < _ff_cc_d:
                    _ta_ff_cc = str(_d_cc.today())
            except Exception:
                pass
            _target_txt_cc = _m_compara_con.group(1).strip()
            _target_norm_cc = _qt(_target_txt_cc.lower())
            _per_b_cc = None
            # "anterior/pasada/pasado" relativo al período A (no a hoy)
            _es_rel_anterior = bool(_re.search(r"\b(anterior|pasad[ao])\b", _target_norm_cc))
            _gran_a_cc_pre = _gran_cc_desde_contexto()
            if _es_rel_anterior:
                try:
                    import calendar as _cal_cc
                    from datetime import date as _d_ccr, timedelta as _td_ccr
                    _fi_a = _d_ccr.fromisoformat(_ta_fi_cc)
                    _ff_a = _d_ccr.fromisoformat(_ta_ff_cc)
                    if "semana" in _target_norm_cc or _gran_a_cc_pre == "semana":
                        _fi_b = _fi_a - _td_ccr(days=7)
                        # La semana anterior ya terminó: mostrar sus 7 días reales
                        # en el gráfico, aunque la actual esté en curso.
                        _ff_b = _fi_b + _td_ccr(days=6)
                        _per_b_cc = {
                            "inicio": str(_fi_b), "fin": str(_ff_b),
                            "label": f"semana anterior ({_fi_b.strftime('%d/%m')}–{_ff_b.strftime('%d/%m')})",
                            "label_corto": "Semana anterior",
                            "granularidad": "semana",
                            "fin_comparado": str(_ff_a - _td_ccr(days=7)),
                        }
                    elif "mes" in _target_norm_cc or _gran_a_cc_pre == "mes":
                        _m_b = _fi_a.month - 1 or 12
                        _y_b = _fi_a.year if _fi_a.month > 1 else _fi_a.year - 1
                        _ult_b = _cal_cc.monthrange(_y_b, _m_b)[1]
                        # misma regla de "mismo día" si A es mes en curso
                        _hoy_ccr = _d_ccr.today()
                        _dia_fin_b = _ult_b
                        if _fi_a.year == _hoy_ccr.year and _fi_a.month == _hoy_ccr.month and _ff_a.day < _ult_b:
                            _dia_fin_b = min(_ff_a.day, _ult_b)
                        _per_b_cc = {
                            "inicio": str(_d_ccr(_y_b, _m_b, 1)),
                            "fin": str(_d_ccr(_y_b, _m_b, _dia_fin_b)),
                            "label": f"{_MESES_NOMBRE[_m_b - 1].capitalize()} {_y_b}",
                            "label_corto": f"{_MESES_NOMBRE[_m_b - 1].capitalize()} {_y_b}",
                            "granularidad": "mes",
                        }
                    elif "año" in _target_norm_cc or "anio" in _target_norm_cc or _gran_a_cc_pre == "año":
                        _y_b = _fi_a.year - 1
                        _per_b_cc = {
                            "inicio": str(_d_ccr(_y_b, 1, 1)), "fin": str(_d_ccr(_y_b, 12, 31)),
                            "label": str(_y_b), "label_corto": str(_y_b),
                            "granularidad": "año",
                        }
                except Exception:
                    _per_b_cc = None
            if not _per_b_cc:
                _per_b_cc = _parsear_periodo_libre(_target_txt_cc)
            if not _per_b_cc:
                # Intentar con contexto de granularidad de período A
                try:
                    from datetime import datetime as _dtcc
                    _d_fi_cc = _dtcc.strptime(_ta_fi_cc, "%Y-%m-%d").date()
                    _d_ff_cc = _dtcc.strptime(_ta_ff_cc, "%Y-%m-%d").date()
                    _gran_a_cc = _gran_cc_desde_contexto()
                    _per_a_ctx = {
                        "inicio": _ta_fi_cc, "fin": _ta_ff_cc,
                        "label": _ta_lbl_cc, "granularidad": _gran_a_cc,
                    }
                    _per_b_cc = _parsear_con_contexto_a(_target_txt_cc, _per_a_ctx)
                except Exception:
                    pass
            if _per_b_cc:
                _gran_cc = _gran_cc_desde_contexto()
                # Mes en curso vs mes completo: usar el mismo día de corte en B.
                try:
                    import calendar as _cal_align
                    from datetime import date as _d_align
                    _fi_a_al = _d_align.fromisoformat(_ta_fi_cc)
                    _ff_a_al = _d_align.fromisoformat(_ta_ff_cc)
                    _fi_b_al = _d_align.fromisoformat(_per_b_cc["inicio"])
                    _ff_b_al = _d_align.fromisoformat(_per_b_cc["fin"])
                    _ult_a_al = _cal_align.monthrange(_fi_a_al.year, _fi_a_al.month)[1]
                    _ult_b_al = _cal_align.monthrange(_fi_b_al.year, _fi_b_al.month)[1]
                    if (
                        _gran_cc == "mes"
                        and _fi_a_al.day == 1
                        and _ff_a_al.day < _ult_a_al
                        and _fi_b_al.day == 1
                        and _ff_b_al.day == _ult_b_al
                    ):
                        _dia_al = min(_ff_a_al.day, _ult_b_al)
                        _per_b_cc["fin"] = str(_d_align(_fi_b_al.year, _fi_b_al.month, _dia_al))
                        _mes_al = _MESES_NOMBRE[_fi_b_al.month - 1].capitalize()
                        _per_b_cc["label"] = (
                            f"{_mes_al} {_fi_b_al.year} "
                            f"(01/{_fi_b_al.month:02d}–{_dia_al:02d}/{_fi_b_al.month:02d})"
                        )
                except Exception:
                    pass
                _lbl_largo_a_cc = _ta_lbl_cc or _ta_fi_cc
                _lbl_a_cc = (
                    (_per_a_inf or {}).get("label_corto")
                    or _lbl_corto_cc(_ta_fi_cc, _ta_ff_cc, _gran_cc, _lbl_largo_a_cc)
                )
                _lbl_b_cc = _lbl_corto_cc(
                    _per_b_cc["inicio"], _per_b_cc["fin"], _gran_cc,
                    _per_b_cc.get("label_corto") or _per_b_cc["label"],
                )
                # Capitalizar nombres de mes en las etiquetas
                _lbl_a_cc = " ".join(w.capitalize() if w.lower() in _MESES_ESP else w for w in _lbl_a_cc.split())
                _lbl_b_cc = " ".join(w.capitalize() if w.lower() in _MESES_ESP else w for w in _lbl_b_cc.split())
                # Orden cronológico y fechas exactas: el usuario pidió comparar
                # con el mes anterior, no anteponer el mes en curso.
                _cmp_txt_cc = _texto_comparando_cronologico({
                    "inicio_a": _ta_fi_cc, "fin_a": _ta_ff_cc,
                    "inicio_b": _per_b_cc["inicio"], "fin_b": _per_b_cc["fin"],
                    "label_a": _lbl_a_cc, "label_b": _lbl_b_cc,
                })
                log_query(
                    user_id=context["user_id"],
                    username=context["username"],
                    sucursal_id=context["sucursal_id"],
                    pregunta=pregunta,
                    estado="OK",
                    categoria="comparacion_libre",
                    sql_generado="",
                    tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
                )
                # Guardar comparación en tema_activo para "en lineal"/"en tabla" posteriores
                _ctx_tema_cc = {
                    "es_comparacion": True,
                    "fecha_inicio":   _ta_fi_cc,
                    "fecha_fin":      _ta_ff_cc,
                    "periodo_etiqueta": _lbl_largo_a_cc,
                    "inicio_b":       _per_b_cc["inicio"],
                    "fin_b":          _per_b_cc["fin"],
                    "fin_b_comparado": _per_b_cc.get("fin_comparado"),
                    "label_a":        _lbl_a_cc,
                    "label_b":        _lbl_b_cc,
                    "label_largo_a":  _lbl_largo_a_cc,
                    "label_largo_b":  _per_b_cc["label"],
                    "granularidad":   _gran_cc,
                    "categoria":      (_ta_cc.get("categoria") or "ventas"),
                    "columnas":       [],
                    "filtros_activos": (_ta_cc.get("filtros_activos") or {}),
                }
                upsert_contexto(
                    context["user_id"],
                    nuevo_turno={"pregunta": pregunta[:300], "resumen": _cmp_txt_cc[:300], "ts": datetime.now().isoformat()},
                    tema_activo=_ctx_tema_cc,
                    pregunta_pendiente=None,
                )
                return {
                    "success": True,
                    "tipo_respuesta": "comparacion_libre",
                    "respuesta": _cmp_txt_cc,
                    "grafico_tipo":   "barras",
                    "inicio_a":      _ta_fi_cc,
                    "fin_a":         _ta_ff_cc,
                    "label_a":       _lbl_a_cc,
                    "label_largo_a": _lbl_largo_a_cc,
                    "inicio_b":      _per_b_cc["inicio"],
                    "fin_b":         _per_b_cc["fin"],
                    "fin_b_comparado": _per_b_cc.get("fin_comparado"),
                    "label_b":       _lbl_b_cc,
                    "label_largo_b": _per_b_cc["label"],
                    "granularidad":  _gran_cc,
                    "puede_generar_reporte": False,
                    "sugerencia":    None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "totales": {}, "tiene_grafico": True,
                    "log_id": None,
                }

    # ── Construir contexto enriquecido para ENTENDER ──────────────────────────
    _historial_ctx = []
    try:
        _ultimas = get_ultimas_consultas(context["user_id"], n=5)
        for _h in reversed(_ultimas):
            _p_h = (_h.get("pregunta") or "")[:120]
            _r_h = (_h.get("resumen") or _h.get("explicacion") or "")[:100]
            _s_h = (_h.get("sql_generado") or "")[:400]
            if _p_h:
                _historial_ctx.append({"pregunta": _p_h, "respuesta": _r_h, "sql": _s_h})
    except Exception as _e_hist:
        logger.warning("No se pudo obtener historial para ENTENDER: %s", _e_hist)

    _tabla_activa_ctx = None
    if conv:
        _estado_conv = conv.get("estado", "")
        if _estado_conv == "vista_previa" and conv.get("diseno_json"):
            try:
                _d_ta = _json.loads(conv["diseno_json"])
                _cols_ta = _d_ta.get("columnas") or []
                _enc_ta = _d_ta.get("encabezados") or {}
                _tabla_activa_ctx = {
                    "titulo": _d_ta.get("titulo", ""),
                    "estado": "vista_previa",
                    "columnas": [
                        {"interno": c, "visible": _enc_ta.get(c, formatear_encabezado(c))}
                        for c in _cols_ta
                    ],
                }
            except Exception as _e_ta:
                logger.warning("No se pudo construir tabla_activa_ctx: %s", _e_ta)
        elif _estado_conv == "respondido":
            _d_resp = None
            if conv.get("diseno_json"):
                try:
                    _d_resp = _json.loads(conv["diseno_json"])
                except Exception:
                    pass
            if _d_resp:
                _cols_r = _d_resp.get("columnas") or []
                _enc_r  = _d_resp.get("encabezados") or {}
                _tabla_activa_ctx = {
                    "titulo": _d_resp.get("titulo") or conv.get("explicacion", ""),
                    "estado": "respondido",
                    "columnas": [
                        {"interno": c, "visible": _enc_r.get(c, formatear_encabezado(c))}
                        for c in _cols_r
                    ],
                    "sql": (conv.get("sql_generado") or "")[:400],
                }
            elif conv.get("explicacion"):
                _tabla_activa_ctx = {
                    "titulo": conv.get("explicacion", ""),
                    "estado": "respondido",
                    "columnas": [],
                    "sql": (conv.get("sql_generado") or "")[:400],
                }

    system_prompt = build_system_prompt(
        sucursal_id=context["sucursal_id"],
        is_admin=context["is_admin"],
        username=context["username"],
        sucursal_nombre=context["sucursal_nombre"],
        sucursales=sucursales,
        nombre_usuario=_nombre_usuario_display,
        historial=_historial_ctx,
        tabla_activa=_tabla_activa_ctx,
        contexto_activo=contexto_activo,
    )

    # [F7] Detección de sucursal pedida (solo admin)
    sucursal_pedida_id = None
    sucursal_pedida_nombre = None
    if context["is_admin"] and sucursales:
        _m_suc = _re.search(r'sucursal\s+(\w+(?:\s+\w+)?)', pregunta, _re.IGNORECASE)
        if _m_suc:
            _token = _m_suc.group(1).strip().lower()
            for _s in sucursales:
                if str(_s["id"]) == _token or _token in _s["nombre"].lower():
                    sucursal_pedida_id = _s["id"]
                    sucursal_pedida_nombre = _s["nombre"]
                    break
            if sucursal_pedida_id is None:
                _lista = ", ".join(f"'{s['nombre']}'" for s in sucursales)
                return {
                    "success": False,
                    "error": f"No existe la sucursal solicitada. Sucursales disponibles: {_lista}.",
                    "status_code": 400,
                }

    _pregunta_entender = _pf_pregunta_override or pregunta
    if context["is_admin"] and sucursal_pedida_id:
        _pregunta_entender = (
            pregunta
            + f"\n[FILTRO OBLIGATORIO]: El WHERE debe contener: idsucursal = {sucursal_pedida_id}."
        )
    elif not context["is_admin"] and context["sucursal_id"]:
        # Si el no-admin menciona otra sucursal, dar la instrucción a Gemini desde el inicio
        # para evitar el reintento costoso (fix del tiempo de 57s)
        _mh = _re.findall(r'sucursal\s+(\w+)', pregunta.lower())
        _suc_id_h = str(context["sucursal_id"])
        _suc_l_h  = context["sucursal_nombre"].lower()
        if any(_m != _suc_id_h and _m not in _suc_l_h for _m in _mh):
            _pregunta_entender = (
                pregunta
                + f"\n[NOTA]: Solo tienes acceso a tu sucursal."
                f" Genera la consulta filtrando por idsucursal = {context['sucursal_id']}."
            )

    # ── ENTENDER: llamada única a Gemini ──────────────────────────────────────
    modelo_usado = None
    _reintentos = 0
    _t_entender = 0.0
    _t_sql = 0.0
    _t_responder = 0.0
    t0_entender = time.time()
    entender_resp = {}
    entender_tipo = None
    pregunta_completa = pregunta   # puede sobreescribirse por ENTENDER
    if _entender_directo:
        # Undo detectado Python-first: omitir llamada a Gemini
        entender_tipo = _entender_directo
    else:
        try:
            entender_resp = _call_gemini_con_reintento(system_prompt, _pregunta_entender)
            modelo_usado = entender_resp.pop("_modelo_usado", None)
            _t_entender = time.time() - t0_entender
            logger.info("[ENTENDER] Gemini: %.0f ms | modelo: %s | tipo: %s",
                        _t_entender * 1000, modelo_usado, entender_resp.get("tipo"))
            entender_tipo = entender_resp.get("tipo", "")
            pregunta_completa = entender_resp.get("pregunta_completa") or pregunta
        except GeminiClientError as gce:
            elapsed = (time.time() - start_time) * 1000
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                estado="ERROR_LLM",
                tiempo_ejecucion_ms=elapsed,
                mensaje_error=str(gce),
            )
            _err_msg = str(gce)
            if "429" in _err_msg or "agotados" in _err_msg.lower():
                _err_msg = "Se alcanzó el límite de uso de la IA. Intenta en unos minutos."
            return {"success": False, "error": _err_msg, "status_code": 500}
        except Exception as _e_ent:
            _t_entender = time.time() - t0_entender
            logger.warning("ENTENDER: Gemini falló (%.1fs, %s), usando fallback Python.", _t_entender, _e_ent)
            entender_tipo = _fallback_tipo(pregunta, conv)

        if not entender_tipo:
            entender_tipo = _fallback_tipo(pregunta, conv)

    # El periodo en curso se guarda en el contexto hasta hoy, no hasta el final
    # del mes/año que pudo proponer el modelo. Así "compáralo con octubre"
    # hereda un fin de noviembre correcto.
    _per_cur_ent = _detectar_periodo_en_curso(pregunta)
    if _per_cur_ent:
        entender_resp["fecha_inicio"] = _per_cur_ent["inicio"]
        entender_resp["fecha_fin"] = _per_cur_ent["fin"]
        entender_resp["periodo_etiqueta"] = _per_cur_ent.get("label") or entender_resp.get("periodo_etiqueta", "")

    # ── Dispatch por tipo ─────────────────────────────────────────────────────
    if entender_tipo == "conversacion":
        _resp_conv = (entender_resp.get("respuesta") or "").strip()
        if not _resp_conv:
            _resp_conv = "¿En qué puedo ayudarte con ventas, inventario, compras o clientes?"
        # El saludo aparece solo en el primer turno o si el usuario saluda.
        if _turnos_previos > 0 and not any(
                k in _qt(pregunta or "").lower()
                for k in ("hola", "buenas", "buenos dias", "hey", "holis")):
            _resp_conv = _quitar_saludo(_resp_conv)
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            sql_generado="",
            estado="OK",
            categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            modelo_usado=modelo_usado,
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_conv[:300], "ts": datetime.now().isoformat()},
            tema_activo=None,
            pregunta_pendiente=None,
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _resp_conv,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    if entender_tipo == "cancelar":
        if conv:
            actualizar_conversacion(conv["id"], estado="cancelado")
        return {
            "success": True,
            "tipo_respuesta": "cancelado",
            "respuesta": "Entendido, no se generará el reporte. ¿En qué más puedo ayudarte?",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": conv["log_id"] if conv else None,
        }

    if entender_tipo == "aclarar":
        _resp_acl = (entender_resp.get("respuesta") or "").strip()
        if not _resp_acl:
            _resp_acl = "No entendí bien tu consulta. ¿Puedes ser más específico?"
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_acl[:300], "ts": datetime.now().isoformat()},
            tema_activo=None,
            pregunta_pendiente=pregunta,
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _resp_acl,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    if entender_tipo == "accion_bloqueada":
        _resp_blq = (entender_resp.get("respuesta") or "").strip()
        elapsed = (time.time() - start_time) * 1000
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="ERROR_SECURITY",
            tiempo_ejecucion_ms=elapsed,
            mensaje_error="Acción bloqueada por ENTENDER.",
            modelo_usado=modelo_usado,
        )
        return {
            "success": False,
            "error": _resp_blq or "Solo puedo consultar información, no modificarla ni eliminarla.",
            "status_code": 403,
        }

    if entender_tipo == "generar_reporte":
        if not conv:
            # Intentar recuperar la última conversación cancelada reciente
            _conv_canc = get_ultima_conv_cancelada(context["user_id"])
            if _conv_canc:
                actualizar_conversacion(_conv_canc["id"], estado="respondido")
                conv = {**_conv_canc, "estado": "respondido"}
            else:
                return {
                    "success": True,
                    "tipo_respuesta": "conversacion",
                    "respuesta": "¿De qué datos quieres el reporte?",
                    "puede_generar_reporte": False,
                    "sugerencia": None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "totales": {}, "tiene_grafico": False,
                    "log_id": None,
                }
        if conv["estado"] == "respondido":
            try:
                cols_vp, rows_vp = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("ENTENDER/generar_reporte/eleccion_tipo: conv_id=%s: %s", conv["id"], _e)
                cols_vp, rows_vp = [], []
            cols_vp_enr, rows_vp_enr, _opcionales_vp = [], [], []
            if cols_vp:
                cols_vp_enr, rows_vp_enr, _opcionales_vp = _enriquecer_filas(
                    conv.get("categoria") or "", cols_vp, rows_vp,
                    sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
            # Las plantillas nunca se aplican solas: hace falta pedirlas.
            _plantilla_ec = None
            _diseno_vp2 = diseno_por_defecto(conv.get("categoria") or "", cols_vp_enr, conv.get("explicacion") or "")
            actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_vp2)
            _totales_vp2 = calcular_totales_y_kpis(cols_vp_enr, rows_vp_enr)
            _cls_vp2 = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_vp2 = _cls_vp2().hallazgos(cols_vp_enr, rows_vp_enr) if rows_vp_enr else ""
            _vista_vp2 = construir_vista_previa(_diseno_vp2, cols_vp_enr, rows_vp_enr, _totales_vp2, _hall_vp2)
            _vista_vp2["tipo_grafico"] = _diseno_vp2.get("tipo_grafico", "ninguno")
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "respuesta": "Aquí tienes la vista previa. ¿Lo descargo en PDF o Excel, con o sin gráfico?",
                "vista_previa": _vista_vp2,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": {"id": _plantilla_ec["id"], "nombre": _plantilla_ec["nombre"]} if _plantilla_ec else None,
                "columnas": [], "filas": [],
                "total_filas": len(rows_vp_enr),
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
                "columnas_opcionales": _opcionales_vp,
            }
        elif conv["estado"] == "vista_previa":
            log_gen = get_log_by_id(conv["log_id"])
            if not log_gen:
                return {"success": False, "error": "No se encontró el registro original.", "status_code": 404}
            try:
                cols_gen, rows_gen = _revalidar_y_ejecutar(log_gen["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("ENTENDER/generar_reporte/vista_previa: conv_id=%s: %s", conv["id"], _e)
                return {"success": False, "error": "No se pudo recuperar los datos para el reporte.", "status_code": 500}
            _diseno_cg = None
            if conv.get("diseno_json"):
                try:
                    _diseno_cg = _json.loads(conv["diseno_json"])
                except Exception as _e_dj:
                    logger.warning("ENTENDER/generar_reporte: diseno_json inválido: %s", _e_dj)
            if columnas_config:
                _diseno_cg = _diseno_cg or diseno_por_defecto(
                    log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
                )
                _diseno_cg["columnas"] = [item["key"] for item in columnas_config]
                _diseno_cg["encabezados"] = {
                    item["key"]: item["etiqueta"]
                    for item in columnas_config
                    if item.get("etiqueta") and item["etiqueta"] != formatear_encabezado(item["key"])
                }
            archivos = _generar_archivos_reporte(log_gen, context, cols_gen, rows_gen, max_rows, diseno=_diseno_cg)
            actualizar_conversacion(conv["id"], estado="generado")
            _firma_cg = "|".join(sorted(cols_gen))
            _diseno_cg_save = _diseno_cg or diseno_por_defecto(
                log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
            )
            _nombre_cg = _limpiar_titulo_plantilla(_diseno_cg_save.get("titulo") or log_gen.get("explicacion") or "Reporte")
            if guardar_plantilla:
                try:
                    guardar_o_actualizar_plantilla(
                        user_id=context["user_id"],
                        categoria=log_gen.get("categoria") or "",
                        firma=_firma_cg,
                        nombre=_nombre_cg,
                        diseno=_diseno_cg_save,
                        pregunta=log_gen.get("pregunta") or "",
                    )
                except Exception as _e_pt:
                    logger.warning("ENTENDER/generar_reporte: no se pudo guardar plantilla: %s", _e_pt)
            _resp_gen = {
                "success": True,
                "tipo_respuesta": "reporte_generado",
                "respuesta": ("Listo. Tu reporte ha sido generado. Puedes descargarlo abajo."
                              + ("" if guardar_plantilla else " ¿Quieres guardarlo como plantilla?")),
                "puede_generar_reporte": False,
                "sugerencia": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": bool(archivos.get("excel_grafico_nombre")),
                "log_id": conv["log_id"],
                **archivos,
            }
            if not guardar_plantilla:
                _resp_gen["solicitar_guardar_plantilla"] = True
                _resp_gen["plantilla_data"] = {
                    "firma": _firma_cg,
                    "nombre": _nombre_cg,
                    "categoria": log_gen.get("categoria") or "",
                    "pregunta": log_gen.get("pregunta") or "",
                    "diseno": _diseno_cg_save,
                }
                try:
                    _ta_pt_gen = (contexto_activo or {}).get("tema_activo") or {}
                    upsert_contexto(
                        context["user_id"], nuevo_turno=None,
                        tema_activo={**_ta_pt_gen, "guardar_plantilla_pendiente": {
                            "firma": _firma_cg,
                            "nombre": _nombre_cg,
                            "categoria": log_gen.get("categoria") or "",
                            "pregunta": log_gen.get("pregunta") or "",
                            "diseno": _diseno_cg_save,
                            "solicitado_nombre": False,
                        }},
                        pregunta_pendiente=None,
                    )
                except Exception as _e_pt_pending:
                    logger.warning(" ENTENDER/generar_reporte: no se pudo marcar plantilla pendiente: %s", _e_pt_pending)
            return _resp_gen
        else:
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": "No hay una vista previa activa para confirmar. Primero haz una consulta.",
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"] if conv else None,
            }

    if entender_tipo == "editar_tabla":
        if not conv:
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": "No hay una tabla activa para editar. Primero realiza una consulta.",
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": None,
            }

        # ── Re-ejecutar SQL para obtener columnas/filas actuales ──────────────
        try:
            _cols_et, _rows_et = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
        except Exception as _e_et:
            logger.error("ENTENDER/editar_tabla: re-ejecución SQL falló: %s", _e_et)
            return {"success": False, "error": "No se pudo recuperar los datos para editar la vista.", "status_code": 500}
        _cols_et, _rows_et, _opcionales_et = _enriquecer_filas(
            conv.get("categoria") or "", _cols_et, _rows_et,
            sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))

        # ── Diseño actual (persiste entre respondido → vista_previa) ──────────
        _diseno_et = (
            _json.loads(conv["diseno_json"])
            if conv.get("diseno_json")
            else diseno_por_defecto(conv.get("categoria") or "", _cols_et, conv.get("explicacion") or "")
        )
        _encabezados_et = _diseno_et.get("encabezados") or {}
        _cols_vis_et    = _diseno_et.get("columnas") or _cols_et

        # ── Historial de diseños para undo (hasta 5 estados) ─────────────────
        _hist_disenos: list = []
        try:
            if conv.get("historial_disenos_json"):
                _hist_disenos = _json.loads(conv["historial_disenos_json"]) or []
        except Exception:
            _hist_disenos = []

        # ── Python-first: intentar parsear sin llamar a Gemini ───────────────
        _py_ops, _necesita_gemini, _es_deshacer = parsear_operaciones_python(
            pregunta, _cols_vis_et, _encabezados_et
        )

        # ── Deshacer ─────────────────────────────────────────────────────────
        if _es_deshacer:
            if not _hist_disenos:
                return {
                    "success": True,
                    "tipo_respuesta": "conversacion",
                    "respuesta": "No hay cambios anteriores que deshacer.",
                    "puede_generar_reporte": False,
                    "sugerencia": None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"],
                }
            _diseno_restaurado = _hist_disenos.pop()
            actualizar_conversacion(
                conv["id"],
                estado="vista_previa",
                diseno=_diseno_restaurado,
                historial_disenos=_hist_disenos if _hist_disenos else None,
            )
            _tot_r  = calcular_totales_y_kpis(_cols_et, _rows_et)
            _cls_r  = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_r = _cls_r().hallazgos(_cols_et, _rows_et) if _rows_et else ""
            _vista_r = construir_vista_previa(_diseno_restaurado, _cols_et, _rows_et, _tot_r, _hall_r)
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "respuesta": "Restauré el diseño anterior. ¿Quieres otro cambio o genero el reporte?",
                "vista_previa": _vista_r,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": conv.get("filas_devueltas") or 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
                "columnas_opcionales": _opcionales_et,
            }

        # ── Obtener ops: Python primero; si falla → DISENO_PROMPT ─────────────
        _origen_ops = "python"
        if _py_ops:
            _ops_et = _py_ops
        elif _necesita_gemini:
            _origen_ops = "gemini_diseno"
            _muestra_et = _rows_et[:2] if _rows_et else []
            _ctx_diseno = {
                "titulo": _diseno_et.get("titulo", ""),
                "columnas_disponibles": [
                    {"interno": c, "visible": _encabezados_et.get(c, formatear_encabezado(c))}
                    for c in _cols_vis_et
                ],
                "filas_ejemplo": [
                    {c: (row[i] if isinstance(row, list) else row.get(c, ""))
                     for i, c in enumerate(_cols_vis_et[:8])}
                    for row in _muestra_et
                ],
            }
            try:
                _diseno_raw = _call_gemini_con_reintento(
                    DISENO_PROMPT,
                    _json.dumps({"pedido": pregunta, "contexto": _ctx_diseno}, ensure_ascii=False),
                    temperature=0.1,
                )
                _diseno_parsed = _json.loads(_diseno_raw)
                if _diseno_parsed.get("mensaje") == "nueva_consulta":
                    return {
                        "success": True,
                        "tipo_respuesta": "conversacion",
                        "respuesta": "Eso parece una consulta nueva. ¿Quieres que busque esa información?",
                        "puede_generar_reporte": False,
                        "sugerencia": None,
                        "plantilla_disponible": None,
                        "columnas": [], "filas": [], "total_filas": 0,
                        "totales": {}, "tiene_grafico": False,
                        "log_id": conv["log_id"],
                    }
                _ops_et = _diseno_parsed.get("operaciones") or []
            except Exception as _e_dp:
                logger.warning("DISENO_PROMPT falló, usando ops de ENTENDER: %s", _e_dp)
                _ops_et = entender_resp.get("operaciones") or []
                _origen_ops = "entender_fallback"
        else:
            _ops_et = entender_resp.get("operaciones") or []
            _origen_ops = "entender"

        # Fallback determinista para columnas opcionales que el LLM no mapeó
        # (p. ej. «agrega la serie y numero» → numero_comprobante).
        if not _ops_et and _opcionales_et:
            _q_norm_opc = _qt(pregunta.lower())
            for _col_opc in _opcionales_et:
                _etq_opc = _qt(formatear_encabezado(_col_opc).lower())
                _palabras_opc = [
                    p for p in _re.findall(r"[a-z]{4,}", _etq_opc)
                    if p not in ("columna", "campo", "mostrar", "agregar")
                ]
                if any(p in _q_norm_opc for p in _palabras_opc):
                    _ops_et = [{"tipo": "mostrar_columna", "columna": _col_opc}]
                    _origen_ops = "python_opcional"
                    break

        if not _ops_et:
            _encab_list = [_encabezados_et.get(c, formatear_encabezado(c)) for c in _cols_vis_et]
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": "No encontré esa columna. Las columnas son: " + ", ".join(_encab_list) + ".",
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
            }

        # ── Guardar diseño actual en historial antes de aplicar ───────────────
        _hist_disenos.append(_diseno_et)
        if len(_hist_disenos) > 5:
            _hist_disenos = _hist_disenos[-5:]

        # ── Aplicar operaciones ───────────────────────────────────────────────
        t0_editar = time.time()
        _diseno_nuevo_et, _aplicados_et, _rechazados_et = aplicar_operaciones(_diseno_et, _ops_et, _cols_et)
        logger.info(
            "[ASISTENTE] editar_tabla origen=%s ops=%d aplicados=%d rechazados=%d %.1fs",
            _origen_ops, len(_ops_et), len(_aplicados_et), len(_rechazados_et),
            time.time() - t0_editar,
        )

        actualizar_conversacion(
            conv["id"],
            estado="vista_previa",
            diseno=_diseno_nuevo_et,
            historial_disenos=_hist_disenos,
        )

        # ── Vista previa ──────────────────────────────────────────────────────
        _totales_et = calcular_totales_y_kpis(_cols_et, _rows_et)
        _cls_et = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
        _hallazgos_et = _cls_et().hallazgos(_cols_et, _rows_et) if _rows_et else ""
        _vista_et = construir_vista_previa(_diseno_nuevo_et, _cols_et, _rows_et, _totales_et, _hallazgos_et)

        # ── Confirmación con encabezados visibles ─────────────────────────────
        def _vis_enc(col_int):
            return _encabezados_et.get(col_int) or formatear_encabezado(col_int)

        _quitadas_conf, _renombradas_conf, _otros_conf = [], [], []
        for _op in _ops_et:
            _t = _op.get("tipo", "")
            if _t == "quitar_columna":
                _quitadas_conf.append(_vis_enc(_op.get("columna", "")))
            elif _t == "mostrar_columna":
                _otros_conf.append(f"devolví {_vis_enc(_op.get('columna', ''))}")
            elif _t == "renombrar_columna":
                _nuevo_cap = ' '.join(
                    w[0].upper() + w[1:] if w else w
                    for w in _op.get('nuevo_nombre', '').split()
                )[:60]
                _renombradas_conf.append(
                    f"'{_vis_enc(_op.get('columna', ''))}' por '{_nuevo_cap}'"
                )
            elif _t == "cambiar_titulo":
                _otros_conf.append(f"puse de título '{_op.get('texto', '')}'")
            elif _t == "ordenar":
                _dir_s = "descendente" if _op.get("direccion") == "desc" else "ascendente"
                _otros_conf.append(f"ordené por {_vis_enc(_op.get('columna', ''))} {_dir_s}")
            elif _t in ("quitar_seccion", "mostrar_seccion"):
                _sec_s = str(_op.get("seccion", ""))
                _accion_s = "quité" if _t == "quitar_seccion" else "activé"
                _otros_conf.append(f"{_accion_s} la sección {_sec_s}")
            elif _t == "limitar_filas":
                _otros_conf.append(f"limité la tabla a {_op.get('n', '')} filas")
            elif _t == "cambiar_tipo_grafico":
                _otros_conf.append("cambié el tipo de gráfico")

        def _join_y(items):
            if not items: return ""
            if len(items) == 1: return items[0]
            return ", ".join(items[:-1]) + " y " + items[-1]

        _partes_conf = []
        if _quitadas_conf:
            _partes_conf.append("quité " + _join_y(_quitadas_conf))
        if _renombradas_conf:
            _partes_conf.append("cambié " + _join_y(_renombradas_conf))
        for _o in _otros_conf:
            _partes_conf.append(_o[0].lower() + _o[1:])

        if _aplicados_et:
            if not _partes_conf:
                _partes_conf.append("apliqué los cambios que pediste")
            if len(_partes_conf) == 1:
                _cuerpo = _partes_conf[0]
            else:
                _cuerpo = ", ".join(_partes_conf[:-1]) + ", y " + _partes_conf[-1]
            _resp_et = "Listo. " + _cuerpo[0].upper() + _cuerpo[1:] + "."
            if _quitadas_conf:
                _resp_et += " Si querías conservar alguna, dime 'devuélvela'."
            else:
                _resp_et += " ¿Quieres otro cambio o genero el reporte?"
        elif _rechazados_et:
            _encab_list = [_encabezados_et.get(c, formatear_encabezado(c)) for c in _cols_vis_et]
            _resp_et = "No encontré esa columna. Las columnas son: " + ", ".join(_encab_list) + "."
        else:
            _resp_et = "No entendí qué cambio querías. Puedes pedir: quitar columna, ordenar por, cambiar el título, renombrar."

        return {
            "success": True,
            "tipo_respuesta": "vista_previa",
            "respuesta": _resp_et,
            "vista_previa": _vista_et,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [],
            "total_filas": conv.get("filas_devueltas") or 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": conv["log_id"],
            "cambios_aplicados": _aplicados_et,
            "cols_renombradas": [
                op.get("columna") for op in _ops_et
                if op.get("tipo") == "renombrar_columna"
            ],
            "columnas_opcionales": _opcionales_et,
        }

    # entender_tipo == "consulta" (o fallback): extraer SQL y continuar
    raw_sql = entender_resp.get("sql", "") or ""
    explicacion = entender_resp.get("explicacion", "")
    resumen_ejecutivo = entender_resp.get("resumen_ejecutivo", "")
    _graf = entender_resp.get("grafico", {})
    grafico_tipo = _graf.get("tipo", "") if isinstance(_graf, dict) else ""
    categoria = entender_resp.get("categoria", "")
    accion_bloqueada = bool(entender_resp.get("accion_bloqueada", False))

    # [PARTE 3] Regla fija Python para "stock bajo": siempre usar SQL fijo (resultados consistentes)
    _pregunta_lower = pregunta.lower()
    _es_stock_bajo = any(k in _pregunta_lower for k in _STOCK_BAJO_KEYS)
    if _es_stock_bajo:
        raw_sql = _build_stock_bajo_sql(context["sucursal_id"], context["is_admin"], sucursales)
        if not categoria:
            categoria = "inventario"
        if not explicacion:
            explicacion = "Artículos con stock por debajo del mínimo"
        logger.info("[PARTE3] Stock bajo: SQL dinámico aplicado (sucursal_id=%s, is_admin=%s).",
                    context["sucursal_id"], context["is_admin"])

    # Sanitizar columna saldo en SQL de Gemini para usuarios no-admin
    if not _es_stock_bajo and not context["is_admin"] and context["sucursal_id"] and raw_sql.strip():
        _sql_sanitizado, _sql_err = _sanitizar_sql_stock(
            raw_sql, context["sucursal_id"], context["is_admin"],
            context, pregunta, system_prompt, modelo_usado,
        )
        if _sql_err:
            return {"success": False, "error": _sql_err, "status_code": 403}
        if _sql_sanitizado:
            raw_sql = _sql_sanitizado

    # Red de seguridad: SQL sin FROM (texto fijo o SELECT 1)
    if raw_sql.strip() and not _re.search(r'\bFROM\b', raw_sql, _re.IGNORECASE):
        _fallback_conv = (explicacion or "").strip()
        if not _fallback_conv:
            _fallback_conv = "¿En qué puedo ayudarte con ventas, inventario, compras o clientes?"
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            sql_generado="",
            estado="OK",
            categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            modelo_usado=modelo_usado,
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _fallback_conv,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    # [F6] Bloqueo de acciones de escritura o SQL vacío
    if accion_bloqueada or not raw_sql.strip() or "WHERE 1 = 0" in raw_sql.upper():
        elapsed = (time.time() - start_time) * 1000
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="ERROR_SECURITY",
            tiempo_ejecucion_ms=elapsed,
            mensaje_error="Acción bloqueada: consulta de escritura o SQL vacío rechazado.",
            modelo_usado=modelo_usado,
        )
        return {
            "success": False,
            "error": "Solo puedo consultar información, no modificarla ni eliminarla.",
            "status_code": 403,
        }

    # [F5] Aviso si el usuario menciona una sucursal diferente a la suya
    _suc_aviso_display = None
    if not context["is_admin"] and context["sucursal_nombre"]:
        _matches = _re.findall(r'sucursal\s+(\w+)', pregunta.lower())
        _suc_id = str(context["sucursal_id"])
        _suc_l  = context["sucursal_nombre"].lower()
        for _m in _matches:
            if _m != _suc_id and _m not in _suc_l:
                _suc_display = context["sucursal_nombre"]
                if _suc_display.lower().startswith("sucursal "):
                    _suc_display = _suc_display[9:]
                _suc_aviso_display = _suc_display
                explicacion = (
                    f"Solo tienes acceso a la Sucursal {_suc_display}. "
                    f"Se muestran los datos de tu sucursal. " + explicacion
                )
                break

    # 2. Validación de SQL con sql_guard (con reintento de Gemini si falta el filtro de sucursal)
    validated_sql = None
    try:
        validated_sql = validate_and_sanitize_sql(
            raw_sql,
            sucursal_id=context["sucursal_id"],
            is_admin=context["is_admin"],
            max_rows_limit=max_rows
        )
    except SQLValidationError as sve:
        if sve.is_sucursal_violation:
            _reintentos += 1
            # Reintento A: Pedir a Gemini que regenere incluyendo el filtro obligatorio
            logger.warning("Intento 1 falló por filtro de sucursal. Pidiendo regeneración a Gemini...")
            retry_prompt = (
                f"Pregunta original: {pregunta}\n"
                f"Tu consulta anterior fue: {raw_sql}\n"
                f"REGLA DE SEGURIDAD VIOLADA: Omitiste el filtro obligatorio 'idsucursal = {context['sucursal_id']}'. "
                f"Regenera la consulta SQL e incluye OBLIGATORIAMENTE 'idsucursal = {context['sucursal_id']}' en el WHERE."
            )
            try:
                retry_response = _call_gemini_con_reintento(system_prompt, retry_prompt)
                modelo_usado = retry_response.pop("_modelo_usado", modelo_usado)
                raw_sql = retry_response.get("sql", "")
                explicacion = retry_response.get("explicacion", explicacion)
                resumen_ejecutivo = retry_response.get("resumen_ejecutivo", resumen_ejecutivo)
                _graf_r = retry_response.get("grafico", {})
                grafico_tipo = _graf_r.get("tipo", grafico_tipo) if isinstance(_graf_r, dict) else grafico_tipo
                categoria = retry_response.get("categoria", categoria)
                validated_sql = validate_and_sanitize_sql(
                    raw_sql,
                    sucursal_id=context["sucursal_id"],
                    is_admin=context["is_admin"],
                    max_rows_limit=max_rows
                )
            except Exception as e_retry:
                elapsed = (time.time() - start_time) * 1000
                log_query(
                    user_id=context["user_id"],
                    username=context["username"],
                    sucursal_id=context["sucursal_id"],
                    pregunta=pregunta,
                    sql_generado=raw_sql,
                    estado="ERROR_SECURITY",
                    tiempo_ejecucion_ms=elapsed,
                    mensaje_error=f"Rechazado tras reintento: {e_retry}"
                )
                return {
                    "success": False,
                    "error": "Por políticas de seguridad y aislamiento de sucursal, no fue posible procesar la consulta.",
                    "status_code": 400
                }
        else:
            elapsed = (time.time() - start_time) * 1000
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado=raw_sql,
                estado="ERROR_VALIDATION",
                tiempo_ejecucion_ms=elapsed,
                mensaje_error=str(sve)
            )
            return {
                "success": False,
                "error": f"Consulta no permitida: {str(sve)}",
                "status_code": 400
            }

    # [F7b] Verificar que el SQL incluya el filtro de sucursal pedida por el admin
    if context["is_admin"] and sucursal_pedida_id and validated_sql:
        if not _re.search(rf'\bidsucursal\s*=\s*{sucursal_pedida_id}\b', validated_sql, _re.IGNORECASE):
            _r2_prompt = (
                f"Pregunta: {pregunta}\nSQL anterior (incorrecto): {validated_sql}\n"
                f"OBLIGATORIO: incluye en el WHERE 'idsucursal = {sucursal_pedida_id}'."
            )
            try:
                _r2 = _call_gemini_con_reintento(system_prompt, _r2_prompt)
                _r2.pop("_modelo_usado", None)
                _sql2 = validate_and_sanitize_sql(
                    _r2.get("sql", ""),
                    sucursal_id=context["sucursal_id"],
                    is_admin=context["is_admin"],
                    max_rows_limit=max_rows,
                )
                validated_sql = _sql2
                explicacion = _r2.get("explicacion", explicacion)
                categoria = _r2.get("categoria", categoria)
                grafico_tipo = (_r2.get("grafico") or {}).get("tipo", grafico_tipo)
            except Exception:
                pass  # Si el reintento falla, usar el SQL anterior

    logger.info("[ASISTENTE] admin=%s sucursal_pedida=%s sucursal_usada=%s",
                context["is_admin"], sucursal_pedida_nombre, context["sucursal_nombre"])

    # 3. Ejecución segura en MySQL (con un reintento de autocorrección si falla)
    columns = []
    rows = []
    t0_sql = time.time()
    _sql_fix_tried = False
    while True:
        try:
            # Los periodos en curso nunca deben traer fechas posteriores a hoy,
            # incluso si la base contiene datos cargados por error.
            validated_sql = _limitar_sql_a_hoy(validated_sql, pregunta)
            with connection.cursor() as cursor:
                cursor.execute(validated_sql)
                if cursor.description:
                    columns = [col[0] for col in cursor.description]
                    raw_rows = cursor.fetchall()
                    for r in raw_rows:
                        rows.append([serialize_cell_value(val) for val in r])
            break  # éxito
        except Exception as db_err:
            elapsed = (time.time() - start_time) * 1000
            logger.error("Error al ejecutar SQL en MySQL: %s. SQL: %s", db_err, validated_sql)
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado=validated_sql,
                estado="ERROR_SQL",
                tiempo_ejecucion_ms=elapsed,
                mensaje_error=str(db_err)
            )
            if _sql_fix_tried:
                return {
                    "success": False,
                    "error": "No pude completar la consulta con los datos solicitados. Intenta reformular tu pregunta.",
                    "status_code": 500
                }
            # Primer fallo: pedir corrección a Gemini
            _reintentos += 1
            logger.warning("SQL falló, pidiendo corrección a Gemini: %s", db_err)
            _fix_prompt = (
                f"Pregunta: {pregunta}\n"
                f"SQL que falló: {validated_sql}\n"
                f"Error MySQL: {db_err}\n"
                f"Corrige el SQL para que funcione. Responde SOLO con JSON con campos 'sql', 'explicacion', 'categoria'."
            )
            try:
                _r_fix = _call_gemini_con_reintento(system_prompt, _fix_prompt)
                _r_fix.pop("_modelo_usado", None)
                _sql_corregido = (_r_fix.get("sql") or "").strip()
                if not _sql_corregido:
                    raise ValueError("Gemini no devolvió SQL corregido")
                validated_sql = validate_and_sanitize_sql(
                    _sql_corregido,
                    sucursal_id=context["sucursal_id"],
                    is_admin=context["is_admin"],
                    max_rows_limit=max_rows,
                )
                if _r_fix.get("explicacion"):
                    explicacion = _r_fix["explicacion"]
                if _r_fix.get("categoria"):
                    categoria = _r_fix["categoria"]
                _sql_fix_tried = True
                logger.info("SQL corregido por Gemini, reintentando ejecución.")
            except Exception as _e_fix:
                logger.error("Autocorrección SQL falló: %s", _e_fix)
                return {
                    "success": False,
                    "error": "No pude completar la consulta con los datos solicitados. Intenta reformular tu pregunta.",
                    "status_code": 500
                }

    _t_sql = time.time() - t0_sql
    elapsed_ms = (time.time() - start_time) * 1000
    row_count = len(rows)
    logger.info("[ASISTENTE] SQL: %.0f ms | filas: %d", _t_sql * 1000, row_count)

    # [F3] Resumen ejecutivo para resultados vacíos
    if row_count == 0:
        _vacios = {
            "financiero": "No se registraron ventas en el período consultado.",
            "inventario": "No hay productos que cumplan esa condición.",
            "compras":    "No se registraron compras en el período consultado.",
            "clientes":   "No se encontraron clientes con ese criterio.",
        }
        if categoria in _vacios:
            resumen_ejecutivo = _vacios[categoria]

    # Regla de máxima prioridad: 1 sola fila → nunca gráfico, sin excepciones
    _pregunta_lower = pregunta.lower()
    if len(rows) <= 1:
        grafico_tipo = "ninguno"
    else:
        # Override: si el usuario pidió explícitamente un gráfico, ignorar "ninguno" de la IA
        _pide_grafico = any(k in _pregunta_lower for k in
                            ("diagrama", "gráfico", "grafico", "gráficame", "graficame"))
        if _pide_grafico and grafico_tipo in ("", "ninguno") and columns:
            _LABEL_KEYS = ("cliente", "proveedor", "producto", "vendedor", "sucursal", "categoria")
            cols_lower = [c.lower() for c in columns]
            has_time  = any(k in c for c in cols_lower for k in _TIME_KEYS)
            has_label = any(k in c for c in cols_lower for k in _LABEL_KEYS)
            if has_time:
                grafico_tipo = "barras_tiempo"
            elif has_label:
                grafico_tipo = "barras_h"
            else:
                grafico_tipo = "barras"

        # Override específico: "menos vendidos" → siempre barras_h
        _MENOS_KEYS = ("menos vendidos", "menos vendido", "menor venta", "menor movimiento")
        if any(k in _pregunta_lower for k in _MENOS_KEYS) and grafico_tipo in ("", "ninguno"):
            grafico_tipo = "barras_h"

    # 4. PASO 3 – RESPONDER: llamar a Gemini para redactar respuesta natural
    # Totales solo de importe/cantidad (nunca RUC, DNI, códigos ni comprobantes).
    _totales_resp = calcular_totales_y_kpis(columns, rows)

    t0_responder = time.time()
    _pregunta_responder = pregunta
    if _suc_aviso_display:
        _pregunta_responder = (
            pregunta
            + f"\n[NOTA]: La consulta se ejecutó para la Sucursal {_suc_aviso_display}."
            f" En tu respuesta nombra solo esta sucursal ({_suc_aviso_display}),"
            f" no la que el usuario mencionó."
        )
    _gem_resp, _mostrar_tabla, _ofrecer_reporte = _llamar_responder(
        _pregunta_responder, columns, rows, _totales_resp
    )
    _t_responder = time.time() - t0_responder

    if _gem_resp:
        respuesta_texto = _gem_resp
        mostrar_tabla = _mostrar_tabla
        ofrecer_reporte = _ofrecer_reporte
    else:
        # Fallback Python cuando RESPONDER falla
        _vacios_conv = {
            "financiero": "No se registraron ventas en el período consultado.",
            "inventario": "No hay productos que cumplan esa condición.",
            "compras":    "No se registraron compras en el período consultado.",
            "clientes":   "No se encontraron clientes con ese criterio.",
        }
        if row_count == 0:
            respuesta_texto = _vacios_conv.get(
                categoria,
                resumen_ejecutivo or "No se encontraron resultados para tu consulta."
            )
            mostrar_tabla = False
            ofrecer_reporte = False
        elif row_count == 1:
            _exp1 = (explicacion or "Consulta procesada").rstrip(".")
            _partes_val = [
                formatear_celda(_col, _val)
                for _col, _val in zip(columns, rows[0])
                if _val not in (None, "")
            ]
            _partes_lbl = [
                f"{formatear_encabezado(_col)}: {formatear_celda(_col, _val)}"
                for _col, _val in zip(columns, rows[0])
                if _val not in (None, "")
            ]
            if len(_partes_val) == 1:
                respuesta_texto = f"{_exp1}: {_partes_val[0]}."
            elif _partes_lbl:
                respuesta_texto = _exp1 + ". " + " · ".join(_partes_lbl[:4]) + "."
            else:
                respuesta_texto = _exp1 + "."
            mostrar_tabla = False
            ofrecer_reporte = False
        else:
            # Tras un 503 con filas ya obtenidas, usar texto natural (total,
            # periodo y pregunta) en vez del listado de hallazgos técnico.
            respuesta_texto = _fallback_texto_natural(
                pregunta, columns, rows, _totales_resp, categoria, resumen_ejecutivo,
                context=context,
            )
            mostrar_tabla = row_count <= 20
            ofrecer_reporte = row_count > 0

    # PASO 3: determinar campo mostrar y forzar ofrecer_reporte=False
    _preg_norm_m = (pregunta or "").strip().lower()
    _pide_tabla_m = any(k in _preg_norm_m for k in (
        "tabla", "listado", "lista", "detalle", "registro", "registros", "muestrame", "muéstrame"
    ))
    _pide_grafico_m = any(k in _preg_norm_m for k in (
        "grafico", "gráfico", "barras", "barra", "linea", "línea", "graficalo", "grafícalo"
    ))
    # El gráfico solo aparece cuando el usuario lo pidió (en esta frase o en el
    # flujo de intención guardado). Gemini nunca lo decide por su cuenta.
    _grafico_solicitado_m = bool(_pide_grafico_m or _grafico_vago_resuelto)
    if not _grafico_solicitado_m:
        grafico_tipo = "ninguno"
    _mostrar_campo = "tabla" if _pide_tabla_m else ("grafico" if _grafico_solicitado_m else "texto")
    if _grafico_vago_resuelto and row_count > 0:
        _mostrar_campo = "grafico"
        grafico_tipo = _grafico_vago_resuelto or grafico_tipo
    if row_count <= 1:
        mostrar_tabla = False
        if not _grafico_solicitado_m:
            _mostrar_campo = "texto"
            grafico_tipo = "ninguno"
    ofrecer_reporte = False  # nunca auto-ofrecer; el usuario pide reporte explícitamente

    # Descartar resúmenes de Gemini que solo repiten una fila con porcentaje.
    respuesta_texto = _resumen_claro_o_total(respuesta_texto, _totales_resp)

    # [F5] Anteponer aviso de sucursal si el no-admin preguntó por otra sucursal
    if _suc_aviso_display:
        respuesta_texto = (
            f"Solo tienes acceso a la Sucursal {_suc_aviso_display}. "
            f"Te muestro sus datos. {respuesta_texto}"
        )

    # Si el texto menciona el periodo en curso, se corrige el rango hasta hoy
    # y se deja el texto sin dobles puntos ni plurales incoherentes.
    respuesta_texto = _limpiar_texto_respuesta(respuesta_texto, pregunta, row_count)
    # Texto fijo para stock bajo, aunque Gemini haya respondido "Tenemos en N registros".
    if (categoria == "inventario" and row_count > 0
            and any(k in _pregunta_lower for k in _STOCK_BAJO_KEYS)):
        _txt_sb = _texto_stock_bajo_natural(columns, rows)
        if _txt_sb:
            respuesta_texto = _txt_sb

    # Ventas agrupadas por vendedor: texto natural, sin "Consulta de la sucursal".
    if (row_count > 0 and "vendedor" in _pregunta_lower
            and any("vendedor" in str(c).lower() for c in columns)):
        _txt_vend = _texto_ventas_por_vendedor(pregunta, columns, rows)
        if _txt_vend:
            respuesta_texto = _txt_vend

    # 5. Registro de auditoría exitoso en SQLite (NUNCA en MySQL de la empresa)
    log_id = log_query(
        user_id=context["user_id"],
        username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta,
        sql_generado=validated_sql,
        estado="OK",
        filas_devueltas=row_count,
        tiempo_ejecucion_ms=elapsed_ms,
        modelo_usado=modelo_usado,
        categoria=categoria,
        explicacion=explicacion,
        resumen=resumen_ejecutivo,
    )
    # Etapa 2: crear conversación activa. Las plantillas solo se usan si el
    # usuario pide «usa mi plantilla X», nunca de forma automática.
    if row_count > 0 and log_id and log_id > 0:
        crear_conversacion(context["user_id"], log_id)

    # 6a. Enriquecer filas con columnas opcionales (BD + derivadas); ocultas por defecto
    _opcionales_keys = []
    if row_count > 0 and categoria:
        try:
            columns, rows, _opcionales_keys = _enriquecer_filas(
                categoria, columns, rows,
                sucursal_id=context.get("sucursal_id"),
                is_admin=context.get("is_admin", False),
            )
        except Exception as _e_opt:
            logger.warning("_enriquecer_filas falló: %s", _e_opt)

    # 6. Calcular totales de importe/cantidad (para fila de resumen en frontend)
    totales = calcular_totales_y_kpis(columns, rows)

    # Sin sugerencias automáticas de reporte ni de plantillas: el usuario decide.
    _sugerencia = None
    _plantilla_disponible = None

    logger.info(
        "[ASISTENTE] tiempos: entender=%.1fs sql=%.1fs responder=%.1fs reintentos=%d modelo=%s",
        _t_entender, _t_sql, _t_responder, _reintentos, modelo_usado,
    )

    # ── Actualizar contexto de conversación ──────────────────────────────────
    try:
        _ctx_turno = {
            "pregunta": (pregunta_completa or pregunta)[:300],
            "resumen": (respuesta_texto or explicacion or "")[:300],
            "ts": datetime.now().isoformat(),
        }
        _ctx_tema = {
            "categoria": categoria or "",
            "sql": validated_sql or "",
            "columnas": columns or [],
            "filas_devueltas": row_count,
            "periodo_etiqueta": entender_resp.get("periodo_etiqueta", ""),
            "fecha_inicio": entender_resp.get("fecha_inicio", ""),
            "fecha_fin": entender_resp.get("fecha_fin", ""),
            "filtros_activos": entender_resp.get("filtros_activos", {}),
            "grafico_tipo": grafico_tipo or "ninguno",
            # El gráfico queda en pantalla hasta que el usuario pida otra cosa:
            # «muéstrame la tabla» debe conservarlo y devolver ambos.
            "grafico_activo": bool(row_count > 0
                                   and grafico_tipo not in ("", "ninguno")),
        }
        _sujeto_final = str(explicacion or "").strip()
        if (not _sujeto_final
                or "consulta de la sucursal" in _sujeto_final.lower()):
            _sujeto_final = str(pregunta_completa or pregunta or "los datos").strip()
        _pend_final = _armar_pendiente_resultado(
            {"respuesta": respuesta_texto, "columnas": columns, "filas": rows,
             "total_filas": row_count, "totales": totales, "log_id": log_id},
            ["tabla", "grafico", "comparacion"],
            sujeto=_sujeto_final, categoria=categoria or "")
        upsert_contexto(
            context["user_id"], nuevo_turno=_ctx_turno, tema_activo=_ctx_tema,
            pregunta_pendiente=(_json_global.dumps(_pend_final, ensure_ascii=False)
                                if _pend_final else None),
        )
    except Exception as _e_ctx:
        logger.warning("upsert_contexto final falló (no crítico): %s", _e_ctx)
        _pend_final = None

    return {
        "success": True,
        "tipo_respuesta": "consulta",
        "pregunta": pregunta,
        "pendiente_resultado": _pend_final if row_count > 0 else None,
        "explicacion": explicacion,
        "respuesta": respuesta_texto,
        "mostrar": _mostrar_campo,
        "mostrar_tabla": mostrar_tabla,
        "ofrecer_reporte": False,
        "sugerencia": None,
        "puede_generar_reporte": row_count > 0,
        "plantilla_disponible": _plantilla_disponible,
        "sql": validated_sql if context["is_admin"] else None,
        "columnas": columns,
        "filas": rows,
        "total_filas": row_count,
        "tiene_grafico": grafico_tipo not in ("", "ninguno"),
        "grafico_tipo": grafico_tipo or "ninguno",
        "grafico_solicitado": _grafico_solicitado_m,
        "opciones": None,
        "log_id": log_id,
        "tiempo_ms": round(elapsed_ms, 2),
        "sucursal": context["sucursal_nombre"],
        "max_rows_alcanzado": row_count >= max_rows,
        "totales": totales,
        "columnas_opcionales": _opcionales_keys,
        "preguntas_relacionadas": _generar_preguntas_relacionadas(pregunta, columns, categoria, context) if row_count > 0 else [],
    }


def generar_alertas_proactivas(user: User) -> list:
    """
    Ejecuta 2 consultas rápidas a MySQL y devuelve una lista de alertas
    para mostrar al usuario al cargar el chat del asistente.
    """
    context = get_user_context(user)
    alertas = []

    if not context["is_authorized"]:
        return alertas

    try:
        with connection.cursor() as cursor:
            # Alerta 1: Comprobantes anulados HOY en la sucursal del usuario
            if context["sucursal_id"]:
                cursor.execute(
                    """
                    SELECT COUNT(*) FROM factura
                    WHERE estado = 'ANU'
                      AND documen IN ('FAC', 'BOL')
                      AND fecha = CURDATE()
                      AND idsucursal = %s
                    """,
                    [context["sucursal_id"]]
                )
                count_anuladas = cursor.fetchone()[0]
                if count_anuladas > 0:
                    alertas.append({
                        "tipo": "warning",
                        "mensaje": (
                            f"Hay {count_anuladas} comprobante"
                            f"{'s' if count_anuladas != 1 else ''} anulado"
                            f"{'s' if count_anuladas != 1 else ''} hoy en tu sucursal."
                        )
                    })

            # Alerta 2: Artículos con stock por debajo del mínimo (columna de sucursal del usuario)
            if not context["is_admin"] and context["sucursal_id"]:
                _saldo_alerta = f"saldo{int(context['sucursal_id']):05d}"
            else:
                # Admin: suma dinámica de todas las sucursales
                try:
                    cursor.execute("SELECT idsucursal FROM sucursal ORDER BY idsucursal")
                    _suc_ids_al = [row[0] for row in cursor.fetchall()]
                except Exception:
                    _suc_ids_al = [1]
                if not _suc_ids_al:
                    _suc_ids_al = [1]
                _saldo_alerta = "(" + " + ".join(f"saldo{sid:05d}" for sid in _suc_ids_al) + ")"
            cursor.execute(
                f"SELECT COUNT(*) FROM articulos WHERE stockmin > 0 AND {_saldo_alerta} < stockmin"
            )
            count_stock_bajo = cursor.fetchone()[0]
            if count_stock_bajo > 0:
                alertas.append({
                    "tipo": "danger",
                    "mensaje": (
                        f"Hay {count_stock_bajo} producto"
                        f"{'s' if count_stock_bajo != 1 else ''} con stock "
                        f"por debajo del mínimo."
                    )
                })

    except Exception as e:
        logger.error("Error al generar alertas proactivas para %s: %s", user.username, e)

    return alertas
