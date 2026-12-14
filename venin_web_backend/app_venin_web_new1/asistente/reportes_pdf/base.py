"""Diseño común de los PDF del Asistente Conversacional Serpico.

Un solo lugar para la cabecera, tarjetas, tablas, gráficos, conclusión y pie.
Los tipos concretos (resumen, alertas, …) solo entregan los datos reales ya
calculados: este módulo no consulta la base ni inventa cifras.

Se usa reportlab (ya instalado en el proyecto), igual que el generador actual.
"""
import html as _html
import os as _os
import re as _re_hex
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.graphics.charts.barcharts import VerticalBarChart, HorizontalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Drawing, String, Wedge
from reportlab.pdfgen import canvas as _pdfgen_canvas
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from ..comun.archivos import (get_exports_dir, limpiar_archivos_antiguos,
                              RETENCION_HORAS)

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

# Color principal del PDF. Se guarda en un ContextVar para que dos peticiones
# concurrentes no se pinten una a la otra. El cambio por chat solo toca este
# color: el logo y el resto de la paleta semántica (verde/rojo de variaciones)
# no se modifican.
_COLOR_VAR = ContextVar("serpico_pdf_color", default=None)
# Color exclusivo del gráfico (barras/líneas). Si no se pidió, el gráfico usa
# el color principal del documento.
_COLOR_GRAFICO_VAR = ContextVar("serpico_pdf_color_grafico", default=None)
_re_hex = _re_hex.compile(r"^#[0-9a-f]{6}$")
_COLORES = {
    "azul": AZUL,
    "verde": VERDE,
    "rojo": ROJO,
    "naranja": NARANJA,
    "gris": GRIS,
}
_LOGO = Path(__file__).resolve().parent / "assets" / "logo_serpico_pdf.png"


def _principal():
    """Color principal vigente (azul Serpico por defecto)."""
    return _COLOR_VAR.get() or AZUL


def _colores_grafico():
    """Colores pedidos solo para el gráfico, o None si no se pidió."""
    return _COLOR_GRAFICO_VAR.get()


def _principal_grafico():
    """Primer color del gráfico; si no se pidió, el principal del documento."""
    colores = _colores_grafico()
    return (colores[0] if colores else None) or _principal()


def _destacado_grafico():
    """Color de la barra destacada (mejor día).

    Con dos colores pedidos, el segundo es para la barra destacada; con uno
    solo, el destacado se queda como siempre (naranja).
    """
    colores = _colores_grafico()
    if colores and len(colores) > 1:
        return colores[1]
    return NARANJA


def resolver_color(nombre: str):
    """Devuelve (nombre_normalizado, colors.Color); None si no se reconoce."""
    clave = str(nombre or "").strip().lower()
    if clave in _COLORES:
        return clave, _COLORES[clave]
    if _re_hex.match(clave):
        try:
            return clave, colors.HexColor(clave)
        except Exception:
            pass
    return None, None


@contextmanager
def color_tema(nombre: str):
    """Contexto que aplica el color principal pedido y lo restaura al salir."""
    _, color = resolver_color(nombre)
    token = _COLOR_VAR.set(color)
    try:
        yield
    finally:
        _COLOR_VAR.reset(token)


@contextmanager
def color_grafico(nombre: str, nombre_2: str = None):
    """Contexto que aplica color(es) solo al gráfico, sin tocar el documento."""
    colores = []
    for nombre_i in (nombre, nombre_2):
        _, color_i = resolver_color(nombre_i)
        if color_i is not None:
            colores.append(color_i)
    token = _COLOR_GRAFICO_VAR.set(tuple(colores) if colores else None)
    try:
        yield
    finally:
        _COLOR_GRAFICO_VAR.reset(token)


def _logo_flowable():
    """Logotipo optimizado (recortado), sin estirar, con altura de 1.6 cm."""
    if not _LOGO.is_file():
        return None
    try:
        ancho_px, alto_px = ImageReader(str(_LOGO)).getSize()
        alto = 1.6 * cm
        ancho = alto * ancho_px / alto_px
        return Image(str(_LOGO), width=ancho, height=alto)
    except Exception:
        return None

# Helvetica no trae los triángulos ▲/▼; si hay una fuente con esos glifos se
# registra solo para las celdas de variación. Si no, se cae a Helvetica.
_VARIACION_FONT = "Helvetica"
for _ruta_font in (
    r"C:\Windows\Fonts\DejaVuSans.ttf",
    r"C:\Windows\Fonts\ARIALUNI.ttf",
):
    if _os.path.exists(_ruta_font):
        try:
            pdfmetrics.registerFont(TTFont("SerpicoVariacion", _ruta_font))
            _VARIACION_FONT = "SerpicoVariacion"
            break
        except Exception:
            pass


