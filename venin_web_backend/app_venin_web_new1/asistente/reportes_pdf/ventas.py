"""PDF tipo Ventas: comprobantes reales del periodo con el diseño común.

Recibe SOLO datos ya calculados por el orquestador (consulta SELECT con filtro
de sucursal). No ejecuta SQL ni inventa cifras.
"""
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

from . import base

_TIPO = "Ventas"
_AZUL_FACTURA = colors.HexColor("#2f6fb5")


def generar(datos: dict) -> dict:
    """Arma el PDF de ventas: tarjetas, gráfico por día y tabla de comprobantes."""
    ancho = A4[0] - 3 * cm
    bloques = []

    tarjetas = [t for t in (datos.get("tarjetas") or []) if t]
    if tarjetas:
        bloques += base.tarjetas(tarjetas, ancho)

    grafico = dict(datos.get("grafico") or {})
    if (not datos.get("sin_grafico") and grafico.get("etiquetas")
            and grafico.get("valores")):
        etiquetas = list(grafico["etiquetas"])
        # Con muchos días, el eje muestra solo dd/mm para no solapar fechas;
        # el texto «Máximo» conserva la fecha completa.
        etiquetas_eje = []
        for etiqueta in etiquetas:
            texto = str(etiqueta)
            partes = texto.split("/")
            etiquetas_eje.append("/".join(partes[:2]) if len(partes) == 3 else texto)
        bloques += base.grafico_barras(
            grafico.get("titulo") or "Ventas por día",
            etiquetas, list(grafico["valores"]), ancho,
            valores_encima=True, etiquetas_eje=etiquetas_eje,
            compact=True,
        )

    columnas = list(datos.get("columnas") or [])
    filas = list(datos.get("filas") or [])
    if columnas and filas:
        colores = {}
        col_tipo = None
        for i, c in enumerate(columnas):
            if str(c).strip().lower() in ("comprobante", "tipo"):
                col_tipo = i
                break
        if col_tipo is not None:
            for idx, fila in enumerate(filas, start=1):
                tipo = str(fila[col_tipo] if len(fila) > col_tipo else "").lower()
                if "factura" in tipo:
                    colores[(idx, col_tipo)] = _AZUL_FACTURA
                elif "boleta" in tipo:
                    colores[(idx, col_tipo)] = base.VERDE
        bloques += base.subtitulo("Detalle de comprobantes", compact=True)
        bloques += base.tabla(columnas, filas, ancho, datos.get("total"),
                              colores=colores, compact=True)

    bloques += base.conclusion(datos.get("conclusion", ""), ancho, compact=True)

    return base.construir(
        _TIPO, datos.get("titulo") or "Reporte de ventas",
        datos.get("pregunta", ""), datos.get("sucursal", ""),
        datos.get("periodo", ""), bloques, datos.get("nombre_archivo", ""),
    )
