import html as _html

from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import Table, TableStyle, Paragraph, Spacer, HRFlowable

from ..comun.formatos import formatear_celda, formatear_encabezado
from ..comun.archivos import get_empresa_datos


def dibujar_cabecera(story, filename, now_str, available_width, styles, estilos):
    _emp = get_empresa_datos()
    header_top = Table(
        [[Paragraph(_emp["nombre"], estilos["empresa_nombre"]),
          Paragraph(
              f"{filename}<br/>"
              f"<font size='6' color='#718096'>Emitido: {now_str}</font>",
              estilos["doc_ref"],
          )],
         [Paragraph(f"RUC {_emp['ruc']} · {_emp['direccion']}",
                    estilos["empresa_sub"]),
          Paragraph("", styles["Normal"])]],
        colWidths=[available_width * 0.6, available_width * 0.4],
    )
    header_top.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
    ]))
    story.append(header_top)
    story.append(Spacer(1, 0.15 * cm))
    story.append(HRFlowable(width="100%", thickness=0.8,
                             color=colors.HexColor("#1A202C"),
                             spaceBefore=2, spaceAfter=5))


def dibujar_metadata(story, explicacion, sucursal, username, now_str, pregunta, estilos):
    # [9] Separar aviso de sucursal del título real
    _SEP = "Se muestran los datos de tu sucursal. "
    titulo_display = explicacion or "Reporte de Consulta Inteligente"
    aviso = ""
    if "Solo tienes acceso" in titulo_display and _SEP in titulo_display:
        idx = titulo_display.index(_SEP) + len(_SEP)
        aviso = titulo_display[:idx].strip()
        titulo_display = titulo_display[idx:].strip() or "Reporte de Consulta Inteligente"

    # [1] Título con leading; fontSize menor si es largo
    _st = estilos["reporte_titulo_largo"] if len(titulo_display) > 90 else estilos["reporte_titulo"]
    story.append(Paragraph(titulo_display, _st))

    if aviso:
        story.append(Paragraph(aviso, estilos["meta_gris"]))

    story.append(Spacer(1, 0.3 * cm))

    # [9] Evitar "Sucursal: Sucursal Yura"
    _suc = (sucursal or "General")
    if _suc.lower().startswith("sucursal "):
        _suc = _suc[9:].strip()

    story.append(Paragraph(
        f"Sucursal: {_suc}  ·  Usuario: {username}  ·  {now_str}",
        estilos["meta_gris"],
    ))
    pregunta_corta = pregunta[:100] + ("…" if len(pregunta) > 100 else "")
    story.append(Paragraph(f'Consulta: <i>"{pregunta_corta}"</i>', estilos["meta_gris"]))
    story.append(Spacer(1, 0.35 * cm))


def _markup_arrows(text: str) -> str:
    """Convierte (+ y (-) en texto coloreado dentro de markup ReportLab."""
    out = _html.escape(text)
    out = out.replace("(+)", '<font color="#276749"><b>(+)</b></font>')
    out = out.replace("(-)", '<font color="#C53030"><b>(-)</b></font>')
    return out


def dibujar_hallazgos(story, resumen_ejecutivo, available_width, estilos, styles):
    if not resumen_ejecutivo:
        return
    hallazgos_table = Table(
        [[Paragraph("", styles["Normal"]),
          Paragraph(f"<b>Hallazgos:</b> {_markup_arrows(resumen_ejecutivo)}", estilos["hallazgos"])]],
        colWidths=[5, available_width - 5],
    )
    hallazgos_table.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (0, 0), colors.HexColor("#F59E0B")),
        ("BACKGROUND",    (1, 0), (1, 0), colors.HexColor("#FFFBEB")),
        ("TOPPADDING",    (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING",    (0, 0), (0, 0),   0),
        ("BOTTOMPADDING", (0, 0), (0, 0),   0),
        ("LEFTPADDING",   (0, 0), (0, 0),   0),
        ("RIGHTPADDING",  (0, 0), (0, 0),   2),
        ("LEFTPADDING",   (1, 0), (1, 0),   8),
        ("RIGHTPADDING",  (1, 0), (1, 0),   8),
    ]))
    story.append(hallazgos_table)
    story.append(Spacer(1, 0.4 * cm))