class _LienzoNumerado(_pdfgen_canvas.Canvas):
    """Pie común en cada página: texto fijo + 'Pág. N de M'."""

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
                             f"Pág. {self._pageNumber} de {len(self._estados)}")


def _estilos():
    base = getSampleStyleSheet()
    return {
        "empresa": ParagraphStyle(
            "SpEmpresa", parent=base["Normal"], fontSize=11, leading=13,
            fontName="Helvetica-Bold", textColor=_principal()),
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
            fontName="Helvetica-Bold", textColor=_principal(), spaceBefore=4),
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
        "ranking_nombre": ParagraphStyle(
            "SpRankingNombre", parent=base["Normal"], fontSize=10, leading=12,
            fontName="Helvetica-Bold", textColor=AZUL),
        "ranking_monto": ParagraphStyle(
            "SpRankingMonto", parent=base["Normal"], fontSize=8.5, leading=10,
            fontName="Helvetica-Bold", textColor=AZUL),
        "tarjeta_detalle": ParagraphStyle(
            "SpTarjetaDetalle", parent=base["Normal"], fontSize=6.5, leading=8,
            textColor=GRIS),
        "seccion": ParagraphStyle(
            "SpSeccion", parent=base["Normal"], fontSize=10, leading=12,
            fontName="Helvetica-Bold", textColor=_principal()),
        "celda": ParagraphStyle(
            "SpCelda", parent=base["Normal"], fontSize=7.5, leading=9.5),
        "celda_derecha": ParagraphStyle(
            "SpCeldaDerecha", parent=base["Normal"], fontSize=7.5, leading=9.5,
            alignment=TA_RIGHT),
        "variacion": ParagraphStyle(
            "SpVariacion", parent=base["Normal"], fontSize=7.5, leading=9.5,
            fontName=_VARIACION_FONT),
        "cabecera_tabla": ParagraphStyle(
            "SpCabeceraTabla", parent=base["Normal"], fontSize=7.5, leading=9,
            fontName="Helvetica-Bold", textColor=colors.white),
        "cabecera_derecha": ParagraphStyle(
            "SpCabeceraDerecha", parent=base["Normal"], fontSize=7.5, leading=9,
            fontName="Helvetica-Bold", textColor=colors.white,
            alignment=TA_RIGHT),
        "conclusion": ParagraphStyle(
            "SpConclusion", parent=base["Normal"], fontSize=8.5, leading=12,
            textColor=colors.HexColor("#374151")),
        "chart_title": ParagraphStyle(
            "SpChartTitle", parent=base["Normal"], fontSize=9, leading=11,
            fontName="Helvetica-Bold", textColor=_principal()),
    }


def _esc(texto) -> str:
    """Escape para markup de Paragraph conservando saltos de línea."""
    return _html.escape(str(texto or "")).replace("\n", "<br/>")


