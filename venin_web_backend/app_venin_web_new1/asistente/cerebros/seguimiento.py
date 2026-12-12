"""Seguimiento sobre resultados recientes (seccion D), movido desde services.py."""

from __future__ import annotations

import re as _re

from .periodos import _detectar_periodo_simple, _qt


_RE_D_ONDE = _re.compile(
    r"(?:informacion|info|datos|detalle).{0,30}(?:de\s*)?onde\s+se\s+vend"
    r"|de\s*onde\s+se\s+vend", _re.IGNORECASE)


_RE_D_COMPROB = _re.compile(
    r"comprobantes?\s+(?:de\s+)?(?:esas?|estas?|los|esos)\s+ventas"
    r"|comprobantes?\s+de\s+(?:esas?|estas?)\b"
    r"|\b(?:los|las|esos|esas|estos|estas|mis|sus)\s+comprobantes?\b"
    r"|\b(?:pasame|muestrame|dame|ver|lista)\s+(?:los|esos|estos|mis)\s+comprobantes?\b",
    _re.IGNORECASE)


_RE_D_TIPO_DOC = _re.compile(
    r"(?:son|son\s+eso|eso\s+son|son\s+estos)\b.{0,40}\b(?:facturas?|boletas?)\b"
    r"|(?:facturas?|boletas?)\b.{0,30}\b(?:facturas?|boletas?)\b", _re.IGNORECASE)


_RE_D_CLIENTE_NUEVO = _re.compile(
    r"(?:informacion|info|datos|detalle).{0,30}\bcliente\s+nuevo"
    r"|\bcliente\s+nuevo\b.{0,30}(?:informacion|datos|detalle)", _re.IGNORECASE)


def _es_seguimiento_D(texto: str) -> bool:
    t = _qt(texto or "").lower()
    return bool(_RE_D_ONDE.search(t) or _RE_D_COMPROB.search(t)
                or _RE_D_TIPO_DOC.search(t) or _RE_D_CLIENTE_NUEVO.search(t))


def _respuesta_seguimiento_D(context: dict, pregunta: str, titulo: str, texto: str,
                             columnas: list, filas: list, categoria: str,
                             start_time: float, tema_actual: dict | None,
                             columnas_completas=None, filas_completas=None,
                             tarjetas=None) -> dict:
    """Respuesta de seguimiento: siempre válida, con tabla, pendiente y pregunta."""
    total = sum(float(f[-1] or 0) for f in filas
                if f and isinstance(f[-1], (int, float, Decimal))) if filas else 0
    _elapsed = round((time.time() - start_time) * 1000, 2)
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado="", estado="OK", filas_devueltas=len(filas),
        tiempo_ejecucion_ms=_elapsed, categoria=categoria, resumen=texto,
    )
    base = {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "categoria": categoria,
        "titulo": titulo, "respuesta": texto, "explicacion": titulo,
        "mostrar": "tabla" if filas else "texto", "mostrar_tabla": bool(filas),
        "ofrecer_reporte": False, "sugerencia": None,
        "puede_generar_reporte": bool(filas), "plantilla_disponible": None,
        "columnas": columnas, "filas": filas, "total_filas": len(filas),
        "totales": {"total": round(total, 2)} if total else {},
        "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "opciones": None,
        "log_id": _log, "tiempo_ms": _elapsed,
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [],
        "tarjetas": tarjetas or [],
    }
    if columnas_completas is not None:
        base["columnas_completas"] = columnas_completas
        base["filas_completas"] = filas_completas or []
    _pend = _armar_pendiente_resultado(
        base, ["tabla", "grafico"], sujeto=titulo, categoria=categoria)
    base["pendiente_resultado"] = _pend
    _ta = {k: v for k, v in (tema_actual or {}).items() if k != "reporte_conv"}
    _ta.update({"categoria": categoria, "sujeto": titulo,
                "columnas": columnas, "filas_devueltas": len(filas)})
    upsert_contexto(context["user_id"],
                    nuevo_turno={"pregunta": pregunta[:300], "resumen": texto[:300],
                                 "ts": datetime.now().isoformat()},
                    tema_activo=_ta,
                    pregunta_pendiente=(_json_global.dumps(_pend, ensure_ascii=False)
                                        if _pend else None))
    return base