def dibujar_kpis(story, kpis: list, available_width: float, estilos: dict):
    if not kpis:
        return
    n_k = len(kpis)
    kpi_w = available_width / n_k
    kpi_tbl = Table(
        [[Paragraph(lbl, estilos["kpi_label"]) for lbl, _ in kpis],
         [Paragraph(val, estilos["kpi_value"]) for _, val in kpis]],
        colWidths=[kpi_w] * n_k,
        rowHeights=[14, 22],
    )
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
        ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW",     (0, 0), (-1, 0),  0.5, colors.HexColor("#90CDF4")),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 0.35 * cm))


# --- construir_tabla helpers ---

_COLS_OCULTAS = {"porcentaje_total"}

_PESO_GRANDE = frozenset({
    "cliente", "proveedor", "nombre", "razon", "razonsocial",
    "sucursal", "articulo", "producto", "descripcion",
})
_PESO_MEDIO = frozenset({
    "fecha", "dia", "total", "monto", "importe", "ganancia",
    "comprobante", "venta", "subtotal", "valorvta", "igv",
    "numero_comprobante",
})
_ALIGN_DERECHA = frozenset({
    "total", "monto", "importe", "igv", "ganancia", "subtotal",
    "num_", "cantidad", "facturas", "boletas", "comprobantes",
    "variacion", "diferencia", "pct", "precio", "valorvta", "porcentaje",
})
_LABEL_CONSTANTE = {"sucursal": "Sucursal", "moneda": "Moneda", "estado": "Estado"}


def _peso_col(col_name):
    col_l = col_name.lower()
    if any(k in col_l for k in _PESO_GRANDE):
        return 3.0
    if any(k in col_l for k in _PESO_MEDIO):
        return 1.3
    return 0.8


