"""Diseño común de los PDF del Asistente Conversacional Serpico.

Un solo lugar para la cabecera, tarjetas, tablas, gráficos, conclusión y pie.
Los tipos concretos (resumen, alertas, …) solo entregan los datos reales ya
calculados: este módulo no consulta la base ni inventa cifras.

Se usa reportlab (ya instalado en el proyecto), igual que el generador actual.
"""
import html as _html
import uuid
from datetime import date, datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.pdfgen import canvas as _pdfgen_canvas
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from ..comun.archivos import (get_exports_dir, get_empresa_datos,
                              limpiar_archivos_antiguos, RETENCION_HORAS)

AZUL     = colors.HexColor("#1f3b57")
NARANJA  = colors.HexColor("#f39c12")
VERDE    = colors.HexColor("#276749")
ROJO     = colors.HexColor("#c53030")
GRIS     = colors.HexColor("#718096")
CEBRA    = colors.HexColor("#f5f8fb")
CREMA    = colors.HexColor("#fff4e2")
CONCLUSION_BG = colors.HexColor("#fff7ea")
BORDE    = colors.HexColor("#d9e2ec")

_PIE_TEXTO = ("Generado automáticamente por el Asistente Conversacional "
              "— Serpico S.R.L.")


class _LienzoNumerado(_pdfgen_canvas.Canvas):
    """Pie común en cada página: texto fijo + 'Pág. N'."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._estados = []

    def showPage(self):
        self._estados.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        for estado in self._estados:
            self.__dict__.update(estado)
            self._pie()
            super().showPage()
        super().save()

    def _pie(self):
        ancho, _ = self._pagesize
        self.setFont("Helvetica", 7)
        self.setFillColor(GRIS)
        self.drawString(1.5 * cm, 0.8 * cm, _PIE_TEXTO)
        self.drawRightString(ancho - 1.5 * cm, 0.8 * cm,
                             f"Pág. {self._pageNumber}")


def _estilos():
    base = getSampleStyleSheet()
    return {
        "empresa": ParagraphStyle(
            "SpEmpresa", parent=base["Normal"], fontSize=11, leading=13,
            fontName="Helvetica-Bold", textColor=AZUL),
        "subtitulo": ParagraphStyle(
            "SpSubtitulo", parent=base["Normal"], fontSize=7.5, leading=9,
            textColor=GRIS),
        "meta": ParagraphStyle(
            "SpMeta", parent=base["Normal"], fontSize=7.5, leading=10,
            alignment=TA_RIGHT, textColor=colors.HexColor("#374151")),
        "etiqueta": ParagraphStyle(
            "SpEtiqueta", parent=base["Normal"], fontSize=7.5, leading=9,
            fontName="Helvetica-Bold", textColor=colors.white),
        "titulo": ParagraphStyle(
            "SpTitulo", parent=base["Normal"], fontSize=16, leading=20,
            fontName="Helvetica-Bold", textColor=AZUL, spaceBefore=4),
        "pregunta": ParagraphStyle(
            "SpPregunta", parent=base["Normal"], fontSize=8, leading=11,
            textColor=GRIS),
        "tarjeta_label": ParagraphStyle(
            "SpTarjetaLabel", parent=base["Normal"], fontSize=6.5, leading=8,
            fontName="Helvetica-Bold", textColor=GRIS),
        "tarjeta_valor": ParagraphStyle(
            "SpTarjetaValor", parent=base["Normal"], fontSize=11.5, leading=14,
            fontName="Helvetica-Bold", textColor=AZUL),
        "tarjeta_principal": ParagraphStyle(
            "SpTarjetaPrincipal", parent=base["Normal"], fontSize=13, leading=16,
            fontName="Helvetica-Bold", textColor=NARANJA),
        "tarjeta_detalle": ParagraphStyle(
            "SpTarjetaDetalle", parent=base["Normal"], fontSize=6.5, leading=8,
            textColor=GRIS),
        "seccion": ParagraphStyle(
            "SpSeccion", parent=base["Normal"], fontSize=10, leading=12,
            fontName="Helvetica-Bold", textColor=AZUL),
        "celda": ParagraphStyle(
            "SpCelda", parent=base["Normal"], fontSize=7.5, leading=9.5),
        "cabecera_tabla": ParagraphStyle(
            "SpCabeceraTabla", parent=base["Normal"], fontSize=7.5, leading=9,
            fontName="Helvetica-Bold", textColor=colors.white),
        "conclusion": ParagraphStyle(
            "SpConclusion", parent=base["Normal"], fontSize=8.5, leading=12,
            textColor=colors.HexColor("#374151")),
        "chart_title": ParagraphStyle(
            "SpChartTitle", parent=base["Normal"], fontSize=9, leading=11,
            fontName="Helvetica-Bold", textColor=AZUL),
    }


def _esc(texto) -> str:
    """Escape para markup de Paragraph conservando saltos de línea."""
    return _html.escape(str(texto or "")).replace("\n", "<br/>")


def cabecera(sucursal: str = "", periodo: str = "",
             generado: date | None = None, nombre_tipo: str = "",
             titulo: str = "", pregunta: str = "", ancho: float = 0):
    """Bloque superior: logo S, empresa, datos de contexto, línea naranja y título.

    Devuelve una lista de flowables, lista para extender el ``story``.
    """
    estilos = _estilos()
    generado = generado or date.today()
    if isinstance(generado, datetime):
        generado = generado.date()
    emp = get_empresa_datos()
    suc = str(sucursal or "General")
    if suc.lower().startswith("sucursal "):
        suc = suc[9:].strip()

    logo = Table([["S"]], colWidths=[1.05 * cm], rowHeights=[1.05 * cm])
    logo.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), AZUL),
        ("TEXTCOLOR", (0, 0), (-1, -1), NARANJA),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 18),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    datos = Table([
        [Paragraph(_esc(emp["nombre"]), estilos["empresa"])],
        [Paragraph("Asistente Conversacional", estilos["subtitulo"])],
    ], colWidths=[ancho - 1.35 * cm] if ancho else None)
    datos.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    contexto = Paragraph(
        f"Sucursal: {_esc(suc)}<br/>Periodo: {_esc(periodo or '—')}<br/>"
        f"Generado: {generado.strftime('%d/%m/%Y')}",
        estilos["meta"],
    )
    fila = Table([[logo, datos, contexto]],
                 colWidths=[1.2 * cm, (ancho - 1.2 * cm) * 0.55,
                            (ancho - 1.2 * cm) * 0.45] if ancho else None)
    fila.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))

    story = [fila, Spacer(1, 0.25 * cm),
             Table([[""]], colWidths=[ancho] if ancho else None,
                   rowHeights=[2.5],
                   style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), NARANJA),
                                     ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                     ("RIGHTPADDING", (0, 0), (-1, -1), 0)])),
             Spacer(1, 0.3 * cm)]
    if nombre_tipo:
        etiqueta = Table([[Paragraph(_esc(nombre_tipo).upper(), estilos["etiqueta"])]],
                         colWidths=[ancho] if ancho else None)
        etiqueta.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), NARANJA),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story += [etiqueta, Spacer(1, 0.15 * cm)]
    if titulo:
        story.append(Paragraph(_esc(titulo), estilos["titulo"]))
    if pregunta:
        story.append(Paragraph(
            f'Pregunta: <i>"{_esc(pregunta)}"</i>', estilos["pregunta"]))
    story.append(Spacer(1, 0.35 * cm))
    return story


def tarjetas(items: list, ancho: float):
    """Fila de 2 a 5 tarjetas: etiqueta / valor / detalle opcional."""
    items = [i for i in (items or []) if i][:5]
    if not items:
        return []
    estilos = _estilos()
    n = len(items)
    w = ancho / n
    fila_labels, fila_valores, fila_detalles = [], [], []
    for it in items:
        principal = bool(it.get("principal"))
        lbl = Paragraph(_esc(it.get("etiqueta", "")).upper(), estilos["tarjeta_label"])
        val_style = estilos["tarjeta_principal"] if principal else estilos["tarjeta_valor"]
        val = Paragraph(_esc(it.get("valor", "")), val_style)
        det = Paragraph(_esc(it.get("detalle", "")), estilos["tarjeta_detalle"])
        fila_labels.append(lbl)
        fila_valores.append(val)
        fila_detalles.append(det)
    tabla = Table([fila_labels, fila_valores, fila_detalles], colWidths=[w] * n,
                  rowHeights=[0.55 * cm, 1.05 * cm, 0.5 * cm])
    cmds = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDE),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]
    for idx, it in enumerate(items):
        if it.get("principal"):
            cmds += [("BACKGROUND", (idx, 0), (idx, 2), AZUL),
                     ("TEXTCOLOR", (idx, 2), (idx, 2), colors.white)]
        elif it.get("tono") == "verde":
            cmds.append(("TEXTCOLOR", (idx, 1), (idx, 1), VERDE))
        elif it.get("tono") == "rojo":
            cmds.append(("TEXTCOLOR", (idx, 1), (idx, 1), ROJO))
    tabla.setStyle(TableStyle(cmds))
    return [tabla, Spacer(1, 0.4 * cm)]


def subtitulo(texto: str):
    """Subtítulo con barrita naranja a la izquierda."""
    estilos = _estilos()
    barra = Table([[""]], colWidths=[3], rowHeights=[0.45 * cm],
                  style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), NARANJA),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                    ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    tabla = Table([[barra, Paragraph(_esc(texto), estilos["seccion"])]],
                  colWidths=[5, None])
    tabla.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (1, 0), (1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return [Spacer(1, 0.15 * cm), tabla, Spacer(1, 0.2 * cm)]


_NUMEROS = ("total", "monto", "importe", "precio", "stock", "minimo",
            "umbral", "cantidad", "igv", "saldo", "venta", "ticket",
            "comprobantes", "facturas", "boletas", "dia", "numero", "faltan")


def tabla(columnas: list, filas: list, ancho: float, total=None):
    """Tabla azul/blanco con cebra y fila TOTAL crema con borde naranja.

    ``total`` es una lista opcional con los valores de la última fila; su
    primera celda se fuerza a 'TOTAL'. Los números se alinean a la derecha.
    """
    columnas = [str(c) for c in (columnas or [])]
    if not columnas:
        return []
    estilos = _estilos()
    datos = [[Paragraph(_esc(c).upper(), estilos["cabecera_tabla"])
              for c in columnas]]
    for fila in (filas or []):
        datos.append([Paragraph(_esc(v), estilos["celda"]) for v in fila])
    if total is not None:
        fila_total = ["TOTAL"] + list(total[1:])
        datos.append([Paragraph(f"<b>{_esc(v)}</b>", estilos["celda"])
                      for v in fila_total])

    pesos = []
    for col in columnas:
        c = col.lower()
        pesos.append(3.0 if any(k in c for k in ("producto", "nombre", "cliente",
                                                  "accion", "descripcion"))
                     else 1.2)
    suma = sum(pesos) or 1
    anchos = [ancho * p / suma for p in pesos]
    t = Table(datos, colWidths=anchos, repeatRows=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), AZUL),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    for i, col in enumerate(columnas):
        if any(k in col.lower() for k in _NUMEROS):
            cmds.append(("ALIGN", (i, 1), (i, -1), "RIGHT"))
    for r in range(1, len(datos)):
        bg = colors.white if r % 2 else CEBRA
        cmds.append(("BACKGROUND", (0, r), (-1, r), bg))
    if total is not None:
        ultima = len(datos) - 1
        cmds += [
            ("BACKGROUND", (0, ultima), (-1, ultima), CREMA),
            ("BOX", (0, ultima), (-1, ultima), 1, NARANJA),
        ]
    t.setStyle(TableStyle(cmds))
    return [t, Spacer(1, 0.3 * cm)]


def _variacion_color(texto: str):
    s = str(texto or "")
    if "▲" in s or s.strip().startswith("+"):
        return VERDE
    if "▼" in s or s.strip().startswith("-"):
        return ROJO
    return None


def conclusion(texto: str, ancho: float):
    """Caja 'Conclusión del asistente' con fondo crema y borde izquierdo."""
    if not texto:
        return []
    estilos = _estilos()
    cuerpo = Paragraph(_esc(texto), estilos["conclusion"])
    caja = Table([[cuerpo]], colWidths=[ancho])
    caja.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CONCLUSION_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 3, NARANJA),
        ("BOX", (0, 0), (-1, -1), 0.4, CREMA),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return [KeepTogether(caja), Spacer(1, 0.25 * cm)]


def _grafico_base(titulo: str, etiquetas: list, valores: list, ancho: float,
                  tipo: str = "barras"):
    """Dibuja barras o línea en azul; el valor máximo resaltado en naranja."""
    estilos = _estilos()
    if not etiquetas or not valores:
        return []
    drawing = Drawing(ancho, 190)
    if tipo == "linea":
        chart = HorizontalLineChart()
        chart.x, chart.y, chart.width, chart.height = 45, 35, ancho - 70, 130
        chart.data = [list(valores)]
        chart.categoryAxis.categoryNames = [str(e) for e in etiquetas]
        chart.lines[0].strokeColor = AZUL
        chart.lines[0].strokeWidth = 2
        chart.valueAxis.valueMin = 0
        punto_max = chart.lines[0]
        _ = punto_max  # el máximo se anota abajo, sin inventar valores
    else:
        chart = VerticalBarChart()
        chart.x, chart.y, chart.width, chart.height = 45, 35, ancho - 70, 130
        chart.data = [list(valores)]
        chart.categoryAxis.categoryNames = [str(e) for e in etiquetas]
        chart.bars[0].fillColor = AZUL
        chart.valueAxis.valueMin = 0
    drawing.add(chart)
    max_val = max(valores)
    max_idx = valores.index(max_val)
    drawing.add(String(45, 12,
                       f"Máximo: {etiquetas[max_idx]} — {max_val:,.2f}".replace(",", "_").replace(".", ",").replace("_", "."),
                       fontName="Helvetica-Bold", fontSize=7, fillColor=NARANJA))
    return [Paragraph(_esc(titulo), estilos["chart_title"]), drawing,
            Spacer(1, 0.3 * cm)]


def grafico_barras(titulo: str, etiquetas: list, valores: list, ancho: float):
    return _grafico_base(titulo, etiquetas, valores, ancho, "barras")


def grafico_linea(titulo: str, etiquetas: list, valores: list, ancho: float):
    return _grafico_base(titulo, etiquetas, valores, ancho, "linea")


def pie():
    """El pie se dibuja en _LienzoNumerado; se deja esta función por API común."""
    return []


def construir(tipo: str, titulo: str, pregunta: str, sucursal: str,
              periodo: str, bloques: list, nombre_archivo: str = "") -> dict:
    """Arma y guarda el PDF. ``bloques`` son flowables ya construidos.

    Devuelve {filename, filepath, url} con la misma forma que el generador
    anterior, para que 'Mis reportes' y los endpoints sigan funcionando igual.
    """
    limpiar_archivos_antiguos(horas=RETENCION_HORAS)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = nombre_archivo or f"reporte_asistente_{uuid.uuid4().hex[:8]}_{timestamp}.pdf"
    if not filename.endswith(".pdf"):
        filename += ".pdf"
    filepath = get_exports_dir() / filename
    doc = SimpleDocTemplate(
        str(filepath), pagesize=A4,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
        topMargin=1.2 * cm, bottomMargin=1.4 * cm,
    )
    ancho = A4[0] - 3 * cm
    story = cabecera(sucursal, periodo, date.today(), tipo, titulo,
                     pregunta, ancho)
    story += list(bloques or [])
    doc.build(story, canvasmaker=_LienzoNumerado)
    return {
        "filename": filename,
        "filepath": str(filepath),
        "url": f"/api/asistente/descargar_pdf/{filename}/",
    }
