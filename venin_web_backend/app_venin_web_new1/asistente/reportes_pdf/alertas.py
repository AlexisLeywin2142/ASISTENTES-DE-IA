"""PDF tipo 8: Alertas de stock y cobranzas vencidas.

Recibe SOLO datos reales ya calculados por el orquestador; no ejecuta SQL.
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

from . import base


def generar(datos: dict) -> dict:
    """Arma el PDF de alertas con los datos del handler Python.

    Claves: titulo, pregunta, sucursal, periodo, tarjetas, columnas, filas,
    conclusion, vencidas (opcional: columnas/filas), nota, nombre_archivo.
    """
    ancho = A4[0] - 3 * cm
    bloques = []

    tarjetas = datos.get("tarjetas") or []
    if tarjetas:
        bloques += base.tarjetas(tarjetas, ancho)

    if datos.get("nota"):
        bloques += base.conclusion(datos["nota"], ancho)

    columnas = datos.get("columnas") or []
    filas = datos.get("filas") or []
    if columnas and filas:
        bloques += base.subtitulo("Productos que necesitan atención")
        bloques += base.tabla(columnas, filas, ancho)

    vencidas = datos.get("vencidas") or {}
    if vencidas.get("columnas") and vencidas.get("filas"):
        bloques += base.subtitulo("Facturas vencidas por cobrar")
        bloques += base.tabla(vencidas["columnas"], vencidas["filas"], ancho)

    bloques += base.conclusion(datos.get("conclusion", ""), ancho)

    return base.construir(
        "Alertas", datos.get("titulo", "Alertas"),
        datos.get("pregunta", ""), datos.get("sucursal", ""),
        datos.get("periodo", ""), bloques,
        datos.get("nombre_archivo", ""),
    )
