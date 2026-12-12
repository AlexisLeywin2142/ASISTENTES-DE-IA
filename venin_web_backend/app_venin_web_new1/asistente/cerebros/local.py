"""Deteccion de respuestas locales deterministas.

Constantes y funciones de deteccion pura que se resuelven antes de llamar
a Gemini: capacidades, listas de nombres y seguimientos. Sin acceso a BD.
"""
from __future__ import annotations

import random as _random
import re as _re
import time
import unicodedata as _unicodedata
from datetime import datetime

from ..audit_logger import log_query, upsert_contexto
from .intent import _AFIRMATIVAS_RESPONDIDO, _AFIRMATIVAS_VISTAPREVIA
from .periodos import _qt
from .vagos import _resp_vaga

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
    ("productos", "Inventario", (
        "¿Qué productos tienen stock bajo?",
        "Stock de mi sucursal",
        "Productos más vendidos de noviembre",
    )),
    ("cobranzas", "Cobranzas", (
        "¿Cuánto cobramos este mes?",
        "¿Quién nos debe?",
        "Cobranzas por cliente",
    )),
    ("notas_credito", "Notas de crédito", (
        "Notas de crédito de noviembre",
        "Últimas notas de crédito",
        "Notas de crédito por cliente",
    )),
    ("proveedores", "Proveedores", (
        "Proveedores con más compras",
        "Directorio de proveedores",
        "Compras por proveedor",
    )),
    ("reportes", "Reportes y gráficos", (
        "Hazme un reporte de ventas",
        "Reporte de ventas de octubre en PDF",
        "Quiero hacer un gráfico",
    )),
)

