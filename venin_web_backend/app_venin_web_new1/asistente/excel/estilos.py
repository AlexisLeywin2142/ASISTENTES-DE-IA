_COLORES_EXCEL = {
    "azul": "#1F4E78",
    "verde": "#276749",
    "rojo": "#C53030",
    "naranja": "#F39C12",
    "gris": "#718096",
}


def color_excel(color: str, defecto: str) -> str:
    """Convierte el color conversado en un hex válido para xlsxwriter."""
    valor = str(color or "").strip()
    if not valor:
        return defecto
    return _COLORES_EXCEL.get(
        valor.lower(), valor if valor.startswith("#") else defecto)


def get_formatos(workbook, color: str = "") -> dict:
    """
    Retorna todos los formatos xlsxwriter del reporte Excel.
    Todos los formatos son creados en el workbook recibido.
    """
    acento = color_excel(color, "#1F4E78")
    return {
        "title": workbook.add_format({
            "bold": True, "font_size": 15,
            "font_color": acento, "align": "left", "valign": "vcenter",
        }),
        "meta_label": workbook.add_format({
            "bold": True, "font_size": 9,
            "font_color": "#4A5568", "align": "left",
        }),
        "meta_val": workbook.add_format({
            "font_size": 9, "font_color": "#2D3748", "align": "left",
        }),
        "header": workbook.add_format({
            "bold": True, "font_size": 10, "font_color": "#FFFFFF",
            "bg_color": acento, "align": "center", "valign": "vcenter",
            "border": 1, "border_color": "#D2D6DC",
        }),
        "cell": workbook.add_format({
            "font_size": 9, "font_color": "#1A202C",
            "align": "left", "valign": "vcenter",
            "text_wrap": True, "border": 1, "border_color": "#E2E8F0",
        }),
        "cell_alt": workbook.add_format({
            "font_size": 9, "font_color": "#1A202C",
            "bg_color": "#F7FAFC", "align": "left", "valign": "vcenter",
            "text_wrap": True, "border": 1, "border_color": "#E2E8F0",
        }),
        "cell_num": workbook.add_format({
            "font_size": 9, "font_color": "#1A202C",
            "align": "right", "valign": "vcenter",
            "num_format": "#,##0.00", "border": 1, "border_color": "#E2E8F0",
        }),
        "cell_num_alt": workbook.add_format({
            "font_size": 9, "font_color": "#1A202C",
            "bg_color": "#F7FAFC", "align": "right", "valign": "vcenter",
            "num_format": "#,##0.00", "border": 1, "border_color": "#E2E8F0",
        }),
        "warning": workbook.add_format({
            "italic": True, "font_size": 9, "font_color": "#975A16",
            "bg_color": "#FEFCBF", "border": 1, "border_color": "#D69E2E",
            "align": "left",
        }),
        "total_bg": workbook.add_format({
            "bold": True, "font_size": 9, "font_color": "#1A202C",
            "bg_color": "#E2E8F0", "border": 1, "border_color": "#CBD5E0",
            "align": "left", "valign": "vcenter",
        }),
        "total_num": workbook.add_format({
            "bold": True, "font_size": 9, "font_color": acento,
            "bg_color": "#E2E8F0", "border": 1, "border_color": "#CBD5E0",
            "align": "right", "valign": "vcenter", "num_format": "#,##0.00",
        }),
    }
