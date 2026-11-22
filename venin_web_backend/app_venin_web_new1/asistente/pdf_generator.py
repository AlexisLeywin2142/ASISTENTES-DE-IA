import uuid
import logging
from datetime import datetime

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.pdfgen import canvas as _pdfgen_canvas

from .comun.archivos import get_exports_dir, limpiar_archivos_antiguos, RETENCION_HORAS
from .comun.formatos import _MONEY_KEYS
from .comun.deteccion import detectar_tipo_reporte
from .comun.calculos import calcular_totales_y_kpis, ordenar_kpis
from .pdf.estilos import get_estilos
from .pdf.bloques import (dibujar_cabecera, dibujar_metadata,
                           dibujar_hallazgos, dibujar_kpis, construir_tabla)
from .pdf.graficos import elegir_grafico, titulo_grafico, dibujar_grafico, dibujar_comparacion

logger = logging.getLogger(__name__)


class _NumberedCanvas(_pdfgen_canvas.Canvas):
    """Canvas con pie de página 'Página X de Y'."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        n = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(n)
            super().showPage()
        super().save()

    def _draw_footer(self, total):
        w, _ = self._pagesize
        self.setFont("Helvetica", 6)
        self.setFillColorRGB(0.47, 0.55, 0.60)
        self.drawString(1.5 * cm, 0.7 * cm, "Generado por el Asistente de Serpico")
        self.drawRightString(w - 1.5 * cm, 0.7 * cm,
                             f"Página {self._pageNumber} de {total}")


def generar_pdf_reporte(pregunta: str, explicacion: str, columnas: list, filas: list,
                        username: str = "", sucursal: str = "",
                        max_rows_alcanzado: bool = False,
                        incluir_grafico: bool = False,
                        resumen_ejecutivo: str = "",
                        tipo_grafico: str = "",
                        comparacion: dict = None,
                        incluir_tabla: bool = True,
                        incluir_resumen: bool = True,
                        incluir_kpis: bool = True,
                        incluir_totales: bool = True,
                        encabezados: dict = None) -> dict:
    """
    Genera un archivo PDF profesional (.pdf) con los resultados de la consulta del Asistente.
    Retorna un diccionario con el nombre del archivo y la URL de descarga.
    """
    limpiar_archivos_antiguos(horas=RETENCION_HORAS)

    exports_dir = get_exports_dir()
    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    random_id = uuid.uuid4().hex[:8]
    filename = f"reporte_asistente_{random_id}_{timestamp_str}.pdf"
    filepath = exports_dir / filename

    pagesize = landscape(A4) if len(columnas) >= 6 else A4
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=pagesize,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    available_width = pagesize[0] - 3 * cm

    styles = getSampleStyleSheet()
    estilos = get_estilos(styles)

    story = []
    now_str = datetime.now().strftime('%d/%m/%Y %H:%M')

    dibujar_cabecera(story, filename, now_str, available_width, styles, estilos)
    dibujar_metadata(story, explicacion, sucursal, username, now_str, pregunta, estilos)
    if incluir_resumen:
        dibujar_hallazgos(story, resumen_ejecutivo, available_width, estilos, styles)

    if columnas and filas:
        tipo_reporte = detectar_tipo_reporte(columnas)
        totales_pdf = calcular_totales_y_kpis(columnas, filas)

        _es_conteo_simple = (
            tipo_reporte == "conteo"
            and len(filas) == 1
            and len(columnas) == 1
            and isinstance(filas[0][0], (int, float))
        )

        if _es_conteo_simple:
            valor = filas[0][0]
            valor_fmt = f"{int(valor)}" if valor == int(valor) else f"{valor}"
            story.append(Paragraph(f"El total es: {valor_fmt}", estilos["reporte_titulo"]))
        else:
            if incluir_kpis:
                _enc_pdf = encabezados or {}
                kpis = []
                for k, v in ordenar_kpis(totales_pdf):
                    lbl = (_enc_pdf.get(k) or k.replace("_", " ")).upper()
                    if any(m in k.lower() for m in _MONEY_KEYS):
                        val_str = f"S/ {v:,.2f}"
                    elif v == int(v):
                        val_str = f"{int(v):,}"
                    else:
                        val_str = f"{v:,.2f}"
                    kpis.append((lbl, val_str))
                dibujar_kpis(story, kpis, available_width, estilos)

            if incluir_grafico and filas:
                _col_l_r = [c.lower() for c in columnas]
                if comparacion and isinstance(comparacion, dict) and (comparacion.get("labels") or []):
                    drawing = dibujar_comparacion(comparacion, available_width)
                    chart_title = "Comparación con periodo anterior"
                else:
                    if tipo_reporte == "conteo":
                        tipo = "ninguno"
                    elif tipo_reporte == "inventario":
                        tipo = "barras_h"
                    elif tipo_reporte == "clientes":
                        tipo = ("barras_h"
                                if any(any(k in c for k in _MONEY_KEYS) for c in _col_l_r)
                                else "ninguno")
                    else:
                        tipo = elegir_grafico(columnas, filas, tipo_grafico)
                    drawing = dibujar_grafico(tipo, columnas, filas, available_width)
                    chart_title = titulo_grafico(tipo)
                if drawing:
                    story.append(Spacer(1, 0.4 * cm))
                    story.append(Paragraph(f"Gráfico: {chart_title}", estilos["chart_title"]))
                    story.append(drawing)
                    story.append(Spacer(1, 0.3 * cm))

            if incluir_tabla:
                totales_para_tabla = totales_pdf if incluir_totales else {}
                tabla, meta_constantes = construir_tabla(
                    columnas, filas, available_width, estilos, tipo_reporte, totales_para_tabla,
                    encabezados=encabezados,
                )
                story.append(tabla)
                if meta_constantes:
                    story.append(Spacer(1, 0.15 * cm))
                    story.append(Paragraph(meta_constantes, estilos["meta_gris"]))

        if max_rows_alcanzado:
            story.append(Spacer(1, 0.3 * cm))
            story.append(Paragraph(
                f"Nota: Este reporte fue acotado a {len(filas)} registros por política de rendimiento.",
                estilos["warning"],
            ))

    # [5] Pie de página con número de página
    doc.build(story, canvasmaker=_NumberedCanvas)

    return {
        "filename": filename,
        "filepath": str(filepath),
        "url": f"/api/asistente/descargar_pdf/{filename}/",
        "total_filas": len(filas),
    }