# Cada área: (secciones en negrita, ejemplos reales de preguntas).
_AYUDA_DETALLE = {
    "ventas": (
        (
            ("Resumen de ventas:", "cuánto vendimos en un periodo"),
            ("Comprobantes:", "facturas y boletas emitidas"),
            ("Ventas por cliente:", "totales agrupados por cliente"),
            ("Ventas por vendedor:", "totales agrupados por vendedor"),
            ("Productos vendidos:", "unidades y monto por producto"),
            ("Ventas al crédito:", "lo que está pendiente de cobro"),
            ("Comparación y gráficos:", "un periodo contra otro"),
        ),
        (
            "¿Cómo nos fue esta semana?", "Ventas de octubre",
            "Ventas por vendedor de octubre", "Productos más vendidos de noviembre",
            "Ventas al crédito pendientes de cobro", "Compara setiembre con octubre",
        ),
    ),
    "compras": (
        (
            ("Resumen de compras:", "cuánto compramos en un periodo"),
            ("Comprobantes de compra:", "facturas y boletas recibidas"),
            ("Compras por proveedor:", "totales agrupados por proveedor"),
            ("Productos comprados:", "unidades y monto por producto"),
            ("Comparación de compras:", "un periodo contra otro"),
            ("Órdenes y documentos:", "consulta de compras del mes"),
            ("Reportes de compras:", "listado o PDF/Excel"),
        ),
        (
            "Compras de octubre", "¿Cuánto le compramos a cada proveedor este mes?",
            "Últimas compras", "Productos más comprados de noviembre",
            "Compras de octubre comparadas con setiembre",
        ),
    ),
    "clientes": (
        (
            ("Total de clientes:", "cuántos hay registrados o con compras"),
            ("Clientes nuevos:", "primera compra en el periodo"),
            ("Clientes que más compran:", "por monto o cantidad de compras"),
            ("Datos de clientes:", "RUC/DNI, dirección y teléfono"),
            ("Clientes con deuda:", "saldo pendiente de cobro"),
            ("Buscar cliente:", "por nombre o RUC"),
            ("Reportes de clientes:", "listado o PDF/Excel"),
        ),
        (
            "¿Cuántos clientes tengo?", "Clientes nuevos de este mes",
            "Clientes que más compraron en noviembre", "Nombres de todos los clientes",
            "¿Quiénes hicieron más compras este mes?",
            "Me pasas los datos del cliente nuevo",
        ),
    ),
    "productos": (
        (
            ("Consultar stock:", "saldo disponible en tu sucursal"),
            ("Listar productos:", "catálogo de artículos"),
            ("Productos con stock bajo:", "por debajo del mínimo"),
            ("Productos sin stock:", "saldo cero en la sucursal"),
            ("Valor del inventario:", "costo y precio de los artículos"),
            ("Buscar productos:", "por nombre o código"),
            ("Reportes de inventario:", "listado o PDF/Excel"),
        ),
        (
            "Stock de mi sucursal", "¿Qué productos tienen stock bajo?",
            "Productos sin stock", "Precio del cemento",
            "Dime los productos más vendidos", "Productos más comprados de noviembre",
        ),
    ),
    "cobranzas": (
        (
            ("Resumen de cobranzas:", "cuánto cobramos en el periodo"),
            ("Quién nos debe:", "clientes con saldo pendiente"),
            ("Cobranzas por cliente:", "totales cobrados por cliente"),
            ("Últimas cobranzas:", "los cobros más recientes"),
            ("Comprobantes cobrados:", "facturas y boletas canceladas"),
            ("Comparación de cobranzas:", "un periodo contra otro"),
            ("Reportes de cobranzas:", "listado o PDF/Excel"),
        ),
        (
            "¿Cuánto cobramos este mes?", "¿Quién nos debe?",
            "Últimas cobranzas", "Cobranzas por cliente",
            "Cobranzas de noviembre", "Compara las cobranzas con el mes anterior",
        ),
    ),
    "notas_credito": (
        (
            ("Resumen de notas:", "total emitido en el periodo"),
            ("Últimas notas:", "las más recientes de la sucursal"),
            ("Notas por cliente:", "totales agrupados por cliente"),
            ("Notas por comprobante:", "documento de origen"),
            ("Comparación de notas:", "un periodo contra otro"),
            ("Motivos:", "por qué se emitieron"),
            ("Reportes de notas:", "listado o PDF/Excel"),
        ),
        (
            "Notas de crédito de noviembre", "Últimas notas de crédito",
            "Notas de crédito por cliente", "Notas de crédito de octubre",
            "Resumen de notas de crédito de este mes",
        ),
    ),
    "proveedores": (
        (
            ("Directorio de proveedores:", "RUC, contacto y teléfono"),
            ("Proveedores con más compras:", "por monto comprado"),
            ("Compras por proveedor:", "comprobantes agrupados"),
            ("Datos de proveedor:", "buscar uno por nombre o RUC"),
            ("Productos por proveedor:", "qué le compramos"),
            ("Comparación:", "un periodo contra otro"),
            ("Reportes de proveedores:", "listado o PDF/Excel"),
        ),
        (
            "Proveedores con más compras", "Directorio de proveedores",
            "Compras por proveedor", "¿Cuánto le compramos a cada proveedor este mes?",
            "Compras por proveedor de octubre",
        ),
    ),
    "reportes": (
        (
            ("Reporte conversado:", "crear listado/registro/informe"),
            ("Columnas:", "elegir las que quieres ver"),
            ("Gráficos:", "de barras, línea o comparación"),
            ("Comparaciones:", "dos periodos lado a lado"),
            ("Descargas:", "PDF o Excel"),
            ("Edición:", "cambiar columnas o quitar gráfico"),
            ("Vista previa:", "revisar antes de descargar"),
        ),
        (
            "Hazme un reporte de ventas", "Reporte de ventas de octubre en PDF",
            "Quiero hacer un gráfico", "Compara setiembre con octubre",
            "Muéstrame la tabla", "Agrega el vendedor al reporte",
        ),
    ),
}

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
    "notas_credito": ("notas de credito", "nota de credito", "notas credito",
                      "notas", "creditos", "credito"),
    "proveedores": ("proveedores", "proveedor", "directorio de proveedores"),
    "reportes": ("reporte", "reportes", "informe", "grafico", "grafica",
                 "graficas", "graficos", "pdf", "excel", "comparacion",
                 "comparar"),
    "cobranzas": ("cobranzas", "cobranza", "cobros", "cobro", "deudas", "deuda"),
    "ventas": ("ventas", "venta", "facturas", "factura", "boletas", "boleta"),
    "compras": ("compras", "compra"),
    "clientes": ("clientes", "cliente", "empresas", "empresa"),
    "productos": ("productos", "producto", "articulos", "articulo", "stock",
                  "stok", "inventario", "almacen"),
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