def cabecera(sucursal: str = "", periodo: str = "",
             generado: date | None = None, nombre_tipo: str = "",
             titulo: str = "", pregunta: str = "", ancho: float = 0):
    """Bloque superior: logo real, empresa, contexto, píldora y título.

    El logotipo va a la izquierda y «Asistente Conversacional» al lado,
    alineados verticalmente. Devuelve flowables listos para el ``story``.
    """
    estilos = _estilos()
    generado = generado or date.today()
    if isinstance(generado, datetime):
        generado = generado.date()
    suc = str(sucursal or "General")
    if suc.lower().startswith("sucursal "):
        suc = suc[9:].strip()

    logo = _logo_flowable()
    if logo is None:  # fallback mínimo si falta el archivo de imagen
        logo = Table([["S"]], colWidths=[1.05 * cm], rowHeights=[1.05 * cm])
        logo.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), AZUL),
            ("TEXTCOLOR", (0, 0), (-1, -1), NARANJA),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 18),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
    # El logotipo ya incluye "SERPICO S.R.L.": no repetirlo como texto.
    datos = Table([
        [Paragraph("Asistente Conversacional", estilos["empresa"])],
    ], colWidths=[ancho - getattr(logo, "drawWidth", 1.05 * cm)] if ancho else None)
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
    ancho_logo = getattr(logo, "drawWidth", 1.05 * cm)
    ancho_restante = max((ancho or 18 * cm) - ancho_logo, 6 * cm)
    fila = Table([[logo, datos, contexto]],
                 colWidths=[ancho_logo, ancho_restante * 0.55,
                            ancho_restante * 0.45] if ancho else None)
    fila.setStyle(TableStyle([
        ("VALIGN", (0, 0), (1, 0), "MIDDLE"),
        ("VALIGN", (2, 0), (2, 0), "TOP"),
        ("LEFTPADDING", (1, 0), (1, 0), 8),
        ("LEFTPADDING", (0, 0), (0, 0), 0),
        ("LEFTPADDING", (2, 0), (2, 0), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))

    story = [fila, Spacer(1, 0.3 * cm)]
    # Etiqueta del tipo como PÍLDORA pequeña junto al título (no barra ancha).
    ancho_util = ancho or 18 * cm
    if titulo or nombre_tipo:
        celdas, anchos = [], []
        if nombre_tipo:
            texto_tipo = _esc(nombre_tipo).upper()
            ancho_pildora = min(4 * cm, max(2.1 * cm,
                                            0.25 * cm * len(texto_tipo) + 0.9 * cm))
            pildora = Table([[Paragraph(texto_tipo, estilos["etiqueta"])]],
                            colWidths=[ancho_pildora - 0.5 * cm])
            pildora.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), _principal()),
                ("ROUNDEDCORNERS", [5]),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            celdas.append(pildora)
            anchos.append(ancho_pildora)
        if titulo:
            if celdas:
                celdas.append("")
                anchos.append(0.25 * cm)
            celdas.append(Paragraph(_esc(titulo), estilos["titulo"]))
            anchos.append(ancho_util - sum(anchos))
        fila_titulo = Table([celdas], colWidths=anchos)
        fila_titulo.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(fila_titulo)
    if pregunta:
        story.append(Paragraph(
            f'Pregunta: <i>"{_esc(pregunta)}"</i>', estilos["pregunta"]))
    story.append(Spacer(1, 0.35 * cm))
    return story


def _cabe_en_linea(texto: str, size: float, ancho: float) -> bool:
    return pdfmetrics.stringWidth(texto, "Helvetica-Bold", size) <= ancho


def _lineas_nombre(texto: str, size: float, ancho: float) -> list:
    lineas, actual = [], ""
    for palabra in str(texto or "").split():
        candidato = f"{actual} {palabra}".strip()
        if _cabe_en_linea(candidato, size, ancho):
            actual = candidato
            continue
        if actual:
            lineas.append(actual)
            actual = ""
        if _cabe_en_linea(palabra, size, ancho):
            actual = palabra
            continue
        recorte = palabra
        while recorte and not _cabe_en_linea(recorte + "…", size, ancho):
            recorte = recorte[:-1]
        actual = recorte + "…"
    if actual:
        lineas.append(actual)
    return lineas


def _nombre_ranking(nombre, ancho: float) -> tuple:
    """Nombre en azul, hasta 2 líneas; achica la letra y solo recorta si hace falta."""
    texto = str(nombre or "").strip() or "—"
    disponible = max(ancho - 10, 20)
    for size in (11, 10.5, 10, 9.5, 9, 8.5, 8, 7.5, 7, 6.5, 6):
        lineas = _lineas_nombre(texto, size, disponible)
        if len(lineas) <= 2:
            return "<br/>".join(_esc(linea) for linea in lineas), size
    size, lineas = 6, _lineas_nombre(texto, 6, disponible)[:2]
    if len(lineas) == 2:
        segunda = lineas[1]
        while segunda and not _cabe_en_linea(segunda + "…", size, disponible):
            segunda = segunda[:-1]
        lineas[1] = segunda + "…"
    return "<br/>".join(_esc(linea) for linea in lineas), size


