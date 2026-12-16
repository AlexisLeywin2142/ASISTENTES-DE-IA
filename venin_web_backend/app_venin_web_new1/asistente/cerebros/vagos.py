"""Deteccion de temas vagos y menu numerico de graficos.

Constantes y funciones de deteccion puras. Las funciones de respuesta que
llaman a _opciones_struct / _tabla_desde_opciones quedan en services.py
e importan de aqui.
"""
import re as _re

from ..audit_logger import log_query, upsert_contexto
from .periodos import (
    _qt,
    _periodo_desde_opcion,
    _es_anio,
    _detectar_periodo_simple,
    _numero_opcion,
    _rango_desde_etiqueta,
)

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

    Acepta 'el clientes', 'mejor compras', 'no, de productos' o variantes como
    'en caso de ventas', 'sobre ventas', 'lo de clientes'; rechaza frases
    completas como 'compáralo con el mes anterior' o 'cuantos clientes tengo'.
    """
    t = _qt(pregunta or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s,]+|[¿?¡!.\s,]+$", "", t)
    if not t or len(t.split()) > 7:
        return None
    # «los 5», «top 10»: piden una cantidad, no eligen el tema 5 del menú.
    if _re.search(r"\b(?:los?|las?|top)\s+\d{1,2}\b", t):
        return None
    # «vendimos», «vendió», «vendieron», «facturamos»: ventas propias (sujeto:
    # nosotros), siempre indican tema "ventas" aunque vengan con más palabras.
    if _re.search(r"\b(?:vendimos|vendidos?|vendido|vendio|vendieron|facturamos|facturados?|facturaron|facturacion)\b", t):
        # Frase con periodo concreto ("vendimos hoy"): no es selección de tema,
        # dejar que seguimiento_periodo la atienda directamente.
        if not _detectar_periodo_simple(t):
            return "ventas"
        return None
    permitidas = set(_GRAFICO_ORDINALES)
    permitidas.update((
        "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del",
        "me", "que", "con", "e", "y", "por", "favor", "no", "ese", "esa",
        "quiero", "dame", "mejor", "mejores", "top", "opcion", "numero", "tema",
        # Referencias al tema: «en caso de ventas», «sobre compras»,
        # «acerca de clientes», «lo de stock», «info de productos».
        "en", "caso", "sobre", "acerca", "lo", "info", "informacion",
        "respecto", "referente", "relacionado", "relacionada",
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
    # «d3» se entiende como «3» (falta de espacio/tecla en el chat).
    t2 = _re.sub(r"^\s*d\s*(?=\d)", "", t2).strip()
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


# ══════════════════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════════════════
# Parte 2 · Área 4: temas vagos pendientes y menú de tema
# Bloques movidos tal cual desde flujo_principal.py, sin cambios de lógica.
# ══════════════════════════════════════════════════════════════════════════


def atender_pendiente_vago(context: dict, pregunta: str, accion, max_rows: int,
                           start_time: float, pend_vago, ta_vago: dict,
                           es_reporte_vago: bool, guardar_turno_vago,
                           state: dict):
    """Resuelve un pendiente ``tema_vago`` y reescribe la pregunta.

    Escribe en ``state`` la pregunta y los valores resueltos igual que el
    bloque original de ``flujo_principal``.
    """
    from .intent import (
        _es_pregunta_completa_vaga, _respuesta_opciones_vago,
        _pregunta_periodo_vago,
    )
    from .helpers import _detectar_limite_pedido
    from ..comun.estado import _armar_pendiente_resultado
    from .clientes import (
        _tema_activo_clientes_nuevos, _respuesta_clientes_nuevos,
        _respuesta_clientes_tengo, _respuesta_top_clientes_vago,
    )
    from .grafico import _respuesta_periodo_grafico
    from .productos import _respuesta_top_productos_vago
    from .notas_credito import _respuesta_credito_pendiente_vago

    _pend_vago = pend_vago
    _es_reporte_vago = es_reporte_vago
    _ta_vago = ta_vago
    _guardar_turno_vago = guardar_turno_vago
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
                # Si el usuario dice "ok/perfecto/listo" sin elegir opción,
                # re-mostrar las opciones sin abandonar el menú.
                _t_norm_afirm = _qt(pregunta or "").lower().strip().rstrip(".!¡¿?").strip()
                _AFIRM_SIN_OPCION = {"ok", "okay", "entendido", "perfecto", "listo"}
                if _t_norm_afirm in _AFIRM_SIN_OPCION and _grupo_pend in _VAGO_OPCIONES:
                    _ops_re = _VAGO_OPCIONES[_grupo_pend]
                    _txt_ops = "\n".join(
                        f"{i + 1}. {desc}" for i, (_, desc, _) in enumerate(_ops_re))
                    return _resp_vaga(f"¿Cuál opción quieres?\n{_txt_ops}")
                # Mensaje no reconocido como opción → abandonar el menú y
                # procesar como pregunta nueva (mismo patrón que 46d701c).
                upsert_contexto(context["user_id"], nuevo_turno=None,
                                tema_activo=_ta_vago, pregunta_pendiente=None)
                state["pend_vago"] = None
                return None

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
                    tipo_grafico=_tipo_grafico_vago or "lineas",
                    limite=_detectar_limite_pedido(pregunta) or 10)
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
                    context, max_rows, start_time, _periodo_vago or "",
                    limite=_detectar_limite_pedido(pregunta) or 10)
                _pend_tp_vago = _armar_pendiente_resultado(
                    _resp_tp_vago, ["tabla", "grafico", "comparacion"],
                    sujeto="los productos más vendidos", categoria="productos")
                _guardar_turno_vago(_resp_tp_vago.get("respuesta", ""), _pend_tp_vago)
                return _resp_tp_vago

            pregunta = _pregunta_concreta_vaga(
                _grupo_pend, _opcion_vago, _periodo_vago or "")
            state["pregunta"] = pregunta
            _guardar_turno_vago("", None)
            _pend_vago = None
            _vago_resuelto = True
            # La petición de gráfico se hizo antes de concretar la pregunta;
            # conservarla aquí evita que se pierda al reescribir el texto.
            _grafico_vago_resuelto = _tipo_grafico_vago or "lineas"
    state["pregunta"] = pregunta
    state["pend_vago"] = _pend_vago
    state["vago_resuelto"] = _vago_resuelto
    state["grafico_vago_resuelto"] = _grafico_vago_resuelto
    return None


def responder_vagos_tema(context: dict, pregunta: str, accion,
                         es_reporte_vago: bool, pend_vago, vago_resuelto: bool,
                         guardar_turno_vago):
    """Tema vago suelto: preguntar qué quiere ver, sin filas ni datos."""
    from .intent import _respuesta_opciones_vago

    if (not pend_vago and not vago_resuelto and not accion
            and not es_reporte_vago):
        _tema_vago = _detectar_tema_vago(pregunta)
        if _tema_vago:
            _txt_vago, _tbl_vago, _ops_vago = _respuesta_opciones_vago(_tema_vago)
            guardar_turno_vago(_txt_vago, {
                "handler": "tema_vago", "tema": _tema_vago, "opcion": None,
            })
            return _resp_vaga(_txt_vago, _tbl_vago, _ops_vago)
    return None
