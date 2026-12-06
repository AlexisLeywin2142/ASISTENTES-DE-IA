"""Utilidades compartidas del orquestador (movidas desde services.py)."""

from __future__ import annotations


def _call_gemini_con_reintento(*args, **kwargs):
    """Llama a Gemini y reintenta una vez (≈2 s) si el servicio devolvió 503.

    No modifica gemini_client.py: solo envuelve la llamada desde el orquestador.
    Si el segundo intento también falla, propaga la excepción para que cada
    etapa use su respaldo Python correspondiente.
    """
    try:
        return call_gemini(*args, **kwargs)
    except GeminiClientError as _e:
        _msg = str(_e)
        if "no está disponible" not in _msg and "503" not in _msg:
            raise
        logger.warning("Gemini 503: reintentando una vez en 2 s...")
        time.sleep(2)
        return call_gemini(*args, **kwargs)


def _sanitizar_sql_stock(sql, sucursal_id, is_admin, context, pregunta, system_prompt, modelo_usado):
    """
    Para usuarios no-admin: detecta columnas saldoNNNNN incorrectas en el SQL generado
    por Gemini. Si encuentra una de otra sucursal, rechaza y reintenta Gemini una vez.
    Retorna (sql_correcto, None) si OK, o (None, mensaje_error) si no se pudo corregir.
    """
    if is_admin or not sucursal_id:
        return sql, None

    suc_int = int(sucursal_id)
    col_correcta = f"{suc_int:05d}"
    col_correcta_full = f"saldo{col_correcta}"

    matches = _RE_SALDO_COL.findall(sql)
    wrong_cols = [m for m in matches if m != col_correcta]
    if not wrong_cols:
        return sql, None

    logger.warning(
        "[AUDIT_STOCK] SQL rechazado — usuario=%s sucursal_id=%s columnas incorrectas=%s | sql=%.300s",
        context["username"], sucursal_id, wrong_cols, sql,
    )
    log_query(
        user_id=context["user_id"],
        username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta,
        sql_generado=sql[:500],
        estado="ERROR_SECURITY",
        mensaje_error=f"SQL stock con columna incorrecta: saldo{wrong_cols[0]}",
        modelo_usado=modelo_usado,
    )

    _retry_pregunta = (
        pregunta
        + f"\n[CORRECCIÓN OBLIGATORIA]: Debes usar a.{col_correcta_full} como columna de stock."
        f" El usuario pertenece a la sucursal {sucursal_id}."
        f" NO uses ninguna otra columna saldoNNNNN."
    )
    try:
        _retry_resp = _call_gemini_con_reintento(system_prompt, _retry_pregunta, temperature=0.0)
        _retry_resp.pop("_modelo_usado", None)
        _retry_sql = (_retry_resp.get("sql") or "").strip()
        if _retry_sql:
            _retry_matches = _RE_SALDO_COL.findall(_retry_sql)
            _retry_wrong = [m for m in _retry_matches if m != col_correcta]
            if not _retry_wrong:
                logger.info(
                    "[AUDIT_STOCK] Reintento OK — usuario=%s columna: %s",
                    context["username"], col_correcta_full,
                )
                return _retry_sql, None
            logger.error(
                "[AUDIT_STOCK] Reintento falló de nuevo — usuario=%s columna incorrecta: %s",
                context["username"], _retry_wrong,
            )
    except Exception as _e_retry:
        logger.error("[AUDIT_STOCK] Reintento Gemini falló: %s", _e_retry)

    return None, "No puedo consultar stock de otra sucursal."


def _fallback_tipo(pregunta: str, conv: dict = None) -> str:
    """
    Fallback Python para clasificar intención cuando Gemini falla en ENTENDER.
    Usa las reglas fijas originales. Retorna tipo del nuevo esquema:
    'consulta' | 'generar_reporte' | 'cancelar' | 'usar_plantilla_fallback'
    """
    norm = pregunta.strip().lower().rstrip(".")
    # Issue 10: "quiero hacer un reporte, me equivoqué" must NOT be treated as cancel
    _norm_no_acc = _unicodedata.normalize("NFD", norm)
    _norm_no_acc = "".join(c for c in _norm_no_acc if _unicodedata.category(c) != "Mn")
    if "reporte" in _norm_no_acc and any(w in _norm_no_acc for w in ("equivoque", "me confundi", "queria")):
        return "generar_reporte"
    if norm in _CANCELAR:
        return "cancelar"
    if conv:
        estado_conv = conv.get("estado", "")
        plantilla_id = conv.get("plantilla_id")
        if estado_conv == "respondido":
            if plantilla_id and norm in _USAR_PLANTILLA:
                return "usar_plantilla_fallback"
            if plantilla_id and norm in _NUEVO_DISENO:
                return "generar_reporte"
            if norm in _AFIRMATIVAS_RESPONDIDO:
                return "generar_reporte"
        if estado_conv == "vista_previa":
            if norm in _AFIRMATIVAS_VISTAPREVIA:
                return "generar_reporte"
    return "consulta"


