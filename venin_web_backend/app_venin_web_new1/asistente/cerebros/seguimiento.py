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
    r"^\s*(?:(?:y|ahora)\s+){0,2}(?:"
    r"comparal[oa]s?\s+(?:con|vs|contra)\b|"
    r"(?:(?:los?|las?)\s+)?(?:puedes|podrias)\s+"
    r"comparar(?:l[oa]s?)?\s+(?:con|vs|contra)\b|"
    r"comparad[oa]\s+(?:con|vs|contra)\b|"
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
    r"ventas?|vnetas?|vendimos|vendio|vendieron|facturamos|facturaron|facturacion|"
    r"compras?|facturas?|boletas?|creditos?|cobranzas?|"
    r"notas?\s+de\s+credito|comprobantes?|guias?|transportistas?|"
    r"conductores?|vehiculos?)\b",
    _re.IGNORECASE,
)

# Frases de ventas generales: «como nos fue», «como vamos», «como estamos»,
# «como nos va». Aunque detecten un periodo NO deben seguir el contexto de
# clientes/productos/marcas; se tratan siempre como consulta de ventas propia.
_RE_FRASE_VENTAS_GENERAL = _re.compile(
    r"\bcomo\s+(?:nos\s+(?:fue|va)\b|(?:vamos|estamos|quedamos|salimos)\b)",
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
    # «compáralo con X» / «y ahora los puedes comparar con X» deben ir a
    # _responder_comparar_con (prechecks_python), no aquí.
    from .grafico import _RE_COMPARAR_CON as _RE_CC_SEG
    if _RE_CC_SEG.match(pregunta):
        return None
    # Consultas de marca («cuanto vendimos de sika este mes») deben ir al
    # handler de marcas, no aquí (6 palabras coinciden con _es_solo_periodo).
    from .marcas import detectar_marcas as _detectar_marcas_seg
    if _detectar_marcas_seg(pregunta, None):
        return None
    _per_seg = _detectar_periodo_simple(pregunta)
    _q_norm_seg = _qt(pregunta or "").lower().strip()
    _continua_periodo = bool(_RE_CONTINUACION_PERIODO.match(_q_norm_seg))
    _nombra_tema = bool(_RE_TEMA_CONSULTA.search(_q_norm_seg))
    # «como nos fue en noviembre», «como nos va esta semana», etc. son frases
    # de ventas generales: aunque detecten un periodo, no deben seguir el
    # contexto de clientes ni tratarse como continuación de periodo puro.
    _es_frase_ventas_gral = bool(_RE_FRASE_VENTAS_GENERAL.search(_q_norm_seg))
    # Un pedido de periodo puro («y del año pasado», «en 2025», «esta semana»)
    # no debe secuestrar una consulta que nombra su propio tema
    # («productos mas vendidos de noviembre» tras una lista de clientes).
    _es_solo_periodo = bool(_per_seg) and not _es_frase_ventas_gral and (
        _continua_periodo
        or (len(_q_norm_seg.split()) <= 6 and not _nombra_tema)
    )
    if (_es_solo_periodo and not accion and not _es_clientes_nuevos(pregunta)
            and not _es_vendedor(pregunta)):
        from .periodos import msg_periodo_sin_datos as _msg_psd2
        _ta_seg = (contexto_activo or {}).get("tema_activo") or {}
        # Un periodo suelto sobre un ranking de clientes cambia el periodo de
        # ESE ranking (monto o número de compras). No debe abrir ventas ni
        # consultar el rango de fechas de alta de los clientes.
        _es_ventas_propias_seg = _es_frase_ventas_gral or bool(_re.search(
            r"\b(?:vnetas?|vendimos|vendidos?|vendio|vendieron|facturamos|facturados?|facturaron)\b",
            _q_norm_seg,
        ))
        _marca_cl_seg = _ta_seg.get("ranking_clientes")
        if isinstance(_marca_cl_seg, dict) and not _es_ventas_propias_seg:
            from .clientes import _respuesta_top_clientes_vago
            from ..comun.estado import _armar_pendiente_resultado
            from ..audit_logger import upsert_contexto
            _por_cantidad_seg = bool(_marca_cl_seg.get("por_cantidad"))
            _resp_cl_seg = _respuesta_top_clientes_vago(
                context, max_rows, start_time, _per_seg[2],
                por_cantidad=_por_cantidad_seg,
                limite=int(_marca_cl_seg.get("limite") or 10))
            if _resp_cl_seg.get("success"):
                import json as _json_seg
                from datetime import datetime as _dt_seg
                _pend_cl_seg = _armar_pendiente_resultado(
                    _resp_cl_seg, ["tabla", "grafico", "comparacion"],
                    sujeto=("los clientes que hicieron más compras"
                            if _por_cantidad_seg
                            else "los clientes que más compraron"),
                    categoria="clientes")
                _ta_cl_seg = {k: v for k, v in _ta_seg.items()
                              if k not in ("reporte_conv", "pdf_tipo",
                                           "pdf_datos")}
                _ta_cl_seg.update({
                    "categoria": "clientes",
                    "sql": _resp_cl_seg.get("sql") or "",
                    "periodo": _resp_cl_seg.get("periodo") or "",
                    "periodo_etiqueta": _resp_cl_seg.get("periodo_etiqueta") or "",
                    "fecha_inicio": _resp_cl_seg.get("fecha_inicio") or "",
                    "fecha_fin": _resp_cl_seg.get("fecha_fin") or "",
                    "idclientes": _resp_cl_seg.get("idclientes") or [],
                    "ranking_clientes": _marca_cl_seg,
                })
                upsert_contexto(
                    context["user_id"],
                    nuevo_turno={
                        "pregunta": pregunta[:300],
                        "resumen": _resp_cl_seg.get("respuesta", "")[:300],
                        "ts": _dt_seg.now().isoformat(),
                    },
                    tema_activo=_ta_cl_seg,
                    pregunta_pendiente=(
                        _json_seg.dumps(_pend_cl_seg, ensure_ascii=False)
                        if _pend_cl_seg else None),
                )
                return _resp_cl_seg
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
        elif any(k in _q_norm_seg for k in ("venta", "vendid", "vendimos", "factura", "boleta")):
            _dom_seg2 = "ventas"
        _ps_ini2, _ps_fin2, _ps_etq2, _ps_gran2 = _per_seg
        # Si el contexto activo era un ranking de marcas, re-consultar con el nuevo periodo.
        # «cuanto vendimos», «como nos fue», «cuanto se vendió» son ventas generales
        # y deben cortar el contexto de marcas igual que ya lo hacen con clientes.
        if _ta_seg.get("es_marca") and not _es_ventas_propias_seg:
            _marca_ctx = str(_ta_seg.get("marca") or "").strip()
            _cat_marca = str(_ta_seg.get("categoria") or "")
            from .marcas import responder_marcas as _resp_marcas_seg
            if _marca_ctx and _cat_marca in ("ventas_marca", "stock_marca", "productos_marca", "top_marca"):
                # Continuacion de periodo para una marca especifica: mantener marca
                # y guardar periodo anterior para que "compara" funcione.
                _prev_ini_m = _ta_seg.get("fecha_inicio") or ""
                _prev_fin_m = _ta_seg.get("fecha_fin") or ""
                _prev_etq_m = str(_ta_seg.get("periodo_etiqueta") or _ta_seg.get("periodo") or "")
                _r_marca_seg = _resp_marcas_seg(
                    context, f"cuanto se vendio de {_marca_ctx} en {_ps_etq2}", start_time, max_rows)
                if _r_marca_seg:
                    if _prev_ini_m and _prev_etq_m and _prev_etq_m != _ps_etq2:
                        from ..audit_logger import (get_contexto_activo as _get_ctx_m,
                                                    upsert_contexto as _upsert_m)
                        import json as _json_m
                        _ctx_post_m = _get_ctx_m(context["user_id"]) or {}
                        _ta_post_m = (_ctx_post_m.get("tema_activo") or {}).copy()
                        _ta_post_m.update({
                            "periodo_anterior_inicio": _prev_ini_m,
                            "periodo_anterior_fin": _prev_fin_m,
                            "periodo_anterior_etq": _prev_etq_m,
                        })
                        # Preservar pregunta_pendiente y tambien guardar periodo_anterior
                        # ahi porque el director puede sobreescribir tema_activo al volver.
                        _pend_raw_m = _ctx_post_m.get("pregunta_pendiente")
                        _pend_m = None
                        if _pend_raw_m:
                            try:
                                _cand_m = _json_m.loads(_pend_raw_m)
                                if isinstance(_cand_m, dict):
                                    _pend_m = _cand_m
                            except (TypeError, ValueError):
                                _pend_m = None
                        if isinstance(_pend_m, dict):
                            _pend_m["periodo_anterior_inicio"] = _prev_ini_m
                            _pend_m["periodo_anterior_fin"] = _prev_fin_m
                            _pend_m["periodo_anterior_etq"] = _prev_etq_m
                            _pend_raw_m = _json_m.dumps(_pend_m, ensure_ascii=False)
                        _upsert_m(context["user_id"], nuevo_turno=None,
                                  tema_activo=_ta_post_m,
                                  pregunta_pendiente=_pend_raw_m)
                    return _r_marca_seg
            else:
                _r_marca_seg = _resp_marcas_seg(
                    context, f"marcas mas vendidas de {_ps_etq2}", start_time, max_rows)
                if _r_marca_seg:
                    return _r_marca_seg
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
                import logging as _log_seg; _log_seg.getLogger(__name__).info(
                    "[SEG-LOG] '%s' → salida: calcular_resumen (SIN guardar periodo_anterior)", pregunta[:60])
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
            # Fix 5: capturar el periodo ANTERIOR antes de que _rps_seg lo sobreescriba.
            _prev_ini_seg = _ta_seg.get("fecha_inicio") or ""
            _prev_fin_seg = _ta_seg.get("fecha_fin") or ""
            _prev_etq_seg = str(_ta_seg.get("periodo_etiqueta") or _ta_seg.get("periodo") or "")
            from .periodos import responder_periodo_simple as _rps_seg
            _pregunta_seg = f"cuanto vendimos de {_ps_etq2}"
            _resp_per_seg = _rps_seg(
                context, _pregunta_seg, pregunta, contexto_activo, accion,
                max_rows, start_time, None)
            if _resp_per_seg:
                import logging as _log_seg2; _log_seg2.getLogger(__name__).info(
                    "[SEG-LOG] '%s' → salida: _rps_seg. prev_etq='%s' nuevo_etq='%s' "
                    "guardando_per_ant=%s",
                    pregunta[:60], _prev_etq_seg, _ps_etq2,
                    bool(_prev_ini_seg and _prev_etq_seg and _prev_etq_seg != _ps_etq2))
                # Fix 5: si había un periodo previo distinto, guardarlo en tema_activo
                # para que "compara" lo encuentre como periodo_anterior.
                if (_prev_ini_seg and _prev_etq_seg
                        and _prev_etq_seg != _ps_etq2):
                    from ..audit_logger import (get_contexto_activo as _get_ctx_seg,
                                                upsert_contexto as _upsert_seg2)
                    _ctx_post = _get_ctx_seg(context["user_id"]) or {}
                    _ta_post = (_ctx_post.get("tema_activo") or {}).copy()
                    _ta_post.update({
                        "periodo_anterior_inicio": _prev_ini_seg,
                        "periodo_anterior_fin": _prev_fin_seg,
                        "periodo_anterior_etq": _prev_etq_seg,
                    })
                    _upsert_seg2(context["user_id"], nuevo_turno=None,
                                 tema_activo=_ta_post, pregunta_pendiente=None)
                return _resp_per_seg