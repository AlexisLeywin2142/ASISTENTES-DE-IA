"""PDF tipo 1: Listado de comprobantes, compras o clientes.

Recibe SOLO datos reales ya calculados por el orquestador; no ejecuta SQL.
La tabla, las tarjetas, la conclusión y el pie salen de ``base.py``.
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

from . import base


def generar(datos: dict) -> dict:
    """Arma el PDF de listado con los datos ya mostrados en el chat.

    Claves: titulo, pregunta, sucursal, periodo, tarjetas, columnas, filas,
    total (fila opcional), conclusion, nombre_archivo.
    """
    ancho = A4[0] - 3 * cm
    bloques = []

    tarjetas = datos.get("tarjetas") or []
    if tarjetas:
        bloques += base.tarjetas(tarjetas, ancho)

    columnas = datos.get("columnas") or []
    filas = datos.get("filas") or []
    if columnas and filas:
        bloques += base.subtitulo("Detalle del listado")
        bloques += base.tabla(columnas, filas, ancho, datos.get("total"))
    elif datos.get("sin_datos"):
        bloques += base.conclusion(datos["sin_datos"], ancho)

    bloques += base.conclusion(datos.get("conclusion", ""), ancho)

    return base.construir(
        "Listado", datos.get("titulo", "Listado"),
        datos.get("pregunta", ""), datos.get("sucursal", ""),
        datos.get("periodo", ""), bloques,
        datos.get("nombre_archivo", ""),
    )
