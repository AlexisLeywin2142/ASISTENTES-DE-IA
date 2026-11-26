def insertar_grafico(workbook, worksheet, columnas, filas, start_row,
                     encabezados=None, tipo_grafico="", comparacion=None):
    """
    Inserta el gráfico al lado derecho de la tabla.

    Las celdas de "Resultados" se escriben como TEXTO (formatear_celda), así que
    un gráfico que apunte a ellas queda vacío. Por eso los valores se vuelcan a
    una hoja oculta "DatosGrafico" con write_number (números reales) y el
    gráfico apunta SIEMPRE a esa hoja.
    """
    if not filas or not columnas:
        return

    KEYWORDS = ("total", "cantidad", "monto", "stock", "saldo")

    def _num(v):
        if v is None or isinstance(v, bool):
            return None
        if isinstance(v, (int, float)):
            return float(v)
        try:
            return float(str(v).replace(",", ""))
        except (TypeError, ValueError):
            return None

    # Serie de comparación (si viene completa). Se detecta ANTES de buscar una
    # columna numérica: la tabla de variación guarda importes como texto
    # ("S/ 1,234.56", "▲ ...") y no tiene una columna numérica detectable.
    comp = None
    if isinstance(comparacion, dict):
        c_labels = [str(x) for x in (comparacion.get("labels") or [])]
        c_actual = [(_num(x) or 0.0) for x in (comparacion.get("actual") or [])]
        c_ant    = [(_num(x) or 0.0) for x in (comparacion.get("anterior") or [])]
        n = min(len(c_labels), len(c_actual), len(c_ant))
        if n >= 2:
            comp = {
                "labels":    c_labels[:30],
                "actual":    c_actual[:30],
                "anterior":  c_ant[:30],
                "label_a":   str(comparacion.get("label_a") or "Periodo actual")[:40],
                "label_b":   str(comparacion.get("label_b") or "Periodo anterior")[:40],
            }

    # Elegir columna numérica (la proyectada que recibe esta función).
    num_col_idx = None
    if not comp:
        for c_idx, col_name in enumerate(columnas):
            if any(k in str(col_name).lower() for k in KEYWORDS):
                if c_idx < len(filas[0]) and _num(filas[0][c_idx]) is not None:
                    num_col_idx = c_idx
                    break
        if num_col_idx is None:
            best_max = None
            for c_idx in range(len(columnas)):
                vals = [_num(fila[c_idx]) for fila in filas if c_idx < len(fila)]
                vals = [v for v in vals if v is not None]
                if not vals:
                    continue
                cmax = max(vals)
                if best_max is None or cmax > best_max:
                    best_max = cmax
                    num_col_idx = c_idx
        if num_col_idx is None:
            return

    # Primera columna de texto como etiquetas; si no hay, se numeran.
    label_col_idx = None
    if num_col_idx is not None:
        for c_idx in range(len(columnas)):
            if c_idx == num_col_idx:
                continue
            muestra = [fila[c_idx] for fila in filas[:10] if c_idx < len(fila)]
            if muestra and all(_num(v) is None for v in muestra):
                label_col_idx = c_idx
                break

    _enc = encabezados or {}
    _display = (
        (_enc.get(columnas[num_col_idx]) or str(columnas[num_col_idx]).replace("_", " ").title())
        if num_col_idx is not None else "Comparación"
    )
    tg = str(tipo_grafico or "").strip().lower()
    if tg == "ninguno":
        return

    data_sheet = workbook.add_worksheet("DatosGrafico")
    data_sheet.hide()

    if comp:
        for i, lbl in enumerate(comp["labels"]):
            data_sheet.write_string(i, 0, lbl)
            data_sheet.write_number(i, 1, comp["actual"][i])
            data_sheet.write_number(i, 2, comp["anterior"][i])
        data_end = len(comp["labels"]) - 1
        chart_type = "line"
    else:
        chart_rows = min(len(filas), 30)
        if chart_rows < 1:
            return
        for i in range(chart_rows):
            fila = filas[i]
            if label_col_idx is not None and label_col_idx < len(fila):
                lbl = fila[label_col_idx]
            else:
                lbl = i + 1
            data_sheet.write_string(i, 0, "" if lbl is None else str(lbl))
            v = _num(fila[num_col_idx]) if num_col_idx < len(fila) else None
            data_sheet.write_number(i, 1, 0.0 if v is None else v)
        data_end = chart_rows - 1
        if tg in ("lineas", "puntos", "comparacion"):
            chart_type = "line"
        else:
            chart_type = "column"

    chart = workbook.add_chart({"type": chart_type})
    categories = ["DatosGrafico", 0, 0, data_end, 0]

    if comp:
        chart.add_series({
            "name":       comp["label_a"],
            "categories": categories,
            "values":     ["DatosGrafico", 0, 1, data_end, 1],
        })
        chart.add_series({
            "name":       comp["label_b"],
            "categories": categories,
            "values":     ["DatosGrafico", 0, 2, data_end, 2],
        })
        chart.set_title({"name": "Comparación con periodo anterior"})
    else:
        series = {
            "name":       _display,
            "categories": categories,
            "values":     ["DatosGrafico", 0, 1, data_end, 1],
        }
        if tg == "lineas":
            series["marker"] = {"type": "circle", "size": 5}
        elif tg == "puntos":
            series["marker"] = {"type": "circle", "size": 5}
            series["line"]   = {"none": True}
        chart.add_series(series)
        chart.set_title({"name": f"Gráfico: {_display}"})

    chart.set_style(10)
    chart.set_size({"width": 480, "height": 300})
    worksheet.insert_chart(start_row, len(columnas) + 2, chart)
