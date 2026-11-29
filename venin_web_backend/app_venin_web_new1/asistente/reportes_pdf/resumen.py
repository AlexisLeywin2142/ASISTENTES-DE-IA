"""PDF tipo 6: Resumen de ventas.

Recibe SOLO datos reales ya calculados por el orquestador; no ejecuta SQL.
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

from . import base


def generar(datos: dict) -> dict:
    """Arma el PDF de resumen con los datos del handler Python.

    Claves esperadas en ``datos``: titulo, pregunta, sucursal, periodo,
    tarjetas, puntos (lista de strings), tabla (opcional: columnas/filas/total),
    conclusion, nombre_archivo.
    """
    ancho = A4[0] - 3 * cm
    bloques = []

    tarjetas = datos.get("tarjetas") or []
    if tarjetas:
        bloques += base.tarjetas(tarjetas, ancho)

    puntos = [p for p in (datos.get("puntos") or []) if str(p).strip()]
    if puntos:
        bloques += base.subtitulo("Puntos clave")
        bloques += base.tabla(["Punto clave"], [[p] for p in puntos], ancho)

    tabla = datos.get("tabla") or {}
    if tabla.get("columnas") and tabla.get("filas"):
        bloques += base.subtitulo(tabla.get("titulo", "Detalle"))
        bloques += base.tabla(
            tabla["columnas"], tabla["filas"], ancho, tabla.get("total"))

    grafico = datos.get("grafico") or {}
    if grafico.get("etiquetas") and grafico.get("valores"):
        fn = (base.grafico_linea if grafico.get("tipo") == "linea"
              else base.grafico_barras)
        bloques += fn(grafico.get("titulo", "Evolución diaria"),
                      grafico["etiquetas"], grafico["valores"], ancho)

    bloques += base.conclusion(datos.get("conclusion", ""), ancho)

    return base.construir(
        "Resumen", datos.get("titulo", "Resumen"),
        datos.get("pregunta", ""), datos.get("sucursal", ""),
        datos.get("periodo", ""), bloques,
        datos.get("nombre_archivo", ""),
    )
