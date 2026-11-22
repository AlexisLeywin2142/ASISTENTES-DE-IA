from reportlab.lib import colors
from reportlab.graphics.shapes import Drawing, Line, String
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.charts.barcharts import VerticalBarChart, HorizontalBarChart
from reportlab.graphics.widgets.markers import makeMarker

from ..comun.formatos import _fmt_label
from ..comun.deteccion import _is_num, _DOC_FIRST_COL, _TIME_KEYS, _resolver_ejes


def elegir_grafico(columnas: list, filas: list, tipo_sugerido: str = "") -> str:
    """
    Devuelve el tipo de gráfico más adecuado para los datos.
    Tipos: barras | barras_h | barras_tiempo | lineas | apiladas | ninguno
    Si tipo_sugerido es válido se usa directamente, salvo que los datos fuercen "ninguno".
    """
    VALIDOS = {"barras", "barras_h", "barras_tiempo", "lineas", "apiladas", "ninguno"}

    # Los tipos del wizard se resuelven como línea con marcadores.
    if tipo_sugerido in ("puntos", "comparacion"):
        tipo_sugerido = "lineas"

    if not filas or len(filas) <= 1 or not columnas:
        return "ninguno"
    primera_col = columnas[0].lower()
    if any(k in primera_col for k in _DOC_FIRST_COL):
        if tipo_sugerido not in (VALIDOS - {"ninguno"}):
            return "ninguno"

    if tipo_sugerido in VALIDOS:
        return tipo_sugerido

    col_l  = [c.lower() for c in columnas]
    sample = filas[0]

    num_idxs = [i for i, (c, v) in enumerate(zip(col_l, sample)) if _is_num(c, v)]
    if not num_idxs:
        return "ninguno"

    _PRODUCT_COLS = ("nombre", "codigo", "articulo", "producto")
    if any(k in c for c in col_l for k in _PRODUCT_COLS):
        return "barras_h"

    has_base = any(k in c for c in col_l for k in ("valorvta", "valor_vta", "baseimp", "neto"))
    has_igv  = any("igv" in c for c in col_l)
    if has_base and has_igv:
        return "apiladas"

    has_time = any(k in c for c in col_l for k in _TIME_KEYS)
    if has_time:
        return "barras_tiempo" if len(filas) <= 12 else "lineas"

    return "barras_h" if len(filas) > 5 else "barras"


def titulo_grafico(tipo: str) -> str:
    return {
        "barras":        "Comparativo por categoría",
        "barras_h":      "Ranking",
        "barras_tiempo": "Evolución por período",
        "lineas":        "Tendencia en el tiempo",
        "apiladas":      "Base imponible e IGV por período",
    }.get(tipo, "Gráfico")


def _barras_v(filas_graf, num_idx, labels, cw):
    data    = [float(r[num_idx]) for r in filas_graf]
    drawing = Drawing(cw + 20, 230)
    bc = VerticalBarChart()
    bc.x, bc.y, bc.width, bc.height = 30, 50, cw, 150
    bc.data = [data]
    bc.valueAxis.valueMin = 0
    bc.valueAxis.labels.fontSize   = 6
    bc.valueAxis.labels.fontName   = "Helvetica"
    bc.valueAxis.labelTextFormat   = lambda v: f"S/ {v:,.0f}" if v > 0 else "0"
    bc.bars[0].fillColor   = colors.HexColor("#1F4E78")
    bc.bars[0].strokeColor = colors.white
    bc.bars[0].strokeWidth = 0.5
    bc.categoryAxis.categoryNames   = labels
    bc.categoryAxis.labels.angle    = 30 if len(labels) > 4 else 0
    bc.categoryAxis.labels.dx       = -8 if len(labels) > 4 else 0
    bc.categoryAxis.labels.fontSize = 6
    bc.categoryAxis.labels.fontName = "Helvetica"
    bc.barLabelFormat = lambda v: f"S/ {v:,.0f}"
    bc.barLabels.nudge    = 7
    bc.barLabels.fontSize = 6
    bc.barLabels.fontName = "Helvetica"
    drawing.add(bc)
    return drawing