def tarjetas(items: list, ancho: float, ranking: bool = False):
    """Tarjetas separadas, con borde redondeado y espacio entre ellas.

    La principal va con el color principal y el valor en naranja. En el ranking
    la tarjeta N.º 1 es blanca con borde izquierdo naranja, el nombre se ajusta
    a dos líneas y el monto va debajo; las tres tarjetas miden lo mismo.
    """
    items = [i for i in (items or []) if i][:5]
    if not items:
        return []
    estilos = _estilos()
    n = len(items)
    separacion = 0.22 * cm
    w = (ancho - separacion * (n - 1)) / n
    celdas, anchos = [], []
    # Misma altura para las tres tarjetas del ranking.
    altos_ranking = [0.38 * cm, 0.86 * cm, 0.45 * cm]

    for idx, it in enumerate(items):
        principal = bool(it.get("principal"))
        lbl_color = colors.white if (principal and not ranking) else GRIS
        lbl_style = ParagraphStyle(
            f"SpCardLabel{idx}", parent=estilos["tarjeta_label"],
            textColor=lbl_color)
        detalle = str(it.get("detalle") or "").strip()

        if ranking:
            nombre_html, size_nombre = _nombre_ranking(it.get("valor"), w)
            nombre_style = ParagraphStyle(
                f"SpRankingNombre{idx}", parent=estilos["ranking_nombre"],
                fontSize=size_nombre, leading=size_nombre * 1.25,
                textColor=AZUL)
            if principal:
                filas = [
                    [Paragraph(_esc(it.get("etiqueta", "")).upper(), lbl_style)],
                    [Paragraph(nombre_html, nombre_style)],
                    [Paragraph(_esc(detalle), estilos["ranking_monto"])],
                ]
            else:
                val_style = ParagraphStyle(
                    f"SpCardValor{idx}", parent=estilos["tarjeta_valor"],
                    textColor=(VERDE if it.get("tono") == "verde" else
                               ROJO if it.get("tono") == "rojo" else AZUL))
                filas = [
                    [Paragraph(_esc(it.get("etiqueta", "")).upper(), lbl_style)],
                    [Paragraph(_esc(it.get("valor", "")), val_style)],
                    [Paragraph(_esc(detalle), estilos["tarjeta_detalle"])],
                ]
            altos = altos_ranking
        else:
            val_style = (estilos["tarjeta_principal"] if principal
                         else estilos["tarjeta_valor"])
            det_style = ParagraphStyle(
                f"SpCardDetalle{idx}", parent=estilos["tarjeta_detalle"],
                textColor=colors.HexColor("#dce6f0") if principal else GRIS)
            filas = [
                [Paragraph(_esc(it.get("etiqueta", "")).upper(), lbl_style)],
                [Paragraph(_esc(it.get("valor", "")), val_style)],
            ]
            alto_valor = 0.72 * cm
            if detalle:
                filas.append([Paragraph(_esc(detalle), det_style)])
            else:
                # Misma altura visual que las tarjetas con subtexto, sin fila vacía.
                alto_valor = 1.14 * cm
            altos = [0.42 * cm, alto_valor] + ([0.42 * cm] if detalle else [])

        tarjeta = Table(filas, colWidths=[w], rowHeights=altos)
        cmds = [
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("BACKGROUND", (0, 0), (-1, -1),
             colors.white if ranking else (_principal() if principal else colors.white)),
            ("BOX", (0, 0), (-1, -1),
             (0.7 if principal else 0.6),
             NARANJA if principal else BORDE),
            ("ROUNDEDCORNERS", [6]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ]
        if ranking and principal:
            cmds.append(("LINEBEFORE", (0, 0), (0, -1), 4, NARANJA))
        # Borde izquierdo de color pedido por el tipo de reporte (p. ej. ventas:
        # naranja para el total, azul para facturas, verde para boletas).
        borde = it.get("borde")
        if borde and not ranking:
            _, color_borde = resolver_color(str(borde))
            if color_borde is not None:
                cmds.append(("LINEBEFORE", (0, 0), (0, -1), 3, color_borde))
        if not ranking and not principal and it.get("tono") == "verde":
            cmds.append(("TEXTCOLOR", (1, 0), (1, 0), VERDE))
        elif not ranking and not principal and it.get("tono") == "rojo":
            cmds.append(("TEXTCOLOR", (1, 0), (1, 0), ROJO))
        tarjeta.setStyle(TableStyle(cmds))
        celdas.append(tarjeta)
        anchos.append(w)
        if idx < n - 1:
            celdas.append("")
            anchos.append(separacion)

    fila = Table([celdas], colWidths=anchos)
    fila.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return [fila, Spacer(1, 0.35 * cm)]


def subtitulo(texto: str, compact: bool = False):
    """Subtítulo con barrita naranja a la izquierda."""
    estilos = _estilos()
    barra = Table([[""]], colWidths=[3], rowHeights=[0.45 * cm],
                  style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), _principal()),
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
    if compact:
        return [Spacer(1, 0.08 * cm), tabla, Spacer(1, 0.1 * cm)]
    return [Spacer(1, 0.15 * cm), tabla, Spacer(1, 0.2 * cm)]


_NUMEROS = ("total", "monto", "importe", "precio", "stock", "minimo",
            "umbral", "cantidad", "igv", "saldo", "venta", "ticket",
            "comprobantes", "facturas", "boletas", "dia", "numero", "faltan")