def _llamar_responder(pregunta: str, columns: list, rows: list, totales: dict) -> tuple:
    """
    PASO 3 – RESPONDER: llama a Gemini con RESPUESTA_PROMPT para generar una respuesta
    natural junto con los flags mostrar_tabla y ofrecer_reporte.
    PRIVACIDAD: Se envía a Gemini una muestra de máximo 20 filas para redactar la respuesta.
    Los textos están cortados a 60 caracteres.
    Retorna (respuesta, mostrar_tabla, ofrecer_reporte, titulo, conclusion, pregunta).
    Si Gemini falla, retorna None en todos los campos (la plantilla Python es el respaldo).
    """
    from ..comun.formatos import formatear_encabezado
    row_count = len(rows)
    cols_info = ", ".join(f'{c} ({formatear_encabezado(c)})' for c in columns)
    totales_str = ", ".join(
        f'{k}: {v}' for k, v in (totales or {}).items() if isinstance(v, (int, float))
    )
    # PRIVACIDAD: muestra de máximo 20 filas, textos cortados a 60 chars
    sample = rows[:20]
    header_line = " | ".join(columns)
    row_lines = []
    for fila in sample:
        cells = []
        for val in fila:
            s = str(val) if val is not None else ""
            if len(s) > 60:
                s = s[:57] + "..."
            cells.append(s)
        row_lines.append(" | ".join(cells))
    muestra_str = header_line + "\n" + "\n".join(row_lines) if row_lines else header_line
    # Conteos exactos de columnas categóricas calculados en Python (evita que Gemini cuente del muestra)
    from collections import Counter as _Counter
    _CATEG_KEYS_R = ("documen", "tipo", "estado", "nivel_stock", "clasepago")
    _conteos_parts = []
    for _ci_r, _cn_r in enumerate(columns):
        _cl_r = _cn_r.lower()
        if any(k in _cl_r for k in _CATEG_KEYS_R):
            _vals_cat = [r[_ci_r] for r in rows if r[_ci_r] not in (None, "")]
            if _vals_cat:
                _cnt = _Counter(_vals_cat)
                _cnt_str = ", ".join(f"{k}: {v}" for k, v in sorted(_cnt.items()))
                _conteos_parts.append(f"{_cn_r}: {{{_cnt_str}}}")

    mensaje = (
        f'Pregunta del usuario: "{pregunta}"\n'
        f'Total de filas: {row_count}\n'
        f'Columnas: {cols_info}\n'
    )
    if totales_str:
        mensaje += f'Totales numéricos: {totales_str}\n'
    if _conteos_parts:
        mensaje += (
            f'Recuentos exactos por categoría'
            f' (usa ESTOS números, no cuentes del muestra): {"; ".join(_conteos_parts)}\n'
        )
    mensaje += f'Muestra (hasta 20 filas, textos cortados a 60 chars):\n{muestra_str}'
    try:
        resp = _call_gemini_con_reintento(RESPUESTA_PROMPT, mensaje)
        resp.pop("_modelo_usado", None)
        texto = (resp.get("respuesta") or "").strip()
        if not texto:
            return None, None, None, None, None, None
        # Issue 8b: clean "55.0 unidades" → "55 unidades" in response text
        texto = _re.sub(r'(\d+)\.0(\s)', r'\1\2', texto)
        _titulo_raw = (resp.get("titulo") or "").strip()
        # Quitar preposiciones/artículos colgantes que Gemini deja al truncar
        for _ in range(3):
            _nuevo = _re.sub(
                r'\s+(?:por|de|en|a|al|del|con|y|o|e|el|la|los|las|un|una)\s*$',
                '', _titulo_raw, flags=_re.IGNORECASE).strip()
            if _nuevo == _titulo_raw:
                break
            _titulo_raw = _nuevo
        return (
            texto,
            bool(resp.get("mostrar_tabla", False)),
            bool(resp.get("ofrecer_reporte", False)),
            _titulo_raw or None,
            (resp.get("conclusion") or "").strip() or None,
            (resp.get("pregunta") or "").strip() or None,
        )
    except Exception as _e:
        logger.warning("RESPONDER: Gemini falló (%s), usando plantilla Python.", _e)
        return None, None, None, None, None, None


def _revalidar_y_ejecutar(sql: str, context: dict, max_rows: int, pregunta: str = ""):
    """
    Re-valida y re-ejecuta SQL de un log anterior.
    Retorna (columns: list, rows: list) o lanza Exception.
    """
    validated = validate_and_sanitize_sql(
        sql,
        sucursal_id=context["sucursal_id"],
        is_admin=context["is_admin"],
        max_rows_limit=max_rows,
    )
    validated = _limitar_sql_a_hoy(validated, pregunta)
    columns, rows = [], []
    with connection.cursor() as cur:
        cur.execute(validated)
        if cur.description:
            columns = [col[0] for col in cur.description]
            for r in cur.fetchall():
                rows.append([serialize_cell_value(v) for v in r])
    return columns, rows