def _responder_D(context: dict, pregunta: str, contexto_activo: dict | None,
                 start_time: float, max_rows: int) -> dict | None:
    """Seguimientos sobre resultados anteriores usando memoria de 5 temas."""
    t = _qt(pregunta or "").lower()
    _ta = (contexto_activo or {}).get("tema_activo") or {}
    hist = _ta.get("temas_recientes") or []
    if not hist:
        return None

    # 1) «información de donde se vendió» sobre los productos más vendidos.
    if _RE_D_ONDE.search(t):
        _tema = _tema_reciente(hist, ("productos", "inventario"),
                               ("vendid", "mas vendidos", "top"))
        if not _tema:
            return None
        _nombres = [str(f[0]) for f in (_tema.get("filas") or [])
                    if f and str(f[0]).strip()][:10]
        if not _nombres:
            return None
        _per = (_detectar_periodo_simple(_tema.get("pregunta") or "")
                or _detectar_periodo_simple(pregunta))
        if _per:
            _ini, _fin = _per[0], _per[1]
            _etq = _per[2]
        else:
            _ini, _fin, _etq = date(2026, 7, 1), date.today(), "el historial disponible"
        _ph = ",".join(["%s"] * len(_nombres))
        _sql_parts = [
            "SELECT a.nombre AS producto,",
            "  DATE_FORMAT(f.fecha,'%%d/%%m/%%Y') AS fecha,",
            "  CONCAT(f.documen,' ',f.serie,'-',LPAD(f.numero,8,'0')) AS comprobante,",
            "  TRIM(CONCAT_WS(' ',NULLIF(c.nombre,''),NULLIF(c.apellidos,''))) AS cliente,",
            "  SUM(df.cantidad) AS unidades,",
            "  ROUND(SUM(df.cantidad*df.preuni),2) AS total,",
            "  f.documen AS tipo",
            "FROM detfactu df",
            "JOIN factura f ON f.idfactura = df.idfactura",
            "JOIN articulos a ON a.idproduct = df.idproduct",
            "LEFT JOIN clientes c ON c.idcliente = f.idcliente",
            "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL')",
            "  AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()",
            f"  AND a.nombre IN ({_ph})",
        ]
        _params = [str(_ini), str(_fin)] + _nombres
        if not context.get("is_admin") and context.get("sucursal_id"):
            _sql_parts.append("  AND f.idsucursal = %s")
            _params.append(int(context["sucursal_id"]))
        _sql_parts += ["GROUP BY a.nombre, f.idfactura, c.idcliente",
                       "ORDER BY f.fecha DESC, a.nombre LIMIT 50"]
        _sql = "\n".join(_sql_parts)
        try:
            with connection.cursor() as _cur:
                _cur.execute(_sql, _params)
                _filas_full = [[serialize_cell_value(v) for v in r]
                               for r in _cur.fetchall()]
        except Exception as _e_d1:
            logger.warning("donde se vendió: %s", _e_d1)
            _filas_full = []
        _cols_full = ["producto", "fecha", "comprobante", "cliente",
                      "unidades", "total", "tipo"]
        _filas = [list(f[:6]) for f in _filas_full]
        _monto = sum(float(f[5] or 0) for f in _filas_full)
        _txt = (f"Estos son los {len(_filas)} movimientos donde se vendieron esos "
                f"productos en {_etq}, por **S/ {_monto:,.2f}**. "
                "¿Quieres ver solo los comprobantes o saber si son facturas o boletas?")
        return _respuesta_seguimiento_D(
            context, pregunta, "Dónde se vendieron esos productos", _txt,
            ["Producto", "Fecha", "Comprobante", "Cliente", "Unidades", "Total"],
            _filas, "ventas_detalle", start_time, _ta, _cols_full, _filas_full)

    # 2) «los comprobantes de esas ventas» / «esos comprobantes».
    if _RE_D_COMPROB.search(t):
        _tema = _tema_reciente(
            hist, ("ventas_detalle", "ventas", "financiero"),
            ("ventas", "comprobantes", "movimientos", "vend", "donde"))
        _cf = ((_tema.get("columnas_completas") or _tema.get("columnas") or [])
               if _tema else [])
        _ff = ((_tema.get("filas_completas") or _tema.get("filas") or [])
               if _tema else [])
        _bajo = [str(c).lower() for c in _cf]
        i_comp = next((i for i, c in enumerate(_bajo)
                       if "comprobante" in c or "numero" in c), -1)
        i_fec = next((i for i, c in enumerate(_bajo) if "fecha" in c or c == "dia"), -1)
        i_cli = next((i for i, c in enumerate(_bajo) if "cliente" in c), -1)
        i_tot = next((i for i, c in enumerate(_bajo)
                      if "total" in c or "monto" in c), -1)
        i_tip = next((i for i, c in enumerate(_bajo)
                      if "tipo" in c or c == "documen"), -1)

        if i_comp >= 0 or i_fec >= 0:
            def _cel(f, i):
                return f[i] if 0 <= i < len(f) else ""
            # Un mismo comprobante puede tener varios productos: se muestra una
            # sola fila por comprobante con el total acumulado.
            _agrupados = {}
            for f in _ff:
                _clave = str(_cel(f, i_comp) or _cel(f, i_fec))
                if _clave not in _agrupados:
                    _agrupados[_clave] = [_cel(f, i_comp) or _cel(f, i_fec),
                                          _cel(f, i_fec), _cel(f, i_cli),
                                          0.0, _cel(f, i_tip)]
                try:
                    _agrupados[_clave][3] += float(_cel(f, i_tot) or 0)
                except (TypeError, ValueError):
                    pass
            _filas = list(_agrupados.values())[:50]
            _monto = sum(fila[3] for fila in _agrupados.values())
            _txt = (f"Aquí tienes los {len(_filas)} comprobantes de esas ventas, "
                    f"por **S/ {_monto:,.2f}**. "
                    "¿Quieres que te diga cuáles son facturas y cuáles boletas?")
            _cols_full = ["comprobante", "fecha", "cliente", "total", "tipo"]
            return _respuesta_seguimiento_D(
                context, pregunta, "Comprobantes de esas ventas", _txt,
                ["Comprobante", "Fecha", "Cliente", "Total", "Tipo"],
                _filas, "ventas_comprobantes", start_time, _ta, _cols_full,
                [list(f) for f in _filas])

        # El tema anterior no trae comprobantes (p. ej. «productos más vendidos»):
        # se consultan directamente los del periodo, SIN pasar por Gemini.
        _per_comp = (
            _detectar_periodo_simple(str(_ta.get("periodo_etiqueta") or ""))
            or _detectar_periodo_simple((_tema or {}).get("pregunta") or "")
            or _detectar_periodo_simple(pregunta)
        )
        if _per_comp:
            _ini_comp, _fin_comp, _etq_comp = _per_comp[0], _per_comp[1], _per_comp[2]
        else:
            _ini_comp, _fin_comp, _etq_comp = date(2026, 7, 1), date.today(), "el historial disponible"
        _sql_comp = [
            "SELECT CONCAT(f.documen,' ',f.serie,'-',LPAD(f.numero,8,'0')) AS comprobante,",
            "  DATE_FORMAT(f.fecha,'%%d/%%m/%%Y') AS fecha,",
            "  TRIM(CONCAT_WS(' ',NULLIF(c.nombre,''),NULLIF(c.apellidos,''))) AS cliente,",
            "  f.total AS total,",
            "  CASE f.documen WHEN 'FAC' THEN 'Factura' WHEN 'BOL' THEN 'Boleta' ELSE f.documen END AS tipo",
            "FROM factura f",
            "JOIN clientes c ON f.idcliente = c.idcliente",
            "JOIN sucursal s ON f.idsucursal = s.idsucursal",
            "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL')",
            "  AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()",
        ]
        _p_comp = [str(_ini_comp), str(_fin_comp)]
        if not context.get("is_admin") and context.get("sucursal_id"):
            _sql_comp.append("  AND f.idsucursal = %s")
            _p_comp.append(int(context["sucursal_id"]))
        _sql_comp.append("ORDER BY f.fecha DESC, f.idfactura DESC LIMIT 50")
        try:
            with connection.cursor() as _cur_comp:
                _cur_comp.execute("\n".join(_sql_comp), _p_comp)
                _filas_comp = [[serialize_cell_value(v) for v in r]
                               for r in _cur_comp.fetchall()]
        except Exception as _e_comp:
            logger.warning("comprobantes de esas ventas: %s", _e_comp)
            return None
        if not _filas_comp:
            return None
        _monto_comp = sum(float(f[3] or 0) for f in _filas_comp)
        _txt_comp = (f"Aquí tienes los {len(_filas_comp)} comprobantes de esas "
                     f"ventas en {_etq_comp}, por **S/ {_monto_comp:,.2f}**. "
                     "¿Quieres que te diga cuáles son facturas y cuáles boletas?")
        return _respuesta_seguimiento_D(
            context, pregunta, "Comprobantes de esas ventas", _txt_comp,
            ["Comprobante", "Fecha", "Cliente", "Total", "Tipo"],
            _filas_comp, "ventas_comprobantes", start_time, _ta,
            ["comprobante", "fecha", "cliente", "total", "tipo"],
            [list(f) for f in _filas_comp])

    # 3) «son facturas o boletas».
    if _RE_D_TIPO_DOC.search(t) and "factura" in t and "boleta" in t:
        # Gemini suele guardar el tema anterior como «clientes» o «financiero»
        # aunque la pregunta fuera de comprobantes. Buscar por columna, no por
        # categoría: el tema útil es el que trae tipo_comprobante/documen.
        def _tiene_tipo(_th):
            _cc = [str(c).lower() for c in (
                _th.get("columnas_completas") or _th.get("columnas") or [])]
            return any("tipo" in c or c == "documen" for c in _cc)

        _tema = next((_th for _th in reversed(list(hist or []))
                      if isinstance(_th, dict) and _tiene_tipo(_th)), None)
        if not _tema:
            _tema = _tema_reciente(hist, ("ventas_comprobantes", "ventas_detalle",
                                          "ventas", "financiero"))
        if not _tema:
            return None
        _cf = _tema.get("columnas_completas") or _tema.get("columnas") or []
        _ff = _tema.get("filas_completas") or _tema.get("filas") or []
        _bajo = [str(c).lower() for c in _cf]
        i_tip = next((i for i, c in enumerate(_bajo)
                      if "tipo" in c or c in ("documen", "tipo_documento")), -1)
        i_tot = next((i for i, c in enumerate(_bajo)
                      if "total" in c or "monto" in c), -1)
        if i_tip < 0:
            return None
        def _tipo(v):
            s = str(v or "").strip().upper()
            if s.startswith("FAC"):
                return "Factura"
            if s.startswith("BOL"):
                return "Boleta"
            return s or "Sin dato"
        _agr = {}
        for f in _ff:
            _k = _tipo(f[i_tip] if i_tip < len(f) else "")
            _v = float(f[i_tot] or 0) if 0 <= i_tot < len(f) else 0.0
            _c, _m = _agr.get(_k, (0, 0.0))
            _agr[_k] = (_c + 1, _m + _v)
        if not _agr:
            return None
        _filas = [[k, c, f"S/ {m:,.2f}"] for k, (c, m) in sorted(_agr.items())]
        _fact, _fact_m = _agr.get("Factura", (0, 0.0))
        _bol, _bol_m = _agr.get("Boleta", (0, 0.0))
        _fact_txt = f"{_fact} {'es factura' if _fact == 1 else 'son facturas'}"
        _bol_txt = f"{_bol} {'es boleta' if _bol == 1 else 'son boletas'}"
        _txt = (f"De esos {len(_ff)} comprobantes, **{_fact_txt}** y "
                f"**{_bol_txt}**. "
                "¿Quieres el listado separado por tipo?")
        _tarjetas_tipo = [
            {"etiqueta": "Facturas",
             "valor": f"{_fact} · S/ {_fact_m:,.2f}", "tono": "azul"},
            {"etiqueta": "Boletas",
             "valor": f"{_bol} · S/ {_bol_m:,.2f}", "tono": "naranja"},
        ]
        return _respuesta_seguimiento_D(
            context, pregunta, "Facturas y boletas de esas ventas", _txt,
            ["Tipo", "Cantidad", "Total"], _filas,
            "ventas_tipo_comprobante", start_time, _ta,
            tarjetas=_tarjetas_tipo)

    # 4) «información del cliente nuevo» (datos completos del tema anterior).
    if _RE_D_CLIENTE_NUEVO.search(t):
        _tema = _tema_reciente(hist, ("clientes_nuevos",),
                               ("cliente", "clientes"))
        if not _tema:
            return None
        _cf = _tema.get("columnas_completas") or []
        _ff = _tema.get("filas_completas") or []
        if not _cf or not _ff:
            # El tema puede venir del pendiente de clientes nuevos.
            _pend_raw = (contexto_activo or {}).get("pregunta_pendiente")
            try:
                _pend = _json_global.loads(_pend_raw) if _pend_raw else {}
            except (TypeError, ValueError):
                _pend = {}
            _cf = _pend.get("columnas_completas") or []
            _ff = _pend.get("filas_completas") or []
        _bajo = [str(c).lower() for c in _cf]
        def _idx(nombre):
            return next((i for i, c in enumerate(_bajo) if nombre in c), -1)
        _idxs = [_idx("ruc"), _idx("cliente"), _idx("direccion"), _idx("telefono"),
                 _idx("fecha_primera"), _idx("monto_primera")]
        if any(i < 0 for i in _idxs) or not _ff:
            return None
        _filas = [[f[i] if 0 <= i < len(f) else "" for i in _idxs]
                  for f in _ff[:10]]
        _txt = (f"Estos son los datos del cliente nuevo: RUC/DNI, dirección, "
                f"teléfono y fecha y monto de su primera compra. "
                "¿Quieres comparar esa primera compra con el periodo anterior?")
        return _respuesta_seguimiento_D(
            context, pregunta, "Datos del cliente nuevo", _txt,
            ["RUC/DNI", "Cliente", "Dirección", "Teléfono",
             "Fecha primera compra", "Monto primera compra"],
            _filas, "clientes_nuevos", start_time, _ta)
    return None


