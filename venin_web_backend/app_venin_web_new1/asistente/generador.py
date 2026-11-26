import logging

from .comun.deteccion import detectar_tipo_reporte
from .pdf_generator import generar_pdf_reporte
from .excel_generator import generar_excel_reporte
from .tipos.financiero import ReporteFinanciero
from .tipos.inventario import ReporteInventario
from .tipos.compras import ReporteCompras
from .tipos.conteo import ReporteConteo
from .tipos.clientes import ReporteClientes
from .tipos.comparacion import ReporteComparacion

logger = logging.getLogger(__name__)

_TIPOS = {
    "financiero": ReporteFinanciero,
    "inventario": ReporteInventario,
    "compras":    ReporteCompras,
    "conteo":     ReporteConteo,
    "clientes":   ReporteClientes,
    "comparacion": ReporteComparacion,
}


def generar_reporte(categoria: str, formato: str, **datos) -> dict:
    """
    Genera un reporte PDF o Excel seleccionando el tipo de reporte correcto.

    Args:
        categoria: "financiero"|"inventario"|"compras"|"conteo"|"clientes".
                   Si está vacío se detecta automáticamente desde las columnas.
        formato:   "pdf" | "excel"
        **datos:   pregunta, explicacion, columnas, filas, username, sucursal,
                   max_rows_alcanzado, incluir_grafico, resumen_ejecutivo, tipo_grafico
    """
    if not categoria:
        categoria = detectar_tipo_reporte(datos.get("columnas", []))

    cls = _TIPOS.get(categoria, ReporteFinanciero)
    reporte = cls()
    secs = set(reporte.secciones(datos))

    # Hallazgos dinámicos: calculados con datos reales, se anteponen al resumen_ejecutivo
    texto_hallazgos = reporte.hallazgos(
        datos.get("columnas", []),
        datos.get("filas", []),
    )
    if texto_hallazgos:
        prev = datos.get("resumen_ejecutivo", "")
        datos["resumen_ejecutivo"] = texto_hallazgos + ("\n\n" + prev if prev else "")

    # Anular gráfico si el tipo no lo soporta (ej. conteo, clientes listado)
    if "grafico" not in secs:
        datos["incluir_grafico"] = False

    # Fijar tipo_grafico por defecto del tipo si el llamador no lo especificó
    if "grafico" in secs and not datos.get("tipo_grafico"):
        datos["tipo_grafico"] = reporte.tipo_grafico(datos)

    logger.debug(
        "generar_reporte: categoria=%s formato=%s secciones=%s tipo_grafico=%s",
        categoria, formato, secs, datos.get("tipo_grafico"),
    )

    _sec_kwargs = dict(
        incluir_tabla   = datos.get("incluir_tabla",   True),
        incluir_resumen = datos.get("incluir_resumen", True),
        incluir_kpis    = datos.get("incluir_kpis",    True),
        incluir_totales = datos.get("incluir_totales", True),
        encabezados     = datos.get("encabezados",     None),
    )

    if formato == "excel":
        return generar_excel_reporte(
            pregunta=datos.get("pregunta", ""),
            explicacion=datos.get("explicacion", ""),
            columnas=datos.get("columnas", []),
            filas=datos.get("filas", []),
            username=datos.get("username", ""),
            sucursal=datos.get("sucursal", ""),
            max_rows_alcanzado=datos.get("max_rows_alcanzado", False),
            incluir_grafico=datos.get("incluir_grafico", False),
            resumen_ejecutivo=datos.get("resumen_ejecutivo", ""),
            tipo_grafico=datos.get("tipo_grafico", ""),
            comparacion=datos.get("comparacion"),
            **_sec_kwargs,
        )
    return generar_pdf_reporte(
        pregunta=datos.get("pregunta", ""),
        explicacion=datos.get("explicacion", ""),
        columnas=datos.get("columnas", []),
        filas=datos.get("filas", []),
        username=datos.get("username", ""),
        sucursal=datos.get("sucursal", ""),
        max_rows_alcanzado=datos.get("max_rows_alcanzado", False),
        incluir_grafico=datos.get("incluir_grafico", False),
        resumen_ejecutivo=datos.get("resumen_ejecutivo", ""),
        tipo_grafico=datos.get("tipo_grafico", ""),
        comparacion=datos.get("comparacion"),
        **_sec_kwargs,
    )
