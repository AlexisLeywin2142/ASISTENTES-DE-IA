from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT


def get_estilos(styles) -> dict:
    """
    Retorna un diccionario con todos los ParagraphStyles del reporte PDF.
    Requiere el objeto 'styles' de getSampleStyleSheet() como base.
    """
    return {
        "warning": ParagraphStyle(
            "Warning", parent=styles["Normal"],
            fontSize=8, textColor=colors.HexColor("#975A16"),
        ),
        "empresa_nombre": ParagraphStyle(
            "EmpresaNombre", parent=styles["Normal"],
            fontSize=12, fontName="Helvetica-Bold",
            textColor=colors.HexColor("#1A202C"),
        ),
        "empresa_sub": ParagraphStyle(
            "EmpresaSub", parent=styles["Normal"],
            fontSize=7, textColor=colors.HexColor("#718096"),
        ),
        "doc_ref": ParagraphStyle(
            "DocRef", parent=styles["Normal"],
            fontSize=8, textColor=colors.HexColor("#4A5568"),
            alignment=TA_RIGHT,
        ),
        "reporte_titulo": ParagraphStyle(
            "ReporteTitulo", parent=styles["Normal"],
            fontSize=16, fontName="Helvetica-Bold",
            textColor=colors.black, spaceAfter=3, leading=20,
        ),
        "reporte_titulo_largo": ParagraphStyle(
            "ReporteTituloLargo", parent=styles["Normal"],
            fontSize=13, fontName="Helvetica-Bold",
            textColor=colors.black, spaceAfter=3, leading=17,
        ),
        "meta_gris": ParagraphStyle(
            "MetaGris", parent=styles["Normal"],
            fontSize=7, textColor=colors.HexColor("#718096"), spaceAfter=2,
        ),
        "kpi_label": ParagraphStyle(
            "KpiLabel", parent=styles["Normal"],
            fontSize=6, textColor=colors.HexColor("#4A5568"),
            alignment=TA_CENTER,
        ),
        "kpi_value": ParagraphStyle(
            "KpiValue", parent=styles["Normal"],
            fontSize=11, fontName="Helvetica-Bold",
            textColor=colors.HexColor("#1F4E78"),
            alignment=TA_CENTER,
        ),
        "hallazgos": ParagraphStyle(
            "Hallazgos", parent=styles["Normal"],
            fontSize=8, textColor=colors.HexColor("#374151"),
            leading=11,
        ),
        "chart_title": ParagraphStyle(
            "ChartTitle", parent=styles["Normal"],
            fontSize=9, fontName="Helvetica-Bold",
            textColor=colors.HexColor("#1B365D"),
            spaceAfter=4,
        ),
        "cell_wrap": ParagraphStyle(
            "CellWrap", parent=styles["Normal"],
            fontSize=7, leading=9,
        ),
        "header_cell": ParagraphStyle(
            "HeaderCell", parent=styles["Normal"],
            fontSize=7, fontName="Helvetica-Bold",
            textColor=colors.white, alignment=TA_CENTER, leading=9,
        ),
    }
