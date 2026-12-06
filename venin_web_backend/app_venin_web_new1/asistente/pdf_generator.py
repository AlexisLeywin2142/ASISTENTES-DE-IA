import logging

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from .comun.archivos import get_exports_dir, limpiar_archivos_antiguos, RETENCION_HORAS
from .comun.formatos import _MONEY_KEYS
from .comun.deteccion import detectar_tipo_reporte
from .comun.calculos import calcular_totales_y_kpis, ordenar_kpis
from .pdf.estilos import get_estilos
from .pdf.bloques import dibujar_hallazgos, dibujar_kpis
from .pdf.graficos import elegir_grafico, titulo_grafico, dibujar_grafico, dibujar_comparacion
from .reportes_pdf import base as _base

logger = logging.getLogger(__name__)

# El pie con "Pág. N" ahora vive en reportes_pdf.base._LienzoNumerado.
_LienzoNumerado = _base._LienzoNumerado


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
    Cabecera, tabla y pie usan el diseño común de reportes_pdf/base.py.
    Retorna un diccionario con el nombre del archivo y la URL de descarga.
    """
    limpiar_archivos_antiguos(horas=RETENCION_HORAS)

    # El diseño común es A4 vertical; se conserva la Orientación horizontal
    # cuando hay muchas columnas para no perder legibilidad (funcionalidad previa).
    pagesize = landscape(A4) if len(columnas) >= 6 else A4
    ancho = pagesize[0] - 3 * cm

    estilos = get_estilos(getSampleStyleSheet())

    # ── Cabecera común (logo S, empresa, sucursal, periodo, generado, línea) ──
    titulo = explicacion or "Reporte de Consulta Inteligente"
    _aviso = "Se muestran los datos de tu sucursal. "
    if "Solo tienes acceso" in titulo and _aviso in titulo:
        titulo = titulo.split(_aviso, 1)[1].strip() or titulo
    # El "Periodo" se toma del propio texto cuando viene en la explicación.
    from .cerebros.periodos import _detectar_periodo_simple
    _per = _detectar_periodo_simple(pregunta or "")
    periodo = str(_per[2]) if _per else ""
    story = _base.cabecera(sucursal, periodo, None, "Consulta", titulo,
                           pregunta, ancho)

    if incluir_resumen:
        dibujar_hallazgos(story, resumen_ejecutivo, ancho, estilos,
                          getSampleStyleSheet())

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
                dibujar_kpis(story, kpis, ancho, estilos)

            if incluir_grafico and filas:
                _col_l_r = [c.lower() for c in columnas]
                if comparacion and isinstance(comparacion, dict) and (comparacion.get("labels") or []):
                    drawing = dibujar_comparacion(comparacion, ancho)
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
                    drawing = dibujar_grafico(tipo, columnas, filas, ancho)
                    chart_title = titulo_grafico(tipo)
                if drawing:
                    story.append(Spacer(1, 0.4 * cm))
                    story.append(Paragraph(f"Gráfico: {chart_title}", estilos["chart_title"]))
                    story.append(drawing)
                    story.append(Spacer(1, 0.3 * cm))

            if incluir_tabla:
                # Tabla con el diseño común: azul/blanca, cebra y fila TOTAL.
                _enc = encabezados or {}
                columnas_mostrar = [_enc.get(c) or c.replace("_", " ").title()
                                    for c in columnas]
                filas_str = [
                    [str(v) if v is not None else "" for v in fila]
                    for fila in filas
                ]
                total_fila = None
                if incluir_totales and totales_pdf and len(filas) > 1:
                    total_fila = ["TOTAL"] + [
                        str(totales_pdf.get(c, "")) for c in columnas[1:]
                    ]
                story += _base.tabla(columnas_mostrar, filas_str, ancho,
                                     total_fila)

        if max_rows_alcanzado:
            story.append(Spacer(1, 0.3 * cm))
            story.append(Paragraph(
                f"Nota: Este reporte fue acotado a {len(filas)} registros por política de rendimiento.",
                estilos["warning"],
            ))

    from .reportes_pdf import base as _b
    from datetime import datetime
    import uuid
    filename = f"reporte_asistente_{uuid.uuid4().hex[:8]}_{datetime.now():%Y%m%d_%H%M%S}.pdf"
    filepath = _b.get_exports_dir() / filename
    doc = SimpleDocTemplate(
        str(filepath), pagesize=pagesize,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
        topMargin=1.2 * cm, bottomMargin=1.4 * cm,
    )
    story += _b.pie()
    doc.build(story, canvasmaker=_LienzoNumerado)

    return {
        "filename": filename,
        "filepath": str(filepath),
        "url": f"/api/asistente/descargar_pdf/{filename}/",
        "total_filas": len(filas),
    }