_RE_COMPARAR_SEGUIMIENTO = _re.compile(
    r"\bcompar\w*\b|\bconpara\w*\b", _re.IGNORECASE)


_RE_POR_DIA_SEGUIMIENTO = _re.compile(
    r"\b(?:por\s+d[ií]as?|d[ií]a\s+a\s+d[ií]a|diario)\b", _re.IGNORECASE)


_RE_INICIO_SEGUIMIENTO = _re.compile(
    r"^\s*(?:pero|mas|ahora|entonces|sino|y|ademas)\b", _re.IGNORECASE)


_RE_COMPARACION_CONTINUACION = _re.compile(
    r"^\s*(?:y\s+|ahora\s+)?(?:comparad[oa]\s+(?:con|vs|contra)\b|"
    r"compar[ae]\s+(?:con|vs|contra)\b|vs\b|versus\b|contra\b)",
    _re.IGNORECASE,
)


# Continuaciones que solo cambian el periodo («y del año pasado», «en 2025»,
# «ahora esta semana»). No nombran un tema propio.
_RE_CONTINUACION_PERIODO = _re.compile(
    r"^\s*(?:y|ahora|pero|entonces|sino|adem[aá]s|tambi[eé]n)\b"
    r"|^\s*(?:del?|en|de\s+el|del\s+a[nñ]o|del\s+ano)\b",
    _re.IGNORECASE,
)