def _barras_h(filas_all, num_idx, labels, cw):
    cw = min(cw, 340)
    paired    = [(r, lbl) for r, lbl in zip(filas_all, labels) if r[num_idx] is not None]
    TOP_N     = 10
    top       = paired[:TOP_N]
    otros_n   = len(paired) - TOP_N
    otros_sum = sum(float(x[0][num_idx]) for x in paired[TOP_N:])

    data       = [float(x[0][num_idx]) for x in top]
    labels_out = [x[1][:25] for x in top]
    if otros_n > 0:
        data.insert(0, otros_sum)
        labels_out.insert(0, f"Otros ({otros_n})")

    n       = len(data)
    ch      = n * 20 + 30
    drawing = Drawing(cw + 100, ch + 20)
    bc = HorizontalBarChart()
    bc.x, bc.y, bc.width, bc.height = 90, 10, cw, ch
    bc.data = [data]
    bc.valueAxis.valueMin = 0
    bc.valueAxis.labels.fontSize  = 6
    bc.valueAxis.labels.fontName  = "Helvetica"
    bc.valueAxis.labelTextFormat  = lambda v: f"S/ {v:,.0f}" if v > 0 else "0"
    bc.bars[0].fillColor   = colors.HexColor("#1F4E78")
    bc.bars[0].strokeColor = colors.white
    bc.bars[0].strokeWidth = 0.5
    if otros_n > 0:
        bc.bars[(0, 0)].fillColor = colors.HexColor("#9E9E9E")
    bc.categoryAxis.categoryNames   = labels_out
    bc.categoryAxis.labels.fontSize = 6
    bc.categoryAxis.labels.fontName = "Helvetica"
    bc.categoryAxis.labels.dx = -5
    bc.barLabelFormat = lambda v: f"S/ {v:,.0f}"
    bc.barLabels.nudge    = 5
    bc.barLabels.fontSize = 6
    bc.barLabels.fontName = "Helvetica"
    drawing.add(bc)
    return drawing


def _lineas(filas_graf, num_idx, labels, cw):
    data  = [float(r[num_idx]) for r in filas_graf]
    n_pts = len(data)
    drawing = Drawing(cw + 20, 230)
    lc = HorizontalLineChart()
    lc.x, lc.y, lc.width, lc.height = 30, 50, cw, 150
    lc.data = [data]
    lc.valueAxis.valueMin = 0
    lc.valueAxis.labels.fontSize  = 6
    lc.valueAxis.labels.fontName  = "Helvetica"
    lc.valueAxis.labelTextFormat  = lambda v: f"S/ {v:,.0f}" if v > 0 else "0"
    lc.lines[0].strokeColor = colors.HexColor("#1F4E78")
    lc.lines[0].strokeWidth = 2
    marker = makeMarker("FilledCircle")
    marker.size = 4
    marker.fillColor = colors.HexColor("#1F4E78")
    lc.lines[0].symbol = marker
    lc.categoryAxis.categoryNames   = labels
    lc.categoryAxis.labels.angle    = 30 if n_pts > 12 else 0
    lc.categoryAxis.labels.dx       = -8 if n_pts > 12 else 0
    lc.categoryAxis.labels.fontSize = 6
    lc.categoryAxis.labels.fontName = "Helvetica"
    drawing.add(lc)
    avg   = sum(data) / len(data)
    max_v = max(data) or 1
    y_avg = lc.y + (avg / max_v) * lc.height
    avg_ln = Line(lc.x, y_avg, lc.x + lc.width, y_avg)
    avg_ln.strokeColor     = colors.HexColor("#9E9E9E")
    avg_ln.strokeWidth     = 0.8
    avg_ln.strokeDashArray = [4, 3]
    drawing.add(avg_ln)
    drawing.add(String(lc.x + 4, y_avg + 2,
                       f"Prom: S/ {avg:,.0f}",
                       fontSize=6, fontName="Helvetica",
                       fillColor=colors.HexColor("#9E9E9E")))
    return drawing


def _apiladas(col_l, filas_graf, cw):
    base_idx = next((i for i, c in enumerate(col_l)
                     if any(k in c for k in ("valorvta", "valor_vta", "baseimp", "base_imp",
                                             "imponible", "neto", "ganancia"))), None)
    igv_idx  = next((i for i, c in enumerate(col_l) if "igv" in c), None)
    lbl_idx  = next((i for i, c in enumerate(col_l)
                     if any(k in c for k in _TIME_KEYS)), None)
    if base_idx is None or igv_idx is None:
        return None
    base_v = [float(r[base_idx]) for r in filas_graf if r[base_idx] is not None]
    igv_v  = [float(r[igv_idx])  for r in filas_graf if r[igv_idx]  is not None]
    if not base_v or len(base_v) != len(igv_v):
        return None
    labels = ([str(r[lbl_idx])[:10] for r in filas_graf[:len(base_v)]]
              if lbl_idx is not None else [str(i) for i in range(len(base_v))])
    drawing = Drawing(cw + 20, 230)
    bc = VerticalBarChart()
    bc.x, bc.y, bc.width, bc.height = 30, 50, cw, 150
    bc.data = [base_v, igv_v]
    bc.valueAxis.valueMin = 0
    bc.valueAxis.labels.fontSize  = 6
    bc.valueAxis.labels.fontName  = "Helvetica"
    bc.valueAxis.labelTextFormat  = lambda v: f"S/ {v:,.0f}" if v > 0 else "0"
    bc.bars[0].fillColor   = colors.HexColor("#1F4E78")
    bc.bars[0].strokeColor = colors.white
    bc.bars[1].fillColor   = colors.HexColor("#4A90D9")
    bc.bars[1].strokeColor = colors.white
    bc.categoryAxis.categoryNames   = labels
    bc.categoryAxis.labels.angle    = 30 if len(labels) > 6 else 0
    bc.categoryAxis.labels.dx       = -8 if len(labels) > 6 else 0
    bc.categoryAxis.labels.fontSize = 6
    bc.categoryAxis.labels.fontName = "Helvetica"
    drawing.add(bc)
    return drawing