def _enriquecer_filas(categoria: str, columnas: list, filas: list,
                      sucursal_id=None, is_admin: bool = False):
    """
    Enriquece las filas con columnas opcionales obtenidas de la BD y columnas derivadas.
    Devuelve (columnas_ampliadas, filas_ampliadas, opcionales_keys).
    Nunca lanza excepción: si falla cualquier enriquecimiento, omite esa columna y continúa.
    Los IDs se pasan como parámetros al cursor para evitar inyección SQL.
    """
    new_cols = list(columnas)
    new_filas = [list(fila) for fila in filas]
    opcionales_keys = []

    # ── A. Columnas derivadas (sin consulta BD) ───────────────────────────────
    if categoria == "financiero":
        if "total_vendido" in new_cols and "num_comprobantes" in new_cols:
            i_tv = new_cols.index("total_vendido")
            i_nc = new_cols.index("num_comprobantes")
            datos = []
            for fila in new_filas:
                tv, nc = fila[i_tv], fila[i_nc]
                if isinstance(tv, (int, float)) and isinstance(nc, (int, float)) and nc > 0:
                    datos.append(round(tv / nc, 2))
                else:
                    datos.append(None)
            for i, fila in enumerate(new_filas):
                fila.append(datos[i])
            new_cols.append("promedio_comprobante")
            opcionales_keys.append("promedio_comprobante")

        if "total_boletas" in new_cols and "total_vendido" in new_cols:
            i_tb = new_cols.index("total_boletas")
            i_tv = new_cols.index("total_vendido")
            datos = []
            for fila in new_filas:
                tb, tv = fila[i_tb], fila[i_tv]
                if isinstance(tb, (int, float)) and isinstance(tv, (int, float)) and tv > 0:
                    datos.append(round(tb / tv * 100, 1))
                else:
                    datos.append(None)
            for i, fila in enumerate(new_filas):
                fila.append(datos[i])
            new_cols.append("porcentaje_boletas")
            opcionales_keys.append("porcentaje_boletas")

    elif categoria == "compras":
        _total_keys = [c for c in new_cols if any(k in c.lower() for k in ("total", "monto", "importe"))]
        _count_keys = [c for c in new_cols if any(k in c.lower() for k in ("num_", "cantidad", "count", "compras"))]
        if _total_keys and _count_keys:
            i_tot = new_cols.index(_total_keys[0])
            i_cnt = new_cols.index(_count_keys[0])
            datos = []
            for fila in new_filas:
                tot, cnt = fila[i_tot], fila[i_cnt]
                if isinstance(tot, (int, float)) and isinstance(cnt, (int, float)) and cnt > 0:
                    datos.append(round(tot / cnt, 2))
                else:
                    datos.append(None)
            for i, fila in enumerate(new_filas):
                fila.append(datos[i])
            new_cols.append("promedio_compra")
            opcionales_keys.append("promedio_compra")

    # ── B. Columnas de BD (enriquecimiento por FK) ────────────────────────────
    catalog = _OPTIONAL_COLS.get(categoria, [])
    if not catalog or not new_filas:
        return new_cols, new_filas, opcionales_keys

    logger.info("[ENRICH] categoria=%s cols_base=%s", categoria, new_cols)
    for col_def in catalog:
        col_key = col_def["key"]
        if col_key in new_cols:
            logger.info("[ENRICH] skip '%s': ya presente en resultado", col_key)
            continue  # ya presente, no duplicar

        # Buscar columna FK en el resultado actual
        fk_col = next((c for c in col_def["clave_fila"] if c in new_cols), None)
        if fk_col is None:
            logger.info("[ENRICH] skip '%s': ninguna clave FK %s en resultado", col_key, col_def["clave_fila"])
            continue

        fk_idx = new_cols.index(fk_col)
        ids = list({fila[fk_idx] for fila in new_filas
                    if fila[fk_idx] is not None and fila[fk_idx] != ""})
        if not ids:
            logger.info("[ENRICH] skip '%s': FK '%s' sin valores no-nulos", col_key, fk_col)
            continue

        ph = ", ".join(["%s"] * len(ids))
        sql = col_def["sql"].format(ph=ph)
        try:
            with connection.cursor() as cur:
                cur.execute(sql, ids)
                lookup = {row[0]: row[1] for row in cur.fetchall()}
        except Exception as _e:
            logger.warning("_enriquecer_filas/%s falló: %s", col_key, _e)
            continue

        for fila in new_filas:
            fila.append(lookup.get(fila[fk_idx]))
        new_cols.append(col_key)
        opcionales_keys.append(col_key)

    return new_cols, new_filas, opcionales_keys
