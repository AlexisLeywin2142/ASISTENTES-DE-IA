"""Flujo principal del asistente, movido desde services.py."""

from __future__ import annotations


def _procesar_consulta_asistente_raw(user: User, pregunta: str, columnas_config=None, diseno_config=None, guardar_plantilla=True, accion=None) -> dict:
    """
    Orquesta el flujo completo de consulta del Asistente:
    1. Determina contexto de usuario y seguridad.
    2. Construye el prompt con reglas y esquema real.
    3. Llama a Gemini para traducir lenguaje natural a SQL.
    4. Valida y sanea con sql_guard (con reintento seguro si falta sucursal).
    5. Ejecuta la consulta de solo lectura en MySQL.
    6. Registra la auditoría en SQLite (sin datos de clientes en logs).
    7. Retorna la respuesta lista para el frontend.
    """
    start_time = time.time()
    context = get_user_context(user)
    pregunta_original = pregunta
    # Se usa más abajo para decidir si los clientes nuevos se entregan ya con
    # gráfico; se inicializa aquí porque algunas ramas no pasan por el menú
    # de gráficos.
    _grafico_vago_resuelto = ""

    if not context["is_authorized"]:
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="ERROR_SECURITY",
            mensaje_error="Usuario no autorizado para usar el Asistente"
        )
        return {
            "success": False,
            "error": "No tienes permisos asignados para utilizar el Asistente. Contacta al administrador.",
            "status_code": 403
        }

    # ── Acción directa del wizard: generar reporte sin pasar por NLU ──────────
    if accion == "wizard_generar":
        _cfg_wiz = load_assistant_config()
        _max_rows_wiz = _cfg_wiz["max_rows_limit"]
        _conv_wiz = get_conversacion_activa(context["user_id"])
        if not _conv_wiz:
            return {"success": False, "error": "No hay una consulta activa para generar el reporte.", "status_code": 400}
        _log_wiz = get_log_by_id(_conv_wiz["log_id"])
        if not _log_wiz:
            return {"success": False, "error": "No se encontró el registro de la consulta.", "status_code": 404}
        try:
            _cols_wiz, _rows_wiz = _revalidar_y_ejecutar(_log_wiz["sql_generado"], context, _max_rows_wiz)
        except Exception as _e_wiz:
            logger.error("wizard_generar: re-ejecución falló: %s", _e_wiz)
            return {"success": False, "error": "No se pudo recuperar los datos.", "status_code": 500}
        _diseno_wiz = _aplicar_diseno_config(
            diseno_config, _cols_wiz,
            _conv_wiz.get("categoria") or "",
            _conv_wiz.get("explicacion") or ""
        )
        archivos_wiz = _generar_archivos_reporte(
            _log_wiz, context, _cols_wiz, _rows_wiz, _max_rows_wiz, diseno=_diseno_wiz
        )
        actualizar_conversacion(_conv_wiz["id"], estado="generado")
        _firma_wiz = "|".join(sorted(_cols_wiz))
        _nombre_wiz = _limpiar_titulo_plantilla(
            _diseno_wiz.get("titulo") or _log_wiz.get("explicacion") or "Reporte"
        )
        if guardar_plantilla:
            try:
                guardar_o_actualizar_plantilla(
                    user_id=context["user_id"],
                    categoria=_log_wiz.get("categoria") or "",
                    firma=_firma_wiz,
                    nombre=_nombre_wiz,
                    diseno=_diseno_wiz,
                    pregunta=_log_wiz.get("pregunta") or "",
                )
            except Exception as _e_pt:
                logger.warning("wizard_generar: no se pudo guardar plantilla: %s", _e_pt)
        return {
            "success": True,
            "tipo_respuesta": "reporte_generado",
            "respuesta": "Listo. Tu reporte ha sido generado. Puedes descargarlo abajo.",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": bool(archivos_wiz.get("excel_grafico_nombre")),
            "log_id": _conv_wiz["log_id"],
            **archivos_wiz,
        }

    # ── Acción directa: usar diseño estándar (sin plantilla) ─────────────────────
    if accion == "estandar":
        _cfg_est = load_assistant_config()
        _max_rows_est = _cfg_est["max_rows_limit"]
        _conv_est = get_conversacion_activa(context["user_id"])
        if not _conv_est:
            return {"success": False, "error": "No hay una consulta activa.", "status_code": 400}
        try:
            _cols_est, _rows_est = _revalidar_y_ejecutar(
                _conv_est["sql_generado"], context, _max_rows_est
            )
        except Exception as _e_est:
            logger.error("estandar: re-ejecución falló: %s", _e_est)
            return {"success": False, "error": "No se pudo recuperar los datos.", "status_code": 500}
        _diseno_est = {"columnas": list(_cols_est)}
        actualizar_conversacion(_conv_est["id"], estado="vista_previa", diseno=_diseno_est)
        _totales_est = calcular_totales_y_kpis(_cols_est, _rows_est)
        _cls_est = _TIPOS_REPORTE.get(_conv_est.get("categoria") or "", ReporteFinanciero)
        _hallazgos_est = _cls_est().hallazgos(_cols_est, _rows_est) if _rows_est else ""
        _cols_est, _rows_est, _opcionales_est = _enriquecer_filas(
            _conv_est.get("categoria") or "", _cols_est, _rows_est,
            sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False)
        )
        _vista_est = construir_vista_previa(_diseno_est, _cols_est, _rows_est, _totales_est, _hallazgos_est)
        return {
            "success": True,
            "tipo_respuesta": "vista_previa",
            "respuesta": "Listo. ¿Quieres cambiar algo o genero el reporte?",
            "vista_previa": _vista_est,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [],
            "total_filas": len(_rows_est),
            "totales": {}, "tiene_grafico": False,
            "log_id": _conv_est["log_id"],
            "columnas_opcionales": _opcionales_est,
        }

    # ── Acción: comparar_libre (dos períodos arbitrarios) ────────────────────
    if accion == "comparar_libre":
        import json as _json_cl
        from datetime import datetime as _dt_cl
        _corte_dia_cl = None  # último día válido del mes en curso (oculta 26–31)
        try:
            _params_cl = _json_cl.loads(pregunta)
            _ia_str = _params_cl["inicio_a"]
            _fa_str = _params_cl["fin_a"]
            _ib_str = _params_cl["inicio_b"]
            _fb_str = _params_cl["fin_b"]
            _gran_cl = _params_cl.get("granularidad", "mes")
            _label_a_cl = _params_cl.get("label_a", "Período A")
            _label_b_cl = _params_cl.get("label_b", "Período B")
            # Si la semana actual va en curso, B cubre la semana completa para
            # el gráfico, pero el texto compara solo los mismos días.
            _fb_comparado_cl = _params_cl.get("fin_b_comparado")
        except Exception:
            return {"success": False, "error": "Parámetros inválidos para comparar_libre.", "status_code": 400}
        try:
            _dt_cl.strptime(_ia_str, "%Y-%m-%d")
            _dt_cl.strptime(_fa_str, "%Y-%m-%d")
            _dt_cl.strptime(_ib_str, "%Y-%m-%d")
            _dt_cl.strptime(_fb_str, "%Y-%m-%d")
        except ValueError:
            return {"success": False, "error": "Fechas inválidas para comparar_libre.", "status_code": 400}
        # Ningún periodo puede consultar días posteriores a hoy.
        _hoy_cl = _dt_cl.now().date()
        for _clave_fin in ("fin_a", "fin_b"):
            _valor_fin = _params_cl[_clave_fin]
            if _dt_cl.strptime(_valor_fin, "%Y-%m-%d").date() > _hoy_cl:
                _params_cl[_clave_fin] = str(_hoy_cl)
        _fa_str = _params_cl["fin_a"]
        _fb_str = _params_cl["fin_b"]
        _fb_original_cl = _fb_str  # fin_b antes de alineación (mes completo)
        _mes_en_curso_cl = False
        if _gran_cl == "mes" and _fa_str[:7] == str(_hoy_cl)[:7]:
            _corte_dia_cl = int(_fa_str[8:10])
        # Mes en curso vs mes completo: comparar hasta el mismo día.
        if _gran_cl == "mes":
            try:
                import calendar as _cal_cl
                _ia_d = _dt_cl.strptime(_ia_str, "%Y-%m-%d").date()
                _fa_d = _dt_cl.strptime(_fa_str, "%Y-%m-%d").date()
                _ib_d = _dt_cl.strptime(_ib_str, "%Y-%m-%d").date()
                _fb_d = _dt_cl.strptime(_fb_str, "%Y-%m-%d").date()
                _ult_a = _cal_cl.monthrange(_ia_d.year, _ia_d.month)[1]
                _ult_b = _cal_cl.monthrange(_ib_d.year, _ib_d.month)[1]
                _a_parcial = (_ia_d.day == 1 and _fa_d.day < _ult_a and _ia_d.year == _hoy_cl.year and _ia_d.month == _hoy_cl.month)
                _b_parcial = (_ib_d.day == 1 and _fb_d.day < _ult_b and _ib_d.year == _hoy_cl.year and _ib_d.month == _hoy_cl.month)
                if _a_parcial and not _b_parcial:
                    _fb_d = _fb_d.replace(day=min(_fa_d.day, _ult_b))
                    _fb_str = str(_fb_d)
                    _params_cl["fin_b"] = _fb_str
                    _corte_dia_cl = _fa_d.day
                    _mes_en_curso_cl = True
                elif _b_parcial and not _a_parcial:
                    _fa_d = _fa_d.replace(day=min(_fb_d.day, _ult_a))
                    _fa_str = str(_fa_d)
                    _params_cl["fin_a"] = _fa_str
                    _corte_dia_cl = _fa_d.day
            except Exception:
                pass
        if _gran_cl == "año":
            _dfmt_cl = "%%m/%%Y"
            _grp_cl  = "YEAR(f.fecha), MONTH(f.fecha)"
            _ord_cl  = "YEAR(f.fecha), MONTH(f.fecha)"
        else:
            _dfmt_cl = "%%d/%%m/%%Y"
            _grp_cl  = "f.fecha"
            _ord_cl  = "f.fecha"

        def _run_cl(fi, ff):
            _parts_cl = [
                f"SELECT DATE_FORMAT(f.fecha, '{_dfmt_cl}') AS dia,",
                "       SUM(f.total) AS total_vendido",
                "FROM factura f",
                "WHERE f.estado != 'ANU'",
                "  AND f.documen IN ('FAC', 'BOL')",
                "  AND f.fecha BETWEEN %s AND %s",
            ]
            _p_cl = [fi, ff]
            if not context.get("is_admin") and context.get("sucursal_id"):
                _parts_cl.append("  AND f.idsucursal = %s")
                _p_cl.append(context["sucursal_id"])
            _parts_cl.append(f"GROUP BY {_grp_cl} ORDER BY {_ord_cl} LIMIT 500")
            with connection.cursor() as _cur:
                _cur.execute("\n".join(_parts_cl), _p_cl)
                _rows = _cur.fetchall()
                _cols = [d[0] for d in _cur.description]
            return _cols, [list(r) for r in _rows]

        try:
            _cols_a, _rows_a = _run_cl(_ia_str, _fa_str)
            _cols_b, _rows_b = _run_cl(_ib_str, _fb_str)
            # Mes en curso: descartar días posteriores al corte que pudiera
            # haber cargado la base por error (la tabla no debe mostrarlos).
            if _corte_dia_cl:
                def _dia_cl(r):
                    _s = str(r[0])
                    return int(_s.split("/")[0]) if "/" in _s else None
                _rows_a = [r for r in _rows_a if (_dia_cl(r) or 0) <= _corte_dia_cl]
                _rows_b = [r for r in _rows_b if (_dia_cl(r) or 0) <= _corte_dia_cl]
            # Mes en curso vs año anterior: consulta adicional del mes completo
            _cols_b_full, _rows_b_full, _total_b_resto_cl = None, [], 0.0
            if _mes_en_curso_cl and not _params_cl.get("solo_dias"):
                _cols_b_full, _rows_b_full = _run_cl(_ib_str, _fb_original_cl)
                _total_b_resto_cl = round(sum(
                    float(r[1] or 0) for r in _rows_b_full
                    if (_dia_cl(r) or 0) > _corte_dia_cl
                ), 2)
        except Exception as _e_cl:
            logger.exception("comparar_libre SQL error: %s", _e_cl)
            return {"success": False, "error": "Error al consultar los períodos.", "status_code": 500}

        # ── Período vacío: si uno de los dos no tiene datos ───────────────────
        _a_vacio = len(_rows_a) == 0 or all((r[1] or 0) == 0 for r in _rows_a)
        _b_vacio = len(_rows_b) == 0 or all((r[1] or 0) == 0 for r in _rows_b)
        if _a_vacio or _b_vacio:
            # Obtener la fecha mínima con ventas reales (filtro de sucursal incluido)
            try:
                _min_parts = [
                    "SELECT MIN(fecha) FROM factura",
                    "WHERE estado != 'ANU'",
                    "  AND documen IN ('FAC', 'BOL')",
                    "  AND total > 0",
                ]
                _min_p = []
                if not context.get("is_admin") and context.get("sucursal_id"):
                    _min_parts.append("  AND idsucursal = %s")
                    _min_p.append(context["sucursal_id"])
                with connection.cursor() as _cur_min:
                    _cur_min.execute("\n".join(_min_parts), _min_p)
                    _min_row = _cur_min.fetchone()
                _min_fecha_cl = str(_min_row[0]) if _min_row and _min_row[0] else None
            except Exception:
                _min_fecha_cl = None

            if _a_vacio and not _b_vacio:
                _which_cl = "a"
                _label_vacio_cl  = _label_a_cl
                _label_datos_cl  = _label_b_cl
                _unico_cols = _cols_b
                _unico_rows = _rows_b
            elif _b_vacio and not _a_vacio:
                _which_cl = "b"
                _label_vacio_cl  = _label_b_cl
                _label_datos_cl  = _label_a_cl
                _unico_cols = _cols_a
                _unico_rows = _rows_a
            else:
                # Ambos vacíos
                return {
                    "success": True,
                    "tipo_respuesta": "comparacion_libre",
                    "periodo_vacio": {
                        "which": "both",
                        "label_vacio":    _label_a_cl,
                        "label_con_datos": None,
                        "min_fecha":      _min_fecha_cl,
                    },
                    "granularidad": _gran_cl,
                }

            return {
                "success": True,
                "tipo_respuesta": "comparacion_libre",
                "periodo_vacio": {
                    "which":          _which_cl,
                    "label_vacio":    _label_vacio_cl,
                    "label_con_datos": _label_datos_cl,
                    "min_fecha":      _min_fecha_cl,
                },
                "periodo_unico": {"columnas": _unico_cols, "filas": _unico_rows},
                "granularidad": _gran_cl,
            }

        # ── Texto enriquecido de comparación ─────────────────────────────────
        _rows_b_txt = _rows_b
        if _fb_comparado_cl and _gran_cl == "semana":
            _dia_limite_txt = int(_fb_comparado_cl[8:10])
            _filtradas = [
                r for r in _rows_b
                if int(str(r[0]).split("/")[0]) <= _dia_limite_txt
            ]
            if _filtradas:
                _rows_b_txt = _filtradas
        if not _rows_b_txt:
            _rows_b_txt = _rows_b
        _total_a_cl = round(sum(float(r[1] or 0) for r in _rows_a), 2)
        _total_b_cl = round(sum(float(r[1] or 0) for r in _rows_b_txt), 2)
        def _fmt_sol(n):
            return f"S/ {n:,.2f}"
        _diff_cl   = round(_total_a_cl - _total_b_cl, 2)
        _pct_cl    = round(abs(_diff_cl) / _total_b_cl * 100, 1) if _total_b_cl > 0 else 0.0
        _signo_cl  = "+" if _diff_cl >= 0 else "-"
        _mas_cl    = "más" if _diff_cl >= 0 else "menos"

        def _cap_label_txt_cl(valor):
            _txt = " ".join(
                w.capitalize() if w.lower() in _MESES_ESP else w
                for w in str(valor or "").split()
            )
            return (_txt[:1].upper() + _txt[1:]) if _txt else str(valor or "")

        _label_a_cl = _cap_label_txt_cl(_label_a_cl)
        _label_b_cl = _cap_label_txt_cl(_label_b_cl)

        def _en_frase_label_cl(valor):
            _txt = str(valor or "").strip()
            # Evita «a favor de del 01/11…»: los rangos se nombran sin el "del".
            _txt = _re.sub(r"^del\s+", "", _txt, flags=_re.IGNORECASE)
            return (_txt[:1].lower() + _txt[1:]) if _txt else _txt

        def _con_articulo_label_cl(valor, mayuscula=False):
            _txt = _en_frase_label_cl(valor)
            _bajo = _txt.lower()
            if _bajo.startswith("semana "):
                return ("La " if mayuscula else "la ") + _bajo
            if _bajo.startswith("mes "):
                return ("El " if mayuscula else "el ") + _bajo
            return (_txt[:1].upper() + _txt[1:]) if mayuscula else _txt

        # El texto empieza por el periodo más reciente y nombra el anterior
        # en minúscula a mitad de frase ("... más que la semana anterior").
        try:
            _a_es_reciente_cl = (
                _dt_cl.strptime(_ia_str, "%Y-%m-%d").date()
                >= _dt_cl.strptime(_ib_str, "%Y-%m-%d").date()
            )
        except ValueError:
            _a_es_reciente_cl = True
        if _a_es_reciente_cl:
            _lbl_reciente_cl, _tot_reciente_cl = (
                _con_articulo_label_cl(_label_a_cl, mayuscula=True), _total_a_cl)
            _lbl_anterior_cl, _tot_anterior_cl = (
                _con_articulo_label_cl(_label_b_cl), _total_b_cl)
        else:
            _lbl_reciente_cl, _tot_reciente_cl = (
                _con_articulo_label_cl(_label_b_cl, mayuscula=True), _total_b_cl)
            _lbl_anterior_cl, _tot_anterior_cl = (
                _con_articulo_label_cl(_label_a_cl), _total_a_cl)
        _diff_rec_cl = round(_tot_reciente_cl - _tot_anterior_cl, 2)
        _pct_rec_cl = (
            round(abs(_diff_rec_cl) / _tot_anterior_cl * 100, 1)
            if _tot_anterior_cl > 0 else 0.0
        )
        _mas_rec_cl = "más" if _diff_rec_cl >= 0 else "menos"
        # Aclarar el corte real con fechas exactas, en orden cronológico.
        # Antes se decía "del 1 al 26 de cada mes", lo cual ocultaba que el
        # mes anterior también se corta el día 26 y no estaba completo.
        _comparar_hasta_cl = ""
        if _ia_str and _fa_str and _ib_str and _fb_str:
            def _ddmm_cl(_iso_cl):
                try:
                    _f_cl = _dt_cl.strptime(str(_iso_cl)[:10], "%Y-%m-%d").date()
                    return f"{_f_cl.day:02d}/{_f_cl.month:02d}"
                except (TypeError, ValueError):
                    return str(_iso_cl or "")[:10]

            # Mismo orden que la frase: primero el período reciente, luego el
            # anterior (antes se imprimían en orden cronológico, al revés).
            if _a_es_reciente_cl:
                _ini_reciente_cl, _fin_reciente_cl = _ia_str, _fa_str
                _ini_anterior_cl, _fin_anterior_cl = _ib_str, _fb_str
            else:
                _ini_reciente_cl, _fin_reciente_cl = _ib_str, _fb_str
                _ini_anterior_cl, _fin_anterior_cl = _ia_str, _fa_str
            if (_ini_reciente_cl[:4] != _ini_anterior_cl[:4]
                    and _ini_reciente_cl[5:] == _ini_anterior_cl[5:]
                    and _fin_reciente_cl[5:] == _fin_anterior_cl[5:]):
                # Dos años comparados con el mismo corte: 01/01–05/12 de cada año.
                _comparar_hasta_cl = (
                    f" ({_ddmm_cl(_ini_reciente_cl)}–"
                    f"{_ddmm_cl(_fin_reciente_cl)} de cada año)"
                )
            else:
                _comparar_hasta_cl = (
                    f" ({_ddmm_cl(_ini_reciente_cl)}–{_ddmm_cl(_fin_reciente_cl)} vs "
                    f"{_ddmm_cl(_ini_anterior_cl)}–{_ddmm_cl(_fin_anterior_cl)})"
                )
        if _tot_anterior_cl > 0:
            _resp_txt_cl = (
                f"{_lbl_reciente_cl} vendió {_fmt_sol(_tot_reciente_cl)}, "
                f"un {_pct_rec_cl} % {_mas_rec_cl} que {_lbl_anterior_cl} "
                f"({_fmt_sol(_tot_anterior_cl)}){_comparar_hasta_cl}."
            )
        else:
            _resp_txt_cl = (
                f"{_lbl_reciente_cl} vendió {_fmt_sol(_tot_reciente_cl)}, "
                f"sin ventas en {_lbl_anterior_cl}{_comparar_hasta_cl}."
            )
        # Día de mayor diferencia — alinear por número de día del mes (1..31)
        if _gran_cl == "mes" and _rows_a and _rows_b:
            _map_a_txt = {}
            for r in _rows_a:
                _dk = int(str(r[0]).split('/')[0]) if '/' in str(r[0]) else int(r[0] or 0)
                _map_a_txt[_dk] = float(r[1] or 0)
            _map_b_txt = {}
            for r in _rows_b:
                _dk = int(str(r[0]).split('/')[0]) if '/' in str(r[0]) else int(r[0] or 0)
                _map_b_txt[_dk] = float(r[1] or 0)
            _map_reciente_txt = _map_a_txt if _a_es_reciente_cl else _map_b_txt
            _map_anterior_txt = _map_b_txt if _a_es_reciente_cl else _map_a_txt
            _lbl_reciente_dk_cl = _con_articulo_label_cl(
                _label_a_cl if _a_es_reciente_cl else _label_b_cl, mayuscula=True)
            _lbl_anterior_dk_cl = _con_articulo_label_cl(
                _label_b_cl if _a_es_reciente_cl else _label_a_cl)
            _max_dv_cl, _max_dk_cl = 0.0, 0
            for _k_cl in set(list(_map_reciente_txt.keys()) + list(_map_anterior_txt.keys())):
                _dv_cl = abs(
                    _map_reciente_txt.get(_k_cl, 0) - _map_anterior_txt.get(_k_cl, 0))
                if _dv_cl > _max_dv_cl:
                    _max_dv_cl, _max_dk_cl = _dv_cl, _k_cl
            if _max_dk_cl:
                _v_rec_cl = _map_reciente_txt.get(_max_dk_cl, 0)
                _v_ant_cl = _map_anterior_txt.get(_max_dk_cl, 0)
                _lbl_favor_cl = (
                    _lbl_reciente_dk_cl if _v_rec_cl >= _v_ant_cl
                    else _lbl_anterior_dk_cl
                )
                _resp_txt_cl += (
                    f"\nEl día {_max_dk_cl} fue el de mayor diferencia: "
                    f"+{_fmt_sol(_max_dv_cl)} a favor de "
                    f"{_en_frase_label_cl(_lbl_favor_cl)}."
                )
        if _mes_en_curso_cl and not _params_cl.get("solo_dias"):
            _resp_txt_cl += (
                f"\n¿Quieres ver solo los días comparados (1 al {_corte_dia_cl})"
                f" o lo prefieres en línea, en tabla o como reporte?"
            )
        else:
            _resp_txt_cl += "\n¿Lo quieres en línea, en tabla o te lo preparo como reporte?"
        # Tarjetas con el MISMO sentido que el texto y la fila TOTAL: primero el
        # período más reciente, luego el anterior; diferencia = reciente - anterior
        # y variación % calculada sobre el anterior (no sobre el reciente).
        _tono_diff_cl = "verde" if _diff_rec_cl >= 0 else "rojo"
        _signo_tarj_cl = "+" if _diff_rec_cl >= 0 else "-"

        def _nombre_tarjeta_cl(valor):
            _txt = str(valor or "").strip()
            for _art in ("La ", "El ", "la ", "el "):
                if _txt.startswith(_art):
                    _txt = _txt[len(_art):]
                    break
            return (_txt[:1].upper() + _txt[1:]) if _txt else str(valor or "")

        _devolver_mes_completo = (
            _mes_en_curso_cl and not _params_cl.get("solo_dias") and _cols_b_full
        )
        # Persistir mes_en_curso para que _responder_solo_dias_comparados lo lea.
        if _devolver_mes_completo:
            _ta_mec = (get_contexto_activo(context["user_id"]) or {}).get("tema_activo") or {}
            _ta_mec = {k: v for k, v in _ta_mec.items() if k != "reporte_conv"}
            _ta_mec["mes_en_curso"] = True
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_mec, pregunta_pendiente=None)
        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "periodo_a": {"columnas": _cols_a, "filas": _rows_a},
            "periodo_b": {"columnas": _cols_b, "filas": _rows_b},
            "inicio_a": _ia_str, "fin_a": _fa_str,
            "inicio_b": _ib_str, "fin_b": _fb_str,
            "granularidad": _gran_cl,
            "respuesta_texto": _resp_txt_cl,
            "mes_en_curso": bool(_devolver_mes_completo),
            "hoy_dia": _corte_dia_cl if _devolver_mes_completo else None,
            "total_resto_anterior": _total_b_resto_cl if _devolver_mes_completo else None,
            "fin_b_completo": _fb_original_cl if _devolver_mes_completo else None,
            "periodo_b_completo": (
                {"columnas": _cols_b_full, "filas": _rows_b_full}
                if _devolver_mes_completo else None
            ),
            "tarjetas": [
                {"etiqueta": _nombre_tarjeta_cl(_lbl_reciente_cl),
                 "valor": _fmt_sol(_tot_reciente_cl), "tono": "azul"},
                {"etiqueta": _nombre_tarjeta_cl(_lbl_anterior_cl),
                 "valor": _fmt_sol(_tot_anterior_cl), "tono": "naranja"},
                {"etiqueta": "Diferencia",
                 "valor": f"{_signo_tarj_cl}{_fmt_sol(abs(_diff_rec_cl))}",
                 "tono": _tono_diff_cl},
                {"etiqueta": "Variación",
                 "valor": f"{_signo_tarj_cl}{_pct_rec_cl} %",
                 "tono": _tono_diff_cl},
            ],
        }

    # ── Acción: comparar período anterior ───────────────────────────────────
    if accion == "comparar_periodo":
        import json as _json_cmp
        from datetime import datetime as _dt_cmp, timedelta as _td_cmp
        import calendar as _cal_cmp
        try:
            _params = _json_cmp.loads(pregunta)
            _fi_str   = _params["fecha_inicio"]
            _ff_str   = _params["fecha_fin"]
            _tipo_cmp = _params.get("tipo", "semana")
        except Exception:
            return {"success": False, "error": "Parámetros inválidos para comparar_periodo.", "status_code": 400}
        try:
            _fi = _dt_cmp.strptime(_fi_str, "%Y-%m-%d").date()
            _ff = _dt_cmp.strptime(_ff_str, "%Y-%m-%d").date()
        except ValueError:
            return {"success": False, "error": "Fechas inválidas para comparar_periodo.", "status_code": 400}
        if _tipo_cmp == "semana":
            # Align to full Monday-Sunday: find Monday of _fi's week
            _weekday = _fi.weekday()          # 0=Mon, 1=Tue, …
            _lunes   = _fi - _td_cmp(days=_weekday)
            _domingo = _lunes + _td_cmp(days=6)
            _fi_ant  = _lunes  - _td_cmp(days=7)
            _ff_ant  = _domingo - _td_cmp(days=7)
        else:
            _mes_ant    = _fi.month - 1 or 12
            _anio_ant   = _fi.year if _fi.month > 1 else _fi.year - 1
            _ultimo_dia = _cal_cmp.monthrange(_anio_ant, _mes_ant)[1]
            _fi_ant = _fi.replace(year=_anio_ant, month=_mes_ant, day=1)
            # Misma ventana de días que el mes consultado (hasta hoy), no el mes
            # anterior completo: el gráfico se corta en el mismo día (p. ej. 1–27).
            _ff_ant = _fi.replace(year=_anio_ant, month=_mes_ant,
                                  day=min(_ff.day, _ultimo_dia))
        _sql_parts = [
            "SELECT DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS dia,",
            "       SUM(f.total) AS total_vendido",
            "FROM factura f",
            "WHERE f.estado != 'ANU'",
            "  AND f.documen IN ('FAC', 'BOL')",
            "  AND f.fecha BETWEEN %s AND %s",
        ]
        _sql_params = [str(_fi_ant), str(_ff_ant)]
        if not context.get("is_admin") and context.get("sucursal_id"):
            _sql_parts.append("  AND f.idsucursal = %s")
            _sql_params.append(context["sucursal_id"])
        _sql_parts.append("GROUP BY f.fecha ORDER BY f.fecha ASC LIMIT 500")
        _sql_cmp = "\n".join(_sql_parts)
        try:
            with connection.cursor() as _cur:
                _cur.execute(_sql_cmp, _sql_params)
                _rows = _cur.fetchall()
                _cols = [d[0] for d in _cur.description]
        except Exception as _e:
            logger.exception("comparar_periodo SQL error: %s", _e)
            return {"success": False, "error": "Error al consultar el período anterior.", "status_code": 500}
        _filas = [list(r) for r in _rows]
        _totales = calcular_totales_y_kpis(_cols, _filas)
        return {
            "success": True,
            "tipo_respuesta": "comparacion",
            "columnas": _cols,
            "filas": _filas,
            "total_filas": len(_filas),
            "totales": _totales,
        }

    # ── Etapa 4: consulta de plantillas guardadas ─────────────────────────────
    _pregunta_lower_pt = pregunta.lower()
    if any(k in _pregunta_lower_pt for k in ("mis reportes guardados", "mis plantillas", "reportes guardados")):
        _lista_pt = listar_plantillas(context["user_id"])
        if not _lista_pt:
            _resp_pt = "No tienes reportes guardados todavía. Genera uno para que lo recuerde."
            _items_pt = []
        else:
            _items_pt = []
            for _pt in _lista_pt:
                _cols_pt = _pt["firma_columnas"].split("|")
                _rsm_pt = resumen_diseno(_pt["diseno"], _cols_pt)
                _fecha_pt = _pt["ultima_vez"][:10]
                try:
                    _fecha_pt = datetime.fromisoformat(_fecha_pt).strftime("%d/%m/%Y")
                except Exception:
                    pass
                _items_pt.append({
                    "id": _pt["id"],
                    "nombre": _pt["diseno"].get("titulo") or _pt["nombre"],
                    "categoria": _pt["categoria"],
                    "resumen": _rsm_pt,
                    "ultima_vez": _fecha_pt,
                    "veces_usada": _pt["veces_usada"],
                })
            _resp_pt = "Aquí están tus reportes guardados:"
        return {
            "success": True,
            "tipo_respuesta": "lista_plantillas",
            "respuesta": _resp_pt,
            "lista_plantillas": _items_pt,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    # ── Respuestas rápidas locales (sin llamar a Gemini) ─────────────────────
    _n_raw = (user.first_name or "").strip() or user.username
    _nombre_rapido = (_n_raw[0].upper() + _n_raw[1:]) if _n_raw else _n_raw
    _norm_rapido = pregunta.strip().lower().rstrip(".!¡¿?").strip()
    # Versión sin tildes para comparaciones insensibles a acentos
    _norm_sin_tilde = "".join(
        c for c in _unicodedata.normalize("NFD", _norm_rapido)
        if _unicodedata.category(c) != "Mn"
    ).lstrip("¿¡")
    _SALUDOS_EXACTOS = {
        "hola", "buenas", "buenos dias", "buenos días",
        "buenas tardes", "buenas noches", "hey", "holis",
    }
    _GRACIAS_EXACTOS = {
        "gracias", "muchas gracias", "ok", "perfecto",
        "de nada", "listo", "entendido",
    }
    _DESPEDIDAS_EXACTAS = {
        "chau", "adios", "adiós", "nos vemos",
        "hasta luego", "bye", "hasta pronto",
    }
    _COMO_ESTAS = {"como estas", "como te encuentras", "como te va", "como andas"}
    _RESP_SALUDO = [
        f"Hola, {_nombre_rapido}. ¿Qué información necesitas hoy?",
        f"Hola, {_nombre_rapido}. ¿En qué puedo ayudarte?",
        f"Hola, {_nombre_rapido}. Puedo consultar ventas, inventario, compras o clientes.",
    ]
    _RESP_GRACIAS = [
        f"Con gusto, {_nombre_rapido}. ¿Necesitas algo más?",
        f"De nada, {_nombre_rapido}. ¿Hay algo más en lo que pueda ayudarte?",
    ]
    _RESP_DESPEDIDA = [
        f"Hasta luego, {_nombre_rapido}. Vuelve cuando necesites consultar algo.",
        f"Nos vemos, {_nombre_rapido}. Cualquier consulta de ventas o inventario, aquí estoy.",
    ]
    _respuesta_rapida = None
    # Nunca revelar credenciales ni datos de acceso (aunque Gemini lo intente).
    if ("contrase" in _norm_sin_tilde or "contrasena" in _norm_sin_tilde
            or "password" in _norm_sin_tilde or "clave" in _norm_sin_tilde) and any(
                k in _norm_sin_tilde for k in (
                    "usuario", "usuarios", "muest", "muestr", "ver", "dame",
                    "mostrar", "muestra", "dar", "acceso", "datos", "clave",
                )):
        _respuesta_rapida = "No puedo mostrar contraseñas ni datos de acceso de los usuarios."
    elif _norm_rapido in _SALUDOS_EXACTOS:
        _respuesta_rapida = _random.choice(_RESP_SALUDO)
    elif _norm_sin_tilde in _COMO_ESTAS:
        _respuesta_rapida = f"Muy bien, gracias, {_nombre_rapido}. ¿Qué información necesitas hoy?"
    elif (_norm_rapido in _GRACIAS_EXACTOS
          and _norm_rapido not in _AFIRMATIVAS_RESPONDIDO
          and _norm_rapido not in _AFIRMATIVAS_VISTAPREVIA):
        _respuesta_rapida = _random.choice(_RESP_GRACIAS)
    elif _norm_rapido in _DESPEDIDAS_EXACTAS:
        _respuesta_rapida = _random.choice(_RESP_DESPEDIDA)
    if _respuesta_rapida:
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="OK",
            categoria="conversacion",
            sql_generado="",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _respuesta_rapida,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }
    # ── fin respuestas rápidas locales ────────────────────────────────────────

    # Mes futuro: nunca responder con un periodo que aún no existe.
    _txt_futuro = _respuesta_mes_futuro(pregunta)
    if _txt_futuro:
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _resp_vaga(_txt_futuro)

    # ── Pre-check: comparación libre de dos períodos ─────────────────────────
    _comp_libre = _detectar_comparacion_libre(pregunta)
    if _comp_libre:
        _lca = _comp_libre.get("label_corto_a") or _comp_libre["label_a"]
        _lcb = _comp_libre.get("label_corto_b") or _comp_libre["label_b"]

        def _txt_comparando_frase_cl():
            """Mismo orden que la frase: primero A, luego B (no cronológico)."""
            from datetime import datetime as _dt_cl
            def _ddmm_cl(_iso_cl):
                try:
                    _f_cl = _dt_cl.strptime(str(_iso_cl)[:10], "%Y-%m-%d").date()
                    return f"{_f_cl.day:02d}/{_f_cl.month:02d}"
                except (TypeError, ValueError):
                    return str(_iso_cl or "")[:10]

            def _en_frase_cl(_valor_cl):
                _txt_cl = str(_valor_cl or "").strip()
                _bajo_cl = _txt_cl.lower()
                if _bajo_cl.startswith("semana "):
                    return "la " + _bajo_cl
                if _bajo_cl.startswith("mes "):
                    return "el " + _bajo_cl
                return _txt_cl[:1].lower() + _txt_cl[1:]

            return (
                f"Comparando {_en_frase_cl(_lca)} "
                f"({_ddmm_cl(_comp_libre['inicio_a'])}\u2013{_ddmm_cl(_comp_libre['fin_a'])}) con "
                f"{_en_frase_cl(_lcb)} "
                f"({_ddmm_cl(_comp_libre['inicio_b'])}\u2013{_ddmm_cl(_comp_libre['fin_b'])})."
            )

        _txt_cmp_cl = (_comp_libre.get("texto_comparando")
                       or _txt_comparando_frase_cl())
        # Si el período A es el mes en curso, la comparación usa solo los mismos
        # días del mes anterior (el resto queda como fechas futuras / null).
        try:
            from datetime import date as _d_fc2, timedelta as _td_fc2
            _hoy_cmp = _d_fc2.today()
            _gran_cmp = _comp_libre.get("granularidad") or "mes"
            _fin_b_cmp = None
            if _gran_cmp == "semana":
                # Lun–Dom: el gráfico muestra la semana anterior completa, pero
                # la tabla compara solo hasta el mismo día de la semana en curso.
                _fin_b_cmp = min(
                    _d_fc2.fromisoformat(_comp_libre["fin_b"][:10]),
                    _hoy_cmp - _td_fc2(days=7)).isoformat()
            else:
                _ia_cmp = _d_fc2.fromisoformat(_comp_libre["inicio_a"][:10])
                if (_ia_cmp.year, _ia_cmp.month) == (_hoy_cmp.year, _hoy_cmp.month):
                    _fin_b_cmp = min(
                        _d_fc2.fromisoformat(_comp_libre["fin_a"][:10]),
                        _hoy_cmp).isoformat()
        except (TypeError, ValueError):
            _fin_b_cmp = None
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="OK",
            categoria="comparacion_libre",
            sql_generado="",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        # Guardar el rango para que un "en tabla" posterior use ESTOS períodos.
        _tema_actual_cl = (get_contexto_activo(context["user_id"]) or {}).get("tema_activo") or {}
        _ta_cl = {k: v for k, v in _tema_actual_cl.items() if k != "reporte_conv"}
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _txt_cmp_cl,
                         "ts": datetime.now().isoformat()},
            tema_activo={
                **_ta_cl,
                "es_comparacion": True,
                "fecha_inicio": _comp_libre["inicio_a"],
                "fecha_fin": _comp_libre["fin_a"],
                "inicio_b": _comp_libre["inicio_b"],
                "fin_b": _comp_libre["fin_b"],
                "label_a": _lca, "label_b": _lcb,
                "fin_b_comparado": _fin_b_cmp,
                "granularidad": _comp_libre.get("granularidad") or "mes",
                "categoria": _ta_cl.get("categoria") or "ventas",
                "grafico_activo": True,
            },
            pregunta_pendiente=None,
        )
        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "respuesta": _txt_cmp_cl,
            "inicio_a":    _comp_libre["inicio_a"],
            "fin_a":       _comp_libre["fin_a"],
            "label_a":     _lca,
            "label_largo_a": _comp_libre["label_a"],
            "inicio_b":    _comp_libre["inicio_b"],
            "fin_b":       _comp_libre["fin_b"],
            "label_b":     _lcb,
            "label_largo_b": _comp_libre["label_b"],
            "fin_b_comparado": _fin_b_cmp,
            "respuesta_texto": _txt_cmp_cl,
            "granularidad": _comp_libre["granularidad"],
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": True,
            "log_id": None,
        }

    # ── PASO 1: ENTENDER ──────────────────────────────────────────────────────
    import json as _json

    config = load_assistant_config()
    max_rows = config["max_rows_limit"]

    sucursales = []
    if context["is_admin"]:
        try:
            with connection.cursor() as _cur:
                _cur.execute("SELECT idsucursal, nombre FROM sucursal ORDER BY idsucursal")
                sucursales = [{"id": r[0], "nombre": r[1]} for r in _cur.fetchall()]
        except Exception as _e_suc:
            logger.warning("No se pudo obtener lista de sucursales: %s", _e_suc)

    _nd_raw = (user.first_name or "").strip() or user.username
    _nombre_usuario_display = (_nd_raw[0].upper() + _nd_raw[1:]) if _nd_raw else _nd_raw

    conv = get_conversacion_activa(context["user_id"])
    contexto_activo = get_contexto_activo(context["user_id"])
    # El saludo solo corresponde al primer turno (o a un saludo explícito).
    _turnos_previos = len((contexto_activo or {}).get("turnos") or [])

    # ── Ventas del principiante: resueltas en Python, sin Gemini ──────────────
    if not accion:
        _pv = _qt(str(pregunta or "")).lower()
        _es_por_mes = bool(_RE_CONSULTA_VENTAS_MES.search(_pv)) and bool(
            _re.search(r"\b(?:este|a[oó]s?|ano|20\d{2})\b", _pv))
        if _es_por_mes and not any(k in _pv for k in ("reporte", "pdf", "excel")):
            return _respuesta_ventas_por_mes(
                context, context["user_id"], pregunta, max_rows, start_time)
        if (_RE_CONTEO_COMPROBANTES.search(_pv)
                and not any(k in _pv for k in ("reporte", "pdf", "excel"))):
            _per_comp = _detectar_periodo_simple(_pv)
            if _per_comp:
                return _respuesta_conteo_comprobantes(
                    context, context["user_id"], pregunta,
                    _per_comp[0], _per_comp[1], _per_comp[2],
                    max_rows, start_time)

        # «y comparado con el mes pasado» / «y vs octubre» sobre la ÚLTIMA
        # consulta de ventas: comparar_libre en Python, nunca Gemini.
        if _RE_COMPARACION_CONTINUACION.match(_pv):
            _ta_comp = dict((contexto_activo or {}).get("tema_activo") or {})
            _pend_raw = (contexto_activo or {}).get("pregunta_pendiente")
            _pend_comp = {}
            if _pend_raw:
                try:
                    _cand = _json_global.loads(_pend_raw)
                    if isinstance(_cand, dict):
                        _pend_comp = _cand
                except (TypeError, ValueError):
                    pass
            _fi_s = str(_ta_comp.get("fecha_inicio")
                        or _pend_comp.get("fecha_inicio") or "")
            _ff_s = str(_ta_comp.get("fecha_fin")
                        or _pend_comp.get("fecha_fin") or "")
            _categoria_comp = str(_ta_comp.get("categoria")
                                  or _pend_comp.get("categoria") or "")
            _reciente_comp = _tema_reciente(
                _ta_comp.get("temas_recientes"), ()) or {}
            _es_ventas_comp = (
                _categoria_comp == "ventas"
                or (_categoria_comp == "financiero" and (
                    "factura" in str(_ta_comp.get("sql") or "").lower()
                    or str(_reciente_comp.get("categoria") or "") == "ventas"))
            )
            if _fi_s and _ff_s and _es_ventas_comp and not _ta_comp.get("pdf_edit"):
                try:
                    from datetime import date as _d_cc, timedelta as _td_cc
                    import calendar as _cal_cc
                    _fi_comp = _d_cc.fromisoformat(_fi_s[:10])
                    _ff_comp = _d_cc.fromisoformat(_ff_s[:10])
                    if _ff_comp > _d_cc.today():
                        _ff_comp = _d_cc.today()
                    _per_b = _detectar_periodo_simple(_pv)
                    _es_anio_comp = (str(_ta_comp.get("granularidad") or "")
                                     == "anio"
                                     or str(_ta_comp.get("periodo_etiqueta") or "")
                                     .lower().startswith(("año", "ano")))
                    # Bug1: «el mismo mes del año pasado» → mismo mes, año-1
                    _es_mismo_mes_ap = bool(
                        _re.search(r"\bmismo\s+mes\b", _pv)
                        and any(k in _pv for k in ("ano pasado", "año pasado",
                                                    "ano anterior", "año anterior")))
                    # Bug1: mes explícito («diciembre del año pasado») →
                    # _per_b ya contiene el mes correcto en año-1 tras la corrección
                    # en periodos.py; usarlo aunque "pasado" esté en el texto.
                    _pv_mes_explicito = any(
                        _re.search(rf"\b{_mn_ex}\b", _pv)
                        for _mn_ex in (
                            "enero", "febrero", "marzo", "abril", "mayo", "junio",
                            "julio", "agosto", "septiembre", "octubre", "noviembre",
                            "diciembre", "ene", "feb", "mar", "abr", "may", "jun",
                            "jul", "ago", "sep", "oct", "nov", "dic"))

                    if _es_mismo_mes_ap:
                        _ib_comp = _fi_comp.replace(year=_fi_comp.year - 1)
                        _bf_comp = _ff_comp.replace(year=_ff_comp.year - 1)
                    elif (_per_b and not _es_anio_comp
                            and ("pasado" not in _pv and "anterior" not in _pv
                                 or (_pv_mes_explicito and _per_b[3] == "mes"))):
                        _ib_comp, _bf_comp = _per_b[0], _per_b[1]
                    elif _es_anio_comp:
                        _ib_comp = _fi_comp.replace(year=_fi_comp.year - 1)
                        _bf_comp = _ff_comp.replace(year=_ff_comp.year - 1)
                    elif "semana" in (_ta_comp.get("periodo_etiqueta") or "").lower():
                        _ib_comp, _bf_comp = (
                            _fi_comp - _td_cc(days=7), _ff_comp - _td_cc(days=7))
                    else:
                        _anio_b = (_fi_comp.year - 1 if _fi_comp.month == 1
                                   else _fi_comp.year)
                        _mes_b = 12 if _fi_comp.month == 1 else _fi_comp.month - 1
                        _ult_b = _cal_cc.monthrange(_anio_b, _mes_b)[1]
                        _ib_comp = _fi_comp.replace(
                            year=_anio_b, month=_mes_b, day=1)
                        _bf_comp = _ff_comp.replace(
                            year=_anio_b, month=_mes_b,
                            day=min(_ff_comp.day, _ult_b))
                    _gran_comp = ("semana" if "semana" in (
                        _ta_comp.get("periodo_etiqueta") or "").lower() else "mes")
                    if _es_anio_comp:
                        _lbl_a = f"Año {_fi_comp.year}"
                        _lbl_b = f"Año {_ib_comp.year}"
                    elif _gran_comp == "mes":
                        _lbl_a = _label_mes_anio(_fi_comp)
                        _lbl_b = _label_mes_anio(_ib_comp)
                    else:
                        _lbl_a = "Esta semana"
                        _lbl_b = "Semana pasada"
                    return _resp_comparacion_chat(
                        context, pregunta, _fi_comp, _ff_comp,
                        _ib_comp, _bf_comp, _lbl_a, _lbl_b,
                        _gran_comp, start_time)
                except Exception:
                    logger.exception("comparación de continuación falló")

    # ── Un pedido nuevo cancela lo pendiente y empieza de cero ────────────────
    # Solo una respuesta corta acorde con lo preguntado (número, periodo,
    # opción del menú, sí/no) conserva el pendiente. «Quiero hacer un gráfico»
    # o «ventas de octubre» son tareas nuevas: deben limpiar el flujo anterior.
    _pedido_nuevo_detectado = (
        _es_pedido_nuevo_para_pendiente(pregunta)
        and not _es_seguimiento_reporte_datos(pregunta))
    # «generar reporte en pdf» tras un resumen/alertas NO es un pedido nuevo:
    # es la continuación del PDF que ya ofrecimos con esos mismos datos.
    if (contexto_activo or {}).get("pregunta_pendiente") in (
            "resumen_alertas_pdf", "doc_elegir_tipo", "doc_datos",
            "doc_confirmar", "doc_nombre"):
        _pedido_nuevo_detectado = False
    _tiene_reporte_conv = isinstance(
        ((contexto_activo or {}).get("tema_activo") or {}).get("reporte_conv"),
        dict)
    if _pedido_nuevo_detectado and (
            (contexto_activo or {}).get("pregunta_pendiente")
            or _tiene_reporte_conv):
        _ta_reinicio = {
            k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
            if k not in ("reporte_conv", "es_comparacion",
                         "guardar_plantilla_pendiente")
        }
        upsert_contexto(context["user_id"], nuevo_turno=None,
                        tema_activo=_ta_reinicio, pregunta_pendiente=None)
        contexto_activo = dict(contexto_activo or {})
        contexto_activo["pregunta_pendiente"] = None
        contexto_activo["tema_activo"] = _ta_reinicio

    # ── Documentos: menú y generación directa (handler Python, sin Gemini) ─────
    # Excluir preguntas de capacidades/ayuda para que no caigan en es_menu_documentos
    # (el regex _RE_MENU incluye «que puedes hacer», que es capacidades, no menú de docs).
    if (not accion and not _es_capacidades(pregunta) and not _es_ayuda(pregunta)
            and not _es_clientes_nuevos(pregunta)):
        _resp_documentos = procesar_documentos(
            user, pregunta, context, contexto_activo, max_rows, start_time)
        if _resp_documentos is not None:
            return _resp_documentos

    # ── Resumen / alertas: Python con datos reales, sin Gemini ni periodo ─────
    if not accion:
        _resp_ra = _procesar_resumen_alertas(
            user, pregunta, context, contexto_activo, max_rows, start_time)
        if _resp_ra is not None:
            return _resp_ra

    # ── Capacidades / áreas: menú numerado, con saludo solo en el primer turno ─
    if _es_capacidades(pregunta) and not accion:
        _saluda_cap = _turnos_previos == 0 or any(
            k in _qt(pregunta).lower() for k in ("hola", "buenas", "buenos dias"))
        _resp_cap = _respuesta_capacidades(
            _nombre_usuario_display if _saluda_cap else "")
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_cap["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"ayuda_activa": True}, pregunta_pendiente=None,
        )
        return _resp_cap

    # ── Eligió un área del menú de ayuda: «en inventario», «el 4», «ventas» ───
    _area_elegida = _area_solo_ayuda(pregunta)
    if _area_elegida and not accion:
        _saluda_area = _turnos_previos == 0 or any(
            k in _qt(pregunta).lower() for k in ("hola", "buenas", "buenos dias"))
        _resp_area = _respuesta_ayuda(
            _area_elegida, _nombre_usuario_display if _saluda_area else "")
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_area["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"ayuda_activa": True}, pregunta_pendiente=None,
        )
        return _resp_area

    # ── Ayuda general / por área: ejemplos concretos, sin tabla ni datos ───────
    if _es_ayuda(pregunta) and not accion:
        _saluda_ayuda = _turnos_previos == 0 or any(
            k in _qt(pregunta).lower() for k in ("hola", "buenas", "buenos dias"))
        _resp_ayu = _respuesta_ayuda(
            _area_de_ayuda(pregunta),
            _nombre_usuario_display if _saluda_ayuda else "")
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_ayu["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"ayuda_activa": True}, pregunta_pendiente=None,
        )
        return _resp_ayu

    # ── "de otro año" → preguntar año real disponible ─────────────────────────
    _t_otro_anio = _qt(pregunta or "").lower().strip().rstrip("?.!")
    if _t_otro_anio in {"de otro año", "de otro ano", "otro año", "otro ano",
                        "en otro año", "en otro ano", "a otro año", "a otro ano",
                        "de que año", "de que ano", "que año", "que ano"}:
        from .periodos import msg_de_que_anio as _msg_de_que_anio
        _ta_oa = (contexto_activo or {}).get("tema_activo") or {}
        _dom_oa = str(_ta_oa.get("categoria") or _ta_oa.get("dominio") or "ventas")
        if _dom_oa in ("financiero", "ventas"):
            _dom_oa = "ventas"
        elif _dom_oa in ("creditos", "credito", "notas_credito"):
            _dom_oa = "nc"
        elif _dom_oa not in ("ventas", "compras", "cobranzas", "nc", "clientes"):
            _dom_oa = "ventas"
        _msg_oa = _msg_de_que_anio(context, _dom_oa)
        return {
            "success": True, "tipo_respuesta": "conversacion",
            "respuesta": _msg_oa, "mostrar": "texto",
            "mostrar_tabla": False, "puede_generar_reporte": False,
            "columnas": [], "filas": [], "total_filas": 0,
            "pregunta": "", "tarjetas": [], "tiene_grafico": False,
        }

    # ── Seguimiento corto de periodo (ej. "y del año pasado", "en 2025") ─────
    _per_seg = _detectar_periodo_simple(pregunta)
    _q_norm_seg = _qt(pregunta or "").lower().strip()
    _es_solo_periodo = bool(_per_seg) and (
        len(_q_norm_seg.split()) <= 6
        or bool(_re.match(r"^(?:y\s+)?(?:del?|en|de\s+el|del\s+año|del\s+ano)\b", _q_norm_seg))
    )
    if (_es_solo_periodo and not accion and not _es_clientes_nuevos(pregunta)
            and not _es_vendedor(pregunta)):
        from .periodos import msg_periodo_sin_datos as _msg_psd2
        _ta_seg = (contexto_activo or {}).get("tema_activo") or {}
        _dom_seg = str(_ta_seg.get("categoria") or "ventas").lower()
        _dom_map = {"financiero": "ventas", "ventas": "ventas", "compras": "compras",
                    "cobranzas": "cobranzas", "clientes": "clientes",
                    "creditos": "nc", "credito": "nc", "notas_credito": "nc", "nc": "nc"}
        _dom_seg2 = _dom_map.get(_dom_seg, "ventas")
        # Inferir dominio por palabras en la pregunta
        if any(k in _q_norm_seg for k in ("compra", "proveedor")):
            _dom_seg2 = "compras"
        elif any(k in _q_norm_seg for k in ("cobranza", "cobro", "cobramos")):
            _dom_seg2 = "cobranzas"
        elif any(k in _q_norm_seg for k in ("nota de credito", "credito pendiente", "por cobrar", "nos debe")):
            _dom_seg2 = "nc"
        elif "cliente" in _q_norm_seg:
            _dom_seg2 = "clientes"
        elif any(k in _q_norm_seg for k in ("venta", "vendimos", "factura", "boleta")):
            _dom_seg2 = "ventas"
        _ps_ini2, _ps_fin2, _ps_etq2, _ps_gran2 = _per_seg
        _sin_seg = _msg_psd2(context, _dom_seg2, _ps_ini2, _ps_fin2)
        if _sin_seg:
            return {
                "success": True, "tipo_respuesta": "conversacion",
                "respuesta": _sin_seg, "mostrar": "texto",
                "mostrar_tabla": False, "puede_generar_reporte": False,
                "columnas": [], "filas": [], "total_filas": 0,
                "pregunta": "", "tarjetas": [], "tiene_grafico": False,
            }
        # Si hay datos y el contexto es ventas/resumen, responder con resumen.
        if _dom_seg2 == "ventas":
            _datos_seg = _calcular_resumen(context, pregunta)
            if _datos_seg and not _datos_seg.get("error") and not _datos_seg.get("sin_datos"):
                # Reutilizar el flujo de respuesta de resumen ya existente es complejo;
                # devolver una respuesta simple de conversación con los datos clave.
                return {
                    "success": True, "tipo_respuesta": "conversacion",
                    "respuesta": _datos_seg.get("respuesta", ""),
                    "mostrar": "texto", "mostrar_tabla": False,
                    "puede_generar_reporte": False,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "pregunta": _datos_seg.get("pregunta_final", ""),
                    "tarjetas": _datos_seg.get("tarjetas", []),
                    "tiene_grafico": False,
                }

    # ── Marcas reales (articulos.marca): handler Python, sin Gemini ────────────
    # Va ANTES de la lista genérica de nombres de productos: «nombre de las
    # marcas de producto» debe devolver marcas, no el catálogo de artículos.
    if not accion:
        _resp_marcas = _respuesta_marcas(context, pregunta, start_time, max_rows)
        if _resp_marcas is not None:
            return _resp_marcas

    # ── Seguimientos sobre los últimos temas (comprobantes, facturas/boletas,
    #    datos del cliente nuevo). Se resuelven antes de Gemini y nunca fallan. ─
    if not accion:
        _resp_d = _responder_D(context, pregunta, contexto_activo,
                               start_time, max_rows)
        if _resp_d is not None:
            return _resp_d

    # ── Nombres de empresas/clientes/productos/proveedores: lista numerada ───
    _cat_nombres = _es_pedido_nombres(pregunta, contexto_activo)
    if _cat_nombres and not accion:
        _resp_nom = _respuesta_lista_nombres(
            context, _cat_nombres, pregunta, start_time)
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_nom["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={}, pregunta_pendiente=None,
        )
        return _resp_nom

    # ── "sí" tras una comparación → vista previa SOLO de la comparación ───────
    _ta_cmp_early = (contexto_activo or {}).get("tema_activo") or {}
    if (_ta_cmp_early.get("es_comparacion")
            and not _ta_cmp_early.get("reporte_conv")
            and not _ta_cmp_early.get("guardar_plantilla_pendiente")):
        _tn_cmp = _qt(pregunta or "").strip().lower().rstrip(".!¡¿? ").lstrip("¿¡ ")
        _es_si_cmp = (_tn_cmp in (_AFIRMATIVAS_RESULTADO | _AFIRMATIVAS_VISTAPREVIA)
                      or ("reporte" in _tn_cmp and any(
                          k in _tn_cmp for k in ("ese", "esta", "con", "así", "asi")))
                      or (_tn_cmp.startswith("quiero") and "reporte" in _tn_cmp))
        # Mes en curso (Opción B): "sí" debe ir a "solo los días comparados" (F13b),
        # no abrir la vista previa del reporte.
        if _es_si_cmp and _ta_cmp_early.get("mes_en_curso") and not _re.search(r"\breporte\b", _tn_cmp):
            _es_si_cmp = False
        if _es_si_cmp:
            try:
                _cmp_datos = _armar_comparacion_reporte(_ta_cmp_early, context)
            except Exception as _e_cmp:
                logger.error("comparación/reporte: %s", _e_cmp)
                return _resp_vaga("No pude preparar la comparación. Inténtalo de nuevo.")
            _sql_cmp = "\n".join([
                "SELECT DAY(f.fecha) AS dia, SUM(f.total) AS total_vendido",
                "FROM factura f",
                "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
                f"  AND f.fecha BETWEEN '{_cmp_datos['inicio']}' AND '{_cmp_datos['fin']}'",
            ])
            if not context["is_admin"] and context.get("sucursal_id"):
                _sql_cmp += f"\n  AND f.idsucursal = {int(context['sucursal_id'])}"
            _log_cmp = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_sql_cmp, estado="OK",
                filas_devueltas=len(_cmp_datos["filas"]),
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
                categoria="comparacion", explicacion=_cmp_datos["titulo"],
                resumen=_cmp_datos["resumen"],
            )
            if _log_cmp and _log_cmp > 0:
                crear_conversacion(context["user_id"], _log_cmp)
                _conv_cmp = get_conversacion_activa(context["user_id"])
                if _conv_cmp:
                    _diseno_cmp = {
                        "titulo": _cmp_datos["titulo"],
                        "columnas": _cmp_datos["columnas"],
                        "encabezados": {},
                        "secciones": {"tabla": True, "resumen": True, "kpis": False,
                                      "totales": False, "grafico": True},
                        "tipo_grafico": "comparacion",
                        "comparacion": _cmp_datos["comparacion"],
                        "filas_comparacion": _cmp_datos["filas"],
                        "tipo_reporte": "comparacion",
                    }
                    actualizar_conversacion(_conv_cmp["id"], estado="vista_previa",
                                            diseno=_diseno_cmp)
            _ta_cmp_limpio = {k: v for k, v in _ta_cmp_early.items()
                              if k != "es_comparacion"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_cmp_limpio, pregunta_pendiente=None)
            return {
                "success": True, "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": "Puedes descargarlo en PDF o Excel desde la vista previa.",
                "vista_previa": {
                    "titulo": _cmp_datos["titulo"],
                    "resumen": _cmp_datos["resumen"],
                    "columnas_visibles": _cmp_datos["columnas"],
                    "columnas": _cmp_datos["columnas"],
                    "encabezados": {},
                    "primeras_filas": _cmp_datos["filas"],
                    "totales": {},
                    "total_filas": len(_cmp_datos["filas"]),
                    "total_con_limite": len(_cmp_datos["filas"]),
                    "tipo_grafico": "comparacion",
                    "serie_grafico": {
                        "labels": _cmp_datos["comparacion"]["labels"],
                        "valores": _cmp_datos["comparacion"]["actual"],
                        "titulo": _cmp_datos["titulo"],
                    },
                    "comparacion": _cmp_datos["comparacion"],
                    "secciones": {"tabla": True, "resumen": True, "kpis": False,
                                  "totales": False, "grafico": True},
                    "periodo_inicio": _cmp_datos["inicio"],
                    "periodo_fin": _cmp_datos["fin"],
                },
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": len(_cmp_datos["filas"]),
                "totales": {}, "tiene_grafico": True,
                "log_id": _log_cmp if _log_cmp and _log_cmp > 0 else None,
            }

    # ── Comparación ya en vista previa: descarga directa, sin repetir la VP ────
    # El diseño guardado tiene la tabla y las dos series; no se reejecuta el SQL
    # de una conversación anterior ni se vuelve a abrir la tarjeta de vista previa.
    _conv_cmp_vp = conv if conv and conv.get("estado") in ("vista_previa", "generado") else None
    _diseno_cmp_vp = _diseno_desde_conversacion(_conv_cmp_vp)
    if _conv_cmp_vp and _es_diseno_comparacion(_diseno_cmp_vp):
        _desc_cmp_vp = _intencion_descarga(pregunta)
        _tn_cmp_vp = _qt(pregunta or "").strip().lower().rstrip(".!¡¿? ").lstrip("¿¡ ")
        _afirma_gen_cmp_vp = (
            _tn_cmp_vp in (_AFIRMATIVAS_VISTAPREVIA | _AFIRMATIVAS_RESPONDIDO)
            or _tn_cmp_vp in ("genéralo", "generalo", "hazlo", "adelante")
            or ("genera" in _tn_cmp_vp and "reporte" in _tn_cmp_vp)
        )
        _resp_cmp_vp_base = {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": "",
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False,
            "log_id": _conv_cmp_vp["log_id"],
        }
        if _desc_cmp_vp and not _desc_cmp_vp["formato"]:
            return {**_resp_cmp_vp_base, "respuesta": "¿En PDF o Excel?"}
        if (_desc_cmp_vp and _desc_cmp_vp["formato"]) or _afirma_gen_cmp_vp:
            _fmt_cmp_vp = (_desc_cmp_vp or {}).get("formato")
            _graf_cmp_vp = (_desc_cmp_vp or {}).get("grafico")
            if _graf_cmp_vp is None:
                _graf_cmp_vp = True
            _cols_cmp_vp, _filas_cmp_vp = _filas_comparacion_desde_diseno(_diseno_cmp_vp)
            if not _cols_cmp_vp or not _filas_cmp_vp:
                return {**_resp_cmp_vp_base,
                        "respuesta": "No encontré los datos de esa comparación. Hazla de nuevo."}
            _log_cmp_vp = get_log_by_id(_conv_cmp_vp["log_id"]) or {
                "id": _conv_cmp_vp["log_id"],
                "pregunta": _conv_cmp_vp.get("pregunta") or pregunta,
                "categoria": "comparacion",
                "explicacion": _diseno_cmp_vp.get("titulo") or "",
                "resumen": _diseno_cmp_vp.get("resumen") or "",
            }
            _log_cmp_vp = dict(_log_cmp_vp)
            _log_cmp_vp["categoria"] = "comparacion"
            _log_cmp_vp["explicacion"] = (
                _diseno_cmp_vp.get("titulo") or _log_cmp_vp.get("explicacion") or ""
            )
            _log_cmp_vp["resumen"] = (
                _diseno_cmp_vp.get("resumen") or _log_cmp_vp.get("resumen") or ""
            )
            try:
                _arch_cmp_vp = _generar_archivos_reporte(
                    _log_cmp_vp, context, _cols_cmp_vp, _filas_cmp_vp, max_rows,
                    diseno=_diseno_cmp_vp, incluir_grafico=_graf_cmp_vp,
                )
            except Exception as _e_cmp_gen:
                logger.error("descarga comparación: %s", _e_cmp_gen)
                return {**_resp_cmp_vp_base,
                        "respuesta": "No pude generar el archivo. Inténtalo de nuevo."}
            actualizar_conversacion(_conv_cmp_vp["id"], estado="generado",
                                    diseno=_diseno_cmp_vp)
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in
                             (((contexto_activo or {}).get("tema_activo") or {}).items())
                             if k != "es_comparacion"},
                pregunta_pendiente=None,
            )
            if _fmt_cmp_vp:
                _pref_cmp_vp = f"{_fmt_cmp_vp}_grafico" if _graf_cmp_vp else _fmt_cmp_vp
                _archivos_cmp_vp = {
                    f"{_pref_cmp_vp}_url": _arch_cmp_vp.get(f"{_pref_cmp_vp}_url"),
                    f"{_pref_cmp_vp}_nombre": _arch_cmp_vp.get(f"{_pref_cmp_vp}_nombre"),
                }
                _txt_cmp_vp = (
                    f"Listo. Tu reporte comparativo en {_fmt_cmp_vp.upper()} "
                    "está listo para descargar."
                )
            else:
                _archivos_cmp_vp = {
                    k: _arch_cmp_vp.get(k)
                    for k in ("excel_url", "excel_nombre", "pdf_url", "pdf_nombre",
                              "excel_grafico_url", "excel_grafico_nombre",
                              "pdf_grafico_url", "pdf_grafico_nombre")
                }
                _txt_cmp_vp = (
                    "Listo. Tu reporte comparativo está generado. Puedes descargarlo en PDF o Excel."
                )
            return {
                "success": True, "tipo_respuesta": "reporte_generado",
                "respuesta": _txt_cmp_vp,
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None, "columnas": [], "filas": [],
                "total_filas": 0, "totales": {},
                "tiene_grafico": bool(_arch_cmp_vp.get("excel_grafico_url")
                                      or _arch_cmp_vp.get("pdf_grafico_url")),
                "log_id": _conv_cmp_vp["log_id"],
                **_archivos_cmp_vp,
            }

    # ── Affirmativas / comandos de vista sobre el ÚLTIMO resultado ────────────
    # Debe ir ANTES del pre-check antiguo de "generar_reporte": un "sí" después
    # de "¿Las quieres ver en tabla?" nunca debe abrir la tarjeta de reporte con
    # datos de una consulta anterior.
    _ta_int = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
               if k != "reporte_conv"}
    _pend_raw_pend = (contexto_activo or {}).get("pregunta_pendiente")
    _pend_resultado = None
    _pend_intencion = None
    _pend_vago = None
    if _pend_raw_pend:
        try:
            _cand_pend = _json_global.loads(_pend_raw_pend)
            if isinstance(_cand_pend, dict):
                if _cand_pend.get("handler") == _PENDIENTE_RESULTADO_HANDLER:
                    _pend_resultado = _cand_pend
                elif _cand_pend.get("handler") == _PENDIENTE_INTENCION_GRAFICO_HANDLER:
                    _pend_intencion = _cand_pend
        except (TypeError, ValueError):
            pass
    if _pend_resultado:
        _resp_pend_resultado = _responder_pendiente_resultado(
            _pend_resultado, pregunta, context, start_time,
            tema_activo=_ta_int)
        if _resp_pend_resultado is not None:
            return _resp_pend_resultado

    # «los puedes comparar», «compáralo con el anterior», «pero por día»:
    # comparación directa en el chat, nunca vista previa de un reporte.
    _resp_cmp_seg = _respuesta_comparar_sobre_resultado(
        context, pregunta, _ta_int, _pend_resultado, start_time)
    if _resp_cmp_seg is not None:
        return _resp_cmp_seg

    # «el gráfico y la tabla» después de una comparación por chat: se vuelve a
    # dibujar esa comparación con su tabla de variación, sin abrir reportes.
    _ambos_cmp = _detectar_mostrar_ambos(pregunta, _ta_int)
    if _ambos_cmp and _ta_int.get("es_comparacion"):
        _lbl_cmp_a = _ta_int.get("label_a") or "Período A"
        _lbl_cmp_b = _ta_int.get("label_b") or "Período B"

        def _en_frase_ambos_cmp(valor):
            _txt = str(valor or "").strip()
            if not _txt:
                return _txt
            _bajo = _txt.lower()
            if _bajo.startswith("semana "):
                return "la " + _bajo
            if _bajo.startswith("mes "):
                return "el " + _bajo
            return _txt[:1].lower() + _txt[1:]

        _resp_ambos_cmp = (
            f"Aquí tienes el gráfico y la tabla de la comparación "
            f"entre {_en_frase_ambos_cmp(_lbl_cmp_a)} y "
            f"{_en_frase_ambos_cmp(_lbl_cmp_b)}. "
            "¿Quieres comparar con otro periodo?"
        )
        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "respuesta": _resp_ambos_cmp,
            # El frontend vuelve a pedir los datos (periodo_a/periodo_b) y
            # reemplaza el texto con respuesta_texto; sin este campo se perdía
            # el mensaje «Aquí tienes el gráfico y la tabla…».
            "respuesta_texto": _resp_ambos_cmp,
            # Marcador para que el frontend NO reemplace este texto al volver a
            # pedir los datos de periodo_a/periodo_b en `compararLibre()`.
            "texto_definitivo": True,
            "orden_mostrar": _ambos_cmp["orden"],
            "mostrar": "tabla_grafico",
            "mostrar_tabla": True,
            "tabla_libre": True,
            "inicio_a": _ta_int.get("fecha_inicio") or "",
            "fin_a": _ta_int.get("fecha_fin") or "",
            "inicio_b": _ta_int.get("inicio_b") or "",
            "fin_b": _ta_int.get("fin_b") or "",
            "fin_b_comparado": _ta_int.get("fin_b_comparado"),
            "label_a": _lbl_cmp_a,
            "label_b": _lbl_cmp_b,
            "granularidad": _ta_int.get("granularidad") or "mes",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": True,
            "log_id": None,
        }

    # ── Clientes nuevos: el usuario todavía no eligió el periodo ──────────────
    _pend_clientes_nuevos = None
    if _pend_raw_pend:
        try:
            _cand_cn = _json_global.loads(_pend_raw_pend)
            if (isinstance(_cand_cn, dict)
                    and _cand_cn.get("handler") == _PENDIENTE_CLIENTES_NUEVOS_HANDLER):
                _pend_clientes_nuevos = _cand_cn
        except (TypeError, ValueError):
            pass
    if _pend_clientes_nuevos and not accion and not _pend_intencion:
        _per_cn = _periodo_en_respuesta_vago(pregunta)
        _rango_cn = _rango_desde_etiqueta(_per_cn)
        if _rango_cn:
            _ini_cn, _fin_cn, _etq_cn = _rango_cn
            _con_grafico_cn = bool(
                _grafico_vago_resuelto
                or any(k in _qt(pregunta).lower() for k in (
                    "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
            )
            _resp_cn = _respuesta_clientes_nuevos(
                context, pregunta, _ini_cn, _fin_cn, _etq_cn, start_time,
                max_rows, _con_grafico_cn)
            if _con_grafico_cn and _resp_cn.get("columnas") and _resp_cn.get("filas"):
                _resp_cn["mostrar"] = "grafico"
                _resp_cn["tiene_grafico"] = True
                _resp_cn["grafico_tipo"] = (
                    "lineas" if str(_grafico_vago_resuelto).lower() in ("lineas", "lineal")
                    else "barras_h")
                _resp_cn["grafico_solicitado"] = True
            _ta_cn = _tema_activo_clientes_nuevos(_ta_int, _resp_cn)
            _pend_cn = _resp_cn.get("pendiente_resultado") or _armar_pendiente_resultado(
                _resp_cn, ["tabla", "comparacion"] if _con_grafico_cn
                else ["tabla", "grafico", "comparacion"],
                sujeto="los clientes nuevos", categoria="clientes_nuevos")
            upsert_contexto(context["user_id"], nuevo_turno={
                "pregunta": pregunta[:300],
                "resumen": _resp_cn.get("respuesta", "")[:300],
                "ts": datetime.now().isoformat(),
            }, tema_activo=_ta_cn,
                pregunta_pendiente=(_json_global.dumps(_pend_cn, ensure_ascii=False)
                                    if _pend_cn else None))
            return _resp_cn
        _txt_cn, _tbl_cn, _ops_cn = _pregunta_periodo_vago("clientes", "nuevos")
        return _resp_vaga(_txt_cn, _tbl_cn, _ops_cn)

    # ── Lista detallada de clientes (nombre, RUC/DNI, dirección, teléfono) ────
    _r_lista_det = _responder_lista_detallada_clientes(context, pregunta, start_time)
    if _r_lista_det is not None:
        return _r_lista_det

    # ── Conteo directo de clientes (sin periodo, sin tabla de una fila) ───────
    if _es_clientes_tengo(pregunta) and not accion and not _pend_intencion:
        return _respuesta_clientes_tengo(context, pregunta, start_time)

    # ── Clientes ganados/nuevos: siempre con periodo y base explicada ─────────
    if _es_clientes_nuevos(pregunta) and not accion and not _pend_intencion:
        _per_cn2 = _periodo_en_respuesta_vago(pregunta)
        _rango_cn2 = _rango_desde_etiqueta(_per_cn2)
        if _rango_cn2:
            _ini_cn2, _fin_cn2, _etq_cn2 = _rango_cn2
            _con_grafico_cn2 = bool(
                _grafico_vago_resuelto
                or any(k in _qt(pregunta).lower() for k in (
                    "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
            )
            _resp_cn2 = _respuesta_clientes_nuevos(
                context, pregunta, _ini_cn2, _fin_cn2, _etq_cn2, start_time,
                max_rows, _con_grafico_cn2)
            if _con_grafico_cn2 and _resp_cn2.get("columnas") and _resp_cn2.get("filas"):
                _resp_cn2["mostrar"] = "grafico"
                _resp_cn2["tiene_grafico"] = True
                _resp_cn2["grafico_tipo"] = (
                    "lineas" if str(_grafico_vago_resuelto).lower() in ("lineas", "lineal")
                    else "barras_h")
                _resp_cn2["grafico_solicitado"] = True
            _ta_cn2 = _tema_activo_clientes_nuevos(_ta_int, _resp_cn2)
            _pend_cn2 = _resp_cn2.get("pendiente_resultado") or _armar_pendiente_resultado(
                _resp_cn2, ["tabla", "comparacion"] if _con_grafico_cn2
                else ["tabla", "grafico", "comparacion"],
                sujeto="los clientes nuevos", categoria="clientes_nuevos")
            upsert_contexto(context["user_id"], nuevo_turno={
                "pregunta": pregunta[:300],
                "resumen": _resp_cn2.get("respuesta", "")[:300],
                "ts": datetime.now().isoformat(),
            }, tema_activo=_ta_cn2,
                pregunta_pendiente=(_json_global.dumps(_pend_cn2, ensure_ascii=False)
                                    if _pend_cn2 else None))
            return _resp_cn2
        _txt_cn2, _tbl_cn2, _ops_cn2 = _pregunta_periodo_vago("clientes", "nuevos")
        upsert_contexto(context["user_id"], nuevo_turno={
            "pregunta": pregunta[:300], "respuesta": _txt_cn2[:300],
            "ts": datetime.now().isoformat(),
        }, tema_activo=_ta_int,
            pregunta_pendiente=_json_global.dumps({
                "handler": _PENDIENTE_CLIENTES_NUEVOS_HANDLER,
            }, ensure_ascii=False))
        return _resp_vaga(_txt_cn2, _tbl_cn2, _ops_cn2)

    # ── Cambio de tipo del gráfico ya mostrado (sin volver al menú de temas) ───
    _tipo_cambio = _tipo_cambio_grafico(pregunta)
    _agregar_grafico_sin_tipo = bool(
        not _tipo_cambio and _pide_agregar_grafico(pregunta))
    if _agregar_grafico_sin_tipo:
        _tipo_cambio = "lineas"
    _ta_cmp_act = ((contexto_activo or {}).get("tema_activo") or {})
    if (_tipo_cambio and not accion and not _pend_intencion
            and not _es_anio(pregunta) and not _es_clientes_nuevos(pregunta)
            and not _ta_cmp_act.get("es_comparacion")):
        _conv_cg = get_conversacion_activa(context["user_id"])
        if _conv_cg and _conv_cg.get("sql_generado"):
            try:
                _cg_cols, _cg_rows = _revalidar_y_ejecutar(
                    _conv_cg["sql_generado"], context, max_rows, pregunta)
                if _cg_rows:
                    _cg_elapsed = round((time.time() - start_time) * 1000, 2)
                    _cg_tot = calcular_totales_y_kpis(_cg_cols, _cg_rows)
                    _cg_log = log_query(
                        user_id=context["user_id"], username=context["username"],
                        sucursal_id=context["sucursal_id"], pregunta=pregunta,
                        sql_generado=_conv_cg["sql_generado"], estado="OK",
                        filas_devueltas=len(_cg_rows),
                        tiempo_ejecucion_ms=_cg_elapsed,
                        categoria=_conv_cg.get("categoria") or "",
                        explicacion=_conv_cg.get("explicacion") or "",
                        resumen=_conv_cg.get("resumen") or "",
                    )
                    if _cg_log and _cg_log > 0:
                        crear_conversacion(context["user_id"], _cg_log)
                    _serie_cg = _preparar_serie_grafico(
                        _cg_cols, _cg_rows, _tipo_cambio,
                        _conv_cg.get("categoria") or "")
                    if _serie_cg is None:
                        # Sin serie dibujable no se dice «agregué el gráfico».
                        _cg_cols_out, _cg_rows_out = _cg_cols, _cg_rows
                        _cg_tipo_out, _cg_etq, _cg_val = "ninguno", None, None
                        _cg_aviso = ""
                        _cg_tiene = False
                        _cg_mostrar = "texto"
                        _cg_resp = (
                            "Esta lista no tiene montos ni cantidades para "
                            "graficar. Dime qué columna quieres comparar o "
                            "pide el total por cliente. ¿Lo dejamos en tabla?"
                        )
                    else:
                        (_cg_cols_out, _cg_rows_out, _cg_tipo_out,
                         _cg_etq, _cg_val, _cg_aviso) = _serie_cg
                        _cg_tiene = True
                        _cg_mostrar = "grafico"
                        _cg_txt_tipo = ("barras horizontales"
                                        if _cg_tipo_out == "barras_h" else "líneas")
                        if _agregar_grafico_sin_tipo:
                            _cg_resp = (
                                f"Listo, agregué el gráfico de {_cg_txt_tipo}. "
                                f"{_cg_aviso}¿Lo comparo con el periodo anterior "
                                "o lo dejo en tabla?"
                            )
                        else:
                            _cg_resp = (
                                f"Listo, el gráfico ahora está en {_cg_txt_tipo}. "
                                f"{_cg_aviso}¿Lo comparo con el periodo anterior "
                                "o lo dejo en tabla?"
                            )
                    _ta_cg = {k: v for k, v in (
                        (contexto_activo or {}).get("tema_activo") or {}).items()
                        if k != "reporte_conv"}
                    upsert_contexto(
                        context["user_id"],
                        nuevo_turno={"pregunta": pregunta[:300],
                                     "resumen": _cg_resp[:300],
                                     "ts": datetime.now().isoformat()},
                        tema_activo=_ta_cg, pregunta_pendiente=None,
                    )
                    return {
                        "success": True, "tipo_respuesta": "consulta",
                        "pregunta": pregunta,
                        "respuesta": _cg_resp,
                        "explicacion": _conv_cg.get("explicacion") or "",
                        "mostrar": _cg_mostrar, "mostrar_tabla": not _cg_tiene,
                        "ofrecer_reporte": False, "sugerencia": None,
                        "puede_generar_reporte": False,
                        "plantilla_disponible": None,
                        "columnas": _cg_cols_out, "filas": _cg_rows_out,
                        "total_filas": len(_cg_rows_out), "totales": _cg_tot,
                        "tiene_grafico": _cg_tiene, "grafico_tipo": _cg_tipo_out,
                        "grafico_etiqueta": _cg_etq, "grafico_valor": _cg_val,
                        "grafico_solicitado": _cg_tiene, "log_id": _cg_log,
                        "tiempo_ms": _cg_elapsed,
                        "sucursal": context.get("sucursal_nombre") or "",
                        "max_rows_alcanzado": len(_cg_rows) >= max_rows,
                        "columnas_opcionales": [],
                        "preguntas_relacionadas": [], "opciones": None,
                    }
            except Exception as _e_cg:
                logger.warning("Cambio de gráfico early falló: %s", _e_cg)

    # ── Flujo completo de la intención de gráfico ──────────────────────────────
    # Va antes de las ramas de clientes/periodo sueltos: mientras el menú del
    # gráfico está abierto, cualquier respuesta pertenece a ese menú.
    if _pend_intencion:
        _fi = _pend_intencion.get("fase") or "tema"
        _tema_i = _pend_intencion.get("tema")
        _opcion_i = _pend_intencion.get("opcion")
        _tipo_i = str(_pend_intencion.get("tipo_grafico") or "").strip()

        def _grabar_i(fase, texto_resp, tema=None, opcion=None, tipo=None):
            _pend_i = {
                "handler": _PENDIENTE_INTENCION_GRAFICO_HANDLER,
                "fase": fase, "tema": tema, "opcion": opcion,
                "tipo_grafico": tipo or _tipo_i or "",
            }
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300],
                             "respuesta": (texto_resp or "")[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_int,
                pregunta_pendiente=_json_global.dumps(_pend_i, ensure_ascii=False),
            )
            log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado="", estado="OK", categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )
            return _pend_i

        def _tipo_default_i(tema):
            return "barras_h" if tema in _GRAFICO_NOMBRES else "lineas"

        def _iniciar_tema_i(tema, tipo, aviso=None):
            _tipo_final = tipo or _tipo_default_i(tema)
            _sub = _GRAFICO_SUBOPCIONES.get(tema) or ()
            if _sub:
                _txt, _tbl, _ops = _respuesta_subopciones_grafico(tema)
                if aviso:
                    _txt = f"{aviso} {_txt}"
                _grabar_i("subopcion", _txt, tema=tema, tipo=_tipo_final)
                return _resp_vaga(_txt, _tbl, _ops)
            _opcion = _GRAFICO_OPCION_DEFAULT.get(tema) or "resumen"
            _txt, _tbl, _ops = _respuesta_periodo_grafico(tema)
            if aviso:
                _txt = f"{aviso} {_txt}"
            _grabar_i("periodo", _txt, tema=tema, opcion=_opcion, tipo=_tipo_final)
            return _resp_vaga(_txt, _tbl, _ops)

        def _resolver_i(tema, opcion, periodo, tipo):
            _tipo_final = tipo or _tipo_default_i(tema)
            _pregunta_concreta = _pregunta_concreta_vaga(tema, opcion, periodo or "")
            _pend_resolver = {
                "handler": "tema_vago", "tema": tema, "opcion": opcion,
                "grafico": True, "tipo_grafico": _tipo_final,
            }
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "respuesta": "",
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_int,
                pregunta_pendiente=_json_global.dumps(_pend_resolver, ensure_ascii=False),
            )
            return _pregunta_concreta, _pend_resolver

        # El usuario pidió ver el menú otra vez.
        if _es_pedir_opciones(pregunta):
            _txt, _tbl, _ops = _respuesta_opciones_grafico()
            _grabar_i("tema", _txt)
            return _resp_vaga(_txt, _tbl, _ops)

        # Todavía espera elegir el tema (1..7).
        if _fi == "tema":
            _tema_elegido = (_tema_grafico_desde_texto(pregunta)
                             or _detectar_tema_vago(pregunta))
            if not _tema_elegido:
                _txt, _tbl, _ops = _respuesta_opciones_grafico(
                    "No entendí, elige un número del 1 al 7")
                _grabar_i("tema", _txt)
                return _resp_vaga(_txt, _tbl, _ops)
            _tipo_elegido = (_detectar_tipo_grafico(pregunta) or _tipo_i
                             or _tipo_default_i(_tema_elegido))
            return _iniciar_tema_i(_tema_elegido, _tipo_elegido)

        # Ya hay tema: puede elegir subopción, dar el periodo o cambiar de tema.
        _tipo_actual = (_detectar_tipo_grafico(pregunta) or _tipo_i
                        or _tipo_default_i(_tema_i))
        _periodo_i = _periodo_en_respuesta_vago(pregunta)
        _opcion_sub = _opcion_submenu_grafico(_tema_i, pregunta)
        _tema_nombrado = (_tema_grafico_desde_texto(pregunta)
                          or _detectar_tema_vago(pregunta))
        _num_periodo = _periodo_desde_opcion(pregunta)
        if (_tema_nombrado and _tema_nombrado != _tema_i
                and not _opcion_sub and not _num_periodo):
            _nombre = _tema_nombrado.replace("_", " ")
            return _iniciar_tema_i(
                _tema_nombrado, _tipo_actual,
                aviso=f"Listo, cambiamos a {_nombre}.")

        if _fi == "subopcion":
            if not _opcion_sub:
                # Nombrar el mismo tema toma su opción principal; no se repite
                # la pregunta anterior ni se vuelve a ventas.
                if _tema_nombrado == _tema_i:
                    _opcion_sub = _GRAFICO_OPCION_DEFAULT.get(_tema_i)
                else:
                    _txt, _tbl, _ops = _respuesta_subopciones_grafico(_tema_i)
                    _aviso = ("No entendí, elige un número del 1 al "
                              + str(len(_GRAFICO_SUBOPCIONES[_tema_i])) + ".")
                    _grabar_i("subopcion", _aviso, tema=_tema_i, tipo=_tipo_actual)
                    return _resp_vaga(_aviso + " " + _txt, _tbl, _ops)
            if _opcion_sub in _GRAFICO_SIN_PERIODO:
                pregunta, _pend_vago = _resolver_i(
                    _tema_i, _opcion_sub, "", _tipo_actual)
            else:
                _txt, _tbl, _ops = _respuesta_periodo_grafico(_tema_i)
                _grabar_i("periodo", _txt, tema=_tema_i,
                          opcion=_opcion_sub, tipo=_tipo_actual)
                return _resp_vaga(_txt, _tbl, _ops)
        else:
            if not _periodo_i and not _num_periodo:
                _txt, _tbl, _ops = _respuesta_periodo_grafico(_tema_i)
                if _detectar_tipo_grafico(pregunta):
                    _aviso = ("Listo, el gráfico será en "
                              + ("barras horizontales" if _tipo_actual == "barras_h"
                                 else "líneas") + ".")
                else:
                    _aviso = "No entendí, elige una opción."
                _grabar_i("periodo", _aviso, tema=_tema_i,
                          opcion=_opcion_i, tipo=_tipo_actual)
                return _resp_vaga(_aviso + " " + _txt, _tbl, _ops)
            pregunta, _pend_vago = _resolver_i(
                _tema_i, _opcion_i or _GRAFICO_OPCION_DEFAULT.get(_tema_i),
                _periodo_i, _tipo_actual)

        _pend_intencion = None

    # ── Intención suelta de gráfico: se memoriza antes de preguntar el tema ────
    _conv_activa_ig = get_conversacion_activa(context["user_id"])
    if (not _pend_intencion and _es_solo_intencion_grafico(pregunta)
            and (_pedido_nuevo_detectado
                 or not (_conv_activa_ig and _conv_activa_ig.get("sql_generado")))):
        _txt_int, _tbl_int, _ops_int = _respuesta_opciones_grafico()
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "respuesta": _txt_int[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_int,
            pregunta_pendiente=_json_global.dumps({
                "handler": _PENDIENTE_INTENCION_GRAFICO_HANDLER,
                "tipo_grafico": _detectar_tipo_grafico(pregunta),
            }, ensure_ascii=False),
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _resp_vaga(_txt_int, _tbl_int, _ops_int)

    # ── Python-first: temas vagos ("ventas", "clientes", ...) antes de Gemini ─
    # El usuario solo nombró un tema: se pregunta qué quiere ver, sin filas ni
    # datos. La elección se guarda en pregunta_pendiente para el siguiente turno.
    import json as _json_vago
    _pend_raw_vago = (contexto_activo or {}).get("pregunta_pendiente")
    _pend_vago_leido = None
    if _pend_raw_vago:
        try:
            _cand_vago = _json_vago.loads(_pend_raw_vago)
            if (isinstance(_cand_vago, dict)
                    and _cand_vago.get("handler") == "tema_vago"):
                _pend_vago_leido = _cand_vago
        except (TypeError, ValueError):
            _pend_vago_leido = None
    # El flujo del gráfico ya puede haber dejado un pendiente resuelto arriba.
    if _pend_vago is None:
        _pend_vago = _pend_vago_leido

    _norm_vago = _re.sub(r"\s+", " ", _qt(pregunta).strip().lower())
    _es_reporte_vago = any(kw in _norm_vago for kw in _REPORTE_KEYWORDS)
    _ta_vago = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                if k != "reporte_conv"}

    def _guardar_turno_vago(texto_resp: str, pendiente: dict | None,
                            tema_resp: dict | None = None) -> None:
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "respuesta": (texto_resp or "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=tema_resp if tema_resp is not None else _ta_vago,
            pregunta_pendiente=(_json_vago.dumps(pendiente, ensure_ascii=False)
                                if pendiente else None),
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )

    # La intención de gráfico ya se resolvió arriba, en su propio flujo.

    _vago_resuelto = False
    _grafico_vago_resuelto = ""
    # Reporte/acción, pregunta completa o cambio de tema: el pendiente se descarta.
    # Si el pendiente ya trae un gráfico pedido, una frase como "dame los mejores
    # clientes" no debe descartarlo: solo añade el tema.
    # Un número suelto elige una opción del menú, NO cambia de tema: «ventas»
    # → «3» es «resumen de ventas de este mes», no «clientes».
    _tema_nuevo_vago = (None if _numero_opcion(pregunta, 7) is not None
                        else _detectar_tema_vago(pregunta))
    if _pend_vago and (
            _es_reporte_vago or accion
            or (_es_pregunta_completa_vaga(pregunta) and not _pend_vago.get("grafico"))
            or (_tema_nuevo_vago and _tema_nuevo_vago != _pend_vago.get("tema"))):
        upsert_contexto(context["user_id"], nuevo_turno=None,
                        tema_activo=_ta_vago, pregunta_pendiente=None)
        _pend_vago = None

    if _pend_vago:
        _grupo_pend = _pend_vago.get("tema")
        if _grupo_pend not in _VAGO_OPCIONES:
            _pend_vago = None
        elif _es_pedir_opciones(pregunta):
            _txt_ops, _tbl_ops, _ops_ops = _respuesta_opciones_vago(
                _grupo_pend, _periodo_en_respuesta_vago(pregunta) or "")
            _guardar_turno_vago(_txt_ops, _pend_vago)
            return _resp_vaga(_txt_ops, _tbl_ops, _ops_ops)
        else:
            _n_opcion = _numero_opcion(
                pregunta, len(_VAGO_OPCIONES.get(_grupo_pend, ())))
            _opcion_num = None
            # Un número del menú de periodo («3» = este mes) NO es la opción
            # temática con el mismo número («comparación»).
            if _n_opcion is not None and not _periodo_desde_opcion(pregunta):
                _opcion_num = _VAGO_OPCIONES[_grupo_pend][_n_opcion - 1][0]
            _opcion_vago = (_opcion_num or _pend_vago.get("opcion")
                            or _detectar_opcion_vago(pregunta, _grupo_pend))
            _periodo_vago = _periodo_en_respuesta_vago(pregunta)
            if _periodo_vago in ("mes_especifico", "rango"):
                _txt_extra = (
                    "¿Qué mes? (ej.: octubre)"
                    if _periodo_vago == "mes_especifico"
                    else "¿Del qué día al qué día? (ej.: del 1 al 15 de noviembre)"
                )
                _guardar_turno_vago(_txt_extra, {
                    "handler": "tema_vago", "tema": _grupo_pend,
                    "opcion": _opcion_vago,
                    "grafico": bool(_pend_vago.get("grafico")),
                    "tipo_grafico": _pend_vago.get("tipo_grafico") or "",
                })
                return _resp_vaga(_txt_extra)

            # Si en este turno pide "grafico de barras", actualiza el tipo sin
            # perder la intención de gráfico guardada en el turno anterior.
            _tipo_grafico_vago = (_detectar_tipo_grafico(pregunta)
                                  or _pend_vago.get("tipo_grafico") or "")
            _con_grafico_vago = bool(_pend_vago.get("grafico"))
            _validas_pend = {op for op, _, _ in _VAGO_OPCIONES[_grupo_pend]}

            # "de noviembre" (solo periodo) se entiende como resumen de ese periodo.
            if (not _opcion_vago and _periodo_vago
                    and "resumen" in _validas_pend):
                _opcion_vago = "resumen"

            if not _opcion_vago:
                _txt_ops, _tbl_ops, _ops_ops = _respuesta_opciones_vago(_grupo_pend)
                _txt_vago = "No entendí esa opción. " + _txt_ops
                _guardar_turno_vago(_txt_vago, {
                    "handler": "tema_vago", "tema": _grupo_pend,
                    "opcion": None, "confundido": True,
                })
                return _resp_vaga(_txt_vago, _tbl_ops, _ops_ops)

            if _grupo_pend == "ventas" and _opcion_vago == "credito":
                _resp_cr_vago = _respuesta_credito_pendiente_vago(
                    context, max_rows, start_time)
                _pend_cr_vago = _armar_pendiente_resultado(
                    _resp_cr_vago, ["tabla"],
                    sujeto="las ventas al crédito por cobrar", categoria="ventas")
                _guardar_turno_vago(_resp_cr_vago.get("respuesta", ""), _pend_cr_vago)
                return _resp_cr_vago

            _sin_periodo_vago = _opcion_vago in _VAGO_SIN_PERIODO.get(_grupo_pend, ())
            if not _periodo_vago and not _sin_periodo_vago:
                _txt_vago, _tbl_vago, _ops_vago = _pregunta_periodo_vago(
                    _grupo_pend, _opcion_vago)
                _guardar_turno_vago(_txt_vago, {
                    "handler": "tema_vago", "tema": _grupo_pend,
                    "opcion": _opcion_vago,
                    "grafico": _con_grafico_vago,
                    "tipo_grafico": _tipo_grafico_vago,
                })
                return _resp_vaga(_txt_vago, _tbl_vago, _ops_vago)

            if _grupo_pend == "clientes" and _opcion_vago == "mas_compran":
                _resp_top_vago = _respuesta_top_clientes_vago(
                    context, max_rows, start_time, _periodo_vago or "",
                    con_grafico=_con_grafico_vago,
                    tipo_grafico=_tipo_grafico_vago or "lineas",
                    limite=_detectar_limite_pedido(pregunta) or 10)
                _pend_top_vago = _resp_top_vago.get("pendiente_resultado") or _armar_pendiente_resultado(
                    _resp_top_vago, ["tabla", "comparacion"] if _con_grafico_vago
                    else ["tabla", "grafico", "comparacion"],
                    sujeto="los clientes que más compraron", categoria="clientes")
                _ta_top = {k: v for k, v in _ta_vago.items() if k != "reporte_conv"}
                _ta_top.update({
                    "categoria": "clientes", "sql": _resp_top_vago.get("sql") or "",
                    "periodo": _resp_top_vago.get("periodo") or "",
                    "periodo_etiqueta": _resp_top_vago.get("periodo_etiqueta") or "",
                    "fecha_inicio": _resp_top_vago.get("fecha_inicio") or "",
                    "fecha_fin": _resp_top_vago.get("fecha_fin") or "",
                    "idclientes": _resp_top_vago.get("idclientes") or [],
                })
                _guardar_turno_vago(_resp_top_vago.get("respuesta", ""),
                                    _pend_top_vago, tema_resp=_ta_top)
                return _resp_top_vago

            if _grupo_pend == "clientes" and _opcion_vago in ("nuevos", "total"):
                if _opcion_vago == "nuevos":
                    _rango_cn4 = _rango_desde_etiqueta(_periodo_vago)
                    if not _rango_cn4:
                        _txt_cn4, _tbl_cn4, _ops_cn4 = _respuesta_periodo_grafico("clientes")
                        _guardar_turno_vago(_txt_cn4, _pend_vago)
                        return _resp_vaga(_txt_cn4, _tbl_cn4, _ops_cn4)
                    _resp_cn4 = _respuesta_clientes_nuevos(
                        context, pregunta, _rango_cn4[0], _rango_cn4[1],
                        _rango_cn4[2], start_time, max_rows, _con_grafico_vago)
                else:
                    _resp_cn4 = _respuesta_clientes_tengo(
                        context, "cuantos clientes tengo", start_time)
                if (_con_grafico_vago and _resp_cn4.get("columnas")
                        and _resp_cn4.get("filas")):
                    _resp_cn4["mostrar"] = "grafico"
                    _resp_cn4["tiene_grafico"] = True
                    _resp_cn4["grafico_tipo"] = (
                        "lineas" if str(_tipo_grafico_vago).lower() in ("lineas", "lineal")
                        else "barras_h")
                    _resp_cn4["grafico_solicitado"] = True
                _ta_cn4 = _tema_activo_clientes_nuevos(_ta_vago, _resp_cn4)
                _pend_cn4 = _resp_cn4.get("pendiente_resultado") or _armar_pendiente_resultado(
                    _resp_cn4, ["tabla", "comparacion"] if _con_grafico_vago
                    else ["tabla", "grafico", "comparacion"],
                    sujeto="los clientes nuevos", categoria="clientes_nuevos")
                if _pend_cn4:
                    _guardar_turno_vago(_resp_cn4.get("respuesta", ""), _pend_cn4,
                                        tema_resp=_ta_cn4)
                return _resp_cn4

            if _grupo_pend == "ventas" and _opcion_vago == "productos":
                _resp_tp_vago = _respuesta_top_productos_vago(
                    context, max_rows, start_time, _periodo_vago or "",
                    limite=_detectar_limite_pedido(pregunta) or 10)
                _pend_tp_vago = _armar_pendiente_resultado(
                    _resp_tp_vago, ["tabla", "grafico", "comparacion"],
                    sujeto="los productos más vendidos", categoria="productos")
                _guardar_turno_vago(_resp_tp_vago.get("respuesta", ""), _pend_tp_vago)
                return _resp_tp_vago

            pregunta = _pregunta_concreta_vaga(
                _grupo_pend, _opcion_vago, _periodo_vago or "")
            _guardar_turno_vago("", None)
            _pend_vago = None
            _vago_resuelto = True
            # La petición de gráfico se hizo antes de concretar la pregunta;
            # conservarla aquí evita que se pierda al reescribir el texto.
            _grafico_vago_resuelto = _tipo_grafico_vago or "lineas"

    # ── Año completo (hasta hoy), con tabla mensual y gráfico si se pidió ─────
    # Se coloca después del flujo vagos para que "gráfico → ventas → todo el año"
    # llegue aquí con la intención de gráfico ya resuelta.
    if (_es_anio(pregunta) and not accion
            and (not _es_reporte_vago or _es_resumen(pregunta))
            and not _es_clientes_nuevos(pregunta_original)):
        _con_grafico_anual = bool(
            _grafico_vago_resuelto
            or any(k in _qt(pregunta_original).lower() for k in (
                "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
        )
        return _respuesta_resumen_anual(
            context, pregunta, max_rows, start_time, _con_grafico_anual)

    # Ranking de clientes: «compró más» va por MONTO; «hizo más compras»
    # va por NÚMERO de compras. Sin periodo en la frase se reutiliza el
    # periodo activo (el usuario sigue hablando de los mismos datos).
    _rank_mc = (_es_ranking_clientes(pregunta_original)
                or ("monto" if _es_mejores_clientes(pregunta_original) else None))
    if (not _pend_vago and not _vago_resuelto and not accion
            and not _es_reporte_vago and _rank_mc):
        _per_mc = _periodo_en_respuesta_vago(pregunta)
        if not _per_mc:
            _ta_rank = ((contexto_activo or {}).get("tema_activo") or {})
            _per_mc = (_ta_rank.get("periodo_etiqueta")
                       or _ta_rank.get("periodo") or None)
        if not _per_mc:
            _txt_mc, _tbl_mc, _ops_mc = _pregunta_periodo_vago(
                "clientes", "mas_compran")
            _guardar_turno_vago(_txt_mc, {
                "handler": "tema_vago", "tema": "clientes", "opcion": "mas_compran",
            })
            return _resp_vaga(_txt_mc, _tbl_mc, _ops_mc)
        _por_cantidad_mc = _rank_mc == "cantidad"
        _resp_mc = _respuesta_top_clientes_vago(
            context, max_rows, start_time, _per_mc,
            por_cantidad=_por_cantidad_mc,
            limite=_detectar_limite_pedido(pregunta_original) or 10)
        _pend_mc = _resp_mc.get("pendiente_resultado") or _armar_pendiente_resultado(
            _resp_mc, ["tabla", "grafico", "comparacion"],
            sujeto=("los clientes que hicieron más compras" if _por_cantidad_mc
                    else "los clientes que más compraron"), categoria="clientes")
        _ta_mc = {k: v for k, v in _ta_vago.items() if k != "reporte_conv"}
        _ta_mc.update({
            "categoria": "clientes", "sql": _resp_mc.get("sql") or "",
            "periodo": _resp_mc.get("periodo") or "",
            "periodo_etiqueta": _resp_mc.get("periodo_etiqueta") or "",
            "fecha_inicio": _resp_mc.get("fecha_inicio") or "",
            "fecha_fin": _resp_mc.get("fecha_fin") or "",
            "idclientes": _resp_mc.get("idclientes") or [],
        })
        _guardar_turno_vago(_resp_mc.get("respuesta", ""), _pend_mc,
                            tema_resp=_ta_mc)
        return _resp_mc

    # ── Python-first: top de productos (F2) ──────────────────────────────────
    _r_top_prod = _responder_top_productos(
        context, pregunta, pregunta_original, accion, max_rows,
        start_time, _norm_vago, _es_reporte_vago, _ta_vago)
    if _r_top_prod is not None:
        return _r_top_prod

    # ── Python-first: ventas por vendedor (F3) ───────────────────────────────
    _r_vendedor = _responder_ventas_vendedor(
        context, accion, pregunta_original, _es_reporte_vago,
        max_rows, start_time)
    if _r_vendedor is not None:
        return _r_vendedor

    if (not _pend_vago and not _vago_resuelto and not accion
            and not _es_reporte_vago):
        _tema_vago = _detectar_tema_vago(pregunta)
        if _tema_vago:
            _txt_vago, _tbl_vago, _ops_vago = _respuesta_opciones_vago(_tema_vago)
            _guardar_turno_vago(_txt_vago, {
                "handler": "tema_vago", "tema": _tema_vago, "opcion": None,
            })
            return _resp_vaga(_txt_vago, _tbl_vago, _ops_vago)

    # ── Python-first: crédito pendiente (F4) ─────────────────────────────────
    _r_credito = _responder_credito_pendiente(
        context, pregunta, accion, max_rows, start_time,
        _es_reporte_vago, _pend_vago, _ta_vago)
    if _r_credito is not None:
        return _r_credito

    # ── Python-first: notas de crédito emitidas (F5) ─────────────────────────
    _r_nc = _responder_nc_emitida(
        context, pregunta, accion, max_rows, start_time,
        _es_reporte_vago, _pend_vago, _ta_vago)
    if _r_nc is not None:
        return _r_nc

    # ── Python-first: cobranzas (F6) ─────────────────────────────────────────
    _r_cobranza = _responder_cobranza(
        context, pregunta, accion, max_rows, start_time,
        _es_reporte_vago, _pend_vago, _ta_vago)
    if _r_cobranza is not None:
        return _r_cobranza

    # ── Python-first: periodos simples (sin llamar a Gemini) ────────────────
    _r_periodo_simple = _responder_periodo_simple(
        context, pregunta, pregunta_original, contexto_activo,
        accion, max_rows, start_time, _grafico_vago_resuelto)
    if _r_periodo_simple is not None:
        return _r_periodo_simple

    # ── Python-first: "últimas N ventas/compras/clientes" ────────────────────
    _r_ultimas = _responder_ultimas_n(context, pregunta, contexto_activo, max_rows, start_time)
    if _r_ultimas is not None:
        return _r_ultimas

    # ── Pre-checks Python (cancelar / plantilla) antes de llamar a Gemini ────
    _norm_pre = pregunta.strip().lower().rstrip(".")

    _ta_cancel_check = (contexto_activo or {}).get("tema_activo") or {}
    if _norm_pre in _CANCELAR and (conv or _ta_cancel_check.get("reporte_conv")):
        if conv:
            actualizar_conversacion(conv["id"], estado="cancelado")
        if "reporte_conv" in _ta_cancel_check:
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo={k: v for k, v in _ta_cancel_check.items() if k != "reporte_conv"},
                            pregunta_pendiente=None)
        return {
            "success": True,
            "tipo_respuesta": "cancelado",
            "respuesta": "Entendido, cancelé el reporte. ¿En qué más puedo ayudarte?",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": conv["log_id"] if conv else None,
        }

    # ── Parte 2: descarga y plantillas por texto (después de la vista previa) ──
    def _resp_texto_p2(texto: str, log_id=None) -> dict:
        return {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": texto,
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False,
            "log_id": log_id,
        }

    def _diseno_conv_p2(conversacion: dict) -> dict | None:
        if not conversacion.get("diseno_json"):
            return None
        try:
            return _json.loads(conversacion["diseno_json"])
        except Exception:
            return None

    _ta_p2 = (contexto_activo or {}).get("tema_activo") or {}
    _pendiente_nombre_pt = _ta_p2.get("guardar_plantilla_pendiente")

    # (a) Flujo de guardado de plantilla: confirmación → nombre → guardado
    # El guardado de plantilla tiene prioridad aunque quede estado de wizard activo.
    if isinstance(_pendiente_nombre_pt, dict):
        _log_pt_actual = conv["log_id"] if conv else None
        _nombre_pt = pregunta.strip().strip('"«»').strip()[:60]
        _norm_pt = _qt(_nombre_pt.lower())
        if not _nombre_pt or any(w in _norm_pt for w in ("cancela", "cancelar", "olvidalo")):
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in _ta_p2.items()
                             if k != "guardar_plantilla_pendiente"},
                pregunta_pendiente=None,
            )
            return _resp_texto_p2("No guardé la plantilla. Dime «guárdalo como plantilla» si quieres intentarlo de nuevo.",
                                  _log_pt_actual)
        _afirma_pt = _norm_pt in (_AFIRMATIVAS_RESPONDIDO | _AFIRMATIVAS_VISTAPREVIA)
        if _afirma_pt and not _pendiente_nombre_pt.get("solicitado_nombre"):
            # El usuario confirmó: ahora sí pedimos el nombre (flujo tras "en excel").
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta,
                             "respuesta": "¿Qué nombre le pongo a la plantilla?"},
                tema_activo={**_ta_p2, "guardar_plantilla_pendiente": {
                    **_pendiente_nombre_pt, "solicitado_nombre": True}},
                pregunta_pendiente=None,
            )
            return _resp_texto_p2("¿Qué nombre le pongo a la plantilla?", _log_pt_actual)
        _diseno_guardar = dict(_pendiente_nombre_pt.get("diseno") or {})
        _diseno_guardar["titulo"] = _nombre_pt
        _id_pt = guardar_o_actualizar_plantilla(
            user_id=context["user_id"],
            categoria=_pendiente_nombre_pt.get("categoria") or "",
            firma=_pendiente_nombre_pt.get("firma") or "",
            nombre=_limpiar_titulo_plantilla(_nombre_pt),
            diseno=_diseno_guardar,
            pregunta=_pendiente_nombre_pt.get("pregunta") or "",
        )
        upsert_contexto(
            context["user_id"], nuevo_turno=None,
            tema_activo={k: v for k, v in _ta_p2.items()
                         if k != "guardar_plantilla_pendiente"},
            pregunta_pendiente=None,
        )
        _msg_pt = (f"Guardé la plantilla «{_nombre_pt}». Puedes usarla diciendo «usa mi plantilla {_nombre_pt}»."
                   if _id_pt and _id_pt > 0
                   else "No pude guardar la plantilla. Inténtalo de nuevo.")
        return _resp_texto_p2(_msg_pt, _log_pt_actual)

    # (b) "guárdalo como plantilla" → pedir el nombre
    _pide_guardar_pt = any(k in _qt(pregunta.lower()) for k in (
        "guarda lo como plantilla", "guardalo como plantilla",
        "guardar como plantilla", "guárdalo como plantilla",
        "guarda como plantilla", "salvalo como plantilla",
    ))
    if (_pide_guardar_pt and conv and conv.get("estado") in ("vista_previa", "generado")
            and not isinstance(_ta_p2.get("reporte_conv"), dict)):
        _cols_pt = []
        try:
            _log_pt = get_log_by_id(conv["log_id"])
            if _log_pt:
                _cols_pt, _ = _revalidar_y_ejecutar(_log_pt["sql_generado"], context, max_rows)
        except Exception:
            _cols_pt = []
        if not _cols_pt:
            _cols_pt = list((_diseno_conv_p2(conv) or {}).get("columnas") or [])
        _diseno_pt = _diseno_conv_p2(conv) or diseno_por_defecto(
            "", _cols_pt, conv.get("explicacion") or ""
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta,
                         "respuesta": "¿Qué nombre le pongo a la plantilla?"},
            tema_activo={**_ta_p2, "guardar_plantilla_pendiente": {
                "firma": "|".join(sorted(_cols_pt)),
                "categoria": _log_pt.get("categoria") or "" if _log_pt else "",
                "diseno": _diseno_pt,
                "pregunta": _log_pt.get("pregunta") or "" if _log_pt else "",
                "solicitado_nombre": True,
            }},
            pregunta_pendiente=None,
        )
        return _resp_texto_p2("¿Qué nombre le pongo a la plantilla?", conv["log_id"])

    # (c) "usa mi plantilla X" → aplicar el diseño guardado a la consulta activa
    _pide_usar_pt = any(k in _qt(pregunta.lower()) for k in (
        "usa mi plantilla", "usar mi plantilla", "usa la plantilla",
        "usar la plantilla", "usa mi reporte guardado",
    ))
    if _pide_usar_pt and not isinstance(_ta_p2.get("reporte_conv"), dict):
        _lista_usar = listar_plantillas(context["user_id"])
        _tn_usar = _qt(pregunta.lower())
        _nombre_bus = _tn_usar.split("plantilla", 1)[-1].split("reporte guardado", 1)[-1]
        _nombre_bus = _nombre_bus.strip().strip('"«».,').strip()
        _coinc = [
            p for p in _lista_usar
            if (not _nombre_bus
                or _qt((p.get("nombre") or "").lower()) == _qt(_nombre_bus.lower())
                or _qt(_nombre_bus.lower()) in _qt((p.get("nombre") or "").lower()))
        ]
        if not _coinc:
            _msg = ("No encontré esa plantilla. Di «mis plantillas» para ver las que tienes guardadas."
                    if _lista_usar else
                    "No tienes plantillas guardadas todavía. Di «guárdalo como plantilla» después de generar un reporte.")
            return _resp_texto_p2(_msg, conv["log_id"] if conv else None)
        if len(_coinc) > 1:
            _nombres = ", ".join(f"«{p['nombre']}»" for p in _coinc)
            return _resp_texto_p2(f"Hay varias plantillas que coinciden: {_nombres}. Escribe el nombre exacto.",
                                  conv["log_id"] if conv else None)
        if not conv or conv.get("estado") not in ("vista_previa", "generado"):
            return _resp_texto_p2(
                f"Encontré la plantilla «{_coinc[0]['nombre']}». Haz una consulta de datos y luego dime «usa mi plantilla {_coinc[0]['nombre']}»."
            )
        _pt_elegida = _coinc[0]
        try:
            _log_upt = get_log_by_id(conv["log_id"])
            _cols_upt, _rows_upt = _revalidar_y_ejecutar(
                _log_upt["sql_generado"], context, max_rows
            )
            _cols_upe, _rows_upe, _ = _enriquecer_filas(
                _log_upt.get("categoria") or "", _cols_upt, _rows_upt,
                sucursal_id=context.get("sucursal_id"),
                is_admin=context.get("is_admin", False),
            )
        except Exception as _e_upt:
            logger.error("usa_plantilla: no se pudo re-ejecutar: %s", _e_upt)
            return _resp_texto_p2("No pude aplicar la plantilla. Intenta de nuevo.", conv["log_id"])
        _diseno_upt = dict(_pt_elegida.get("diseno") or {})
        actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_upt)
        _tot_upt = calcular_totales_y_kpis(_cols_upe, _rows_upe)
        _cls_upt = _TIPOS_REPORTE.get(_log_upt.get("categoria") or "", ReporteFinanciero)
        _hall_upt = _cls_upt().hallazgos(_cols_upe, _rows_upe) if _rows_upe else ""
        _vista_upt = construir_vista_previa(_diseno_upt, _cols_upe, _rows_upe, _tot_upt, _hall_upt)
        _vista_upt["tipo_grafico"] = _diseno_upt.get("tipo_grafico", "ninguno")
        return {
            "success": True, "tipo_respuesta": "vista_previa",
            "respuesta": f"Apliqué la plantilla «{_pt_elegida['nombre']}». Puedes descargarla en PDF o Excel desde la vista previa.",
            "vista_previa": _vista_upt, "puede_generar_reporte": False,
            "sugerencia": None, "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": len(_rows_upe),
            "totales": {}, "tiene_grafico": _vista_upt["tipo_grafico"] != "ninguno",
            "log_id": conv["log_id"], "reporte_conv_vp": True,
        }

    # (d) "en pdf", "en excel", "pdf sin gráfico", "excel solo la tabla", "descárgalo"
    _desc_p2 = _intencion_descarga(pregunta)
    if (_desc_p2 and conv and conv.get("estado") in ("vista_previa", "generado")
            and not isinstance(_ta_p2.get("reporte_conv"), dict)):
        if _desc_p2["ambiguo"]:
            _ta_amb = dict(_ta_p2)
            if _desc_p2["grafico"] is not None:
                _ta_amb["preferencia_grafico"] = _desc_p2["grafico"]
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_amb, pregunta_pendiente=None)
            return _resp_texto_p2("¿En PDF o Excel?", conv["log_id"])
        _log_d = get_log_by_id(conv["log_id"])
        if not _log_d:
            return _resp_texto_p2("No encontré los datos de ese reporte. Haz la consulta de nuevo.",
                                  conv["log_id"])
        try:
            _cols_d, _rows_d = _revalidar_y_ejecutar(_log_d["sql_generado"], context, max_rows)
        except Exception as _e_d:
            logger.error("descarga_por_texto: re-ejecución falló: %s", _e_d)
            return _resp_texto_p2("No pude recuperar los datos. Intenta de nuevo.", conv["log_id"])
        _diseno_d = _diseno_conv_p2(conv)
        _modelo_d = (_modelo_reporte_desde_texto(pregunta)
                     or _ta_p2.get("modelo_reporte")
                     or (_diseno_d or {}).get("modelo"))
        _diseno_d = _aplicar_modelo_a_diseno(_diseno_d, _modelo_d, _desc_p2["grafico"])
        _grafico_gen_d = _desc_p2["grafico"]
        if _modelo_d == "listado":
            _grafico_gen_d = False  # el listado es solo tabla: sin totales ni gráfico
        try:
            _archivos_d = _generar_archivos_reporte(
                _log_d, context, _cols_d, _rows_d, max_rows,
                diseno=_diseno_d, incluir_grafico=_grafico_gen_d,
            )
        except Exception as _e_gen:
            logger.error("descarga_por_texto: generación falló: %s", _e_gen)
            return _resp_texto_p2("No pude generar el archivo. Intenta de nuevo.", conv["log_id"])
        actualizar_conversacion(conv["id"], estado="generado", diseno=_diseno_d)
        _con_grafico = _desc_p2["grafico"]
        if _modelo_d == "listado":
            _con_grafico = False
        if _con_grafico is None:
            _con_grafico = _ta_p2.get("preferencia_grafico")
        if _con_grafico is None:
            _con_grafico = bool(
                (_diseno_d.get("secciones") or {}).get("grafico")
                and _diseno_d.get("tipo_grafico") not in (None, "", "ninguno")
            )
        if "preferencia_grafico" in _ta_p2:
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in _ta_p2.items() if k != "preferencia_grafico"},
                pregunta_pendiente=None,
            )
        _fmt = _desc_p2["formato"]
        _pref = "pdf" if _fmt == "pdf" else "excel"
        _pref_salida = f"{_pref}_grafico" if _con_grafico else _pref
        _archivo_d = {
            f"{_pref_salida}_url": _archivos_d.get(f"{_pref_salida}_url"),
            f"{_pref_salida}_nombre": _archivos_d.get(f"{_pref_salida}_nombre"),
        }
        _etiqueta = "PDF" if _fmt == "pdf" else "Excel"
        _detalle = " con gráfico" if _con_grafico else " sin gráfico"
        # Marcar el guardado como pendiente ANTES de responder: el bloque posterior
        # era inalcanzable y hacía que «sí» cayera en el flujo de generar_reporte.
        try:
            _ta_pt_desc = dict(_ta_p2)
            _ta_pt_desc["guardar_plantilla_pendiente"] = {
                "firma": "|".join(sorted(_cols_d)),
                "nombre": _limpiar_titulo_plantilla(
                    _diseno_d.get("titulo") or _log_d.get("explicacion") or "Reporte"
                ),
                "categoria": _log_d.get("categoria") or "",
                "pregunta": _log_d.get("pregunta") or "",
                "diseno": _diseno_d,
                "solicitado_nombre": False,
            }
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_pt_desc, pregunta_pendiente=None)
        except Exception as _e_pt_desc:
            logger.warning("descarga_por_texto: no se pudo marcar plantilla pendiente: %s", _e_pt_desc)
        return {
            "success": True, "tipo_respuesta": "reporte_generado",
            "respuesta": f"Listo, aquí tienes el {_etiqueta}{_detalle}. ¿Quieres guardarlo como plantilla?",
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": _con_grafico,
            "log_id": conv["log_id"],
            "solicitar_guardar_plantilla": True,
            "plantilla_data": {
                "firma": "|".join(sorted(_cols_d)),
                "nombre": _limpiar_titulo_plantilla(
                    _diseno_d.get("titulo") or _log_d.get("explicacion") or "Reporte"
                ),
                "categoria": _log_d.get("categoria") or "",
                "pregunta": _log_d.get("pregunta") or "",
                "diseno": _diseno_d,
            },
            **_archivo_d,
        }

    # ── Máquina de estados: creación conversacional de reporte (B1→B5) ──────────
    _rc_tema_sm = (contexto_activo or {}).get("tema_activo") or {}
    _rc_conv_sm = _rc_tema_sm.get("reporte_conv") if isinstance(_rc_tema_sm, dict) else None
    if isinstance(_rc_conv_sm, dict):
        _rc_paso_sm = _rc_conv_sm.get("paso", "")
        _rc_norm_sm = _qt(pregunta.strip().lower())

        _RC_PRINC = {
            "ventas":    "Fecha, Tipo, Número, Cliente, Total",
            "compras":   "Fecha, Proveedor, Total",
            "clientes":  "Nombre, Apellidos",
            "inventario":"Producto, Unidad, Stock actual",
        }
        _RC_OPC_LABEL = {
            "ventas":    ["Vendedor", "RUC cliente", "Forma de pago", "IGV"],
            "compras":   ["IGV", "Serie y número"],
            "clientes":  ["RUC", "Dirección", "Teléfono"],
            "inventario":["Stock mínimo", "Último costo", "Fecha vencimiento"],
        }
        _RC_OPC_MAP = {
            "ventas": {
                "vendedor":    ["vendedor", "vende"],
                "ruc_cliente": ["ruc"],
                "forma_pago":  ["forma de pago", "forma pago", "pago"],
                "igv":         ["igv"],
            },
            "compras": {
                "igv_compra":   ["igv"],
                "serie_numero": ["serie", "numero"],
            },
            "clientes": {
                "ruc":       ["ruc"],
                "direccion": ["direccion"],
                "telefono":  ["telefono", "celular"],
            },
            "inventario": {
                "stockmin":          ["minimo", "stock minimo"],
                "ultcosto":          ["costo", "ultimo costo"],
                "fecha_vencimiento": ["vencimiento", "fecha vencimiento"],
            },
        }

        def _rc_log_sm():
            log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado="", estado="OK", categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )

        _RC_OPC_DESC = _OPCIONALES_TABLA
        _B1_TABLA_OPC = {
            "columnas": ["Tipo", "Qué incluye"],
            "filas": [
                ["Ventas",    "Facturas y boletas emitidas"],
                ["Compras",   "Compras a proveedores"],
                ["Clientes",  "Directorio de clientes"],
                ["Inventario","Stock de productos"],
            ],
        }

        def _rc_resp_sm(texto, tabla_opciones=None, reporte_conv_vp=False):
            _rc_log_sm()
            r = {
                "success": True, "tipo_respuesta": "conversacion", "respuesta": texto,
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None, "columnas": [], "filas": [],
                "total_filas": 0, "totales": {}, "tiene_grafico": False, "log_id": None,
            }
            if tabla_opciones is not None:
                r["tabla_opciones"] = tabla_opciones
            if reporte_conv_vp:
                r["reporte_conv_vp"] = True
            return r

        # ── Cancelación desde cualquier paso de la máquina de estados ───────
        if any(_rc_norm_sm == w or _rc_norm_sm.startswith(w + " ")
               for w in ("cancela", "cancelar", "olvidalo", "olvídalo", "olvida")):
            _tema_sin_rc_cx = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_tema_sin_rc_cx, pregunta_pendiente=None)
            return _rc_resp_sm("Entendido, cancelé la creación del reporte. ¿En qué más puedo ayudarte?")

        # ── B0: confirmar reuso de tema activo ───────────────────────────────
        if _rc_paso_sm == "B0":
            _si_b0 = any(w in _rc_norm_sm for w in ("si", "sí", "dale", "ese", "eso", "ese mismo", "si quiero"))
            _tipo_b0 = None
            if any(w in _rc_norm_sm for w in ("venta", "ventas", "factura", "boleta")):
                _tipo_b0 = "ventas"
            elif any(w in _rc_norm_sm for w in ("compra", "compras", "proveedor")):
                _tipo_b0 = "compras"
            elif any(w in _rc_norm_sm for w in ("cliente", "clientes")):
                _tipo_b0 = "clientes"
            elif any(w in _rc_norm_sm for w in ("inventario", "stock", "producto", "articulo")):
                _tipo_b0 = "inventario"
            if _si_b0 and conv:
                # Generar vista_previa desde conv existente
                try:
                    _cols_b0, _rows_b0 = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
                except Exception as _e_b0:
                    logger.error("reporte_conv/B0: re-ejecución falló: %s", _e_b0)
                    return _rc_resp_sm("No pude recuperar los datos. Intenta de nuevo.")
                _cols_b0_enr, _rows_b0_enr, _opc_b0 = [], [], []
                if _cols_b0:
                    _cols_b0_enr, _rows_b0_enr, _opc_b0 = _enriquecer_filas(
                        conv.get("categoria") or "", _cols_b0, _rows_b0,
                        sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
                _diseno_b0 = diseno_por_defecto(conv.get("categoria") or "", _cols_b0_enr, conv.get("explicacion") or "")
                _diseno_b0 = _aplicar_modelo_a_diseno(
                    _diseno_b0, _rc_tema_sm.get("modelo_reporte")
                )
                actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_b0)
                _totales_b0  = calcular_totales_y_kpis(_cols_b0_enr, _rows_b0_enr)
                _cls_b0      = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
                _hall_b0     = _cls_b0().hallazgos(_cols_b0_enr, _rows_b0_enr) if _rows_b0_enr else ""
                _vista_b0    = construir_vista_previa(_diseno_b0, _cols_b0_enr, _rows_b0_enr, _totales_b0, _hall_b0)
                _vista_b0["tipo_grafico"] = _diseno_b0.get("tipo_grafico", "ninguno")
                _tema_sin_b0 = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
                upsert_contexto(context["user_id"], nuevo_turno=None,
                                tema_activo=_tema_sin_b0, pregunta_pendiente=None)
                _n_b0 = f"{len(_rows_b0_enr)} registros" if _rows_b0_enr else "sin resultados"
                _rc_log_sm()
                return {
                    "success": True, "tipo_respuesta": "vista_previa",
                    "reporte_conv_vp": True,
                    "respuesta": (f"Aquí tienes la vista previa ({_n_b0})."
                                  " Puedes descargarla en PDF o Excel desde la vista previa."),
                    "vista_previa": _vista_b0, "puede_generar_reporte": False,
                    "sugerencia": None, "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": len(_rows_b0_enr),
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"], "columnas_opcionales": _opc_b0,
                }
            elif _tipo_b0:
                # Usuario especificó tipo directamente → saltar a B2
                _opc_b0_desc = _RC_OPC_DESC.get(_tipo_b0, {})
                _resp_b2_b0 = (
                    f"Reporte de {_tipo_b0}. Columnas fijas: {_RC_PRINC[_tipo_b0]}.\n\n"
                    "Columnas opcionales:\n"
                    + "".join(f"• {k}\n" for k in _opc_b0_desc)
                    + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
                )
                _opc_b0_tbl = {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[k, v] for k, v in _opc_b0_desc.items()]} if _opc_b0_desc else None
                _new_rc_b0t = {**_rc_conv_sm, "paso": "B2", "tipo_reporte": _tipo_b0}
                upsert_contexto(context["user_id"],
                                nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b2_b0},
                                tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b0t},
                                pregunta_pendiente=None)
                return _rc_resp_sm(_resp_b2_b0, tabla_opciones=_opc_b0_tbl)
            else:
                # "no" u otro → mostrar tabla B1
                _b0_b1_resp = (
                    "¿Qué tipo de reporte quieres?\n\n"
                    "• Ventas\n• Compras\n• Clientes\n• Inventario\n\n"
                    "Escribe el tipo que quieres."
                )
                upsert_contexto(context["user_id"],
                                nuevo_turno={"pregunta": pregunta, "respuesta": _b0_b1_resp},
                                tema_activo={**_rc_tema_sm, "reporte_conv": {"paso": "B1"}},
                                pregunta_pendiente=None)
                return _rc_resp_sm(_b0_b1_resp, tabla_opciones=_B1_TABLA_OPC)

        # ── B1: detectar tipo ─────────────────────────────────────────────────
        if _rc_paso_sm == "B1":
            _rc_tipo_det = None
            if any(w in _rc_norm_sm for w in ("venta", "ventas", "factura", "facturas", "boleta", "boletas")):
                _rc_tipo_det = "ventas"
            elif any(w in _rc_norm_sm for w in ("compra", "compras", "proveedor", "proveedores")):
                _rc_tipo_det = "compras"
            elif any(w in _rc_norm_sm for w in ("cliente", "clientes")):
                _rc_tipo_det = "clientes"
            elif any(w in _rc_norm_sm for w in ("inventario", "stock", "producto", "productos", "articulo", "articulos")):
                _rc_tipo_det = "inventario"
            if not _rc_tipo_det:
                return _rc_resp_sm("No reconocí el tipo. Escribe ventas, compras, clientes o inventario.")
            _opc_b1_desc = _RC_OPC_DESC.get(_rc_tipo_det, {})
            _resp_b2 = (
                f"Reporte de {_rc_tipo_det}. Columnas fijas: {_RC_PRINC[_rc_tipo_det]}.\n\n"
                "Columnas opcionales:\n"
                + "".join(f"• {k}\n" for k in _opc_b1_desc)
                + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
            )
            _opc_b1_tbl = {"columnas": ["Columna", "Para qué sirve"],
                           "filas": [[k, v] for k, v in _opc_b1_desc.items()]} if _opc_b1_desc else None
            _new_rc_b1 = {**_rc_conv_sm, "paso": "B2", "tipo_reporte": _rc_tipo_det}
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b2},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b1},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_b2, tabla_opciones=_opc_b1_tbl)

        # ── B2: columnas opcionales ───────────────────────────────────────────
        elif _rc_paso_sm == "B2":
            _rc_tipo_b2 = _rc_conv_sm.get("tipo_reporte", "ventas")
            # Ayuda: re-mostrar opciones si el usuario pregunta cuáles hay
            if any(w in _rc_norm_sm for w in (
                "que columnas", "cuales columnas", "que hay", "que puedo", "cuales son",
                "opciones", "que tengo", "dime las", "cuales", "que columna",
            )):
                _opc_b2_desc = _RC_OPC_DESC.get(_rc_tipo_b2, {})
                _opc_b2_tbl = {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[k, v] for k, v in _opc_b2_desc.items()]} if _opc_b2_desc else None
                return _rc_resp_sm(
                    "Columnas opcionales:\n"
                    + "".join(f"• {k}\n" for k in _opc_b2_desc)
                    + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna».",
                    tabla_opciones=_opc_b2_tbl,
                )
            _ningun_b2 = any(w in _rc_norm_sm for w in (
                "ninguna", "ninguno", "no", "sin", "solo", "las de siempre", "asi esta bien", "asi bien"))
            _cols_add_b2 = []
            if not _ningun_b2:
                for _key_b2, _syns_b2 in (_RC_OPC_MAP.get(_rc_tipo_b2) or {}).items():
                    if any(s in _rc_norm_sm for s in _syns_b2):
                        _cols_add_b2.append(_key_b2)
            _key_label_b2 = {k: list(_RC_OPC_DESC.get(_rc_tipo_b2, {}).keys())[i]
                              for i, k in enumerate((_RC_OPC_MAP.get(_rc_tipo_b2) or {}).keys())}
            if _cols_add_b2:
                _readable_add = [_key_label_b2.get(c, c) for c in _cols_add_b2]
                _add_str = (", ".join(_readable_add[:-1]) + " y " + _readable_add[-1]
                            if len(_readable_add) > 1 else _readable_add[0])
                _cols_conf_b2 = f"Tu reporte tendrá: {_RC_PRINC[_rc_tipo_b2]}, {_add_str}.\n\n"
            else:
                _cols_conf_b2 = ""
            if _rc_tipo_b2 in ("clientes", "inventario"):
                _new_rc_b2 = {**_rc_conv_sm, "paso": "B5", "cols_adicionales": _cols_add_b2,
                               "fecha_inicio": None, "fecha_fin": None, "label_periodo": "sin filtro de fecha"}
                _resp_next = _cols_conf_b2 + "¿Quieres gráfico de barras, línea o sin gráfico?"
            else:
                _new_rc_b2 = {**_rc_conv_sm, "paso": "B4", "cols_adicionales": _cols_add_b2}
                _resp_next = _cols_conf_b2 + "¿De qué período? (ejemplo: noviembre, esta semana, del 1 al 15 de diciembre)"
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_next},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b2},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_next)

        # ── B4: período ───────────────────────────────────────────────────────
        elif _rc_paso_sm == "B4":
            _per_b4 = _parsear_periodo_libre(pregunta)
            if not _per_b4:
                return _rc_resp_sm(
                    "No reconocí el período. Dímelo así: \"noviembre\", \"esta semana\" o \"del 1 al 20 de noviembre\"."
                )
            _new_rc_b4 = {
                **_rc_conv_sm, "paso": "B5",
                "fecha_inicio": _per_b4["inicio"], "fecha_fin": _per_b4["fin"],
                "label_periodo": _per_b4["label"],
            }
            _resp_b5 = f"Período: {_per_b4['label']}.\n¿Quieres gráfico de barras, línea, comparación o sin gráfico?"
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b5},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b4},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_b5)

        # ── B5: gráfico → SQL → vista_previa ──────────────────────────────────
        elif _rc_paso_sm == "B5":
            _grafico_b5 = None
            if any(w in _rc_norm_sm for w in ("barra", "barras")):
                _grafico_b5 = "barras"
            elif any(w in _rc_norm_sm for w in ("linea", "lineas", "lineal")):
                _grafico_b5 = "lineas"
            elif any(w in _rc_norm_sm for w in ("comparacion", "comparar", "compara")):
                _grafico_b5 = "comparacion"
            elif any(w in _rc_norm_sm for w in ("ninguno", "ninguna", "sin", "no")):
                _grafico_b5 = "ninguno"
            if _grafico_b5 is None:
                return _rc_resp_sm("¿Gráfico de barras, línea, comparación o sin gráfico?")

            _rc_tipo_b5 = _rc_conv_sm.get("tipo_reporte", "ventas")
            _rc_fi_b5   = _rc_conv_sm.get("fecha_inicio")
            _rc_ff_b5   = _rc_conv_sm.get("fecha_fin")
            _rc_lbl_b5  = _rc_conv_sm.get("label_periodo", "")
            _rc_add_b5  = _rc_conv_sm.get("cols_adicionales", [])
            _rc_is_adm  = context.get("is_admin", False)
            _rc_suc_id  = context.get("sucursal_id")
            _rc_par     = []
            _rc_opcionales_b5 = []

            if _rc_tipo_b5 == "ventas":
                _rc_sel = [
                    "DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS fecha",
                    "f.documen AS tipo_comprobante",
                    "CONCAT(f.serie, '-', LPAD(f.numero, 8, '0')) AS numero_comprobante",
                    "CONCAT(c.nombre, ' ', COALESCE(c.apellidos,'')) AS cliente",
                    "f.total",
                ]
                _rc_frm = ["FROM factura f", "LEFT JOIN clientes c ON c.idcliente = f.idcliente"]
                _rc_whe = ["WHERE f.estado != 'ANU'", "  AND f.documen IN ('FAC', 'BOL')"]
                if "vendedor" in _rc_add_b5:
                    _rc_sel.append("p.nombre AS vendedor")
                    _rc_frm.append("LEFT JOIN personal p ON p.idpersonal = f.idvende")
                if "ruc_cliente" in _rc_add_b5:
                    _rc_sel.append("c.ruc AS ruc_cliente")
                if "forma_pago" in _rc_add_b5:
                    _rc_sel.append("CASE WHEN f.clasepago='CON' THEN 'Contado' ELSE 'Crédito' END AS forma_pago")
                if "igv" in _rc_add_b5:
                    _rc_sel.append("f.igvt AS igv")
                if _rc_fi_b5 and _rc_ff_b5:
                    _rc_whe.append("  AND f.fecha BETWEEN %s AND %s")
                    _rc_par += [_rc_fi_b5, _rc_ff_b5]
                if not _rc_is_adm and _rc_suc_id:
                    _rc_whe.append("  AND f.idsucursal = %s")
                    _rc_par.append(_rc_suc_id)
                _rc_sql_b5 = ("SELECT " + ",\n       ".join(_rc_sel) + "\n"
                               + "\n".join(_rc_frm) + "\n" + "\n".join(_rc_whe)
                               + "\nORDER BY f.fecha ASC LIMIT 500")
                _rc_cat_b5 = "financiero"

            elif _rc_tipo_b5 == "compras":
                # Se traen también las columnas opcionales para que el editor
                # pueda mostrarlas después sin volver a consultar la BD.
                _rc_sel = [
                    "DATE_FORMAT(cp.fecemi, '%%d/%%m/%%Y') AS fecha",
                    "pr.razonsocial AS proveedor",
                    "cp.total",
                    "cp.igv AS igv",
                    "CONCAT(cp.serie, '-', LPAD(cp.numero, 8, '0')) AS numero_comprobante",
                ]
                _rc_frm = ["FROM compras cp", "LEFT JOIN proveedor pr ON pr.idprovee = cp.idprovee"]
                _rc_whe = ["WHERE cp.estado != 'ANU'"]
                _rc_opcionales_b5 = []
                if "igv_compra" not in _rc_add_b5:
                    _rc_opcionales_b5.append("igv")
                if "serie_numero" not in _rc_add_b5:
                    _rc_opcionales_b5.append("numero_comprobante")
                if _rc_fi_b5 and _rc_ff_b5:
                    _rc_whe.append("  AND cp.fecemi BETWEEN %s AND %s")
                    _rc_par += [_rc_fi_b5, _rc_ff_b5]
                if not _rc_is_adm and _rc_suc_id:
                    _rc_whe.append("  AND cp.idsucursal = %s")
                    _rc_par.append(_rc_suc_id)
                _rc_sql_b5 = ("SELECT " + ",\n       ".join(_rc_sel) + "\n"
                               + "\n".join(_rc_frm) + "\n" + "\n".join(_rc_whe)
                               + "\nORDER BY cp.fecemi ASC LIMIT 500")
                _rc_cat_b5 = "compras"

            elif _rc_tipo_b5 == "clientes":
                _rc_sel = ["c.nombre", "c.apellidos"]
                if "ruc" in _rc_add_b5:
                    _rc_sel.append("c.ruc")
                if "direccion" in _rc_add_b5:
                    _rc_sel.append("c.direccion")
                if "telefono" in _rc_add_b5:
                    _rc_sel.append("c.telefono")
                _rc_sql_b5 = "SELECT " + ", ".join(_rc_sel) + "\nFROM clientes c\nORDER BY c.nombre LIMIT 500"
                _rc_cat_b5 = "clientes"

            else:  # inventario
                _rc_sel = ["a.nombre AS producto", "a.unidad", "a.saldo AS stock_actual"]
                if "stockmin" in _rc_add_b5:
                    _rc_sel.append("a.stockmin AS stock_minimo")
                if "ultcosto" in _rc_add_b5:
                    _rc_sel.append("a.ultcosto AS ultimo_costo")
                if "fecha_vencimiento" in _rc_add_b5:
                    _rc_sel.append("a.fecha_vencimiento")
                _rc_sql_b5 = "SELECT " + ", ".join(_rc_sel) + "\nFROM articulos a\nORDER BY a.nombre LIMIT 500"
                _rc_cat_b5 = "inventario"

            try:
                with connection.cursor() as _cur_b5:
                    _cur_b5.execute(_rc_sql_b5, _rc_par)
                    _cols_b5 = [d[0] for d in _cur_b5.description]
                    _rows_b5 = [list(r) for r in _cur_b5.fetchall()]
            except Exception as _e_b5:
                logger.error("reporte_conv/B5 tipo=%s: %s", _rc_tipo_b5, _e_b5)
                return _rc_resp_sm("Hubo un problema al consultar los datos. Intenta de nuevo.")

            _rc_elapsed_b5 = round((time.time() - start_time) * 1000, 2)
            _rc_rc_b5 = len(_rows_b5)

            # Sustituir %s por valores literales y %% → % para que el SQL guardado
            # pueda ser re-validado y re-ejecutado sin params en editar_tabla.
            _rc_sql_b5_log = _rc_sql_b5
            for _pv_b5 in _rc_par:
                _repl_b5 = f"'{_pv_b5}'" if isinstance(_pv_b5, str) else str(_pv_b5)
                _rc_sql_b5_log = _rc_sql_b5_log.replace('%s', _repl_b5, 1)
            _rc_sql_b5_log = _rc_sql_b5_log.replace('%%', '%')

            _rc_log_id_b5 = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_rc_sql_b5_log, estado="OK", categoria=_rc_cat_b5,
                tiempo_ejecucion_ms=_rc_elapsed_b5,
                explicacion=f"Reporte de {_rc_tipo_b5} - {_rc_lbl_b5}",
                resumen=f"{_rc_rc_b5} registros",
            )
            _rc_conv_id_b5 = -1
            if _rc_rc_b5 > 0 and _rc_log_id_b5 and _rc_log_id_b5 > 0:
                _rc_conv_id_b5 = crear_conversacion(context["user_id"], _rc_log_id_b5)

            _titulo_b5 = (f"{_rc_tipo_b5.capitalize()} – {_rc_lbl_b5} – {context.get('sucursal_nombre', '')}"
                          if _rc_lbl_b5 else f"Reporte de {_rc_tipo_b5}")
            _diseno_b5 = diseno_por_defecto(_rc_cat_b5, _cols_b5, _titulo_b5)
            _diseno_b5["tipo_grafico"] = _grafico_b5 if _grafico_b5 != "ninguno" else "ninguno"
            _secs_b5 = dict(_diseno_b5.get("secciones") or {})
            _secs_b5["grafico"] = (_grafico_b5 != "ninguno")
            _diseno_b5["secciones"] = _secs_b5
            _diseno_b5["periodo"] = {
                "inicio": str(_rc_fi_b5) if _rc_fi_b5 else None,
                "fin": str(_rc_ff_b5) if _rc_ff_b5 else None,
                "label": _rc_lbl_b5,
            }
            _diseno_b5["sucursal"] = context.get("sucursal_nombre", "")
            # Se guarda el tipo real para que un cambio de gráfico por chat
            # sepa si debe reconstruir la comparación del periodo anterior.
            _diseno_b5["tipo_reporte"] = _rc_tipo_b5
            _diseno_b5 = _aplicar_modelo_a_diseno(
                _diseno_b5,
                _rc_tema_sm.get("modelo_reporte") or _rc_conv_sm.get("modelo_reporte"),
            )
            if _rc_conv_id_b5 > 0:
                actualizar_conversacion(_rc_conv_id_b5, estado="vista_previa", diseno=_diseno_b5)
            _totales_b5   = calcular_totales_y_kpis(_cols_b5, _rows_b5)
            _cls_b5       = _TIPOS_REPORTE.get(_rc_cat_b5, ReporteFinanciero)
            _hallazgos_b5 = _cls_b5().hallazgos(_cols_b5, _rows_b5) if _rows_b5 else ""
            _vista_b5     = construir_vista_previa(_diseno_b5, _cols_b5, _rows_b5, _totales_b5, _hallazgos_b5)
            _vista_b5["tipo_grafico"] = _diseno_b5.get("tipo_grafico", _grafico_b5)
            # Periodo para gráfico de comparación en frontend
            try:
                from datetime import date as _date_cls
                _days_b5 = (_date_cls.fromisoformat(str(_rc_ff_b5)) - _date_cls.fromisoformat(str(_rc_fi_b5))).days + 1
            except Exception:
                _days_b5 = 0
            _vista_b5["periodo_inicio"] = str(_rc_fi_b5) if _rc_fi_b5 else None
            _vista_b5["periodo_fin"]    = str(_rc_ff_b5) if _rc_ff_b5 else None
            _lbl_tipo_b5 = str(_rc_lbl_b5 or "").lower()
            _inicio_mes_b5 = bool(_rc_fi_b5 and str(_rc_fi_b5).endswith("-01"))
            if "mes" in _lbl_tipo_b5 or _inicio_mes_b5 or _days_b5 >= 28:
                _vista_b5["periodo_tipo"] = "mes"
            else:
                _vista_b5["periodo_tipo"] = "semana"

            # Serie completa del periodo (no solo las 5 filas de la tarjeta),
            # agrupada por día, para que el gráfico se dibuje en vista previa,
            # editor y después de "listo". El mismo helper se usa cuando el
            # usuario cambia el gráfico por chat ("ahora en barras", etc.).
            if _grafico_b5 != "ninguno":
                _serie_b5 = _construir_serie_grafico(
                    _cols_b5, _rows_b5, context, _rc_tipo_b5,
                    _rc_fi_b5, _rc_ff_b5, _vista_b5["periodo_tipo"],
                )
                if _serie_b5:
                    _vista_b5["serie_grafico"] = _serie_b5
                    _comp_b5 = _serie_b5.get("comparacion")
                    if _comp_b5:
                        # La vista previa consume esta comparación directamente;
                        # el frontend ya no debe inventar la del mes anterior.
                        if _vista_b5["periodo_tipo"] == "mes" and _rc_fi_b5 and _rc_ff_b5:
                            try:
                                from datetime import datetime as _dt_lbl
                                _ini_lbl = _dt_lbl.strptime(str(_rc_fi_b5), "%Y-%m-%d").date()
                                _fin_lbl = _dt_lbl.strptime(str(_rc_ff_b5), "%Y-%m-%d").date()
                                _fechas_ant_lbl = (_comp_b5.get("anterior") or {}).get("fechas") or []
                                _fin_ant_lbl = (
                                    _dt_lbl.strptime(_fechas_ant_lbl[-1], "%d/%m/%Y").date()
                                    if _fechas_ant_lbl else _ini_lbl
                                )
                                _comp_b5["label_actual"] = (
                                    f"{_MESES_NOMBRE[_ini_lbl.month - 1].capitalize()} "
                                    f"(al {_fin_lbl.day:02d}/{_fin_lbl.month:02d})"
                                )
                                _comp_b5["label_anterior"] = (
                                    f"{_MESES_NOMBRE[_fin_ant_lbl.month - 1]} "
                                    f"(al {_fin_ant_lbl.day:02d}/{_fin_ant_lbl.month:02d})"
                                )
                            except Exception:
                                pass
                        _vista_b5["comparacion"] = _comp_b5

            _tema_sin_rc = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_tema_sin_rc, pregunta_pendiente=None)

            _n_b5 = f"{_rc_rc_b5} registros" if _rc_rc_b5 else "sin resultados"
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": (f"Aquí tienes el reporte de {_rc_tipo_b5} ({_n_b5})."
                              " Puedes descargarlo en PDF o Excel desde la vista previa."),
                "vista_previa": _vista_b5,
                "puede_generar_reporte": False,
                "sugerencia": None, "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": _rc_rc_b5,
                "totales": {}, "tiene_grafico": _grafico_b5 != "ninguno",
                "log_id": _rc_log_id_b5, "columnas_opcionales": _rc_opcionales_b5,
            }

    # ── Detección temprana de "crear reporte" (sin llamar a Gemini) ───────────
    _norm_reporte = _re.sub(r"\s+", " ", _qt(pregunta).strip().lower())
    _pide_reporte = any(kw in _norm_reporte for kw in _REPORTE_KEYWORDS)
    _pide_reporte_con_conv = False
    _modelo_detectado = _modelo_reporte_desde_texto(pregunta)
    _m_cat_reporte_check = _RE_REPORTE_CATEGORIA.match(pregunta)

    # (b1) Sinónimos sueltos con categoría: entran a la máquina conversada en B2
    # (tipo ya conocido), en vez de convertirse en una consulta suelta.
    _m_sinonimo_suelto = (
        _m_cat_reporte_check
        and (_m_cat_reporte_check.group("tipo") or "").lower() in _REPORTE_SINONIMOS_SUELTOS
        and not (_m_cat_reporte_check.group("resto") or "").strip(" .!,")
    )
    if _m_sinonimo_suelto:
        _cat_sin = _m_cat_reporte_check.group("categoria").lower().rstrip("s")
        if _cat_sin in ("venta", "factura", "boleta", "comprobante", "producto"):
            _tipo_sin = "ventas" if _cat_sin != "producto" else "inventario"
        elif _cat_sin == "compra":
            _tipo_sin = "compras"
        elif _cat_sin == "cliente":
            _tipo_sin = "clientes"
        else:
            _tipo_sin = "inventario"
        _princ_sin = {
            "ventas": "Fecha, Tipo, Número, Cliente, Total",
            "compras": "Fecha, Proveedor, Total",
            "clientes": "Nombre, Apellidos",
            "inventario": "Producto, Unidad, Stock actual",
        }[_tipo_sin]
        _opc_sin_desc = _OPCIONALES_TABLA[_tipo_sin]
        _opc_sin = list(_opc_sin_desc)
        _resp_sin = (
            f"Reporte de {_tipo_sin}. Columnas fijas: {_princ_sin}.\n\n"
            "Columnas opcionales:\n"
            + "".join(f"• {c}\n" for c in _opc_sin)
            + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
        )
        _ta_sin = (contexto_activo or {}).get("tema_activo") or {}
        _rc_sin = {"paso": "B2", "tipo_reporte": _tipo_sin}
        if _modelo_detectado:
            _rc_sin["modelo_reporte"] = _modelo_detectado
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_sin},
            tema_activo={**_ta_sin, "reporte_conv": _rc_sin},
            pregunta_pendiente=None,
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": _resp_sin,
            "tabla_opciones": {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[c, v] for c, v in _opc_sin_desc.items()]},
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False, "log_id": None,
        }

    # «hazme un reporte con eso / con lo anterior»: prepara la vista previa del
    # resultado que ya está en pantalla, sin volver a preguntar el tipo.
    _pide_reporte_con_eso = bool(_pide_reporte and conv
        and conv.get("estado") in ("respondido", "vista_previa", "generado")
        and _re.search(r"\b(?:con eso|con esto|con lo anterior|con el resultado|del resultado)\b",
                       _norm_reporte))

    if _pide_reporte_con_eso:
        # (a) Hay conv activa y categoría explícita: reutilizar conv
        _pide_reporte_con_conv = True
    elif (_pide_reporte and conv
            and conv.get("estado") in ("respondido", "vista_previa", "generado")
            and _m_cat_reporte_check):
        # (a) Hay conv activa y categoría explícita: reutilizar conv
        _pide_reporte_con_conv = True
        if _modelo_detectado:
            _ta_actual_a = (contexto_activo or {}).get("tema_activo") or {}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo={**_ta_actual_a, "modelo_reporte": _modelo_detectado},
                            pregunta_pendiente=None)
    elif (_pide_reporte and conv
          and conv.get("estado") in ("respondido", "vista_previa", "generado")
          and not _m_cat_reporte_check):
        # Antes: preguntaba "¿Quieres el reporte de...?" (tarjeta vieja). Ahora va al flujo nuevo.
        from .documentos import respuesta_menu as _respuesta_menu_doc
        _ta_actual_a2 = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                         if k != "reporte_conv"}
        upsert_contexto(context["user_id"], nuevo_turno=None,
                        tema_activo=_ta_actual_a2, pregunta_pendiente=None)
        _rmenu_a2 = _respuesta_menu_doc()
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _rmenu_a2
    elif _pide_reporte and not conv:
        _m_cat_reporte = _m_cat_reporte_check
        if _m_cat_reporte:
            # (b) Sin conversación pero con categoría: quitar el prefijo y
            # ejecutar esa consulta por el cauce normal.
            _cat_reporte = _m_cat_reporte.group("categoria").lower()
            _cat_reporte_sing = _cat_reporte.rstrip("s")
            _resto_reporte = (_m_cat_reporte.group("resto") or "").strip()
            _base_reporte = _REPORTE_CATEGORIAS_SING.get(_cat_reporte_sing, _cat_reporte)
            pregunta = (_base_reporte + (" " + _resto_reporte if _resto_reporte else "")).strip()
            _norm_pre = pregunta.strip().lower().rstrip(".")
            if _modelo_detectado:
                _ta_actual_b = (contexto_activo or {}).get("tema_activo") or {}
                upsert_contexto(
                    context["user_id"], nuevo_turno=None,
                    tema_activo={**_ta_actual_b, "modelo_reporte": _modelo_detectado},
                    pregunta_pendiente=None,
                )
        else:
            # (c) Sin conversación ni categoría: B1 — tabla de tipos disponibles.
            _b1_resp = (
                "¿Qué tipo de reporte quieres?\n\n"
                "• Ventas: Facturas y boletas emitidas\n"
                "• Compras: Compras a proveedores\n"
                "• Clientes: Directorio de clientes\n"
                "• Inventario: Stock de productos\n\n"
                "Escribe el tipo que quieres."
            )
            _ta_actual_b1 = (contexto_activo or {}).get("tema_activo") or {}
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta, "respuesta": _b1_resp},
                tema_activo={**_ta_actual_b1, "reporte_conv": {"paso": "B1"},
                             **({"modelo_reporte": _modelo_detectado} if _modelo_detectado else {})},
                pregunta_pendiente=None,
            )
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado="",
                estado="OK",
                categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": _b1_resp,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": None,
                "tabla_opciones": {
                    "columnas": ["Tipo", "Qué incluye"],
                    "filas": [
                        ["Ventas",     "Facturas y boletas emitidas"],
                        ["Compras",    "Compras a proveedores"],
                        ["Clientes",   "Directorio de clientes"],
                        ["Inventario", "Stock de productos"],
                    ],
                },
            }
    elif not conv:
        # (c, continuación) El usuario responde solo la categoría.
        _m_cat_suelta = _RE_CATEGORIA_SUELTA.match(pregunta)
        if _m_cat_suelta:
            _cat_suelta = _m_cat_suelta.group("categoria").lower()
            pregunta = _REPORTE_CATEGORIAS_SING.get(_cat_suelta.rstrip("s"), _cat_suelta)
            _norm_pre = pregunta.strip().lower().rstrip(".")

    _entender_tipo_pre = "generar_reporte" if _pide_reporte_con_conv else None
    if conv and conv.get("estado") == "respondido":
        _plantilla_id_pre = conv.get("plantilla_id")
        if _plantilla_id_pre and _norm_pre in _USAR_PLANTILLA:
            _plantilla_usp = get_plantilla_by_id(context["user_id"], _plantilla_id_pre)
            if _plantilla_usp:
                try:
                    _cols_usp, _rows_usp = _revalidar_y_ejecutar(
                        conv["sql_generado"], context, max_rows
                    )
                except Exception as _e_usp:
                    logger.error("usar_plantilla: re-ejecución falló conv_id=%s: %s", conv["id"], _e_usp)
                    return {"success": False, "error": "No se pudo recuperar los datos.", "status_code": 500}
                _diseno_usp = dict(_plantilla_usp["diseno"])
                _cols_dis = _diseno_usp.get("columnas") or []
                _cols_validas = [c for c in _cols_dis if c in _cols_usp]
                _cols_quitadas = [c for c in _cols_dis if c not in _cols_usp]
                _diseno_usp["columnas"] = _cols_validas if _cols_validas else list(_cols_usp)
                _orden_usp = _diseno_usp.get("orden")
                if _orden_usp and isinstance(_orden_usp, dict) and _orden_usp.get("columna") not in _cols_usp:
                    _diseno_usp["orden"] = None
                _diseno_usp["encabezados"] = {
                    k: v for k, v in (_diseno_usp.get("encabezados") or {}).items() if k in _cols_usp
                }
                actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_usp)
                _totales_usp = calcular_totales_y_kpis(_cols_usp, _rows_usp)
                _cls_usp = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
                _hallazgos_usp = _cls_usp().hallazgos(_cols_usp, _rows_usp) if _rows_usp else ""
                _cols_usp, _rows_usp, _opcionales_usp = _enriquecer_filas(
                    conv.get("categoria") or "", _cols_usp, _rows_usp,
                    sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
                _vista_usp = construir_vista_previa(_diseno_usp, _cols_usp, _rows_usp, _totales_usp, _hallazgos_usp)
                _vista_usp["tipo_grafico"] = _diseno_usp.get("tipo_grafico", "ninguno")
                _aviso_usp = ""
                if _cols_quitadas:
                    _nombres_q = [
                        (_diseno_usp.get("encabezados") or {}).get(c) or formatear_encabezado(c)
                        for c in _cols_quitadas
                    ]
                    _aviso_usp = f" (columnas no disponibles: {', '.join(_nombres_q)})"
                return {
                    "success": True,
                    "tipo_respuesta": "vista_previa",
                    "respuesta": (
                        f"Usé el diseño de «{_plantilla_usp['nombre']}» con los datos actualizados"
                        f"{_aviso_usp}. ¿Quieres cambiar algo o genero el reporte?"
                    ),
                    "vista_previa": _vista_usp,
                    "puede_generar_reporte": False,
                    "sugerencia": None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [],
                    "total_filas": len(_rows_usp),
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"],
                    "columnas_opcionales": _opcionales_usp,
                }
        if _plantilla_id_pre and _norm_pre in _NUEVO_DISENO:
            _entender_tipo_pre = "generar_reporte"
        # Las afirmativas sueltas ("sí", "dale", "ok") ya NO abren la tarjeta
        # antigua de reporte: ese camino reutilizaba el SQL de la conversación
        # anterior y mostraba datos stale. La tarjeta solo sale del flujo
        # explícito de creación/edición de reporte (reporte_conv / B0..B5).
    elif conv and conv.get("estado") == "vista_previa" and _norm_pre in _AFIRMATIVAS_VISTAPREVIA:
        _entender_tipo_pre = "generar_reporte"

    if _entender_tipo_pre == "generar_reporte":
        if _pide_reporte_con_conv or conv["estado"] == "respondido":
            try:
                cols_vp, rows_vp = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("pre-check/generar_reporte/eleccion_tipo: conv_id=%s: %s", conv["id"], _e)
                cols_vp, rows_vp = [], []
            cols_vp_enr, rows_vp_enr, _opcionales_vp = [], [], []
            if cols_vp:
                cols_vp_enr, rows_vp_enr, _opcionales_vp = _enriquecer_filas(
                    conv.get("categoria") or "", cols_vp, rows_vp,
                    sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
            # Las plantillas solo se aplican cuando el usuario las pide
            # explícitamente; un reporte «con eso» usa siempre el diseño estándar.
            _plantilla_ec = None
            _diseno_vp = diseno_por_defecto(conv.get("categoria") or "", cols_vp_enr, conv.get("explicacion") or "")
            actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_vp)
            _totales_vp = calcular_totales_y_kpis(cols_vp_enr, rows_vp_enr)
            _cls_vp = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_vp = _cls_vp().hallazgos(cols_vp_enr, rows_vp_enr) if rows_vp_enr else ""
            _vista_vp = construir_vista_previa(_diseno_vp, cols_vp_enr, rows_vp_enr, _totales_vp, _hall_vp)
            _vista_vp["tipo_grafico"] = _diseno_vp.get("tipo_grafico", "ninguno")
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "respuesta": "Aquí tienes la vista previa. Puedes descargarla en PDF o Excel desde la vista previa.",
                "vista_previa": _vista_vp,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": {"id": _plantilla_ec["id"], "nombre": _plantilla_ec["nombre"]} if _plantilla_ec else None,
                "columnas": [], "filas": [],
                "total_filas": len(rows_vp_enr),
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
                "columnas_opcionales": _opcionales_vp,
            }
        elif conv["estado"] == "vista_previa":
            log_gen = get_log_by_id(conv["log_id"])
            if not log_gen:
                return {"success": False, "error": "No se encontró el registro original.", "status_code": 404}
            try:
                cols_gen, rows_gen = _revalidar_y_ejecutar(log_gen["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("pre-check/generar_reporte/vista_previa: conv_id=%s: %s", conv["id"], _e)
                return {"success": False, "error": "No se pudo recuperar los datos para el reporte.", "status_code": 500}
            _diseno_cg = None
            if conv.get("diseno_json"):
                try:
                    _diseno_cg = _json.loads(conv["diseno_json"])
                except Exception as _e_dj:
                    logger.warning("pre-check/generar_reporte: diseno_json inválido: %s", _e_dj)
            if columnas_config:
                _diseno_cg = _diseno_cg or diseno_por_defecto(
                    log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
                )
                _diseno_cg["columnas"] = [item["key"] for item in columnas_config]
                _diseno_cg["encabezados"] = {
                    item["key"]: item["etiqueta"]
                    for item in columnas_config
                    if item.get("etiqueta") and item["etiqueta"] != formatear_encabezado(item["key"])
                }
            archivos = _generar_archivos_reporte(log_gen, context, cols_gen, rows_gen, max_rows, diseno=_diseno_cg)
            actualizar_conversacion(conv["id"], estado="generado")
            _firma_cg = "|".join(sorted(cols_gen))
            _diseno_cg_save = _diseno_cg or diseno_por_defecto(
                log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
            )
            _nombre_cg = _limpiar_titulo_plantilla(_diseno_cg_save.get("titulo") or log_gen.get("explicacion") or "Reporte")
            if guardar_plantilla:
                try:
                    guardar_o_actualizar_plantilla(
                        user_id=context["user_id"],
                        categoria=log_gen.get("categoria") or "",
                        firma=_firma_cg,
                        nombre=_nombre_cg,
                        diseno=_diseno_cg_save,
                        pregunta=log_gen.get("pregunta") or "",
                    )
                except Exception as _e_pt:
                    logger.warning("pre-check/generar_reporte: no se pudo guardar plantilla: %s", _e_pt)
            _resp_gen = {
                "success": True,
                "tipo_respuesta": "reporte_generado",
                "respuesta": ("Listo. Tu reporte ha sido generado. Puedes descargarlo abajo."
                              + ("" if guardar_plantilla else " ¿Quieres guardarlo como plantilla?")),
                "puede_generar_reporte": False,
                "sugerencia": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": bool(archivos.get("excel_grafico_nombre")),
                "log_id": conv["log_id"],
                **archivos,
            }
            if not guardar_plantilla:
                _resp_gen["solicitar_guardar_plantilla"] = True
                _resp_gen["plantilla_data"] = {
                    "firma": _firma_cg,
                    "nombre": _nombre_cg,
                    "categoria": log_gen.get("categoria") or "",
                    "pregunta": log_gen.get("pregunta") or "",
                    "diseno": _diseno_cg_save,
                }
                try:
                    _ta_pt_gen = (contexto_activo or {}).get("tema_activo") or {}
                    upsert_contexto(
                        context["user_id"], nuevo_turno=None,
                        tema_activo={**_ta_pt_gen, "guardar_plantilla_pendiente": {
                            "firma": _firma_cg,
                            "nombre": _nombre_cg,
                            "categoria": log_gen.get("categoria") or "",
                            "pregunta": log_gen.get("pregunta") or "",
                            "diseno": _diseno_cg_save,
                            "solicitado_nombre": False,
                        }},
                        pregunta_pendiente=None,
                    )
                except Exception as _e_pt_pending:
                    logger.warning(" No se pudo marcar guardado de plantilla pendiente: %s", _e_pt_pending)
            return _resp_gen

    # ── Pre-check undo: saltar Gemini para "deshaz" (evita clasificar como "cancelar") ──
    _p_undo = pregunta.strip().rstrip('.,!?').strip().lower()
    _es_deshacer_pre = bool(_re.search(
        r'\b(deshaz|deshacer|deshace|undo|como\s+estaba(\s+antes)?|restaura[rn]?)\b',
        pregunta, _re.I,
    )) or bool(_re.fullmatch(r'dev[uú][eé]lvela|dev[uú][eé]lveme|como\s+estaba', _p_undo, _re.I))
    _entender_directo = "editar_tabla" if (_es_deshacer_pre and conv) else None

    # ── Pre-check mensajes ambiguos sin referente → aclaración directa ────────
    if _re.fullmatch(
        r'dame\s+(eso|eso\s+mismo|aquello|lo\s+mismo|lo\s+de\s+antes|lo\s+anterior)'
        r'|(eso|aquello|lo\s+mismo|lo\s+anterior)',
        _norm_pre, _re.I,
    ):
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": "¿A qué te refieres? ¿Ventas, compras, inventario o clientes?",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    # ── Python-first: cambio de gráfico (F9+F10) ─────────────────────────────
    _pf_pregunta_override = None   # usado más abajo en _pregunta_entender
    _pregunta_norm_pf = _qt(pregunta.strip().lower())
    _tiene_temporal = any(k in _pregunta_norm_pf for k in _TEMPORAL_KEYS)
    _m_grafico_a = _CAMBIO_GRAFICO_RE.search(pregunta)
    _m_grafico_b = (None if _pedido_nuevo_detectado
                    else _PIDE_GRAFICO_RE.match(pregunta))

    # ── F9+F10: cambio de gráfico (reporte activo / comparación / SQL anterior) ─
    _r_cg = _responder_cambio_grafico(
        context, pregunta, start_time, conv, contexto_activo,
        max_rows, _m_grafico_a, _m_grafico_b, _tiene_temporal)
    if _r_cg is not None:
        return _r_cg

    # ── F11: "solo facturas" / "solo boletas" ────────────────────────────────
    _r_sd = _responder_solo_tipo_doc(context, pregunta, conv, max_rows, start_time)
    if _r_sd is not None:
        return _r_sd

    # ── F12: categoría suelta con conv activa ────────────────────────────────
    _r_cat = _responder_categoria_suelta(context, pregunta, conv, contexto_activo)
    if _r_cat is not None:
        return _r_cat

    # ── F13: "en tabla" después de comparación libre activa ──────────────────
    _r_et = _responder_tabla_comparacion(context, pregunta, contexto_activo, start_time)
    if _r_et is not None:
        return _r_et

    # ── F13b: "solo los días comparados" (Opción A del gráfico mes en curso) ─
    _r_sd = _responder_solo_dias_comparados(context, pregunta, contexto_activo, start_time)
    if _r_sd is not None:
        return _r_sd

    # ── Python-first: "muéstrame esos" / "esos" (F14) ───────────────────────
    _r_me, _override_me = _responder_mostrar_esos(
        context, pregunta, conv, contexto_activo, max_rows, start_time)
    if _r_me is not None:
        return _r_me
    if _override_me is not None:
        _pf_pregunta_override = _override_me

    # ── Python-first: "compáralo con X" / "vs X" usando contexto activo ─────
    _r_comparar_con = _responder_comparar_con(context, pregunta, contexto_activo, start_time)
    if _r_comparar_con is not None:
        return _r_comparar_con

    # ── Construir contexto enriquecido para ENTENDER ──────────────────────────
    _historial_ctx = []
    try:
        _ultimas = get_ultimas_consultas(context["user_id"], n=5)
        for _h in reversed(_ultimas):
            _p_h = (_h.get("pregunta") or "")[:120]
            _r_h = (_h.get("resumen") or _h.get("explicacion") or "")[:100]
            _s_h = (_h.get("sql_generado") or "")[:400]
            if _p_h:
                _historial_ctx.append({"pregunta": _p_h, "respuesta": _r_h, "sql": _s_h})
    except Exception as _e_hist:
        logger.warning("No se pudo obtener historial para ENTENDER: %s", _e_hist)

    _tabla_activa_ctx = None
    if conv:
        _estado_conv = conv.get("estado", "")
        if _estado_conv == "vista_previa" and conv.get("diseno_json"):
            try:
                _d_ta = _json.loads(conv["diseno_json"])
                _cols_ta = _d_ta.get("columnas") or []
                _enc_ta = _d_ta.get("encabezados") or {}
                _tabla_activa_ctx = {
                    "titulo": _d_ta.get("titulo", ""),
                    "estado": "vista_previa",
                    "columnas": [
                        {"interno": c, "visible": _enc_ta.get(c, formatear_encabezado(c))}
                        for c in _cols_ta
                    ],
                }
            except Exception as _e_ta:
                logger.warning("No se pudo construir tabla_activa_ctx: %s", _e_ta)
        elif _estado_conv == "respondido":
            _d_resp = None
            if conv.get("diseno_json"):
                try:
                    _d_resp = _json.loads(conv["diseno_json"])
                except Exception:
                    pass
            if _d_resp:
                _cols_r = _d_resp.get("columnas") or []
                _enc_r  = _d_resp.get("encabezados") or {}
                _tabla_activa_ctx = {
                    "titulo": _d_resp.get("titulo") or conv.get("explicacion", ""),
                    "estado": "respondido",
                    "columnas": [
                        {"interno": c, "visible": _enc_r.get(c, formatear_encabezado(c))}
                        for c in _cols_r
                    ],
                    "sql": (conv.get("sql_generado") or "")[:400],
                }
            elif conv.get("explicacion"):
                _tabla_activa_ctx = {
                    "titulo": conv.get("explicacion", ""),
                    "estado": "respondido",
                    "columnas": [],
                    "sql": (conv.get("sql_generado") or "")[:400],
                }

    system_prompt = build_system_prompt(
        sucursal_id=context["sucursal_id"],
        is_admin=context["is_admin"],
        username=context["username"],
        sucursal_nombre=context["sucursal_nombre"],
        sucursales=sucursales,
        nombre_usuario=_nombre_usuario_display,
        historial=_historial_ctx,
        tabla_activa=_tabla_activa_ctx,
        contexto_activo=contexto_activo,
    )

    # [F7] Detección de sucursal pedida (solo admin)
    sucursal_pedida_id = None
    sucursal_pedida_nombre = None
    if context["is_admin"] and sucursales:
        _m_suc = _re.search(r'sucursal\s+(\w+(?:\s+\w+)?)', pregunta, _re.IGNORECASE)
        if _m_suc:
            _token = _m_suc.group(1).strip().lower()
            for _s in sucursales:
                if str(_s["id"]) == _token or _token in _s["nombre"].lower():
                    sucursal_pedida_id = _s["id"]
                    sucursal_pedida_nombre = _s["nombre"]
                    break
            if sucursal_pedida_id is None:
                _lista = ", ".join(f"'{s['nombre']}'" for s in sucursales)
                return {
                    "success": False,
                    "error": f"No existe la sucursal solicitada. Sucursales disponibles: {_lista}.",
                    "status_code": 400,
                }

    _pregunta_entender = _pf_pregunta_override or pregunta
    if context["is_admin"] and sucursal_pedida_id:
        _pregunta_entender = (
            pregunta
            + f"\n[FILTRO OBLIGATORIO]: El WHERE debe contener: idsucursal = {sucursal_pedida_id}."
        )
    elif not context["is_admin"] and context["sucursal_id"]:
        _pq_suc = (pregunta or "").lower()
        # No-admin pidiendo todas/otras sucursales: bloquear con aviso claro.
        if _re.search(
            r"\b(?:todas?\s+(?:las\s+)?sucursales|todos?\s+las\s+sucursales|todas?\s+las\s+sedes|"
            r"cada\s+sucursal|por\s+sucursal|todas\s+mis\s+sucursales|"
            r"de\s+las\s+sucursales|otras?\s+sucursales)\b",
            _pq_suc,
        ):
            _suc_nom = (context.get("sucursal_nombre") or "tu sucursal asignada").strip()
            _suc_display = _suc_nom if _suc_nom.lower().startswith("sucursal") else f"Sucursal {_suc_nom}"
            return {
                "success": True,
                "tipo_respuesta": "consulta",
                "respuesta": f"Solo tienes acceso a la {_suc_display}.",
                "pregunta": f"¿Quieres ver las ventas de la {_suc_display}?",
                "sql": "",
                "datos": [],
                "columnas": [],
                "total_filas": 0,
                "es_consulta_vacia": True,
                "meta": {"motivo": "sucursal_no_autorizada"},
            }
        # Si el no-admin menciona otra sucursal, dar la instrucción a Gemini desde el inicio
        # para evitar el reintento costoso (fix del tiempo de 57s)
        _mh = _re.findall(r'sucursal\s+(\w+)', pregunta.lower())
        _suc_id_h = str(context["sucursal_id"])
        _suc_l_h  = context["sucursal_nombre"].lower()
        if any(_m != _suc_id_h and _m not in _suc_l_h for _m in _mh):
            _pregunta_entender = (
                pregunta
                + f"\n[NOTA]: Solo tienes acceso a tu sucursal."
                f" Genera la consulta filtrando por idsucursal = {context['sucursal_id']}."
            )

    # B.10 – Inyectar fechas pre-calculadas para que Gemini no las adivine ─────
    _per_pre = _detectar_periodo_simple(_pregunta_entender)
    if _per_pre:
        _ini_pre, _fin_pre = _per_pre[0].isoformat(), _per_pre[1].isoformat()
        _pregunta_entender += (
            f"\n[FECHAS PRE-CALCULADAS]: fecha_inicio={_ini_pre}, fecha_fin={_fin_pre}."
            " Usa EXACTAMENTE estas fechas en la cláusula WHERE del SQL."
        )

    # ── ENTENDER: llamada única a Gemini ──────────────────────────────────────
    modelo_usado = None
    _reintentos = 0
    _t_entender = 0.0
    _t_sql = 0.0
    _t_responder = 0.0
    t0_entender = time.time()
    entender_resp = {}
    entender_tipo = None
    pregunta_completa = pregunta   # puede sobreescribirse por ENTENDER
    if _entender_directo:
        # Undo detectado Python-first: omitir llamada a Gemini
        entender_tipo = _entender_directo
    else:
        try:
            entender_resp = _call_gemini_con_reintento(system_prompt, _pregunta_entender)
            modelo_usado = entender_resp.pop("_modelo_usado", None)
            _t_entender = time.time() - t0_entender
            logger.info("[ENTENDER] Gemini: %.0f ms | modelo: %s | tipo: %s",
                        _t_entender * 1000, modelo_usado, entender_resp.get("tipo"))
            entender_tipo = entender_resp.get("tipo", "")
            pregunta_completa = entender_resp.get("pregunta_completa") or pregunta
        except GeminiClientError as gce:
            elapsed = (time.time() - start_time) * 1000
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                estado="ERROR_LLM",
                tiempo_ejecucion_ms=elapsed,
                mensaje_error=str(gce),
            )
            _err_msg = str(gce)
            if "429" in _err_msg or "agotados" in _err_msg.lower():
                _err_msg = "Se alcanzó el límite de uso de la IA. Intenta en unos minutos."
            return {"success": False, "error": _err_msg, "status_code": 500}
        except Exception as _e_ent:
            _t_entender = time.time() - t0_entender
            logger.warning("ENTENDER: Gemini falló (%.1fs, %s), usando fallback Python.", _t_entender, _e_ent)
            entender_tipo = _fallback_tipo(pregunta, conv)

        if not entender_tipo:
            entender_tipo = _fallback_tipo(pregunta, conv)

    # El periodo en curso se guarda en el contexto hasta hoy, no hasta el final
    # del mes/año que pudo proponer el modelo. Así "compáralo con octubre"
    # hereda un fin de noviembre correcto.
    _per_cur_ent = _detectar_periodo_en_curso(pregunta)
    if _per_cur_ent:
        entender_resp["fecha_inicio"] = _per_cur_ent["inicio"]
        entender_resp["fecha_fin"] = _per_cur_ent["fin"]
        entender_resp["periodo_etiqueta"] = _per_cur_ent.get("label") or entender_resp.get("periodo_etiqueta", "")

    # ── Dispatch por tipo ─────────────────────────────────────────────────────
    if entender_tipo == "conversacion":
        _resp_conv = (entender_resp.get("respuesta") or "").strip()
        if not _resp_conv:
            _resp_conv = "¿En qué puedo ayudarte con ventas, inventario, compras o clientes?"
        # El saludo aparece solo en el primer turno o si el usuario saluda.
        if _turnos_previos > 0 and not any(
                k in _qt(pregunta or "").lower()
                for k in ("hola", "buenas", "buenos dias", "hey", "holis")):
            _resp_conv = _quitar_saludo(_resp_conv)
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            sql_generado="",
            estado="OK",
            categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            modelo_usado=modelo_usado,
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_conv[:300], "ts": datetime.now().isoformat()},
            tema_activo=None,
            pregunta_pendiente=None,
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _resp_conv,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    if entender_tipo == "cancelar":
        if conv:
            actualizar_conversacion(conv["id"], estado="cancelado")
        return {
            "success": True,
            "tipo_respuesta": "cancelado",
            "respuesta": "Entendido, no se generará el reporte. ¿En qué más puedo ayudarte?",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": conv["log_id"] if conv else None,
        }

    if entender_tipo == "aclarar":
        _resp_acl = (entender_resp.get("respuesta") or "").strip()
        if not _resp_acl:
            _resp_acl = "No entendí bien tu consulta. ¿Puedes ser más específico?"
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_acl[:300], "ts": datetime.now().isoformat()},
            tema_activo=None,
            pregunta_pendiente=pregunta,
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _resp_acl,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    if entender_tipo == "accion_bloqueada":
        _resp_blq = (entender_resp.get("respuesta") or "").strip()
        elapsed = (time.time() - start_time) * 1000
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="ERROR_SECURITY",
            tiempo_ejecucion_ms=elapsed,
            mensaje_error="Acción bloqueada por ENTENDER.",
            modelo_usado=modelo_usado,
        )
        _txt_blq = _resp_blq or "Solo puedo consultar información, no modificarla ni eliminarla."
        _r_blq = _resp_vaga(_txt_blq)
        _r_blq["titulo"] = "Consulta no permitida"
        _r_blq["solo_lectura"] = True
        _r_blq["pregunta"] = "¿Qué datos quieres consultar?"
        return _r_blq

    if entender_tipo == "generar_reporte":
        if not conv:
            # Intentar recuperar la última conversación cancelada reciente
            _conv_canc = get_ultima_conv_cancelada(context["user_id"])
            if _conv_canc:
                actualizar_conversacion(_conv_canc["id"], estado="respondido")
                conv = {**_conv_canc, "estado": "respondido"}
            else:
                return {
                    "success": True,
                    "tipo_respuesta": "conversacion",
                    "respuesta": "¿De qué datos quieres el reporte?",
                    "puede_generar_reporte": False,
                    "sugerencia": None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "totales": {}, "tiene_grafico": False,
                    "log_id": None,
                }
        if conv["estado"] == "respondido":
            try:
                cols_vp, rows_vp = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("ENTENDER/generar_reporte/eleccion_tipo: conv_id=%s: %s", conv["id"], _e)
                cols_vp, rows_vp = [], []
            cols_vp_enr, rows_vp_enr, _opcionales_vp = [], [], []
            if cols_vp:
                cols_vp_enr, rows_vp_enr, _opcionales_vp = _enriquecer_filas(
                    conv.get("categoria") or "", cols_vp, rows_vp,
                    sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
            # Las plantillas nunca se aplican solas: hace falta pedirlas.
            _plantilla_ec = None
            _diseno_vp2 = diseno_por_defecto(conv.get("categoria") or "", cols_vp_enr, conv.get("explicacion") or "")
            actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_vp2)
            _totales_vp2 = calcular_totales_y_kpis(cols_vp_enr, rows_vp_enr)
            _cls_vp2 = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_vp2 = _cls_vp2().hallazgos(cols_vp_enr, rows_vp_enr) if rows_vp_enr else ""
            _vista_vp2 = construir_vista_previa(_diseno_vp2, cols_vp_enr, rows_vp_enr, _totales_vp2, _hall_vp2)
            _vista_vp2["tipo_grafico"] = _diseno_vp2.get("tipo_grafico", "ninguno")
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "respuesta": "Aquí tienes la vista previa. Puedes descargarla en PDF o Excel desde la vista previa.",
                "vista_previa": _vista_vp2,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": {"id": _plantilla_ec["id"], "nombre": _plantilla_ec["nombre"]} if _plantilla_ec else None,
                "columnas": [], "filas": [],
                "total_filas": len(rows_vp_enr),
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
                "columnas_opcionales": _opcionales_vp,
            }
        elif conv["estado"] == "vista_previa":
            log_gen = get_log_by_id(conv["log_id"])
            if not log_gen:
                return {"success": False, "error": "No se encontró el registro original.", "status_code": 404}
            try:
                cols_gen, rows_gen = _revalidar_y_ejecutar(log_gen["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("ENTENDER/generar_reporte/vista_previa: conv_id=%s: %s", conv["id"], _e)
                return {"success": False, "error": "No se pudo recuperar los datos para el reporte.", "status_code": 500}
            _diseno_cg = None
            if conv.get("diseno_json"):
                try:
                    _diseno_cg = _json.loads(conv["diseno_json"])
                except Exception as _e_dj:
                    logger.warning("ENTENDER/generar_reporte: diseno_json inválido: %s", _e_dj)
            if columnas_config:
                _diseno_cg = _diseno_cg or diseno_por_defecto(
                    log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
                )
                _diseno_cg["columnas"] = [item["key"] for item in columnas_config]
                _diseno_cg["encabezados"] = {
                    item["key"]: item["etiqueta"]
                    for item in columnas_config
                    if item.get("etiqueta") and item["etiqueta"] != formatear_encabezado(item["key"])
                }
            archivos = _generar_archivos_reporte(log_gen, context, cols_gen, rows_gen, max_rows, diseno=_diseno_cg)
            actualizar_conversacion(conv["id"], estado="generado")
            _firma_cg = "|".join(sorted(cols_gen))
            _diseno_cg_save = _diseno_cg or diseno_por_defecto(
                log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
            )
            _nombre_cg = _limpiar_titulo_plantilla(_diseno_cg_save.get("titulo") or log_gen.get("explicacion") or "Reporte")
            if guardar_plantilla:
                try:
                    guardar_o_actualizar_plantilla(
                        user_id=context["user_id"],
                        categoria=log_gen.get("categoria") or "",
                        firma=_firma_cg,
                        nombre=_nombre_cg,
                        diseno=_diseno_cg_save,
                        pregunta=log_gen.get("pregunta") or "",
                    )
                except Exception as _e_pt:
                    logger.warning("ENTENDER/generar_reporte: no se pudo guardar plantilla: %s", _e_pt)
            _resp_gen = {
                "success": True,
                "tipo_respuesta": "reporte_generado",
                "respuesta": ("Listo. Tu reporte ha sido generado. Puedes descargarlo abajo."
                              + ("" if guardar_plantilla else " ¿Quieres guardarlo como plantilla?")),
                "puede_generar_reporte": False,
                "sugerencia": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": bool(archivos.get("excel_grafico_nombre")),
                "log_id": conv["log_id"],
                **archivos,
            }
            if not guardar_plantilla:
                _resp_gen["solicitar_guardar_plantilla"] = True
                _resp_gen["plantilla_data"] = {
                    "firma": _firma_cg,
                    "nombre": _nombre_cg,
                    "categoria": log_gen.get("categoria") or "",
                    "pregunta": log_gen.get("pregunta") or "",
                    "diseno": _diseno_cg_save,
                }
                try:
                    _ta_pt_gen = (contexto_activo or {}).get("tema_activo") or {}
                    upsert_contexto(
                        context["user_id"], nuevo_turno=None,
                        tema_activo={**_ta_pt_gen, "guardar_plantilla_pendiente": {
                            "firma": _firma_cg,
                            "nombre": _nombre_cg,
                            "categoria": log_gen.get("categoria") or "",
                            "pregunta": log_gen.get("pregunta") or "",
                            "diseno": _diseno_cg_save,
                            "solicitado_nombre": False,
                        }},
                        pregunta_pendiente=None,
                    )
                except Exception as _e_pt_pending:
                    logger.warning(" ENTENDER/generar_reporte: no se pudo marcar plantilla pendiente: %s", _e_pt_pending)
            return _resp_gen
        else:
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": "No hay una vista previa activa para confirmar. Primero haz una consulta.",
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"] if conv else None,
            }

    if entender_tipo == "editar_tabla":
        if not conv:
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": "No hay una tabla activa para editar. Primero realiza una consulta.",
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": None,
            }

        # ── Re-ejecutar SQL para obtener columnas/filas actuales ──────────────
        try:
            _cols_et, _rows_et = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
        except Exception as _e_et:
            logger.error("ENTENDER/editar_tabla: re-ejecución SQL falló: %s", _e_et)
            return {"success": False, "error": "No se pudo recuperar los datos para editar la vista.", "status_code": 500}
        _cols_et, _rows_et, _opcionales_et = _enriquecer_filas(
            conv.get("categoria") or "", _cols_et, _rows_et,
            sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))

        # ── Diseño actual (persiste entre respondido → vista_previa) ──────────
        _diseno_et = (
            _json.loads(conv["diseno_json"])
            if conv.get("diseno_json")
            else diseno_por_defecto(conv.get("categoria") or "", _cols_et, conv.get("explicacion") or "")
        )
        _encabezados_et = _diseno_et.get("encabezados") or {}
        _cols_vis_et    = _diseno_et.get("columnas") or _cols_et

        # ── Historial de diseños para undo (hasta 5 estados) ─────────────────
        _hist_disenos: list = []
        try:
            if conv.get("historial_disenos_json"):
                _hist_disenos = _json.loads(conv["historial_disenos_json"]) or []
        except Exception:
            _hist_disenos = []

        # ── Python-first: intentar parsear sin llamar a Gemini ───────────────
        _py_ops, _necesita_gemini, _es_deshacer = parsear_operaciones_python(
            pregunta, _cols_vis_et, _encabezados_et
        )

        # ── Deshacer ─────────────────────────────────────────────────────────
        if _es_deshacer:
            if not _hist_disenos:
                return {
                    "success": True,
                    "tipo_respuesta": "conversacion",
                    "respuesta": "No hay cambios anteriores que deshacer.",
                    "puede_generar_reporte": False,
                    "sugerencia": None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"],
                }
            _diseno_restaurado = _hist_disenos.pop()
            actualizar_conversacion(
                conv["id"],
                estado="vista_previa",
                diseno=_diseno_restaurado,
                historial_disenos=_hist_disenos if _hist_disenos else None,
            )
            _tot_r  = calcular_totales_y_kpis(_cols_et, _rows_et)
            _cls_r  = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_r = _cls_r().hallazgos(_cols_et, _rows_et) if _rows_et else ""
            _vista_r = construir_vista_previa(_diseno_restaurado, _cols_et, _rows_et, _tot_r, _hall_r)
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "respuesta": "Restauré el diseño anterior. ¿Quieres otro cambio o genero el reporte?",
                "vista_previa": _vista_r,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": conv.get("filas_devueltas") or 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
                "columnas_opcionales": _opcionales_et,
            }

        # ── Obtener ops: Python primero; si falla → DISENO_PROMPT ─────────────
        _origen_ops = "python"
        if _py_ops:
            _ops_et = _py_ops
        elif _necesita_gemini:
            _origen_ops = "gemini_diseno"
            _muestra_et = _rows_et[:2] if _rows_et else []
            _ctx_diseno = {
                "titulo": _diseno_et.get("titulo", ""),
                "columnas_disponibles": [
                    {"interno": c, "visible": _encabezados_et.get(c, formatear_encabezado(c))}
                    for c in _cols_vis_et
                ],
                "filas_ejemplo": [
                    {c: (row[i] if isinstance(row, list) else row.get(c, ""))
                     for i, c in enumerate(_cols_vis_et[:8])}
                    for row in _muestra_et
                ],
            }
            try:
                _diseno_raw = _call_gemini_con_reintento(
                    DISENO_PROMPT,
                    _json.dumps({"pedido": pregunta, "contexto": _ctx_diseno}, ensure_ascii=False),
                    temperature=0.1,
                )
                _diseno_parsed = _json.loads(_diseno_raw)
                if _diseno_parsed.get("mensaje") == "nueva_consulta":
                    return {
                        "success": True,
                        "tipo_respuesta": "conversacion",
                        "respuesta": "Eso parece una consulta nueva. ¿Quieres que busque esa información?",
                        "puede_generar_reporte": False,
                        "sugerencia": None,
                        "plantilla_disponible": None,
                        "columnas": [], "filas": [], "total_filas": 0,
                        "totales": {}, "tiene_grafico": False,
                        "log_id": conv["log_id"],
                    }
                _ops_et = _diseno_parsed.get("operaciones") or []
            except Exception as _e_dp:
                logger.warning("DISENO_PROMPT falló, usando ops de ENTENDER: %s", _e_dp)
                _ops_et = entender_resp.get("operaciones") or []
                _origen_ops = "entender_fallback"
        else:
            _ops_et = entender_resp.get("operaciones") or []
            _origen_ops = "entender"

        # Fallback determinista para columnas opcionales que el LLM no mapeó
        # (p. ej. «agrega la serie y numero» → numero_comprobante).
        if not _ops_et and _opcionales_et:
            _q_norm_opc = _qt(pregunta.lower())
            for _col_opc in _opcionales_et:
                _etq_opc = _qt(formatear_encabezado(_col_opc).lower())
                _palabras_opc = [
                    p for p in _re.findall(r"[a-z]{4,}", _etq_opc)
                    if p not in ("columna", "campo", "mostrar", "agregar")
                ]
                if any(p in _q_norm_opc for p in _palabras_opc):
                    _ops_et = [{"tipo": "mostrar_columna", "columna": _col_opc}]
                    _origen_ops = "python_opcional"
                    break

        if not _ops_et:
            _encab_list = [_encabezados_et.get(c, formatear_encabezado(c)) for c in _cols_vis_et]
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": "No encontré esa columna. Las columnas son: " + ", ".join(_encab_list) + ".",
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
            }

        # ── Guardar diseño actual en historial antes de aplicar ───────────────
        _hist_disenos.append(_diseno_et)
        if len(_hist_disenos) > 5:
            _hist_disenos = _hist_disenos[-5:]

        # ── Aplicar operaciones ───────────────────────────────────────────────
        t0_editar = time.time()
        _diseno_nuevo_et, _aplicados_et, _rechazados_et = aplicar_operaciones(_diseno_et, _ops_et, _cols_et)
        logger.info(
            "[ASISTENTE] editar_tabla origen=%s ops=%d aplicados=%d rechazados=%d %.1fs",
            _origen_ops, len(_ops_et), len(_aplicados_et), len(_rechazados_et),
            time.time() - t0_editar,
        )

        actualizar_conversacion(
            conv["id"],
            estado="vista_previa",
            diseno=_diseno_nuevo_et,
            historial_disenos=_hist_disenos,
        )

        # ── Vista previa ──────────────────────────────────────────────────────
        _totales_et = calcular_totales_y_kpis(_cols_et, _rows_et)
        _cls_et = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
        _hallazgos_et = _cls_et().hallazgos(_cols_et, _rows_et) if _rows_et else ""
        _vista_et = construir_vista_previa(_diseno_nuevo_et, _cols_et, _rows_et, _totales_et, _hallazgos_et)

        # ── Confirmación con encabezados visibles ─────────────────────────────
        def _vis_enc(col_int):
            return _encabezados_et.get(col_int) or formatear_encabezado(col_int)

        _quitadas_conf, _renombradas_conf, _otros_conf = [], [], []
        for _op in _ops_et:
            _t = _op.get("tipo", "")
            if _t == "quitar_columna":
                _quitadas_conf.append(_vis_enc(_op.get("columna", "")))
            elif _t == "mostrar_columna":
                _otros_conf.append(f"devolví {_vis_enc(_op.get('columna', ''))}")
            elif _t == "renombrar_columna":
                _nuevo_cap = ' '.join(
                    w[0].upper() + w[1:] if w else w
                    for w in _op.get('nuevo_nombre', '').split()
                )[:60]
                _renombradas_conf.append(
                    f"'{_vis_enc(_op.get('columna', ''))}' por '{_nuevo_cap}'"
                )
            elif _t == "cambiar_titulo":
                _otros_conf.append(f"puse de título '{_op.get('texto', '')}'")
            elif _t == "ordenar":
                _dir_s = "descendente" if _op.get("direccion") == "desc" else "ascendente"
                _otros_conf.append(f"ordené por {_vis_enc(_op.get('columna', ''))} {_dir_s}")
            elif _t in ("quitar_seccion", "mostrar_seccion"):
                _sec_s = str(_op.get("seccion", ""))
                _accion_s = "quité" if _t == "quitar_seccion" else "activé"
                _otros_conf.append(f"{_accion_s} la sección {_sec_s}")
            elif _t == "limitar_filas":
                _otros_conf.append(f"limité la tabla a {_op.get('n', '')} filas")
            elif _t == "cambiar_tipo_grafico":
                _otros_conf.append("cambié el tipo de gráfico")

        def _join_y(items):
            if not items: return ""
            if len(items) == 1: return items[0]
            return ", ".join(items[:-1]) + " y " + items[-1]

        _partes_conf = []
        if _quitadas_conf:
            _partes_conf.append("quité " + _join_y(_quitadas_conf))
        if _renombradas_conf:
            _partes_conf.append("cambié " + _join_y(_renombradas_conf))
        for _o in _otros_conf:
            _partes_conf.append(_o[0].lower() + _o[1:])

        if _aplicados_et:
            if not _partes_conf:
                _partes_conf.append("apliqué los cambios que pediste")
            if len(_partes_conf) == 1:
                _cuerpo = _partes_conf[0]
            else:
                _cuerpo = ", ".join(_partes_conf[:-1]) + ", y " + _partes_conf[-1]
            _resp_et = "Listo. " + _cuerpo[0].upper() + _cuerpo[1:] + "."
            if _quitadas_conf:
                _resp_et += " Si querías conservar alguna, dime 'devuélvela'."
            else:
                _resp_et += " ¿Quieres otro cambio o genero el reporte?"
        elif _rechazados_et:
            _encab_list = [_encabezados_et.get(c, formatear_encabezado(c)) for c in _cols_vis_et]
            _resp_et = "No encontré esa columna. Las columnas son: " + ", ".join(_encab_list) + "."
        else:
            _resp_et = "No entendí qué cambio querías. Puedes pedir: quitar columna, ordenar por, cambiar el título, renombrar."

        return {
            "success": True,
            "tipo_respuesta": "vista_previa",
            "respuesta": _resp_et,
            "vista_previa": _vista_et,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [],
            "total_filas": conv.get("filas_devueltas") or 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": conv["log_id"],
            "cambios_aplicados": _aplicados_et,
            "cols_renombradas": [
                op.get("columna") for op in _ops_et
                if op.get("tipo") == "renombrar_columna"
            ],
            "columnas_opcionales": _opcionales_et,
        }

    # entender_tipo == "consulta" (o fallback): extraer SQL y continuar
    raw_sql = entender_resp.get("sql", "") or ""
    explicacion = entender_resp.get("explicacion", "")
    resumen_ejecutivo = entender_resp.get("resumen_ejecutivo", "")
    _graf = entender_resp.get("grafico", {})
    grafico_tipo = _graf.get("tipo", "") if isinstance(_graf, dict) else ""
    categoria = entender_resp.get("categoria", "")
    accion_bloqueada = bool(entender_resp.get("accion_bloqueada", False))

    # [PARTE 3] Regla fija Python para "stock bajo": siempre usar SQL fijo (resultados consistentes)
    _pregunta_lower = pregunta.lower()
    _es_stock_bajo = any(k in _pregunta_lower for k in _STOCK_BAJO_KEYS)
    if _es_stock_bajo:
        raw_sql = _build_stock_bajo_sql(context["sucursal_id"], context["is_admin"], sucursales)
        if not categoria:
            categoria = "inventario"
        if not explicacion:
            explicacion = "Artículos con stock por debajo del mínimo"
        logger.info("[PARTE3] Stock bajo: SQL dinámico aplicado (sucursal_id=%s, is_admin=%s).",
                    context["sucursal_id"], context["is_admin"])

    # Sanitizar columna saldo en SQL de Gemini para usuarios no-admin
    if not _es_stock_bajo and not context["is_admin"] and context["sucursal_id"] and raw_sql.strip():
        _sql_sanitizado, _sql_err = _sanitizar_sql_stock(
            raw_sql, context["sucursal_id"], context["is_admin"],
            context, pregunta, system_prompt, modelo_usado,
        )
        if _sql_err:
            return {"success": False, "error": _sql_err, "status_code": 403}
        if _sql_sanitizado:
            raw_sql = _sql_sanitizado

    # Red de seguridad: SQL sin FROM (texto fijo o SELECT 1)
    if raw_sql.strip() and not _re.search(r'\bFROM\b', raw_sql, _re.IGNORECASE):
        _fallback_conv = (explicacion or "").strip()
        if not _fallback_conv:
            _fallback_conv = "¿En qué puedo ayudarte con ventas, inventario, compras o clientes?"
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            sql_generado="",
            estado="OK",
            categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            modelo_usado=modelo_usado,
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _fallback_conv,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    # [F6] Bloqueo de acciones de escritura o SQL vacío
    if accion_bloqueada or not raw_sql.strip() or "WHERE 1 = 0" in raw_sql.upper():
        elapsed = (time.time() - start_time) * 1000
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="ERROR_SECURITY",
            tiempo_ejecucion_ms=elapsed,
            mensaje_error="Acción bloqueada: consulta de escritura o SQL vacío rechazado.",
            modelo_usado=modelo_usado,
        )
        _r_blq = _resp_vaga(
            "Solo puedo consultar información, no modificarla ni eliminarla.")
        _r_blq["titulo"] = "Consulta no permitida"
        _r_blq["solo_lectura"] = True
        _r_blq["pregunta"] = "¿Qué datos quieres consultar?"
        return _r_blq

    # [F5] Aviso si el usuario menciona una sucursal diferente a la suya
    _suc_aviso_display = None
    if not context["is_admin"] and context["sucursal_nombre"]:
        _matches = _re.findall(r'sucursal\s+(\w+)', pregunta.lower())
        _suc_id = str(context["sucursal_id"])
        _suc_l  = context["sucursal_nombre"].lower()
        for _m in _matches:
            if _m != _suc_id and _m not in _suc_l:
                _suc_display = context["sucursal_nombre"]
                if _suc_display.lower().startswith("sucursal "):
                    _suc_display = _suc_display[9:]
                _suc_aviso_display = _suc_display
                explicacion = (
                    f"Solo tienes acceso a la Sucursal {_suc_display}. "
                    f"Se muestran los datos de tu sucursal. " + explicacion
                )
                break

    # 2. Validación de SQL con sql_guard (con reintento de Gemini si falta el filtro de sucursal)
    validated_sql = None
    try:
        validated_sql = validate_and_sanitize_sql(
            raw_sql,
            sucursal_id=context["sucursal_id"],
            is_admin=context["is_admin"],
            max_rows_limit=max_rows
        )
    except SQLValidationError as sve:
        if sve.is_sucursal_violation:
            _reintentos += 1
            # Reintento A: Pedir a Gemini que regenere incluyendo el filtro obligatorio
            logger.warning("Intento 1 falló por filtro de sucursal. Pidiendo regeneración a Gemini...")
            retry_prompt = (
                f"Pregunta original: {pregunta}\n"
                f"Tu consulta anterior fue: {raw_sql}\n"
                f"REGLA DE SEGURIDAD VIOLADA: Omitiste el filtro obligatorio 'idsucursal = {context['sucursal_id']}'. "
                f"Regenera la consulta SQL e incluye OBLIGATORIAMENTE 'idsucursal = {context['sucursal_id']}' en el WHERE."
            )
            try:
                retry_response = _call_gemini_con_reintento(system_prompt, retry_prompt)
                modelo_usado = retry_response.pop("_modelo_usado", modelo_usado)
                raw_sql = retry_response.get("sql", "")
                explicacion = retry_response.get("explicacion", explicacion)
                resumen_ejecutivo = retry_response.get("resumen_ejecutivo", resumen_ejecutivo)
                _graf_r = retry_response.get("grafico", {})
                grafico_tipo = _graf_r.get("tipo", grafico_tipo) if isinstance(_graf_r, dict) else grafico_tipo
                categoria = retry_response.get("categoria", categoria)
                validated_sql = validate_and_sanitize_sql(
                    raw_sql,
                    sucursal_id=context["sucursal_id"],
                    is_admin=context["is_admin"],
                    max_rows_limit=max_rows
                )
            except Exception as e_retry:
                elapsed = (time.time() - start_time) * 1000
                log_query(
                    user_id=context["user_id"],
                    username=context["username"],
                    sucursal_id=context["sucursal_id"],
                    pregunta=pregunta,
                    sql_generado=raw_sql,
                    estado="ERROR_SECURITY",
                    tiempo_ejecucion_ms=elapsed,
                    mensaje_error=f"Rechazado tras reintento: {e_retry}"
                )
                return {
                    "success": False,
                    "error": "Por políticas de seguridad y aislamiento de sucursal, no fue posible procesar la consulta.",
                    "status_code": 400
                }
        else:
            elapsed = (time.time() - start_time) * 1000
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado=raw_sql,
                estado="ERROR_VALIDATION",
                tiempo_ejecucion_ms=elapsed,
                mensaje_error=str(sve)
            )
            return {
                "success": False,
                "error": f"Consulta no permitida: {str(sve)}",
                "status_code": 400
            }

    # [F7b] Verificar que el SQL incluya el filtro de sucursal pedida por el admin
    if context["is_admin"] and sucursal_pedida_id and validated_sql:
        if not _re.search(rf'\bidsucursal\s*=\s*{sucursal_pedida_id}\b', validated_sql, _re.IGNORECASE):
            _r2_prompt = (
                f"Pregunta: {pregunta}\nSQL anterior (incorrecto): {validated_sql}\n"
                f"OBLIGATORIO: incluye en el WHERE 'idsucursal = {sucursal_pedida_id}'."
            )
            try:
                _r2 = _call_gemini_con_reintento(system_prompt, _r2_prompt)
                _r2.pop("_modelo_usado", None)
                _sql2 = validate_and_sanitize_sql(
                    _r2.get("sql", ""),
                    sucursal_id=context["sucursal_id"],
                    is_admin=context["is_admin"],
                    max_rows_limit=max_rows,
                )
                validated_sql = _sql2
                explicacion = _r2.get("explicacion", explicacion)
                categoria = _r2.get("categoria", categoria)
                grafico_tipo = (_r2.get("grafico") or {}).get("tipo", grafico_tipo)
            except Exception:
                pass  # Si el reintento falla, usar el SQL anterior

    logger.info("[ASISTENTE] admin=%s sucursal_pedida=%s sucursal_usada=%s",
                context["is_admin"], sucursal_pedida_nombre, context["sucursal_nombre"])

    # 3. Ejecución segura en MySQL (con un reintento de autocorrección si falla)
    columns = []
    rows = []
    t0_sql = time.time()
    _sql_fix_tried = False
    while True:
        try:
            # Los periodos en curso nunca deben traer fechas posteriores a hoy,
            # incluso si la base contiene datos cargados por error.
            validated_sql = _limitar_sql_a_hoy(validated_sql, pregunta)
            with connection.cursor() as cursor:
                cursor.execute(validated_sql)
                if cursor.description:
                    columns = [col[0] for col in cursor.description]
                    raw_rows = cursor.fetchall()
                    for r in raw_rows:
                        rows.append([serialize_cell_value(val) for val in r])
            break  # éxito
        except Exception as db_err:
            elapsed = (time.time() - start_time) * 1000
            logger.error("Error al ejecutar SQL en MySQL: %s. SQL: %s", db_err, validated_sql)
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado=validated_sql,
                estado="ERROR_SQL",
                tiempo_ejecucion_ms=elapsed,
                mensaje_error=str(db_err)
            )
            if _sql_fix_tried:
                return {
                    "success": False,
                    "error": "No pude completar la consulta con los datos solicitados. Intenta reformular tu pregunta.",
                    "status_code": 500
                }
            # Primer fallo: pedir corrección a Gemini
            _reintentos += 1
            logger.warning("SQL falló, pidiendo corrección a Gemini: %s", db_err)
            _fix_prompt = (
                f"Pregunta: {pregunta}\n"
                f"SQL que falló: {validated_sql}\n"
                f"Error MySQL: {db_err}\n"
                f"Corrige el SQL para que funcione. Responde SOLO con JSON con campos 'sql', 'explicacion', 'categoria'."
            )
            try:
                _r_fix = _call_gemini_con_reintento(system_prompt, _fix_prompt)
                _r_fix.pop("_modelo_usado", None)
                _sql_corregido = (_r_fix.get("sql") or "").strip()
                if not _sql_corregido:
                    raise ValueError("Gemini no devolvió SQL corregido")
                validated_sql = validate_and_sanitize_sql(
                    _sql_corregido,
                    sucursal_id=context["sucursal_id"],
                    is_admin=context["is_admin"],
                    max_rows_limit=max_rows,
                )
                if _r_fix.get("explicacion"):
                    explicacion = _r_fix["explicacion"]
                if _r_fix.get("categoria"):
                    categoria = _r_fix["categoria"]
                _sql_fix_tried = True
                logger.info("SQL corregido por Gemini, reintentando ejecución.")
            except Exception as _e_fix:
                logger.error("Autocorrección SQL falló: %s", _e_fix)
                return {
                    "success": False,
                    "error": "No pude completar la consulta con los datos solicitados. Intenta reformular tu pregunta.",
                    "status_code": 500
                }

    _t_sql = time.time() - t0_sql
    elapsed_ms = (time.time() - start_time) * 1000
    row_count = len(rows)
    logger.info("[ASISTENTE] SQL: %.0f ms | filas: %d", _t_sql * 1000, row_count)

    # [F3] Resumen ejecutivo para resultados vacíos
    if row_count == 0:
        _vacios = {
            "financiero": "No se registraron ventas en el período consultado.",
            "inventario": "No hay productos que cumplan esa condición.",
            "compras":    "No se registraron compras en el período consultado.",
            "clientes":   "No se encontraron clientes con ese criterio.",
        }
        if categoria in _vacios:
            resumen_ejecutivo = _vacios[categoria]

    # Regla de máxima prioridad: 1 sola fila → nunca gráfico, sin excepciones
    _pregunta_lower = pregunta.lower()
    if len(rows) <= 1:
        grafico_tipo = "ninguno"
    else:
        # Override: si el usuario pidió explícitamente un gráfico, ignorar "ninguno" de la IA
        _pide_grafico = any(k in _pregunta_lower for k in
                            ("diagrama", "gráfico", "grafico", "gráficame", "graficame"))
        if _pide_grafico and grafico_tipo in ("", "ninguno") and columns:
            _LABEL_KEYS = ("cliente", "proveedor", "producto", "vendedor", "sucursal", "categoria")
            cols_lower = [c.lower() for c in columns]
            has_time  = any(k in c for c in cols_lower for k in _TIME_KEYS)
            has_label = any(k in c for c in cols_lower for k in _LABEL_KEYS)
            if has_time:
                grafico_tipo = "barras_tiempo"
            elif has_label:
                grafico_tipo = "barras_h"
            else:
                grafico_tipo = "barras"

        # Override específico: "menos vendidos" → siempre barras_h
        _MENOS_KEYS = ("menos vendidos", "menos vendido", "menor venta", "menor movimiento")
        if any(k in _pregunta_lower for k in _MENOS_KEYS) and grafico_tipo in ("", "ninguno"):
            grafico_tipo = "barras_h"

    # 4. PASO 3 – RESPONDER: llamar a Gemini para redactar respuesta natural
    # Totales solo de importe/cantidad (nunca RUC, DNI, códigos ni comprobantes).
    _totales_resp = calcular_totales_y_kpis(columns, rows)

    t0_responder = time.time()
    _pregunta_responder = pregunta
    if _suc_aviso_display:
        _pregunta_responder = (
            pregunta
            + f"\n[NOTA]: La consulta se ejecutó para la Sucursal {_suc_aviso_display}."
            f" En tu respuesta nombra solo esta sucursal ({_suc_aviso_display}),"
            f" no la que el usuario mencionó."
        )
    (_gem_resp, _mostrar_tabla, _ofrecer_reporte,
     _gem_titulo, _gem_conclusion, _gem_pregunta) = _llamar_responder(
        _pregunta_responder, columns, rows, _totales_resp
    )
    _t_responder = time.time() - t0_responder

    if _gem_resp:
        respuesta_texto = _gem_resp
        mostrar_tabla = _mostrar_tabla
        ofrecer_reporte = _ofrecer_reporte
    else:
        # Fallback Python cuando RESPONDER falla
        _vacios_conv = {
            "financiero": "No se registraron ventas en el período consultado.",
            "inventario": "No hay productos que cumplan esa condición.",
            "compras":    "No se registraron compras en el período consultado.",
            "clientes":   "No se encontraron clientes con ese criterio.",
        }
        if row_count == 0:
            respuesta_texto = _vacios_conv.get(
                categoria,
                resumen_ejecutivo or "No se encontraron resultados para tu consulta."
            )
            mostrar_tabla = False
            ofrecer_reporte = False
        elif row_count == 1:
            _exp1 = (explicacion or "Consulta procesada").rstrip(".")
            _partes_val = [
                formatear_celda(_col, _val)
                for _col, _val in zip(columns, rows[0])
                if _val not in (None, "")
            ]
            _partes_lbl = [
                f"{formatear_encabezado(_col)}: {formatear_celda(_col, _val)}"
                for _col, _val in zip(columns, rows[0])
                if _val not in (None, "")
            ]
            if len(_partes_val) == 1:
                respuesta_texto = f"{_exp1}: {_partes_val[0]}."
            elif _partes_lbl:
                respuesta_texto = _exp1 + ". " + " · ".join(_partes_lbl[:4]) + "."
            else:
                respuesta_texto = _exp1 + "."
            mostrar_tabla = False
            ofrecer_reporte = False
        else:
            # Tras un 503 con filas ya obtenidas, usar texto natural (total,
            # periodo y pregunta) en vez del listado de hallazgos técnico.
            respuesta_texto = _fallback_texto_natural(
                pregunta, columns, rows, _totales_resp, categoria, resumen_ejecutivo,
                context=context,
            )
            mostrar_tabla = False
            ofrecer_reporte = row_count > 0

    # PASO 3: determinar campo mostrar y forzar ofrecer_reporte=False
    _preg_norm_m = _qt((pregunta or "").strip()).lower()
    _TABLA_KEYS_M = (
        "tabla", "en tabla", "listado", "lista", "detalle", "detallado",
        "a detalle", "registro", "registros", "muestrame", "muéstrame",
        "me muestras", "muestramelo", "muéstramelo", "me muestra",
        "informacion completa", "información completa", "datos completos",
        "sus datos", "muestrame todo", "muéstrame todo", "lista completa",
        "ver todos", "todos los datos", "el listado",
    )
    # Si pidió reporte/informe/descarga, esta frase no debe forzar tabla: el
    # flujo de reporte conversacional es el que decide (vista previa o archivo).
    _pide_reporte_txt_m = any(k in _preg_norm_m for k in (
        "reporte", "informe", "descargar", "descarga", "pdf", "excel", "documento",
    ))
    _pide_tabla_m = (not _pide_reporte_txt_m) and any(
        k in _preg_norm_m for k in _TABLA_KEYS_M
    )
    _pide_grafico_m = any(k in _preg_norm_m for k in (
        "grafico", "gráfico", "barras", "barra", "linea", "línea", "graficalo", "grafícalo"
    ))
    # El gráfico solo aparece cuando el usuario lo pidió (en esta frase o en el
    # flujo de intención guardado). Gemini nunca lo decide por su cuenta.
    _grafico_solicitado_m = bool(_pide_grafico_m or _grafico_vago_resuelto)
    if not _grafico_solicitado_m:
        grafico_tipo = "ninguno"
    # Tabla y gráfico: solo cuando el usuario los pidió explícitamente.
    mostrar_tabla = _pide_tabla_m and row_count > 0
    _mostrar_campo = "tabla" if _pide_tabla_m else ("grafico" if _grafico_solicitado_m else "texto")
    if _grafico_vago_resuelto and row_count > 0:
        _mostrar_campo = "grafico"
        grafico_tipo = _grafico_vago_resuelto or grafico_tipo
    if row_count <= 1:
        mostrar_tabla = False
        if not _grafico_solicitado_m:
            _mostrar_campo = "texto"
            grafico_tipo = "ninguno"
    ofrecer_reporte = False  # nunca auto-ofrecer; el usuario pide reporte explícitamente

    # Descartar resúmenes de Gemini que solo repiten una fila con porcentaje.
    respuesta_texto = _resumen_claro_o_total(respuesta_texto, _totales_resp)

    # [F5] Anteponer aviso de sucursal si el no-admin preguntó por otra sucursal
    if _suc_aviso_display:
        respuesta_texto = (
            f"Solo tienes acceso a la Sucursal {_suc_aviso_display}. "
            f"Te muestro sus datos. {respuesta_texto}"
        )

    # Si el texto menciona el periodo en curso, se corrige el rango hasta hoy
    # y se deja el texto sin dobles puntos ni plurales incoherentes.
    respuesta_texto = _limpiar_texto_respuesta(respuesta_texto, pregunta, row_count)
    # Texto fijo para stock bajo, aunque Gemini haya respondido "Tenemos en N registros".
    if (categoria == "inventario" and row_count > 0
            and any(k in _pregunta_lower for k in _STOCK_BAJO_KEYS)):
        _txt_sb = _texto_stock_bajo_natural(columns, rows)
        if _txt_sb:
            respuesta_texto = _txt_sb

    # Ventas agrupadas por vendedor: texto natural, sin "Consulta de la sucursal".
    if (row_count > 0 and "vendedor" in _pregunta_lower
            and any("vendedor" in str(c).lower() for c in columns)):
        _txt_vend = _texto_ventas_por_vendedor(pregunta, columns, rows)
        if _txt_vend:
            respuesta_texto = _txt_vend

    # 5. Registro de auditoría exitoso en SQLite (NUNCA en MySQL de la empresa)
    log_id = log_query(
        user_id=context["user_id"],
        username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta,
        sql_generado=validated_sql,
        estado="OK",
        filas_devueltas=row_count,
        tiempo_ejecucion_ms=elapsed_ms,
        modelo_usado=modelo_usado,
        categoria=categoria,
        explicacion=explicacion,
        resumen=resumen_ejecutivo,
    )
    # Etapa 2: crear conversación activa. Las plantillas solo se usan si el
    # usuario pide «usa mi plantilla X», nunca de forma automática.
    if row_count > 0 and log_id and log_id > 0:
        crear_conversacion(context["user_id"], log_id)

    # 6a. Enriquecer filas con columnas opcionales (BD + derivadas); ocultas por defecto
    _opcionales_keys = []
    if row_count > 0 and categoria:
        try:
            columns, rows, _opcionales_keys = _enriquecer_filas(
                categoria, columns, rows,
                sucursal_id=context.get("sucursal_id"),
                is_admin=context.get("is_admin", False),
            )
        except Exception as _e_opt:
            logger.warning("_enriquecer_filas falló: %s", _e_opt)

    # 6. Calcular totales de importe/cantidad (para fila de resumen en frontend)
    totales = calcular_totales_y_kpis(columns, rows)

    # Sin sugerencias automáticas de reporte ni de plantillas: el usuario decide.
    _sugerencia = None
    _plantilla_disponible = None

    logger.info(
        "[ASISTENTE] tiempos: entender=%.1fs sql=%.1fs responder=%.1fs reintentos=%d modelo=%s",
        _t_entender, _t_sql, _t_responder, _reintentos, modelo_usado,
    )

    # ── Actualizar contexto de conversación ──────────────────────────────────
    try:
        _ctx_turno = {
            "pregunta": (pregunta_completa or pregunta)[:300],
            "resumen": (respuesta_texto or explicacion or "")[:300],
            "ts": datetime.now().isoformat(),
        }
        _ctx_tema = {
            "categoria": categoria or "",
            "sql": validated_sql or "",
            "columnas": columns or [],
            "filas_devueltas": row_count,
            "periodo_etiqueta": entender_resp.get("periodo_etiqueta", ""),
            "fecha_inicio": entender_resp.get("fecha_inicio", ""),
            "fecha_fin": entender_resp.get("fecha_fin", ""),
            "filtros_activos": entender_resp.get("filtros_activos", {}),
            "grafico_tipo": grafico_tipo or "ninguno",
            # El gráfico queda en pantalla hasta que el usuario pida otra cosa:
            # «muéstrame la tabla» debe conservarlo y devolver ambos.
            "grafico_activo": bool(row_count > 0
                                   and grafico_tipo not in ("", "ninguno")),
        }
        _sujeto_final = str(explicacion or "").strip()
        if (not _sujeto_final
                or "consulta de la sucursal" in _sujeto_final.lower()):
            _sujeto_final = str(pregunta_completa or pregunta or "los datos").strip()
        _pend_final = _armar_pendiente_resultado(
            {"respuesta": respuesta_texto, "columnas": columns, "filas": rows,
             "total_filas": row_count, "totales": totales, "log_id": log_id},
            ["tabla", "grafico", "comparacion"],
            sujeto=_sujeto_final, categoria=categoria or "")
        upsert_contexto(
            context["user_id"], nuevo_turno=_ctx_turno, tema_activo=_ctx_tema,
            pregunta_pendiente=(_json_global.dumps(_pend_final, ensure_ascii=False)
                                if _pend_final else None),
        )
    except Exception as _e_ctx:
        logger.warning("upsert_contexto final falló (no crítico): %s", _e_ctx)
        _pend_final = None

    # Lista ranking: para respuestas de texto con top-N (productos, clientes, vendedores).
    # Se construye solo cuando el orquestador responde en modo texto (no tabla).
    _lista_ranking = None
    _tarjetas = []
    if row_count > 0 and _mostrar_campo not in ("tabla",):
        _tarjetas = _construir_tarjetas(categoria, columns, rows, totales, context)

    return {
        "success": True,
        "tipo_respuesta": "consulta",
        "pregunta": pregunta,
        "pendiente_resultado": _pend_final if row_count > 0 else None,
        "explicacion": explicacion,
        "respuesta": respuesta_texto,
        "titulo": _gem_titulo,
        "conclusion": _gem_conclusion,
        "pregunta": _gem_pregunta,
        "mostrar": _mostrar_campo,
        "mostrar_tabla": mostrar_tabla,
        "ofrecer_reporte": False,
        "sugerencia": None,
        "puede_generar_reporte": row_count > 0,
        "plantilla_disponible": _plantilla_disponible,
        "sql": validated_sql if context["is_admin"] else None,
        "columnas": columns,
        "filas": rows,
        "total_filas": row_count,
        "tiene_grafico": grafico_tipo not in ("", "ninguno"),
        "grafico_tipo": grafico_tipo or "ninguno",
        "grafico_solicitado": _grafico_solicitado_m,
        "opciones": None,
        "log_id": log_id,
        "tiempo_ms": round(elapsed_ms, 2),
        "sucursal": context["sucursal_nombre"],
        "max_rows_alcanzado": row_count >= max_rows,
        "totales": totales,
        "columnas_opcionales": _opcionales_keys,
        "preguntas_relacionadas": _generar_preguntas_relacionadas(pregunta, columns, categoria, context) if row_count > 0 else [],
        "lista_ranking": _lista_ranking,
        "tarjetas": _tarjetas,
    }