def tabla(columnas: list, filas: list, ancho: float, total=None,
          variacion_col=False, colores=None, compact: bool = False):
    """Tabla azul/blanco con cebra y fila TOTAL crema con borde naranja.

    ``total`` es una lista opcional con los valores de la última fila; su
    primera celda se fuerza a 'TOTAL'. Los números se alinean a la derecha.
    Con ``variacion_col=True``, las celdas con ▲/▼ se pintan verdes/rojas.
    ``colores`` permite teñir celdas concretas: {(fila_1_basada, columna): Color}.
    ``compact=True`` reduce el espaciado para caber en una sola página.
    """
    columnas = [str(c) for c in (columnas or [])]
    if not columnas:
        return []
    estilos = _estilos()
    derecha = {i for i, col in enumerate(columnas)
               if any(k in col.lower() for k in _NUMEROS)}
    datos = [[Paragraph(
        _esc(c).upper(),
        estilos["cabecera_derecha" if i in derecha else "cabecera_tabla"])
        for i, c in enumerate(columnas)]]
    valores = []

    def _celda_parrafo(valor, negrita=False, color=None, alineada=False):
        estilo = estilos["celda_derecha" if alineada else "celda"]
        if variacion_col and _variacion_color(valor):
            estilo = estilos["variacion"]
        if color is not None:
            # Los Paragraph ignoran el TEXTCOLOR de TableStyle: hay que teñir
            # el estilo del propio párrafo.
            estilo = ParagraphStyle(
                f"SpCeldaColor{id(color)}", parent=estilo, textColor=color)
        texto = f"<b>{_esc(valor)}</b>" if negrita else _esc(valor)
        return Paragraph(texto, estilo)

    colores = dict(colores or {})
    for idx_fila, fila in enumerate(filas or [], start=1):
        fila_txt = [str(v) for v in fila]
        valores.append(fila_txt)
        datos.append([
            _celda_parrafo(v, color=colores.get((idx_fila, idx_col)),
                           alineada=(idx_col in derecha))
            for idx_col, v in enumerate(fila_txt)])
    if total is not None:
        fila_total = ["TOTAL"] + list(total[1:])
        fila_total = [str(v) for v in fila_total]
        valores.append(fila_total)
        datos.append([
            _celda_parrafo(v, negrita=True, alineada=(idx_col in derecha))
            for idx_col, v in enumerate(fila_total)])

    pesos = []
    for col in columnas:
        c = col.lower()
        pesos.append(3.0 if any(k in c for k in ("producto", "nombre", "cliente",
                                                  "accion", "descripcion"))
                     else 1.2)
    suma = sum(pesos) or 1
    anchos = [ancho * p / suma for p in pesos]
    t = Table(datos, colWidths=anchos, repeatRows=1)
    padding = 3 if compact else 4
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), _principal()),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    for i in derecha:
        cmds.append(("ALIGN", (i, 0), (i, -1), "RIGHT"))
    for r in range(1, len(datos)):
        bg = colors.white if r % 2 else CEBRA
        cmds.append(("BACKGROUND", (0, r), (-1, r), bg))
        if variacion_col:
            for c, valor in enumerate(valores[r - 1]):
                color = _variacion_color(valor)
                if color:
                    cmds.append(("TEXTCOLOR", (c, r), (c, r), color))
    for (fila, col), color_celda in (colores or {}).items():
        if 1 <= fila < len(datos) and 0 <= col < len(columnas):
            cmds.append(("TEXTCOLOR", (col, fila), (col, fila), color_celda))
    if total is not None:
        ultima = len(datos) - 1
        cmds += [
            ("BACKGROUND", (0, ultima), (-1, ultima), CREMA),
            ("BOX", (0, ultima), (-1, ultima), 1, _principal()),
        ]
    t.setStyle(TableStyle(cmds))
    return [t, Spacer(1, 0.12 * cm if compact else 0.3 * cm)]


def puntos(items: list, ancho: float):
    """Lista de 'Puntos clave' como viñetas (no como tabla)."""
    visibles = [str(p).strip() for p in (items or []) if str(p).strip()]
    if not visibles:
        return []
    estilo = ParagraphStyle(
        "SpPunto", parent=_estilos()["celda"], fontSize=8.5, leading=12,
        leftIndent=12, firstLineIndent=-12, spaceAfter=4,
        textColor=colors.HexColor("#374151"))
    bloques = [Paragraph(f"• {_esc(p)}", estilo) for p in visibles]
    return bloques + [Spacer(1, 0.2 * cm)]


def _variacion_color(texto: str):
    s = str(texto or "")
    if "▲" in s or s.strip().startswith("+"):
        return VERDE
    if "▼" in s or s.strip().startswith("-"):
        return ROJO
    return None