def construir_tabla(columnas, filas, available_width, estilos, tipo_reporte, totales_pdf,
                    encabezados=None):
    """
    Retorna (tabla, metadatos_extra) donde metadatos_extra es una cadena con
    columnas constantes omitidas (ej. 'Sucursal: Yura · Moneda: PEN').
    """
    # [8a] Ocultar serie/numero si existe numero_comprobante
    _col_lower_all = [c.lower() for c in columnas]
    _extra_ocultas = set()
    if "numero_comprobante" in _col_lower_all:
        _extra_ocultas.update({"serie", "numero"})

    # [8b] Detectar columnas texto con valor constante en todas las filas
    _constantes = {}
    if len(filas) > 1:
        for i, c in enumerate(columnas):
            if c.lower() in _COLS_OCULTAS or c.lower() in _extra_ocultas:
                continue
            vals = {r[i] for r in filas if r[i] != ""}
            if len(vals) == 1 and isinstance(next(iter(vals)), str):
                _constantes[c] = str(next(iter(vals)))
                _extra_ocultas.add(c.lower())

    # Filtrar columnas ocultas
    vis_idx  = [i for i, c in enumerate(columnas)
                if c.lower() not in _COLS_OCULTAS and c.lower() not in _extra_ocultas]
    columnas = [columnas[i] for i in vis_idx]
    filas    = [[f[i] for i in vis_idx] for f in filas]
    if totales_pdf:
        totales_pdf = {k: v for k, v in totales_pdf.items()
                       if k.lower() not in _COLS_OCULTAS and k.lower() not in _extra_ocultas}

    # [2] Encabezados como Paragraph para word wrap
    style_header = estilos["header_cell"]
    style_wrap   = estilos["cell_wrap"]
    _enc = encabezados or {}

    # Línea de metadatos para columnas constantes omitidas
    meta_parts = [
        f"{_enc.get(c) or _LABEL_CONSTANTE.get(c.lower(), c.replace('_', ' ').title())}: {v}"
        for c, v in _constantes.items() if v
    ]
    metadatos_extra = " · ".join(meta_parts)
    header_row = [
        Paragraph((_enc.get(c) or formatear_encabezado(c)).upper(), style_header)
        for c in columnas
    ]

    def _fmt_cell(c_idx, v):
        col_l = columnas[c_idx].lower()
        # [6] NULL en diferencia/variacion → "—"
        if v == "" and ("diferencia" in col_l or "variacion" in col_l or col_l.endswith("pct")):
            return "—"
        formatted = formatear_celda(columnas[c_idx], v)
        # [Fix 1] Colorear (+)/(-) en celdas de delta
        if ("diferencia" in col_l or "variacion" in col_l) and isinstance(formatted, str) and formatted not in ("—", ""):
            return Paragraph(_markup_arrows(formatted), style_wrap)
        if isinstance(formatted, str) and len(formatted) > 15:
            return Paragraph(_html.escape(formatted), style_wrap)
        return formatted

    table_data = [header_row] + [
        [_fmt_cell(c_idx, v) for c_idx, v in enumerate(fila)]
        for fila in filas
    ]

    # [6] Fila de TOTALES — incluye "clientes" para listados de ventas con columna cliente
    if totales_pdf and tipo_reporte in ("financiero", "compras", "clientes") and len(filas) > 1:
        tr = []
        for c_idx, col_name in enumerate(columnas):
            if c_idx == 0:
                tr.append("TOTALES")
            elif col_name in totales_pdf:
                val = totales_pdf[col_name]
                tr.append(formatear_celda(col_name, val))
            else:
                tr.append("")
        table_data.append(tr)

    # [3] Anchos proporcionales
    pesos = [_peso_col(c) for c in columnas]
    _total_peso = sum(pesos) or 1
    col_widths = [available_width * p / _total_peso for p in pesos]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)

    style_cmds = [
        ("BACKGROUND",    (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, 0), 8),
        ("ALIGN",         (0, 0), (-1, 0), "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 1), (-1, -1), 7),
        ("ALIGN",         (0, 1), (-1, -1), "LEFT"),
        ("GRID",          (0, 0), (-1, -1), 0.4, colors.HexColor("#D2D6DC")),
        ("TOPPADDING",    (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]

    # [4] Alineación DERECHA para columnas numéricas/montos
    for c_idx, col_name in enumerate(columnas):
        col_l = col_name.lower()
        if any(k in col_l for k in _ALIGN_DERECHA):
            style_cmds.append(("ALIGN", (c_idx, 1), (c_idx, -1), "RIGHT"))

    for row_idx in range(1, len(table_data)):
        bg = colors.white if row_idx % 2 == 1 else colors.HexColor("#F7FAFC")
        style_cmds.append(("BACKGROUND", (0, row_idx), (-1, row_idx), bg))

    if tipo_reporte == "inventario":
        nivel_idx = next(
            (i for i, c in enumerate(columnas) if "nivel_stock" in c.lower()), None
        )
        if nivel_idx is not None:
            for row_idx, fila in enumerate(filas, start=1):
                val = str(fila[nivel_idx]).upper() if fila[nivel_idx] is not None else ""
                if "CRÍT" in val or "CRITICO" in val:
                    style_cmds += [
                        ("BACKGROUND", (nivel_idx, row_idx), (nivel_idx, row_idx), colors.HexColor("#FED7D7")),
                        ("TEXTCOLOR",  (nivel_idx, row_idx), (nivel_idx, row_idx), colors.HexColor("#C53030")),
                    ]
                elif "ALERTA" in val:
                    style_cmds += [
                        ("BACKGROUND", (nivel_idx, row_idx), (nivel_idx, row_idx), colors.HexColor("#FEFCBF")),
                        ("TEXTCOLOR",  (nivel_idx, row_idx), (nivel_idx, row_idx), colors.HexColor("#92400E")),
                    ]
                elif "SUFICIENTE" in val or val == "OK":
                    style_cmds += [
                        ("BACKGROUND", (nivel_idx, row_idx), (nivel_idx, row_idx), colors.HexColor("#C6F6D5")),
                        ("TEXTCOLOR",  (nivel_idx, row_idx), (nivel_idx, row_idx), colors.HexColor("#276749")),
                    ]

    if totales_pdf and tipo_reporte in ("financiero", "compras", "clientes") and len(filas) > 1:
        t_row = len(table_data) - 1
        style_cmds += [
            ("BACKGROUND", (0, t_row), (-1, t_row), colors.HexColor("#E2E8F0")),
            ("FONTNAME",   (0, t_row), (-1, t_row), "Helvetica-Bold"),
            ("FONTSIZE",   (0, t_row), (-1, t_row), 7),
        ]

    table.setStyle(TableStyle(style_cmds))
    return table, metadatos_extra
