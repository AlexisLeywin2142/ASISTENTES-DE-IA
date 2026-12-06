"""Constantes de clasificacion de intencion y deteccion de categorias de reporte.

Datos puros: frozensets, tuplas, dicts y regex compilados. Sin logica de ejecucion.
"""
from __future__ import annotations

import re as _re
import unicodedata as _unicodedata
import difflib as _difflib
import logging
import time
from datetime import datetime

from ..audit_logger import log_query, crear_conversacion, upsert_contexto
from ..comun.calculos import calcular_totales_y_kpis
from .grafico import _MOSTRAR_ESOS_RE
from .periodos import _qt

logger = logging.getLogger(__name__)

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


# ── Normalización previa a la detección de intención (sección E) ──────────────
# Se aplica a TODAS las intenciones antes de clasificar. Solo toca palabras
# relacionadas con el asistente; los nombres propios (productos, clientes,
# proveedores) se dejan intactos cuando vienen en mayúsculas.
_VOCAB_NORMALIZACION = frozenset("""
    ventas venta vender vendido vendidos vendio comprar compras compraron compro
    vendedor vendedores vendedora vendedoras
    clientes cliente nuevo nuevos ganados productos producto inventario stock
    persona personas nombre nombres apellido apellidos
    comprobantes comprobante facturas factura boletas boleta documento documentos
    grafico graficos graficar tabla tablas comparar comparacion comparativo
    semana semanas mes meses anio año hoy ayer anteayer dia dias diario diarias
    informacion info detalles detalle direccion telefono direcciones telefonos
    cuanto cuantas cuantos hicimos tuvimos hicieron tuvieron pasame muestrame
    muestra muestren dime decir quiero necesito reporte registro listado lista
    informe resumen cuadro por ambos juntos juntas ocultar mostrar anterior
    actual anteriormente linea lineas barras barra comparada comparadas
    setiembre septiembre octubre noviembre diciembre enero febrero marzo abril
    mayo junio julio agosto mismos mismo igual otro otros
    si no me lo los las la el los un una del de en y o con para por que
    eres bueno ayuda capacidades areas area ejemplo ejemplos como porque
    primero segundo tercero cuarto quinto uno dos tres cuatro cinco seis
    sin con bajo critico alto disponible registrados registradas
    primera compra pagos cobranzas cobranza credito creditos pendiente
""".split())
_PALABRAS_PEGADAS = (
    (r"\bestasemana\b", "esta semana"),
    (r"\bestemes\b", "este mes"),
    (r"\bestaanio\b|\besteanio\b", "este anio"),
    (r"\blasemana\b", "la semana"),
    (r"\bdelos\b", "de los"),
    (r"\bdelas\b", "de las"),
    (r"\bdeonde\b", "de onde"),
    (r"\bdeonde se\b", "de onde se"),
    (r"\bporfavor\b", "por favor"),
    (r"\bmasvendidos\b", "mas vendidos"),
    (r"\bproductosmas\b", "productos mas"),
    (r"\bclientesnuevos\b", "clientes nuevos"),
    (r"\bsemanaanterior\b", "semana anterior"),
    (r"\bcuantasventas\b", "cuantas ventas"),
    (r"\bcomprobantes\b", "comprobantes"),
)
_CORRECCIONES_FIJAS = {
    "comporbante": "comprobante", "comporbantes": "comprobantes",
    "compobante": "comprobante", "compobantes": "comprobantes",
    "comprobantes": "comprobantes", "comprovante": "comprobante",
    "glafico": "grafico", "glaficos": "graficos",
    "grafik": "grafico", "grafico": "grafico",
    "tuvimo": "tuvimos", "hicimo": "hicimos", "comparamos": "comparar",
    "comparacion": "comparacion", "comparation": "comparacion",
    "informasion": "informacion", "informaciones": "informacion",
    "cliente": "cliente", "clientenuevo": "cliente nuevo",
    "vendido": "vendido", "vendios": "vendidos",
    "estasemana": "esta semana", "estemes": "este mes",
}