def conclusion(texto: str, ancho: float, compact: bool = False):
    """Caja 'Conclusión del asistente' con fondo crema y borde izquierdo."""
    if not texto:
        return []
    estilos = _estilos()
    cuerpo = Paragraph(_esc(texto), estilos["conclusion"])
    caja = Table([[cuerpo]], colWidths=[ancho])
    padding = 5 if compact else 7
    caja.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CONCLUSION_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 3, _principal()),
        ("BOX", (0, 0), (-1, -1), 0.4, CREMA),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
    ]))
    return [KeepTogether(caja),
            Spacer(1, 0.1 * cm if compact else 0.25 * cm)]


def _grafico_base(titulo: str, etiquetas: list, valores: list, ancho: float,
                  tipo: str = "barras", valores_encima: bool = False,
                  etiquetas_eje: list = None, compact: bool = False):
    """Dibuja barras o línea; la barra del mejor día va en naranja."""
    estilos = _estilos()
    if not etiquetas or not valores:
        return []
    valores = [float(v or 0) for v in valores]
    max_val = max(valores)
    max_idx = valores.index(max_val)
    n = len(valores)

    # ── Etiquetas de visualización y lógica de rotación ──────────────────────
    # Si etiquetas_eje no viene de fuera, se parte de las etiquetas originales.
    _display = [str(e) for e in (etiquetas_eje or etiquetas)]

    # Detecta etiquetas "dd/mm" o "dd/mm/yyyy" para decidir rotación/acortado.
    import re as _re
    _RE_DM = _re.compile(r'^(\d{1,2})/(\d{1,2})(?:/\d{4})?$')
    _meses_en_etiq: set = set()
    _todas_dd_mm = all(_RE_DM.match(s) for s in _display)
    if _todas_dd_mm:
        for s in _display:
            m = _RE_DM.match(s)
            if m:
                _meses_en_etiq.add(m.group(2))

    mismo_mes = _todas_dd_mm and len(_meses_en_etiq) == 1
    cruza_mes = _todas_dd_mm and len(_meses_en_etiq) > 1

    # Mismo mes → solo "dd" (el mes ya aparece en título/periodo del PDF).
    # Cruza mes → "dd/mm" (quita el año si viene "dd/mm/yyyy").
    if mismo_mes:
        _display = [s.split('/')[0] for s in _display]
    elif cruza_mes:
        _display = ['/'.join(s.split('/')[:2]) for s in _display]

    # Mismo mes ("dd") → siempre horizontal, independiente de n.
    # Cruza meses ("dd/mm") → 90° si >20 barras, 45° si ≤20.
    if mismo_mes:
        angulo = 0
        extra_bottom = 0
        fs_encima = 5 if n > 20 else 6
    elif n > 20:
        angulo = 90
        extra_bottom = 35   # pts adicionales bajo la zona de etiquetas
        fs_encima = 5       # fuente más pequeña sobre las barras
    elif cruza_mes:
        angulo = 45
        extra_bottom = 20
        fs_encima = 6
    else:
        angulo = 0
        extra_bottom = 0
        fs_encima = 6

    eje_y    = (28 if compact else 35) + extra_bottom
    alto_eje = 100 if compact else 130
    alto     = (152 if compact else 190) + extra_bottom

    drawing = Drawing(ancho, alto)
    if tipo == "linea":
        chart = HorizontalLineChart()
        chart.x, chart.y, chart.width, chart.height = 45, eje_y, ancho - 70, alto_eje
        chart.data = [valores]
        chart.categoryAxis.categoryNames = _display
        chart.lines[0].strokeColor = _principal_grafico()
        chart.lines[0].strokeWidth = 2
        chart.valueAxis.valueMin = 0
    else:
        chart = VerticalBarChart()
        chart.x, chart.y, chart.width, chart.height = 45, eje_y, ancho - 70, alto_eje
        chart.data = [valores]
        chart.categoryAxis.categoryNames = _display
        chart.bars[0].fillColor = _principal_grafico()
        chart.valueAxis.valueMin = 0
        # Sin borde negro: reportlab lo pone por defecto y se duplica sobre
        # la barra del día con valor máximo.
        chart.bars.strokeColor = None
        chart.bars.strokeWidth = 0
        # Acceso directo: recorrer chart.bars bloquea el render en reportlab.
        chart.bars[(0, max_idx)].fillColor = _destacado_grafico()

    # Helvetica en ambos ejes (reportlab usa Times-Roman por defecto).
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7

    # Rotación de etiquetas del eje X para periodos largos o cruce de mes.
    if angulo == 90:
        chart.categoryAxis.labels.angle = 90
        chart.categoryAxis.labels.textAnchor = 'end'
        chart.categoryAxis.labels.dy = -5
    elif angulo == 45:
        chart.categoryAxis.labels.angle = 45
        chart.categoryAxis.labels.textAnchor = 'end'
        chart.categoryAxis.labels.dy = -5

    drawing.add(chart)
    if valores_encima and tipo == "barras" and max_val > 0:
        # Etiqueta de cada barra sobre su punta; el día más alto va en naranja.
        # fs_encima es más pequeño cuando hay >20 barras muy juntas.
        paso = chart.width / max(n, 1)
        for idx, valor in enumerate(valores):
            if valor == 0:
                continue
            x = chart.x + idx * paso + paso / 2
            y = chart.y + (valor / max_val) * chart.height + 3
            texto = f"{valor:,.0f}"
            drawing.add(String(
                x, y, texto, textAnchor="middle", fontName="Helvetica-Bold",
                fontSize=fs_encima, fillColor=NARANJA if idx == max_idx else AZUL))

    # "Máximo:" fijo en la franja inferior del drawing, siempre por debajo de
    # cualquier etiqueta rotada (que se extiende hacia abajo desde eje_y).
    max_txt = f"{max_val:,.2f}"
    drawing.add(String(
        45, 8 if compact else 12,
        f"Máximo: {etiquetas[max_idx]} — {max_txt}",
        fontName="Helvetica-Bold", fontSize=7, fillColor=NARANJA))
    return [Paragraph(_esc(titulo), estilos["chart_title"]), drawing,
            Spacer(1, 0.12 * cm if compact else 0.3 * cm)]


