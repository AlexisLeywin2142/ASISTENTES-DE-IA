"""Deteccion de temas vagos y menu numerico de graficos.

Constantes y funciones de deteccion puras. Las funciones de respuesta que
llaman a _opciones_struct / _tabla_desde_opciones quedan en services.py
e importan de aqui.
"""
import re as _re

from .periodos import (
    _qt,
    _periodo_desde_opcion,
    _es_anio,
    _detectar_periodo_simple,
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