def dibujar_grafico(tipo: str, columnas: list, filas: list, available_width: float):
    """
    Construye un Drawing de ReportLab con el gráfico indicado.
    Retorna None si el tipo es 'ninguno' o los datos no son graficables.
    """
    if tipo == "ninguno" or not filas:
        return None

    col_l = [c.lower() for c in columnas]
    num_idx, labels, filas_graf = _resolver_ejes(col_l, filas)
    if num_idx is None:
        return None

    filas_ok  = [r   for r, lbl in zip(filas_graf, labels) if r[num_idx] is not None]
    labels_ok = [lbl for r, lbl in zip(filas_graf, labels) if r[num_idx] is not None]
    if not filas_ok:
        return None

    cw = min(available_width - 20, 460)

    if tipo in ("barras_tiempo", "lineas"):
        filas_ok  = list(reversed(filas_ok))
        labels_ok = list(reversed(labels_ok))

    if tipo == "barras_tiempo" and len(filas_ok) > 12:
        tipo = "lineas"

    if tipo in ("barras", "barras_tiempo"):
        return _barras_v(filas_ok[:20], num_idx, labels_ok[:20], cw)
    if tipo == "barras_h":
        return _barras_h(filas_ok, num_idx, labels_ok, cw)
    if tipo == "lineas":
        return _lineas(filas_ok[:31], num_idx, labels_ok[:31], cw)
    if tipo == "apiladas":
        drawing = _apiladas(col_l, filas_ok[:20], cw)
        if drawing is not None:
            return drawing
        return _barras_v(filas_ok[:20], num_idx, labels_ok[:20], cw)
    return None


def dibujar_comparacion(comp: dict, available_width: float):
    """Dos series (actual / anterior) en un gráfico de líneas de ReportLab."""
    if not comp or not isinstance(comp, dict):
        return None

    def _f(v):
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0

    labels    = [str(x) for x in (comp.get("labels") or [])]
    actual    = [_f(x) for x in (comp.get("actual") or [])]
    anterior  = [_f(x) for x in (comp.get("anterior") or [])]
    n = min(len(labels), len(actual), len(anterior))
    if n < 2:
        return None
    labels   = labels[:31]
    actual   = actual[:31]
    anterior = anterior[:31]

    cw = min(available_width - 20, 460)
    drawing = Drawing(cw + 20, 230)
    lc = HorizontalLineChart()
    lc.x, lc.y, lc.width, lc.height = 30, 50, cw, 150
    lc.data = [actual, anterior]
    lc.valueAxis.valueMin = 0
    lc.valueAxis.labels.fontSize  = 6
    lc.valueAxis.labels.fontName  = "Helvetica"
    lc.valueAxis.labelTextFormat  = lambda v: f"S/ {v:,.0f}" if v > 0 else "0"

    for idx, color in enumerate(("#E07B00", "#8A94A6")):
        lc.lines[idx].strokeColor = colors.HexColor(color)
        lc.lines[idx].strokeWidth = 2
        marker = makeMarker("FilledCircle")
        marker.size = 4
        marker.fillColor = colors.HexColor(color)
        lc.lines[idx].symbol = marker

    lc.categoryAxis.categoryNames   = labels
    lc.categoryAxis.labels.angle    = 30 if n > 12 else 0
    lc.categoryAxis.labels.dx       = -8 if n > 12 else 0
    lc.categoryAxis.labels.fontSize = 6
    lc.categoryAxis.labels.fontName = "Helvetica"
    drawing.add(lc)

    label_a = str(comp.get("label_a") or "Periodo actual")[:40]
    label_b = str(comp.get("label_b") or "Periodo anterior")[:40]
    drawing.add(String(lc.x, 218, label_a, fontSize=7, fontName="Helvetica",
                       fillColor=colors.HexColor("#E07B00")))
    drawing.add(String(lc.x + min(cw / 2, 200), 218, label_b, fontSize=7, fontName="Helvetica",
                       fillColor=colors.HexColor("#8A94A6")))
    return drawing
