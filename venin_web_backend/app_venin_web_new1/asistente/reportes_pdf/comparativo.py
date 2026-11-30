"""PDF tipo 2: Comparativo de dos periodos con los mismos días.

Recibe SOLO datos reales ya calculados por el orquestador; no ejecuta SQL.
Tarjetas, barras agrupadas, tabla de variación, conclusión y pie: base.py.
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

from . import base


def generar(datos: dict) -> dict:
    """Arma el PDF comparativo.

    Claves: titulo, pregunta, sucursal, periodo, tarjetas, etiquetas, series
    (lista de {nombre, valores}), columnas, filas, total, conclusion,
    nombre_archivo.
    """
    ancho = A4[0] - 3 * cm
    bloques = []

    tarjetas = datos.get("tarjetas") or []
    if tarjetas:
        bloques += base.tarjetas(tarjetas, ancho)

    etiquetas = datos.get("etiquetas") or []
    series = [
        (str(s.get("nombre") or ""), list(s.get("valores") or []))
        for s in (datos.get("series") or []) if isinstance(s, dict)
    ]
    if etiquetas and series and not datos.get("sin_grafico"):
        bloques += base.subtitulo("Comparación por periodo")
        if "linea" in str(datos.get("tipo_grafico") or ""):
            for nombre, valores in series:
                bloques += base.grafico_linea(
                    nombre, etiquetas, valores, ancho)
        else:
            bloques += base.grafico_barras_agrupadas(
                datos.get("grafico_titulo", "Ventas: periodo A vs periodo B"),
                etiquetas, series, ancho)

    columnas = datos.get("columnas") or []
    filas = datos.get("filas") or []
    if columnas and filas:
        bloques += base.subtitulo("Detalle comparativo")
        bloques += base.tabla(columnas, filas, ancho,
                              datos.get("total"), variacion_col=True)

    bloques += base.conclusion(datos.get("conclusion", ""), ancho)

    return base.construir(
        "Comparativo", datos.get("titulo", "Comparación de periodos"),
        datos.get("pregunta", ""), datos.get("sucursal", ""),
        datos.get("periodo", ""), bloques,
        datos.get("nombre_archivo", ""),
    )
