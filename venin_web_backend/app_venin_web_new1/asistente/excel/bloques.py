from datetime import datetime

from ..comun.formatos import formatear_celda, formatear_encabezado

_COLS_OCULTAS = {"porcentaje_total"}


def escribir_cabecera(worksheet, workbook, explicacion, username, sucursal,
                      resumen_ejecutivo, columnas, formatos, encabezados=None) -> int:
    """
    Escribe el bloque de metadatos y la fila de encabezados de tabla.
    Retorna start_row (siempre 7, índice 0-based).
    """
    worksheet.write("A1", "REPORTE DE CONSULTA INTELIGENTE", formatos["title"])

    if explicacion:
        worksheet.write("A3", "Resumen:", formatos["meta_label"])
        worksheet.write("B3", explicacion, formatos["meta_val"])

    worksheet.write("A4", "Generado por:", formatos["meta_label"])
    worksheet.write("B4", f"{username} | {sucursal or 'Sucursal General'}", formatos["meta_val"])

    worksheet.write("A5", "Fecha y Hora:", formatos["meta_label"])
    worksheet.write("B5", datetime.now().strftime("%d/%m/%Y %H:%M:%S"), formatos["meta_val"])

    vis_cols = [(i, c) for i, c in enumerate(columnas) if c.lower() not in _COLS_OCULTAS]

    if resumen_ejecutivo:
        fmt_resumen = workbook.add_format({
            "bold": True, "italic": True, "font_size": 9,
            "font_color": "#374151", "text_wrap": True,
            "align": "left", "valign": "top", "bg_color": "#FFFBEB",
        })
        worksheet.merge_range(5, 0, 5, max(len(vis_cols) - 1, 1), resumen_ejecutivo, fmt_resumen)
        worksheet.set_row(5, 48)

    start_row = 7
    _enc = encabezados or {}
    for nuevo_idx, (_, col_name) in enumerate(vis_cols):
        display = _enc.get(col_name) or formatear_encabezado(col_name)
        worksheet.write(start_row, nuevo_idx, display, formatos["header"])
    worksheet.set_row(start_row, 24)

    return start_row


def escribir_tabla(worksheet, columnas, filas, formatos, start_row) -> tuple:
    """
    Escribe las filas de datos a partir de start_row + 1.
    Retorna (current_row, col_widths).
    """
    vis_cols   = [(i, c) for i, c in enumerate(columnas) if c.lower() not in _COLS_OCULTAS]
    col_widths = [len(str(c)) for _, c in vis_cols]
    current_row = start_row + 1

    for r_idx, fila in enumerate(filas):
        is_alt = (r_idx % 2 == 1)
        worksheet.set_row(current_row, 18)

        for nuevo_idx, (orig_idx, col_name) in enumerate(vis_cols):
            val_str = formatear_celda(col_name, fila[orig_idx])
            if len(val_str) > col_widths[nuevo_idx]:
                col_widths[nuevo_idx] = min(len(val_str), 30)
            cell_fmt = formatos["cell_alt"] if is_alt else formatos["cell"]
            worksheet.write(current_row, nuevo_idx, val_str, cell_fmt)

        current_row += 1

    return current_row, col_widths


def escribir_advertencia(worksheet, row, columnas, n_filas, fmt_warning):
    """Escribe la nota de límite de filas en la fila indicada."""
    worksheet.merge_range(
        row, 0, row, max(len(columnas) - 1, 1),
        f"Nota: Este reporte ha sido acotado a {n_filas} registros por política de rendimiento.",
        fmt_warning,
    )


def escribir_totales(worksheet, columnas, current_row, totales_dict, formatos):
    """Escribe la fila de TOTALES al final de los datos."""
    worksheet.set_row(current_row, 18)
    vis_cols = [(i, c) for i, c in enumerate(columnas) if c.lower() not in _COLS_OCULTAS]
    for nuevo_idx, (_, col_name) in enumerate(vis_cols):
        if nuevo_idx == 0:
            worksheet.write(current_row, nuevo_idx, "TOTALES", formatos["total_bg"])
        elif col_name in totales_dict:
            worksheet.write_number(current_row, nuevo_idx, totales_dict[col_name], formatos["total_num"])
        else:
            worksheet.write(current_row, nuevo_idx, "", formatos["total_bg"])


def escribir_footer(worksheet):
    """Establece el pie de página del reporte."""
    worksheet.set_footer("&L&8Generado por el Asistente de Serpico")