def grafico_barras(titulo: str, etiquetas: list, valores: list, ancho: float,
                   valores_encima: bool = False, etiquetas_eje: list = None,
                   compact: bool = False):
    return _grafico_base(titulo, etiquetas, valores, ancho, "barras",
                         valores_encima=valores_encima,
                         etiquetas_eje=etiquetas_eje, compact=compact)


def grafico_linea(titulo: str, etiquetas: list, valores: list, ancho: float):
    return _grafico_base(titulo, etiquetas, valores, ancho, "linea")


def grafico_torta(titulo: str, etiquetas: list, valores: list, ancho: float,
                  etiquetas_eje: list = None, porcentajes: bool = False):
    """Torta/pastel con datos reales; agrupa «Otros» si hay muchas categorías."""
    estilos = _estilos()
    pares = []
    for idx, valor in enumerate(valores or []):
        try:
            numero = float(valor or 0)
        except (TypeError, ValueError):
            numero = 0.0
        if numero <= 0:
            continue
        lista_etiquetas = etiquetas_eje if etiquetas_eje else etiquetas
        texto = str(lista_etiquetas[idx]) if idx < len(lista_etiquetas or []) else str(idx + 1)
        pares.append((texto, numero))
    total = sum(valor for _, valor in pares)
    if not pares or total <= 0:
        return []
    pares.sort(key=lambda item: item[1], reverse=True)
    if len(pares) > 7:
        visibles = list(pares[:6])
        visibles.append(("Otros", sum(valor for _, valor in pares[6:])))
    else:
        visibles = pares

    drawing = Drawing(ancho, 190)
    centro_x, centro_y, radio = 100, 98, 62
    angulo = 90.0
    principal = _principal_grafico()
    paleta = [principal]
    for color in (NARANJA, VERDE, ROJO, GRIS, CREMA, _destacado_grafico()):
        if color not in paleta:
            paleta.append(color)
    for idx, (_, valor) in enumerate(visibles):
        fin = angulo - 360.0 * (valor / total)
        drawing.add(Wedge(
            centro_x, centro_y, radio, fin, angulo,
            fillColor=paleta[idx % len(paleta)],
            strokeColor=colors.white, strokeWidth=1.2))
        angulo = fin

    estilo_leyenda = ParagraphStyle(
        "SpLeyendaTorta", parent=estilos["celda"], fontSize=7.5, leading=9,
        textColor=colors.HexColor("#374151"))
    filas_leyenda = []
    for idx, (etiqueta, valor) in enumerate(visibles):
        cuadro = Table([[""]], colWidths=[8], rowHeights=[8],
                       style=TableStyle([
                           ("BACKGROUND", (0, 0), (-1, -1),
                            paleta[idx % len(paleta)]),
                           ("BOX", (0, 0), (-1, -1), 0.4, BORDE),
                       ]))
        texto_leyenda = f"{_esc(etiqueta)} — S/ {valor:,.2f}"
        if porcentajes and total:
            texto_leyenda += f" ({valor / total * 100:.1f}%)"
        filas_leyenda.append([cuadro, Paragraph(texto_leyenda, estilo_leyenda)])
    leyenda = Table(filas_leyenda, colWidths=[12, ancho - 12])
    leyenda.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    return [Paragraph(_esc(titulo), estilos["chart_title"]), drawing, leyenda,
            Spacer(1, 0.3 * cm)]