# Temas de negocio: si la pregunta los nombra, es una consulta nueva aunque
# tenga pocas palabras («productos mas vendidos de noviembre»), no un simple
# cambio de periodo sobre el tema anterior.
_RE_TEMA_CONSULTA = _re.compile(
    r"\b(productos?|clientes?|proveedores?|marcas?|vendedores?|"
    r"inventarios?|stocks?|articulos?|categorias?|"
    r"ventas?|compras?|facturas?|boletas?|creditos?|cobranzas?|"
    r"notas?\s+de\s+credito|comprobantes?|guias?|transportistas?|"
    r"conductores?|vehiculos?)\b",
    _re.IGNORECASE,
)


# ══════════════════════════════════════════════════════════════════════════
# Parte 2 · Área 3: seguimiento corto de periodo (movido de flujo_principal)
# ══════════════════════════════════════════════════════════════════════════


def responder_seguimiento_d(context: dict, pregunta: str, contexto_activo,
                            accion, start_time: float, max_rows: int):
    """Seguimientos sobre los últimos temas (sección D)."""
    if accion:
        return None
    return _responder_D(context, pregunta, contexto_activo, start_time, max_rows)


def responder_seguimiento_periodo(context: dict, pregunta: str,
                                  contexto_activo, accion,
                                  start_time: float = 0.0, max_rows: int = 100):
    """«y del año pasado», «en 2025»: periodo suelto sobre el tema activo."""
    from .clientes import _es_clientes_nuevos
    from .ventas import _es_vendedor
    from .resumen import calcular as _calcular_resumen
    _per_seg = _detectar_periodo_simple(pregunta)
    _q_norm_seg = _qt(pregunta or "").lower().strip()
    _continua_periodo = bool(_RE_CONTINUACION_PERIODO.match(_q_norm_seg))
    _nombra_tema = bool(_RE_TEMA_CONSULTA.search(_q_norm_seg))
    # Un pedido de periodo puro ("y del año pasado", "en 2025", "esta semana")
    # no debe secuestrar una consulta que nombra su propio tema
    # (productos mas vendidos de noviembre tras una lista de clientes).
    _es_solo_periodo = bool(_per_seg) and (
        _continua_periodo
        or (len(_q_norm_seg.split()) <= 6 and not _nombra_tema)
    )
    # Issue 3b: follow-up de solo límite/cantidad sobre ranking ("los 10", "solo 5", "quiero 10")
    _m_lim_seg = _re.search(r"\b(?:solo|solamente|unicamente|únicamente|quiero|dame|muestrame|muéstrame|ver|pon|los|las|top)?\s*(\d{1,3})\b", _q_norm_seg)
    _es_solo_limite = False
    _lim_follow = None
    if _m_lim_seg and not _per_seg and not accion:
        try:
            _lim_follow = int(_m_lim_seg.group(1))
        except Exception:
            _lim_follow = None
        _toks_lim = [t for t in _re.findall(r"[a-záéíóúñü0-9]+", _q_norm_seg) if t not in ("los","las","el","la","solo","solamente","unicamente","quiero","dame","muestrame","ver","pon","top","me","dame","por","favor","de","primeros","primeras")]
        # es solo limite si queda poco más que el número
        if _lim_follow and _lim_follow > 0 and len(_toks_lim) <= 2:
            _es_solo_limite = True
    _pend_raw_seg0 = (contexto_activo or {}).get("pregunta_pendiente")
    _pend_seg0 = None
    if _pend_raw_seg0:
        try:
            import json as _json_seg0
            _cand0 = _json_seg0.loads(_pend_raw_seg0)
            if isinstance(_cand0, dict):
                _pend_seg0 = _cand0
        except Exception:
            _pend_seg0 = None
    _ta_seg0 = (contexto_activo or {}).get("tema_activo") or {}
    _sujeto_pend0 = str((_pend_seg0 or {}).get("sujeto") or _ta_seg0.get("sujeto") or "").lower()
    _cat_pend0 = str((_pend_seg0 or {}).get("categoria") or _ta_seg0.get("categoria") or "").lower()
    _es_ranking_pend = bool(
        ("producto" in _sujeto_pend0 and any(k in _sujeto_pend0 for k in ("vendid","mas","más","top")))
        or ("cliente" in _sujeto_pend0 and any(k in _sujeto_pend0 for k in ("compr","mas","más","top")))
        or ("vendedor" in _sujeto_pend0)
        or ("marca" in _sujeto_pend0 and any(k in _sujeto_pend0 for k in ("vendid","mas","más","top")))
        or ("proveedor" in _sujeto_pend0 and any(k in _sujeto_pend0 for k in ("compr","mas","más","top")))
    )

    if (_es_solo_limite and _es_ranking_pend):
        # Reusar periodo del pendiente/tema
        _ps_etq2 = (_pend_seg0 or {}).get("periodo_etiqueta") or _ta_seg0.get("periodo_etiqueta") or "este mes"
        _ps_ini2 = _ta_seg0.get("fecha_inicio")
        _ps_fin2 = _ta_seg0.get("fecha_fin")
        # Normalizar fechas si vienen como string
        from datetime import datetime as _dtp
        if isinstance(_ps_ini2, str):
            try: _ps_ini2 = _dtp.fromisoformat(_ps_ini2).date()
            except Exception: _ps_ini2 = None
        if isinstance(_ps_fin2, str):
            try: _ps_fin2 = _dtp.fromisoformat(_ps_fin2).date()
            except Exception: _ps_fin2 = None
        if not _ps_ini2 or not _ps_fin2:
            # fallback: detectar desde etiqueta
            _per_f = _detectar_periodo_simple(_ps_etq2)
            if _per_f:
                _ps_ini2, _ps_fin2, _ps_etq2, _ = _per_f
        if _ps_ini2 and _ps_fin2:
            # Forzamos que el flujo de abajo lo trate como periodo+limite
            _per_seg = (_ps_ini2, _ps_fin2, _ps_etq2, "dia")
            _es_solo_periodo = True
            # guardamos el limite pedido en pregunta para que el handler lo lea
            pregunta = f"{_sujeto_pend0} de {_ps_etq2} top {_lim_follow}"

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
        # Issue 3: si el follow-up de periodo cae sobre un ranking, preservarlo.
        import json as _json_seg
        _pend_raw_seg = (contexto_activo or {}).get("pregunta_pendiente")
        _pend_seg = None
        if _pend_raw_seg:
            try:
                _cand_seg = _json_seg.loads(_pend_raw_seg)
                if isinstance(_cand_seg, dict):
                    _pend_seg = _cand_seg
            except Exception:
                _pend_seg = None
        _ta_seg_ctx = (contexto_activo or {}).get("tema_activo") or {}
        _sujeto_pend = str((_pend_seg or {}).get("sujeto") or _ta_seg_ctx.get("sujeto") or "").lower()
        _cat_pend = str((_pend_seg or {}).get("categoria") or _ta_seg_ctx.get("categoria") or _dom_seg).lower()

        # Ranking de productos (más vendidos)
        if (("producto" in _sujeto_pend and ("vendid" in _sujeto_pend or "mas" in _sujeto_pend or "más" in _sujeto_pend or "top" in _sujeto_pend))
                or (_cat_pend == "productos" and any(k in _sujeto_pend for k in ("mas", "más", "top", "vendid")))):
            from .productos import _respuesta_top_productos_vago
            from .helpers import _detectar_limite_pedido
            _lim_seg = _detectar_limite_pedido(pregunta) or _detectar_limite_pedido(str((_pend_seg or {}).get("sujeto") or "")) or 10
            # si el pendiente traía un límite guardado, respetarlo cuando el usuario no especifica uno nuevo
            _lim_pend = (_pend_seg or {}).get("limite")
            if not _detectar_limite_pedido(pregunta) and isinstance(_lim_pend, int) and _lim_pend > 0:
                _lim_seg = _lim_pend
            _resp_tp = _respuesta_top_productos_vago(context, max_rows, start_time, _ps_etq2, limite=_lim_seg)
            if isinstance(_resp_tp, dict):
                # actualizar periodo en tema_activo para seguir manteniendo contexto
                _ta_new = dict(_ta_seg_ctx)
                _ta_new["categoria"] = "productos"
                _ta_new["sujeto"] = "los productos más vendidos"
                _ta_new["periodo_etiqueta"] = _ps_etq2
                _ta_new["fecha_inicio"] = _ps_ini2.isoformat() if hasattr(_ps_ini2, 'isoformat') else str(_ps_ini2)
                _ta_new["fecha_fin"] = _ps_fin2.isoformat() if hasattr(_ps_fin2, 'isoformat') else str(_ps_fin2)
                _ta_new["limite"] = _lim_seg
                from ..comun.estado import _armar_pendiente_resultado
                from ..audit_logger import upsert_contexto
                from datetime import datetime as _dt
                _pend_new = _armar_pendiente_resultado(_resp_tp, ["tabla", "grafico", "comparacion"], sujeto="los productos más vendidos", categoria="productos")
                if isinstance(_pend_new, dict):
                    _pend_new["limite"] = _lim_seg
                    _pend_new["periodo_etiqueta"] = _ps_etq2
                    _pend_new["fecha_inicio"] = _ta_new["fecha_inicio"]
                    _pend_new["fecha_fin"] = _ta_new["fecha_fin"]
                upsert_contexto(
                    context["user_id"],
                    nuevo_turno={"pregunta": pregunta[:300], "resumen": str(_resp_tp.get("respuesta",""))[:300], "ts": _dt.now().isoformat()},
                    tema_activo=_ta_new,
                    pregunta_pendiente=(_json_seg.dumps(_pend_new, ensure_ascii=False) if _pend_new else None),
                )
                return _resp_tp

        # Ranking de clientes (más compran / más compras)
        if (("cliente" in _sujeto_pend and ("compr" in _sujeto_pend or "mas" in _sujeto_pend or "más" in _sujeto_pend or "top" in _sujeto_pend))
                or (_cat_pend == "clientes" and any(k in _sujeto_pend for k in ("mas", "más", "top", "compr")))):
            try:
                from .clientes import responder_ranking_clientes
                _preg_rank = f"{(_pend_seg or {}).get('sujeto') or 'clientes que mas compran'} de {_ps_etq2}"
                _resp_cli = responder_ranking_clientes(
                    context, _preg_rank, _preg_rank, None, contexto_activo, max_rows, start_time,
                    _pend_vago=None, _vago_resuelto=False, _es_reporte_vago=False, _ta_vago=_ta_seg_ctx,
                    _guardar_turno_vago=None)
                if _resp_cli:
                    return _resp_cli
            except Exception:
                pass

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
            # Bug A: calcular_resumen requiere "resumen" en el texto; para otras
            # continuaciones de periodo («y en marzo de este año», «en 2025»…)
            # reescribir la pregunta desde la etiqueta detectada y responder directo.
            from .periodos import responder_periodo_simple as _rps_seg
            _pregunta_seg = f"cuanto vendimos de {_ps_etq2}"
            _resp_per_seg = _rps_seg(
                context, _pregunta_seg, pregunta, contexto_activo, accion,
                max_rows, start_time, None)
            if _resp_per_seg:
                return _resp_per_seg