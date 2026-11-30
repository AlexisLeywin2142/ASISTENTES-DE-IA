"""PDF tipo 4: Ranking (top clientes, productos o marcas).

Recibe SOLO datos reales ya calculados por el orquestador; no ejecuta SQL.
Tarjetas, barras horizontales, tabla, conclusión y pie salen de ``base.py``.
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

from . import base


def generar(datos: dict) -> dict:
    """Arma el PDF de ranking.

    Claves: titulo, pregunta, sucursal, periodo, tarjetas, etiquetas, valores,
    columnas, filas, conclusion, nombre_archivo.
    """
    ancho = A4[0] - 3 * cm
    bloques = []

    tarjetas = datos.get("tarjetas") or []
    if tarjetas:
        bloques += base.tarjetas(tarjetas, ancho, ranking=True)

    etiquetas = datos.get("etiquetas") or []
    valores = datos.get("valores") or []
    if etiquetas and valores and not datos.get("sin_grafico"):
        bloques += base.subtitulo("Ranking")
        bloques += base.grafico_barras_horizontales(
            datos.get("grafico_titulo", "Participación por posición"),
            etiquetas, valores, ancho)

    columnas = datos.get("columnas") or []
    filas = datos.get("filas") or []
    if columnas and filas:
        bloques += base.subtitulo("Detalle del ranking")
        bloques += base.tabla(columnas, filas, ancho)

    bloques += base.conclusion(datos.get("conclusion", ""), ancho)

    return base.construir(
        "Ranking", datos.get("titulo", "Ranking"),
        datos.get("pregunta", ""), datos.get("sucursal", ""),
        datos.get("periodo", ""), bloques,
        datos.get("nombre_archivo", ""),
    )
