"""Excel del reporte de ventas: valores numéricos reales y diseño Serpico.

No consulta la base: recibe las filas ya obtenidas con filtro de sucursal.
Los montos se escriben como NÚMERO y las fechas como fecha real de Excel.
"""
import uuid
from datetime import date, datetime
from pathlib import Path

import xlsxwriter

from .comun.archivos import get_exports_dir, limpiar_archivos_antiguos, RETENCION_HORAS

_AZUL = "#1F3B57"
_NARANJA = "#F39C12"
_VERDE = "#276749"
_CABECERA = "#1F3B57"
_CREMA = "#FFF4E2"
_MONEY = '"S/ "#,##0.00'
_DATE = "dd/mm/yyyy"


def _fecha_real(valor):
    if isinstance(valor, datetime):
        return valor
    if isinstance(valor, date):
        return datetime(valor.year, valor.month, valor.day)
    texto = str(valor or "")[:10]
    try:
        return datetime.strptime(texto, "%Y-%m-%d")
    except (TypeError, ValueError):
        return texto


def _monto_real(valor):
    try:
        return float(valor or 0)
    except (TypeError, ValueError):
        return 0.0


def generar_excel_ventas(pregunta: str = "", titulo: str = "Reporte de ventas",
                         sucursal: str = "", periodo: str = "", filas: list = None,
                         total=None, tarjetas: list = None, grafico: dict = None,
                         username: str = "", nombre_archivo: str = "") -> dict:
    """Genera el .xlsx de ventas con hoja de datos y hoja Resumen."""
    limpiar_archivos_antiguos(horas=RETENCION_HORAS)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = nombre_archivo or (
        f"reporte_ventas_{uuid.uuid4().hex[:8]}_{timestamp}.xlsx")
    if not filename.endswith(".xlsx"):
        filename += ".xlsx"
    filepath = Path(get_exports_dir()) / filename

    wb = xlsxwriter.Workbook(str(filepath))
    fmt_titulo = wb.add_format({
        "bold": True, "font_size": 16, "font_color": _AZUL, "valign": "vcenter"})
    fmt_meta = wb.add_format({"font_size": 9, "font_color": "#5C6B78"})
    fmt_header = wb.add_format({
        "bold": True, "font_color": "white", "bg_color": _CABECERA,
        "align": "center", "valign": "vcenter", "border": 1,
        "border_color": _CABECERA, "text_wrap": True})
    fmt_texto = wb.add_format({"font_size": 10, "valign": "vcenter"})
    fmt_fecha = wb.add_format({
        "font_size": 10, "num_format": _DATE, "valign": "vcenter"})
    fmt_money = wb.add_format({
        "font_size": 10, "num_format": _MONEY, "align": "right", "valign": "vcenter"})
    fmt_total_label = wb.add_format({
        "bold": True, "bg_color": _CREMA, "font_color": _AZUL,
        "top": 1, "top_color": _AZUL})
    fmt_total_money = wb.add_format({
        "bold": True, "bg_color": _CREMA, "font_color": _AZUL,
        "num_format": _MONEY, "align": "right", "top": 1, "top_color": _AZUL})

    ws = wb.add_worksheet("Ventas")
    ws.hide_gridlines(2)
    ws.set_column("A:A", 14)
    ws.set_column("B:B", 14)
    ws.set_column("C:C", 10)
    ws.set_column("D:D", 14)
    ws.set_column("E:E", 17)
    ws.set_row(0, 26)

    ws.write(0, 0, titulo or "Reporte de ventas", fmt_titulo)
    generado = date.today().strftime("%d/%m/%Y")
    ws.write(1, 0, f"Sucursal: {sucursal or 'General'}", fmt_meta)
    ws.write(2, 0, f"Periodo: {periodo or '—'}", fmt_meta)
    ws.write(3, 0, f"Generado: {generado}", fmt_meta)
    if pregunta:
        ws.write(4, 0, f"Pregunta: {pregunta}", fmt_meta)

    encabezados = ["Fecha", "Comprobante", "Serie", "Número", "Total"]
    header_row = 6
    for col, texto in enumerate(encabezados):
        ws.write(header_row, col, texto, fmt_header)
    ws.set_row(header_row, 22)

    filas = list(filas or [])
    for idx, fila in enumerate(filas):
        fila = list(fila or [])
        r = header_row + 1 + idx
        fecha = _fecha_real(fila[0] if len(fila) > 0 else "")
        if isinstance(fecha, (date, datetime)):
            ws.write_datetime(r, 0, fecha, fmt_fecha)
        else:
            ws.write(r, 0, fecha, fmt_texto)
        ws.write(r, 1, str(fila[1] if len(fila) > 1 else ""), fmt_texto)
        ws.write(r, 2, str(fila[2] if len(fila) > 2 else ""), fmt_texto)
        # Número como texto para conservar ceros a la izquierda (00000071).
        ws.write_string(r, 3, str(fila[3] if len(fila) > 3 else ""), fmt_texto)
        ws.write_number(r, 4, _monto_real(fila[4] if len(fila) > 4 else 0), fmt_money)

    ultima_fila = header_row + len(filas)
    if filas:
        ws.autofilter(header_row, 0, ultima_fila, 4)
        ws.freeze_panes(header_row + 1, 0)
    fila_total = ultima_fila + 1
    ws.write(fila_total, 0, "TOTAL", fmt_total_label)
    ws.write_blank(fila_total, 1, None, fmt_total_label)
    ws.write_blank(fila_total, 2, None, fmt_total_label)
    ws.write_blank(fila_total, 3, None, fmt_total_label)
    if filas:
        ws.write_formula(
            fila_total, 4,
            f"=SUM(E{header_row + 2}:E{ultima_fila + 1})", fmt_total_money)
    else:
        ws.write_number(fila_total, 4, _monto_real(
            (total or [None, None, None, None, 0])[-1] if isinstance(total, (list, tuple))
            else total), fmt_total_money)

    # ── Hoja Resumen: tarjetas + gráfico nativo por día ──────────────────────
    rs = wb.add_worksheet("Resumen")
    rs.hide_gridlines(2)
    rs.set_column("A:A", 20)
    rs.set_column("B:B", 18)
    rs.set_column("C:C", 3)
    rs.set_column("D:D", 20)
    rs.set_column("E:E", 18)
    rs.set_column("F:F", 3)
    rs.set_column("G:G", 20)
    rs.set_column("H:H", 18)
    rs.set_row(0, 26)
    rs.write(0, 0, titulo or "Reporte de ventas", fmt_titulo)
    rs.write(1, 0, f"Periodo: {periodo or '—'} · Sucursal: {sucursal or 'General'}",
             fmt_meta)

    colores = [_NARANJA, _AZUL, _VERDE]
    for idx, tarjeta in enumerate(list(tarjetas or [])[:3]):
        if idx >= 3:
            break
        col = idx * 3
        color = colores[idx]
        fmt_label = wb.add_format({
            "bold": True, "font_size": 8, "font_color": "#718096",
            "bg_color": "#F7FAFD", "left": 3, "left_color": color,
            "align": "left", "valign": "vcenter"})
        fmt_valor = wb.add_format({
            "bold": True, "font_size": 12, "font_color": color,
            "bg_color": "#F7FAFD", "left": 3, "left_color": color,
            "align": "left", "valign": "vcenter"})
        fmt_detalle = wb.add_format({
            "font_size": 8, "font_color": "#5C6B78", "bg_color": "#F7FAFD",
            "left": 3, "left_color": color, "align": "left", "valign": "vcenter"})
        rs.write(3, col, str(tarjeta.get("etiqueta", "")).upper(), fmt_label)
        rs.write(4, col, str(tarjeta.get("valor", "")), fmt_valor)
        rs.write(5, col, str(tarjeta.get("detalle", "")), fmt_detalle)

    datos = dict(grafico or {})
    etiquetas = list(datos.get("etiquetas") or [])
    valores = [_monto_real(v) for v in (datos.get("valores") or [])]
    if etiquetas and valores:
        for i, (etq, val) in enumerate(zip(etiquetas, valores)):
            rs.write(2 + i, 7, str(etq), fmt_texto)
            rs.write_number(2 + i, 8, val, fmt_money)
        chart = wb.add_chart({"type": "column"})
        puntos = []
        if max(valores) > 0:
            puntos = [{
                "position": valores.index(max(valores)),
                "fill": {"color": _NARANJA},
            }]
        chart_series = {
            "name": "Ventas",
            "categories": ["Resumen", 2, 7, 2 + len(valores) - 1, 7],
            "values": ["Resumen", 2, 8, 2 + len(valores) - 1, 8],
            "fill": {"color": _AZUL},
        }
        if puntos:
            chart_series["points"] = puntos
        chart.add_series(chart_series)
        chart.set_title({"name": "Ventas por día"})
        chart.set_x_axis({"name": "Día", "num_font": {"rotation": -45}})
        chart.set_y_axis({"name": "S/", "num_format": _MONEY})
        chart.set_style(10)
        chart.set_size({"width": 660, "height": 330})
        rs.insert_chart("B8", chart)

    wb.close()
    return {
        "filename": filename,
        "filepath": str(filepath),
        "url": f"/api/asistente/descargar/{filename}/",
        "total_filas": len(filas),
    }