_CAPACIDADES_AREAS_KW = frozenset({
    "ventas", "venta", "compras", "compra", "inventario", "clientes", "cliente",
    "cobranzas", "cobranza", "productos", "producto", "facturas", "factura",
    "boletas", "boleta", "comprobantes", "comprobante", "proveedores", "proveedor",
    "reportes", "reporte", "stock", "creditos", "credito", "notas",
})
# Patrones de «ayuda» genérica: solo aplican cuando NO hay área específica.
_AYUDA_GENERICA_KW = (
    "puedes ayudar", "podrias ayudar", "me ayudas", "ayudame",
    "puedes ayudarme", "podrias ayudarme",
    "puedes ayuda", "podrias ayuda", "puedes ayudame", "podrias ayudame",
    "me ayuda",
)


def _es_capacidades(texto: str) -> bool:
    """Preguntas sobre qué sabe hacer el asistente (no piden datos)."""
    t = _re.sub(r"\s+", " ", _qt(texto or "").lower()).strip(" .!?¿¡")
    if not t:
        return False
    # «ayudame» se normaliza a la palabra suelta «ayuda» → caso especial.
    if t in ("ayuda", "hola ayuda", "buenas ayuda"):
        return True
    if any(k in t for k in (
        "que puedes hacer", "que puede hacer", "que consultar puedes hacer",
        "que puedes consultar", "que consultas puedes hacer", "que informacion tienes",
        "que informacion puedes", "en que areas", "en que area", "areas tienes",
        "areas de informacion", "que areas manejas", "que areas tienes informacion",
        "eres bueno", "eres buena", "en que eres bueno", "en que eres buena",
        "que sabes hacer", "que sabes", "que haces", "para que sirves",
        "que me puedes contar", "que puedes contarme", "cuales son tus opciones",
        # Respuesta vaga al menú de ayuda: «de que tipo», «que tipo tienes»
        "de que tipo", "que tipo tienes", "que tipos tienes",
    )):
        return True
    # «puedes ayudar» / «me ayudas» sin área específica (ej. «en ventas en que me
    # puedes ayudar» lo maneja _es_ayuda, no aquí).
    if any(k in t for k in _AYUDA_GENERICA_KW):
        palabras = set(t.split())
        return not bool(palabras & _CAPACIDADES_AREAS_KW)
    return False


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


_AREA_POR_NUMERO = {str(i + 1): clave for i, (clave, _, _)
                    in enumerate(_AYUDA_AREAS)}
_RE_AREA_NUMERO = _re.compile(
    r"^(?:el|la|opcion|numero|num|nro|alternativa)\s+(\d{1,2})$")


def _area_solo_ayuda(texto: str) -> "str | None":
    """El usuario eligió un área del menú: «en inventario», «el 4», «ventas».

    Se usa solo justo después de la ayuda (lo decide el orquestador), así que
    una frase con periodo o con pedido de datos no se interpreta como ayuda.
    """
    t = _re.sub(r"\s+", " ", _qt(texto or "").lower()).strip(" .!?¿¡")
    if not t:
        return None
    _m_num = _RE_AREA_NUMERO.match(t)
    if _m_num:
        return _AREA_POR_NUMERO.get(str(int(_m_num.group(1))))
    if t.isdigit():
        return _AREA_POR_NUMERO.get(str(int(t)))
    # Quitar cortesía y preposiciones de una respuesta corta al menú.
    for _prefijo in (
        "hola ", "buenas ", "buenos dias ", "ayudame con ", "ayudame ",
        "quiero ayuda de ", "quiero ayuda con ", "ayuda de ", "ayuda con ",
        "ayuda ", "opciones de ", "opcion de ", "menu de ", "en ", "sobre ",
        "de ", "con ",
    ):
        if t.startswith(_prefijo):
            t = t[len(_prefijo):].strip()
            break
    if not t or any(k in t for k in (
        "esta semana", "este mes", "mes pasado", "semana pasada", "octubre",
        "noviembre", "setiembre", "cuanto", "muestrame", "pasame", "dame",
        "listado", "reporte", "grafico", "compar",
    )):
        return None
    for area, palabras in _AYUDA_AREA_PALABRAS.items():
        if t in palabras:
            return area
    return None