def _normalizar_pregunta(texto: str) -> str:
    """Normaliza una pregunta antes de detectar la intención.

    Minúsculas, sin tildes, separa palabras pegadas y corrige faltas de
    ortografía frecuentes con ``difflib`` contra el vocabulario del asistente.
    Las palabras escritas en mayúsculas (nombres de productos, clientes, etc.)
    no se corrigen para no inventar datos.
    """
    if not texto:
        return ""
    original = str(texto)
    sin_tildes = "".join(
        c for c in _unicodedata.normalize("NFD", original)
        if _unicodedata.category(c) != "Mn"
    )
    t = sin_tildes.lower().strip()
    for patron, reemplazo in _PALABRAS_PEGADAS:
        t = _re.sub(patron, reemplazo, t)
    palabras = t.split()
    corregidas = []
    for i, palabra in enumerate(palabras):
        if palabra in _CORRECCIONES_FIJAS:
            corregidas.append(_CORRECCIONES_FIJAS[palabra])
            continue
        if palabra in _VOCAB_NORMALIZACION or palabra.isdigit():
            corregidas.append(palabra)
            continue
        # No tocar nombres propios escritos con mayúsculas.
        token_original = original.split()[i] if i < len(original.split()) else palabra
        if any(c.isupper() for c in token_original):
            corregidas.append(palabra)
            continue
        if len(palabra) < 4:
            corregidas.append(palabra)
            continue
        candidato = _difflib.get_close_matches(
            palabra, _VOCAB_NORMALIZACION, n=1, cutoff=0.83)
        corregidas.append(candidato[0] if candidato else palabra)
    return _re.sub(r"\s{2,}", " ", " ".join(corregidas)).strip()


# ── Python-first: categoría suelta con conv activa (F12) ─────────────────────
def _responder_categoria_suelta(context, pregunta, conv, contexto_activo):
    """F12: solo una categoría escrita con conv anterior con fecha → pide aclaración."""
    _m_cat_pf = _RE_CATEGORIA_SUELTA.match(pregunta)
    if not (_m_cat_pf and conv and conv.get("sql_generado")):
        return None
    _prev_sql_pf = (conv.get("sql_generado") or "").lower()
    _tiene_fecha_pf = any(k in _prev_sql_pf for k in ("between", "yearweek", "fecha", "fecemi"))
    if not _tiene_fecha_pf:
        return None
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
        nuevo_turno={"pregunta": pregunta[:300], "resumen": _acl_pf[:300],
                     "ts": datetime.now().isoformat()},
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


# ── Python-first: "muéstrame esos" / "esos" (F14) ────────────────────────────
def _responder_mostrar_esos(context, pregunta, conv, contexto_activo, max_rows, start_time):
    """F14: re-ejecuta SQL anterior (>1 fila) o construye override para Gemini (≤1 fila).

    Returns (dict_or_None, override_or_None).
    """
    if not (_MOSTRAR_ESOS_RE.match(pregunta) and conv and conv.get("sql_generado")):
        return None, None
    _filas_prev = conv.get("filas_devueltas", 0) or 0
    if _filas_prev > 1:
        # Re-ejecutar misma SQL sin Gemini
        try:
            from .. import services as _svc
            _me_cols, _me_rows = _svc._revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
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
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _me_respuesta[:300],
                             "ts": datetime.now().isoformat()},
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
            }, None
        except Exception as _e_me:
            logger.warning("Python-first mostrar_esos falló, siguiendo flujo normal: %s", _e_me)
            return None, None
    elif _filas_prev <= 1:
        # Conteo → construir pregunta de listado para Gemini
        _ta_cat = ((contexto_activo or {}).get("tema_activo") or {}).get("categoria") or conv.get("categoria") or ""
        _ta_periodo = ((contexto_activo or {}).get("tema_activo") or {}).get("periodo_etiqueta") or ""
        _prev_sql = (conv.get("sql_generado") or "").lower()
        _CAT_LISTADO_MAP = {
            "financiero": "ventas", "inventario": "productos en inventario",
            "compras": "compras", "clientes": "clientes",
        }
        if _ta_cat == "conteo":
            if "cliente" in _prev_sql:
                if "factura" in _prev_sql:
                    _listado_desc = (
                        "clientes distintos que compraron "
                        "(una fila por cliente con GROUP BY c.idcliente: "
                        "ruc, nombre, dirección, teléfono, num_compras, ultima_compra)"
                    )
                else:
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
            _override = (
                f"muéstrame la lista de {_listado_desc} de {_ta_periodo}"
                f" (listado con filas individuales, sin COUNT, sin GROUP BY)"
            )
        else:
            _override = (
                f"muéstrame la lista de {_listado_desc}"
                f" (listado con filas individuales, sin COUNT, sin GROUP BY)"
            )
        return None, _override
    return None, None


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


def _pregunta_periodo_vago(grupo: str, opcion: str):
    """Menú de periodo que siempre nombra el tema elegido."""
    return _respuesta_periodo_grafico(grupo)


_MOSTRAR_AMBOS_RE = _re.compile(
    r"\b(?:las\s+dos\s+cosas|los\s+dos(?:\s+(?:juntos?|juntas?))?|"
    r"ambos(?:\s+(?:juntos?|juntas?))?|todo\s+junto|juntos?|juntas?)\b",
    _re.IGNORECASE)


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
    # El usuario escribe «glafico» (con l) y se lo entiende como «gráfico».
    t = _re.sub(r"\bglafic\w*\b", "grafico", t)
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