def grafico_barras_agrupadas(titulo: str, etiquetas: list, series: list,
                             ancho: float, colores=None):
    """Barras agrupadas A vs B: gris para A y azul para B por defecto.

    ``series`` es una lista de pares (nombre, valores). Se usa en el
    comparativo; el diseño (ejes, fuentes, máximo) viene de este módulo.
    """
    estilos = _estilos()
    if not etiquetas or not series:
        return []
    colores = list(colores or _colores_grafico() or [GRIS, _principal()])
    drawing = Drawing(ancho, 190)
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 45, 35, ancho - 70, 130
    chart.data = [[float(v or 0) for v in vals] for _, vals in series]
    chart.categoryAxis.categoryNames = [str(e) for e in etiquetas]
    chart.valueAxis.valueMin = 0
    for idx in range(len(series)):
        chart.bars[idx].fillColor = colores[idx % len(colores)]
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7
    drawing.add(chart)
    # Leyenda ABAJO del gráfico: un cuadrito de color por serie con su nombre
    # real (p. ej. «Noviembre 2026» / «Octubre 2026»).
    estilo_leyenda = ParagraphStyle(
        "SpLeyenda", parent=estilos["celda"], fontSize=7.5, leading=9,
        textColor=colors.HexColor("#374151"))
    filas_leyenda = []
    for idx, (nombre, _) in enumerate(series):
        color = colores[idx % len(colores)]
        cuadro = Table([[""]], colWidths=[8], rowHeights=[8],
                       style=TableStyle([
                           ("BACKGROUND", (0, 0), (-1, -1), color),
                           ("BOX", (0, 0), (-1, -1), 0.4, BORDE),
                       ]))
        filas_leyenda.append([
            cuadro, Paragraph(_esc(nombre), estilo_leyenda)])
    leyenda = Table(filas_leyenda, colWidths=[12, ancho - 12])
    leyenda.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    return [Paragraph(_esc(titulo), estilos["chart_title"]), drawing, leyenda,
            Spacer(1, 0.3 * cm)]


def grafico_barras_horizontales(titulo: str, etiquetas: list, valores: list,
                                ancho: float):
    """Barras horizontales para ranking: N.º 1 arriba y en naranja."""
    estilos = _estilos()
    if not etiquetas or not valores:
        return []
    # HorizontalBarChart dibuja la primera categoría abajo; se invierte para
    # que el orden del gráfico sea exactamente el de la tabla (N.º 1 arriba).
    pares = list(zip(etiquetas, valores))
    pares.reverse()
    etiquetas = [str(e) for e, _ in pares]
    valores = [float(v or 0) for _, v in pares]
    drawing = Drawing(ancho, 35 + 22 * len(etiquetas))
    chart = HorizontalBarChart()
    chart.x, chart.y = 100, 15
    chart.width, chart.height = ancho - 125, 20 * len(etiquetas)
    chart.data = [valores]
    chart.categoryAxis.categoryNames = etiquetas
    chart.valueAxis.valueMin = 0
    chart.bars[0].fillColor = _principal_grafico()
    chart.bars[(0, len(valores) - 1)].fillColor = _destacado_grafico()
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 6.5
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7
    drawing.add(chart)
    return [Paragraph(_esc(titulo), estilos["chart_title"]), drawing,
            Spacer(1, 0.3 * cm)]


def pie():
    """El pie se dibuja en _LienzoNumerado; se deja esta función por API común."""
    return []


def construir(tipo: str, titulo: str, pregunta: str, sucursal: str,
              periodo: str, bloques: list, nombre_archivo: str = "",
              color: str = None) -> dict:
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
    _, color_hex = resolver_color(color)
    token = _COLOR_VAR.set(color_hex) if color_hex is not None else None
    try:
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
    finally:
        if token is not None:
            _COLOR_VAR.reset(token)
    return {
        "filename": filename,
        "filepath": str(filepath),
        "url": f"/api/asistente/descargar_pdf/{filename}/",
    }