def _es_pedido_nombres(texto: str, contexto=None) -> "str | None":
    """Devuelve la categoría cuando se piden NOMBRES (no un ranking).

    `contexto` se acepta por compatibilidad con el orquestador; la detección es
    solo textual.
    """
    t = _re.sub(r"\s+", " ", _qt(texto or "").lower())
    # «solo personas» / «solo empresas» como filtro por tipo de documento
    if _re.search(r"\bsolo\s+personas?\b", t):
        return "personas"
    if _re.search(r"\bsolo\s+empresas?\b", t):
        return "empresas"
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
    if _re.search(r"\bpersonas?\b", t):
        return "personas"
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


def _respuesta_ayuda(area: str | None = None, nombre: str = "") -> dict:
    """Ayuda general o ayuda de un área, siempre con ejemplos reales y sin datos."""
    _saludo = f"Hola, {nombre}. " if nombre else ""
    _nombres = {clave: etiqueta for clave, etiqueta, _ in _AYUDA_AREAS}
    if area:
        _etiqueta = _nombres.get(area) or str(area).replace("_", " ").capitalize()
        _etiqueta_baja = _etiqueta.lower()
        _detalle = _AYUDA_DETALLE.get(area)
        if _detalle:
            _secciones, _ejemplos = _detalle
        else:
            _secciones, _ejemplos = (), _AYUDA_PREGUNTAS.get(area, ())
        _resp = _resp_vaga(
            _saludo + f"Puedo ayudarte con {_etiqueta_baja}. Estas son las opciones:")
        # sin título repetitivo (issue 1)
        _resp["lista"] = [
            f"**{rotulo}** {detalle}." for rotulo, detalle in _secciones
        ]
        _resp["ejemplos"] = list(_ejemplos)
        _resp["conclusion"] = "**Ejemplos de lo que puedes preguntarme:**"
        _resp["pregunta"] = "¿Por cuál empezamos?"
        return _resp
    _items = [
        f"**{etiqueta}:** " + ", ".join(f"«{e}»" for e in ejemplos[:2])
        + ("…" if len(ejemplos) > 2 else ".")
        for _, etiqueta, ejemplos in _AYUDA_AREAS
    ]
    _resp = _resp_vaga(
        _saludo + "Puedo ayudarte con estas áreas. Elige una y te muestro ejemplos.")
    # sin título repetitivo (issue 1)
    _resp["lista"] = _items
    _resp["ejemplos"] = []
    _resp["pregunta"] = "¿Por cuál empezamos?"
    return _resp


def _respuesta_capacidades(nombre: str = "") -> dict:
    """Compatibilidad: la ayuda general usa el mismo formato estándar."""
    return _respuesta_ayuda(None, nombre)


