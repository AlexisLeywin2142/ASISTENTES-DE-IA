import uuid
import logging
from datetime import datetime

import xlsxwriter

from .comun.archivos import get_exports_dir, limpiar_archivos_antiguos, RETENCION_HORAS
from .comun.calculos import calcular_totales_y_kpis
from .comun.deteccion import detectar_tipo_reporte
from .excel.estilos import get_formatos
from .excel.bloques import (escribir_cabecera, escribir_tabla,
                             escribir_advertencia, escribir_totales, escribir_footer)
from .excel.graficos import insertar_grafico

logger = logging.getLogger(__name__)


def generar_excel_reporte(pregunta: str, explicacion: str, columnas: list, filas: list,
                          username: str = "", sucursal: str = "",
                          max_rows_alcanzado: bool = False,
                          incluir_grafico: bool = False,
                          resumen_ejecutivo: str = "",
                          incluir_tabla: bool = True,
                          incluir_resumen: bool = True,
                          incluir_kpis: bool = True,
                          incluir_totales: bool = True,
                          encabezados: dict = None,
                           tipo_grafico: str = "",
                           comparacion: dict = None,
                           nombre_archivo: str = "",
                           color: str = "") -> dict:
    """
    Genera un archivo Excel profesional (.xlsx) con los resultados de la consulta.
    Retorna un diccionario con el nombre del archivo y la URL de descarga.
    """
    limpiar_archivos_antiguos(horas=RETENCION_HORAS)

    exports_dir = get_exports_dir()
    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    random_id = uuid.uuid4().hex[:8]
    filename = str(nombre_archivo or
                   f"reporte_asistente_{random_id}_{timestamp_str}.xlsx")
    if not filename.endswith(".xlsx"):
        filename += ".xlsx"
    filepath = exports_dir / filename

    workbook  = xlsxwriter.Workbook(str(filepath))
    worksheet = workbook.add_worksheet("Resultados")
    worksheet.hide_gridlines(0)

    formatos  = get_formatos(workbook, color)
    _resumen_excel = resumen_ejecutivo if incluir_resumen else ""
    start_row = escribir_cabecera(
        worksheet, workbook, explicacion, username, sucursal,
        _resumen_excel, columnas, formatos,
        encabezados=encabezados,
    )

    tipo_reporte = detectar_tipo_reporte(columnas)
    _es_conteo_simple = (
        tipo_reporte == "conteo"
        and len(filas) == 1
        and len(columnas) == 1
        and isinstance(filas[0][0], (int, float))
    )

    if _es_conteo_simple:
        valor = filas[0][0]
        valor_fmt = str(int(valor)) if valor == int(valor) else str(valor)
        fmt_texto = workbook.add_format({
            "font_size": 12, "bold": True, "align": "left", "valign": "vcenter",
        })
        worksheet.write(start_row + 1, 0, f"El total es: {valor_fmt}", fmt_texto)
        worksheet.set_column(0, 0, 40)
    else:
        current_row = start_row
        col_widths = [12] * len(columnas)

        if incluir_tabla:
            current_row, col_widths = escribir_tabla(worksheet, columnas, filas, formatos, start_row)
            for c_idx, width in enumerate(col_widths):
                worksheet.set_column(c_idx, c_idx, max(width + 4, 12))

            if incluir_totales:
                totales_dict = calcular_totales_y_kpis(columnas, filas, requerir_todos=True)
                if totales_dict:
                    escribir_totales(worksheet, columnas, current_row, totales_dict, formatos)

            if max_rows_alcanzado:
                escribir_advertencia(worksheet, current_row + 1, columnas, len(filas), formatos["warning"])

            if incluir_grafico and filas:
                insertar_grafico(workbook, worksheet, columnas, filas, start_row,
                                     encabezados=encabezados, tipo_grafico=tipo_grafico,
                                     comparacion=comparacion)

    escribir_footer(worksheet)
    workbook.close()

    return {
        "filename": filename,
        "filepath": str(filepath),
        "url": f"/api/asistente/descargar/{filename}/",
        "total_filas": len(filas),
    }