def responder_respuestas_rapidas(user, pregunta: str, context: dict,
                                 start_time: float):
    """Saludos, agradecimientos, despedidas y bloqueo de credenciales."""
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
        "hola que tal", "que tal", "hola como estas", "hola como te va",
        "hola como andas", "buenas que tal", "holaa", "ola",
    }
    _GRACIAS_EXACTOS = {
        "gracias", "muchas gracias", "ok", "perfecto",
        "de nada", "listo", "entendido",
    }
    _DESPEDIDAS_EXACTAS = {
        "chau", "adios", "adiós", "nos vemos",
        "hasta luego", "bye", "hasta pronto",
    }
    _COMO_ESTAS = {"como estas", "como te encuentras", "como te va", "como andas", "que tal", "que tal estas"}
    _RESP_SALUDO = [
        f"¡Hola, {_nombre_rapido}! ¿Cómo estás? Estoy listo para ayudarte con la información de tu empresa. ¿Qué deseas consultar hoy?",
    ]
    _RESP_GRACIAS = [
        f"Con gusto, {_nombre_rapido}. ¿Necesitas algo más?",
        f"De nada, {_nombre_rapido}. ¿Hay algo más en lo que pueda ayudarte?",
    ]
    _RESP_DESPEDIDA = [
        f"Hasta luego, {_nombre_rapido}. Vuelve cuando necesites consultar algo.",
        f"Nos vemos, {_nombre_rapido}. Cualquier consulta de ventas o inventario, aquí estoy.",
    ]
    _norm_saludo = _re.sub(r"[^a-z0-9\s]", "", _norm_sin_tilde).strip()
    _norm_saludo = _re.sub(r"\s+", " ", _norm_saludo)
    _SALUDOS_PREFIX = ("hola", "buenas", "buenos dias", "buenas tardes", "buenas noches", "hey", "holis", "ola")
    _es_saludo = (
        _norm_rapido in _SALUDOS_EXACTOS
        or _norm_saludo in _SALUDOS_EXACTOS
        or (any(_norm_saludo == p or _norm_saludo.startswith(p + " ") for p in _SALUDOS_PREFIX)
            and len(_norm_saludo.split()) <= 6
            and not any(k in _norm_saludo for k in ("venta", "compra", "cliente", "product", "stock", "reporte", "factura", "boleta", "cuanto", "cuanta", "dame", "muestra", "listar", "grafi", "compar", "vend")))
    )
    _respuesta_rapida = None
    # Nunca revelar credenciales ni datos de acceso (aunque Gemini lo intente).
    if ("contrase" in _norm_sin_tilde or "contrasena" in _norm_sin_tilde
            or "password" in _norm_sin_tilde or "clave" in _norm_sin_tilde) and any(
                k in _norm_sin_tilde for k in (
                    "usuario", "usuarios", "muest", "muestr", "ver", "dame",
                    "mostrar", "muestra", "dar", "acceso", "datos", "clave",
                )):
        _respuesta_rapida = "No puedo mostrar contraseñas ni datos de acceso de los usuarios."
    elif _es_saludo:
        _respuesta_rapida = _random.choice(_RESP_SALUDO)
    elif _norm_sin_tilde in _COMO_ESTAS or _norm_saludo in _COMO_ESTAS:
        _respuesta_rapida = f"¡Hola, {_nombre_rapido}! ¿Cómo estás? Estoy listo para ayudarte con la información de tu empresa. ¿Qué deseas consultar hoy?"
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
    return None


def responder_capacidades_ayuda(user, pregunta: str, accion, contexto_activo: dict,
                                context: dict, start_time: float):
    """Menú de capacidades, área elegida y ayuda general, en ese orden."""
    _nd_raw = (user.first_name or "").strip() or user.username
    _nombre_usuario_display = (_nd_raw[0].upper() + _nd_raw[1:]) if _nd_raw else _nd_raw
    # El saludo solo corresponde al primer turno (o a un saludo explícito).
    _turnos_previos = len((contexto_activo or {}).get("turnos") or [])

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
            tema_activo={"ayuda_activa": True}, pregunta_pendiente=None,
        )
        return _resp_cap

    _area_elegida = _area_solo_ayuda(pregunta)
    if _area_elegida and not accion:
        _saluda_area = _turnos_previos == 0 or any(
            k in _qt(pregunta).lower() for k in ("hola", "buenas", "buenos dias"))
        _resp_area = _respuesta_ayuda(
            _area_elegida, _nombre_usuario_display if _saluda_area else "")
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_area["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"ayuda_activa": True}, pregunta_pendiente=None,
        )
        return _resp_area

    if _es_ayuda(pregunta) and not accion:
        _saluda_ayuda = _turnos_previos == 0 or any(
            k in _qt(pregunta).lower() for k in ("hola", "buenas", "buenos dias"))
        _resp_ayu = _respuesta_ayuda(
            _area_de_ayuda(pregunta),
            _nombre_usuario_display if _saluda_ayuda else "")
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_ayu["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"ayuda_activa": True}, pregunta_pendiente=None,
        )
        return _resp_ayu

    return None
