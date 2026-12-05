"""Funciones de diseño, modelo y generación de reportes descargables."""
from __future__ import annotations

import json
import re as _re
import copy
import logging

from .periodos import _qt
from ..comun.diseno import diseno_por_defecto
from ..audit_logger import update_log_files

logger = logging.getLogger(__name__)


def _aplicar_diseno_a_datos(diseno: dict, columnas: list, filas: list) -> tuple:
    """
    Transforma columnas y filas según el diseño guardado, listo para pasar a los generadores.
    Retorna (columnas_finales, filas_finales, kwargs_extra).
    kwargs_extra: titulo, encabezados, incluir_tabla, incluir_resumen, incluir_kpis, incluir_totales.
    Las columnas_finales conservan sus NOMBRES INTERNOS para que formatear_celda y totales funcionen.
    El dict 'encabezados' se usa solo para mostrar las cabeceras en PDF/Excel.
    """
    if not diseno:
        return columnas, filas, {}

    # Filtrar y ordenar columnas visibles
    cols_vis = [c for c in (diseno.get("columnas") or columnas) if c in columnas]
    if not cols_vis:
        cols_vis = list(columnas)
    indices = [columnas.index(c) for c in cols_vis]

    # Proyectar filas
    filas_vis = [[fila[i] for i in indices] for fila in filas]

    # Ordenar
    orden = diseno.get("orden")
    if orden and isinstance(orden, dict):
        col_ord = orden.get("columna")
        desc    = orden.get("desc", False)
        if col_ord in cols_vis:
            idx_ord = cols_vis.index(col_ord)
            try:
                filas_vis = sorted(
                    filas_vis,
                    key=lambda r: (r[idx_ord] is None, r[idx_ord]),
                    reverse=desc,
                )
            except TypeError:
                pass

    # Aplicar límite
    limite = diseno.get("limite")
    if limite and isinstance(limite, int) and 1 <= limite <= 500:
        filas_vis = filas_vis[:limite]

    # Flags de secciones — columnas conservan NOMBRES INTERNOS para que
    # formatear_celda / totales / KPIs sigan funcionando correctamente.
    encabezados = diseno.get("encabezados") or {}
    secs = diseno.get("secciones") or {}
    kwargs_extra = {
        "titulo":          diseno.get("titulo", ""),
        "encabezados":     encabezados,   # solo para display de cabeceras
        "incluir_tabla":   secs.get("tabla",   True),
        "incluir_resumen": secs.get("resumen", True),
        "incluir_kpis":    secs.get("kpis",    True),
        "incluir_totales": secs.get("totales", True),
        "tipo_grafico":    diseno.get("tipo_grafico", ""),
        "comparacion":     diseno.get("comparacion"),
    }

    return cols_vis, filas_vis, kwargs_extra


def _generar_archivos_reporte(log: dict, context: dict, columns: list, rows: list,
                               max_rows: int, diseno: dict = None,
                               incluir_grafico: bool | None = None) -> dict:
    """
    Genera los archivos (Excel, PDF, Excel+gráfico, PDF+gráfico) para un log dado.
    Actualiza el log con los nombres de archivo y devuelve un dict con urls y nombres.

    incluir_grafico:
        None  → genera las 4 variantes (comportamiento por defecto).
        True  → solo las variantes con gráfico.
        False → solo las variantes sin gráfico.
    """
    from ..generador import generar_reporte as _generar

    # Apply design transformation if available
    cols_final = columns
    rows_final = rows
    kwargs_diseno: dict = {}
    if diseno:
        cols_final, rows_final, kwargs_diseno = _aplicar_diseno_a_datos(diseno, columns, rows)

    titulo_diseno = kwargs_diseno.pop("titulo", "") or ""
    categoria   = log.get("categoria") or ""
    explicacion = titulo_diseno or log.get("explicacion") or ""
    resumen     = log.get("resumen") or ""

    base_kwargs = dict(
        pregunta=log["pregunta"],
        explicacion=explicacion,
        columnas=cols_final,
        filas=rows_final,
        username=context["username"],
        sucursal=context["sucursal_nombre"],
        max_rows_alcanzado=(len(rows) >= max_rows),
        resumen_ejecutivo=resumen,
        **kwargs_diseno,
    )
    result = {}
    _combos = [
        ("excel", False, "excel_url",        "excel_nombre"),
        ("pdf",   False, "pdf_url",          "pdf_nombre"),
        ("excel", True,  "excel_grafico_url", "excel_grafico_nombre"),
        ("pdf",   True,  "pdf_grafico_url",   "pdf_grafico_nombre"),
    ]
    if incluir_grafico is True:
        _combos = [c for c in _combos if c[1]]
    elif incluir_grafico is False:
        _combos = [c for c in _combos if not c[1]]
    for formato, grafico, k_url, k_nom in _combos:
        try:
            d = _generar(categoria, formato, incluir_grafico=grafico, **base_kwargs)
            result[k_url] = d.get("url")
            result[k_nom] = d.get("filename")
        except Exception as _e:
            logger.error("Error generando %s grafico=%s para log_id=%s: %s",
                         formato, grafico, log.get("id"), _e)
            result[k_url] = None
            result[k_nom] = None

    update_log_files(
        log_id=int(log["id"]),
        excel_filename=result.get("excel_nombre") or log.get("excel_filename"),
        pdf_filename=result.get("pdf_nombre") or log.get("pdf_filename"),
        excel_grafico_filename=(result.get("excel_grafico_nombre")
                                or log.get("excel_grafico_filename")),
        pdf_grafico_filename=(result.get("pdf_grafico_nombre")
                              or log.get("pdf_grafico_filename")),
    )
    return result


def _diseno_desde_conversacion(conversacion: dict | None) -> dict | None:
    """Lee diseno_json de una conversación (SQLite devuelve texto, no dict)."""
    if not conversacion:
        return None
    valor = conversacion.get("diseno_json")
    if isinstance(valor, dict):
        return valor
    if isinstance(valor, str):
        try:
            return json.loads(valor)
        except (TypeError, ValueError):
            return None
    return None


_MODELOS_REPORTE = (
    ("listado",  ("listado", "listados", "lista", "listas")),
    ("registro", ("registro", "registros", "detalle", "relacion")),
    ("reporte",  ("reporte", "reportes", "informe", "informes", "documento",
                  "cuadro", "resena", "resumen", "consolidado")),
)


def _modelo_reporte_desde_texto(texto: str) -> str | None:
    """Detecta el modelo (listado/registro/reporte) pedido por el usuario."""
    tn = _qt((texto or "").lower())
    for modelo, claves in _MODELOS_REPORTE:
        if any(_re.search(rf"\b{_re.escape(k)}\b", tn) for k in claves):
            return modelo
    return None


def _aplicar_modelo_a_diseno(diseno: dict, modelo: str | None,
                             forzar_grafico: bool | None = None) -> dict:
    """
    Ajusta las secciones del diseño según el modelo elegido:
      listado → solo tabla (sin totales, resumen ni gráfico)
      registro → tabla + TOTAL (sin resumen ni gráfico)
      reporte → resumen + KPIs + tabla + TOTAL + gráfico si se eligió
    No muta el diseño original.
    """
    d = copy.deepcopy(diseno or {})
    secs = dict(d.get("secciones") or {})
    if modelo == "listado":
        secs.update({"resumen": False, "kpis": False, "totales": False, "grafico": False})
        d["tipo_grafico"] = "ninguno"
    elif modelo == "registro":
        secs.update({"resumen": False, "kpis": False, "totales": True,
                     "grafico": secs.get("grafico", False)})
    elif modelo == "reporte":
        secs.update({"resumen": True, "kpis": True, "totales": True,
                     "grafico": secs.get("grafico", True)})
    if forzar_grafico is True:
        secs["grafico"] = True
    elif forzar_grafico is False:
        secs["grafico"] = False
    d["secciones"] = secs
    if modelo:
        d["modelo"] = modelo
    return d


def _intencion_descarga(texto: str) -> dict | None:
    """
    Interpreta una petición de descarga escrita en lenguaje natural.
    Retorna dict con: formato ('pdf'|'excel'|None), grafico (True/False/None),
    ambiguo (bool), o None si el texto no pide una descarga.
    """
    tn = _qt((texto or "").lower()).strip().rstrip(".!¡¿?").strip()
    if not tn:
        return None
    _pdf = any(p in tn for p in ("pdf", "pfd", "en pdf", "a pdf"))
    _xls = any(x in tn for x in ("excel", "exel", "xecel", "xls"))
    _descargar = any(p in tn for p in (
        "descarga", "descargalo", "descargame", "descargar", "bajalo", "baja el", "bajar",
    ))
    if not (_pdf or _xls or _descargar):
        if any(s in tn for s in ("con grafico", "con el grafico", "con gráfico")):
            return {"formato": None, "grafico": True, "ambiguo": True}
        return None
    formato = None
    if _pdf and not _xls:
        formato = "pdf"
    elif _xls and not _pdf:
        formato = "excel"
    grafico = None
    if any(s in tn for s in ("sin grafico", "sin el grafico", "sin gráfico",
                             "solo la tabla", "solo tabla", "sin totales")):
        grafico = False
    elif any(s in tn for s in ("con grafico", "con el grafico", "con gráfico",
                               "incluye el grafico", "con comparison")):
        grafico = True
    return {"formato": formato, "grafico": grafico, "ambiguo": formato is None}


def _aplicar_diseno_config(diseno_config, columnas: list, categoria: str, explicacion: str) -> dict:
    """
    Construye un diseño a partir del config enviado por el asistente guiado.
    Aplica columnas, orden y título sobre el diseño por defecto.
    """
    diseno = diseno_por_defecto(categoria, columnas, explicacion)
    if not diseno_config or not isinstance(diseno_config, dict):
        return diseno
    # Columnas
    cols_pedidas = diseno_config.get("columnas") or []
    cols_validas = [c for c in cols_pedidas if c in columnas]
    if cols_validas:
        diseno["columnas"] = cols_validas
    cols_sel = diseno_config.get("columnas_seleccionadas") or []
    cols_sel_validas = [c for c in cols_sel if c in columnas]
    if cols_sel_validas:
        diseno["columnas_seleccionadas"] = cols_sel_validas
    # Orden
    ord_cfg = diseno_config.get("orden")
    if ord_cfg and isinstance(ord_cfg, dict):
        col_ord = ord_cfg.get("columna")
        if col_ord and col_ord in columnas:
            diseno["orden"] = {"columna": col_ord, "desc": bool(ord_cfg.get("desc", False))}
    # Título
    titulo = str(diseno_config.get("titulo") or "").strip()[:120]
    if titulo:
        diseno["titulo"] = titulo
    # Tipo de gráfico
    tipo_grafico = str(diseno_config.get("tipo_grafico") or "ninguno").strip()
    if tipo_grafico:
        diseno["tipo_grafico"] = tipo_grafico
    # Serie de comparación enviada por el wizard (números reales, longitud acotada).
    _comp = diseno_config.get("comparacion")
    if isinstance(_comp, dict):
        try:
            _labels = [str(x)[:12] for x in (_comp.get("labels") or [])][:60]
            _actual = [float(x or 0) for x in (_comp.get("actual") or [])][:60]
            _ant    = [float(x or 0) for x in (_comp.get("anterior") or [])][:60]
            _n = min(len(_labels), len(_actual), len(_ant))
            if _n >= 2:
                diseno["comparacion"] = {
                    "labels":   _labels[:_n],
                    "actual":   _actual[:_n],
                    "anterior": _ant[:_n],
                    "label_a":  str(_comp.get("label_a") or "Periodo actual")[:40],
                    "label_b":  str(_comp.get("label_b") or "Periodo anterior")[:40],
                }
        except (TypeError, ValueError):
            pass
    return diseno


def _payload_listado(pregunta: str, respuesta: dict, sucursal: str = "") -> dict:
    """Listado de comprobantes: solo el tipo pedido y con los datos reales."""
    columnas = [str(c) for c in _pdf_columnas(respuesta)]
    filas = list(respuesta.get("filas") or [])
    totales = dict(respuesta.get("totales") or {})
    permitidos, titulo_tipo = _pdf_tipo_comprobante(pregunta)
    inicio, fin = _pdf_rango_fechas(pregunta, respuesta)

    idx_id = _pdf_indice(columnas, ("idfactura",))
    idx_serie = _pdf_indice(columnas, ("serie",))
    idx_numero = _pdf_indice(columnas, ("numero", "número"))
    idx_fecha = _pdf_indice(columnas, ("fecha",))
    idx_total = _pdf_indice(columnas, ("total", "monto", "importe"))
    idx_doc = _pdf_indice(columnas, ("documen", "tipo de comprobante", "tipo"))

    # Nunca mezclar FAC/BOL con NCR: si el usuario pidió facturas, solo FAC.
    filas_filtradas = []
    for fila in filas:
        if idx_doc is not None and idx_doc < len(fila):
            doc = str(fila[idx_doc] or "").strip().upper()
            if doc and doc not in permitidos and doc not in ("FACTURA", "BOLETA"):
                continue
            if doc == "FACTURA" and "FAC" not in permitidos:
                continue
            if doc == "BOLETA" and "BOL" not in permitidos:
                continue
        filas_filtradas.append(fila)

    tarjetas = []
    total_calculado = None
    es_comprobantes = idx_id is not None and (
        idx_serie is not None or idx_numero is not None)
    enriquecido = _pdf_enriquecer_comprobantes(respuesta) if es_comprobantes else {}

    if es_comprobantes:
        montos = []
        filas_pdf = []
        con_estado = False
        for numero, fila in enumerate(filas_filtradas, 1):
            serie = _pdf_txt(fila[idx_serie]) if idx_serie is not None else ""
            numero_doc = _pdf_txt(fila[idx_numero]) if idx_numero is not None else ""
            comprobante = "-".join(p for p in (serie.strip(), numero_doc.strip()) if p)
            fecha = (_pdf_fecha_ddmmyyyy(fila[idx_fecha])
                     if idx_fecha is not None else "—")
            completo = None
            if idx_id is not None and idx_id < len(fila):
                try:
                    completo = enriquecido.get(int(fila[idx_id]))
                except (TypeError, ValueError):
                    completo = None
            completo = completo or {}
            monto = (_pdf_num(fila[idx_total])
                     if idx_total is not None and idx_total < len(fila) else 0.0)
            montos.append(monto)
            estado = str(completo.get("estado") or "").strip()
            con_estado = con_estado or bool(estado)
            filas_pdf.append([
                str(numero), comprobante or "—", fecha,
                completo.get("cliente") or "—", completo.get("ruc") or "—",
                _pdf_money(monto),
            ] + ([estado or "—"] if estado else []))
        total_calculado = round(sum(montos), 2)
        columnas_pdf = ["N.º", "Comprobante", "Fecha", "Cliente", "RUC/DNI", "Total"]
        if any(len(f) == 7 for f in filas_pdf):
            columnas_pdf.append("Estado")
        else:
            filas_pdf = [f[:6] for f in filas_pdf]
        total_pdf = ["TOTAL", "", "", "", "", _pdf_money(total_calculado)]
        if len(columnas_pdf) == 7:
            total_pdf.append("")
    else:
        columnas_pdf = ["N.º"] + [_pdf_etiqueta_columna(c) for c in columnas]
        filas_pdf = []
        for numero, fila in enumerate(filas_filtradas, 1):
            nueva = [str(numero)]
            for idx, col in enumerate(columnas):
                valor = _pdf_txt(fila[idx] if idx < len(fila) else "")
                if valor and _pdf_es_moneda(col):
                    valor = _pdf_money(valor)
                nueva.append(valor)
            filas_pdf.append(nueva)
        total_pdf = ["TOTAL"] + [""] * len(columnas)
        for clave, valor in totales.items():
            if not _pdf_es_moneda(clave) or clave not in columnas:
                continue
            total_pdf[columnas.index(clave) + 1] = _pdf_money(valor)
        montos = [v for k, v in totales.items() if _pdf_es_moneda(k)]
        total_calculado = float(montos[0]) if montos else None

    if filas_filtradas:
        if total_calculado is not None:
            tarjetas.append({"etiqueta": "Total",
                             "valor": _pdf_money(total_calculado),
                             "principal": True})
        tarjetas.append({"etiqueta": "Cantidad",
                         "valor": f"{len(filas_filtradas):,}", "tono": "azul"})
        idx_estado = _pdf_indice(columnas, ("estado", "situacion", "condicion"))
        if idx_estado is not None:
            pendientes = sum(
                1 for fila in filas_filtradas
                if idx_estado < len(fila)
                and any(p in _pdf_txt(fila[idx_estado]).upper()
                        for p in ("PEN", "PEND", "POR PAGAR", "DEUD"))
            )
            if pendientes:
                tarjetas.append({"etiqueta": "Pendientes",
                                 "valor": f"{pendientes:,}", "tono": "naranja"})
    fila_total = total_pdf if any(total_pdf[1:]) else None

    if filas_filtradas:
        resumen = f"El listado contiene {len(filas_filtradas):,} registros"
        if tarjetas and tarjetas[0].get("etiqueta") == "Total":
            resumen += f" por {tarjetas[0]['valor']}"
        conclusion = resumen + " en el periodo consultado."
    else:
        conclusion = "No hay registros para el periodo consultado."

    etiqueta = _pdf_etiqueta_periodo(inicio, fin, pregunta)
    titulo = f"{titulo_tipo} — {etiqueta}" if etiqueta else titulo_tipo
    return {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal or str(respuesta.get("sucursal") or ""),
        "periodo": _pdf_periodo_rango(inicio, fin)
                   or _pdf_periodo(respuesta)
                   or _pdf_periodo_desde_pregunta(pregunta),
        "tarjetas": tarjetas,
        "columnas": columnas_pdf,
        "filas": filas_pdf,
        "total": fila_total,
        "conclusion": conclusion,
    }


def _payload_ranking(pregunta: str, respuesta: dict, sucursal: str = "") -> dict:
    """Ranking ordenado por el MISMO criterio en barras y tabla."""
    columnas = _pdf_columnas(respuesta)
    filas = list(respuesta.get("filas") or [])
    idx_nombre = _pdf_indice(columnas, ("cliente", "producto", "marca", "nombre"))
    if idx_nombre is None and columnas:
        idx_nombre = 0
    idx_cantidad = _pdf_indice(columnas, _PDF_CANTIDAD_CLAVES)
    idx_monto = _pdf_indice(columnas, _PDF_MONEDA_CLAVES)
    tiene_clientes = any(k in _qt(str(col)).lower() for col in columnas
                         for k in ("cliente", "apellido"))
    texto = _qt(str(pregunta or "")).lower()
    por_cantidad = bool(_re.search(
        r"m[áa]s unidades|por unidades|m[áa]s cantidad|m[áa]s compras", texto))

    datos = []
    for fila in filas:
        if tiene_clientes:
            partes = [
                _pdf_txt(fila[i]) for i, col in enumerate(columnas)
                if any(k in _qt(str(col)).lower() for k in ("cliente", "apellido"))
                and i < len(fila)
            ]
            nombre = " ".join(p for p in partes if p).strip()
        else:
            nombre = (_pdf_txt(fila[idx_nombre])
                      if idx_nombre is not None and idx_nombre < len(fila) else "")
        cantidad_txt = (_pdf_txt(fila[idx_cantidad])
                        if idx_cantidad is not None and idx_cantidad < len(fila) else "—")
        monto = (_pdf_num(fila[idx_monto])
                 if idx_monto is not None and idx_monto < len(fila) else 0.0)
        datos.append({
            "nombre": nombre or "—",
            "cantidad": cantidad_txt,
            "cantidad_num": _pdf_num(cantidad_txt),
            "monto": monto,
        })
    datos.sort(key=lambda d: d["cantidad_num"] if por_cantidad else d["monto"],
               reverse=True)

    denominador = sum(
        d["cantidad_num"] if por_cantidad else d["monto"] for d in datos)
    acumulado = 0.0
    filas_pdf = []
    for numero, dato in enumerate(datos, 1):
        valor = dato["cantidad_num"] if por_cantidad else dato["monto"]
        parte = (valor / denominador * 100) if denominador > 0 else 0.0
        acumulado += parte
        filas_pdf.append([
            str(numero), dato["nombre"], dato["cantidad"],
            _pdf_money(dato["monto"]),
            f"{parte:,.1f} %", f"{acumulado:,.1f} %",
        ])

    total_monto = round(sum(d["monto"] for d in datos), 2)
    top3 = (round(sum(d["cantidad_num"] if por_cantidad else d["monto"]
                      for d in datos[:3]) / denominador * 100, 1)
            if denominador > 0 else 0.0)
    tarjetas = []
    if datos:
        tarjetas.append({
            # Nombre completo: base.tarjetas(ranking=True) lo ajusta a dos
            # líneas y recorta con «…» solo cuando realmente no cabe.
            "etiqueta": "N.º 1",
            "valor": " ".join(str(datos[0]["nombre"] or "").split()),
            "detalle": (_pdf_money(datos[0]["monto"]) if not por_cantidad
                        else f"{datos[0]['cantidad']} unidades"),
            "principal": True,
        })
        tarjetas.append({"etiqueta": "Top 3", "valor": f"{top3:,.1f} %",
                         "tono": "verde"})
        tarjetas.append({
            "etiqueta": "Unidades" if por_cantidad else "Total",
            "valor": (f"{int(denominador):,}" if por_cantidad
                      else _pdf_money(total_monto)),
            "tono": "azul",
        })

    inicio, fin = _pdf_rango_fechas(pregunta, respuesta)
    etiqueta = _pdf_etiqueta_periodo(inicio, fin, pregunta)
    if tiene_clientes:
        limite = _re.search(r"\b(?:top\s*)?(\d{1,2})\s+(?:clientes|mejores)", texto)
        base = f"Top {limite.group(1)} clientes" if limite else "Clientes que más compraron"
    elif "marca" in texto:
        base = "Marcas más vendidas"
    else:
        base = "Productos más vendidos"
    titulo = f"{base} — {etiqueta}" if etiqueta else base
    conclusion = (
        f"Los tres primeros puestos concentran el {top3:,.1f} % de "
        f"{('las unidades' if por_cantidad else _pdf_money(total_monto))} "
        "en el periodo consultado."
        if datos else "No hay datos para armar el ranking."
    )
    valores_grafico = [
        d["cantidad_num"] if por_cantidad else d["monto"] for d in datos]
    return {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal or str(respuesta.get("sucursal") or ""),
        "periodo": _pdf_periodo_rango(inicio, fin)
                   or _pdf_periodo(respuesta)
                   or _pdf_periodo_desde_pregunta(pregunta),
        "tarjetas": tarjetas,
        "etiquetas": [_pdf_cortar(d["nombre"], 32) for d in datos],
        "valores": valores_grafico,
        "grafico_titulo": base,
        "columnas": ["Puesto", "Nombre", "Cantidad", "Monto",
                      "Particip.", "Acumulado"],
        "filas": filas_pdf,
        "conclusion": conclusion,
    }


def _pdf_fechas_comparativo(respuesta: dict, contexto: dict) -> dict:
    tema = dict((contexto or {}).get("tema_activo") or {})
    return {
        "inicio_a": str(respuesta.get("inicio_a") or tema.get("fecha_inicio") or ""),
        "fin_a": str(respuesta.get("fin_a") or tema.get("fecha_fin") or ""),
        "inicio_b": str(respuesta.get("inicio_b") or tema.get("inicio_b") or ""),
        "fin_b": str(respuesta.get("fin_b") or tema.get("fin_b") or ""),
        "fin_b_comparado": str(
            respuesta.get("fin_b_comparado") or tema.get("fin_b_comparado") or ""),
        "granularidad": str(respuesta.get("granularidad") or tema.get("granularidad") or "mes"),
        "label_a": str(respuesta.get("label_a") or tema.get("label_a") or "Periodo A"),
        "label_b": str(respuesta.get("label_b") or tema.get("label_b") or "Periodo B"),
    }


def _pdf_flechas(diferencia: float, porcentaje) -> tuple:
    flecha = "▲" if diferencia >= 0 else "▼"
    texto_diff = (f"{flecha} {_pdf_money(abs(diferencia))}"
                  if abs(diferencia) > 0 else "—")
    texto_pct = (f"{flecha} {porcentaje:,.1f} %"
                 if porcentaje is not None else "—")
    return texto_diff, texto_pct


def _payload_comparativo(user: User, fechas: dict, sucursal: str = "",
                         pregunta: str = "") -> dict:
    """Recupera las dos series reales y las agrupa según el rango pedido."""
    parametros = {k: v for k, v in (fechas or {}).items()
                  if k in ("inicio_a", "fin_a", "inicio_b", "fin_b",
                           "fin_b_comparado", "granularidad", "label_a", "label_b")}
    comparacion = _procesar_consulta_asistente_raw(
        user, _json_global.dumps(parametros, ensure_ascii=False), accion="comparar_libre"
    )
    label_a = str(parametros.get("label_a") or "Periodo A")
    label_b = str(parametros.get("label_b") or "Periodo B")
    titulo = f"Ventas: {label_a.lower()} vs {label_b.lower()} (mismos días)"
    base_payload = {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal,
        "periodo": f"{label_a} vs {label_b}",
        "tarjetas": [],
        "etiquetas": [], "series": [], "columnas": [], "filas": [],
        "total": None, "conclusion": "",
    }
    if not comparacion.get("success"):
        base_payload["conclusion"] = "No se pudo comparar los periodos con datos reales."
        return base_payload
    if comparacion.get("periodo_vacio"):
        base_payload["conclusion"] = (
            "Uno de los periodos no tiene ventas reales, por eso no se muestra "
            "una comparación con cifras inventadas."
        )
        return base_payload

    filas_a = list((comparacion.get("periodo_a") or {}).get("filas") or [])
    filas_b = list((comparacion.get("periodo_b") or {}).get("filas") or [])

    def _parse(valor):
        try:
            return date.fromisoformat(str(valor)[:10])
        except (TypeError, ValueError):
            return None

    ini_a, fin_a = _parse(parametros.get("inicio_a")), _parse(parametros.get("fin_a"))
    dias = ((fin_a - ini_a).days + 1) if (ini_a and fin_a) else 31
    if dias <= 10:
        modo = "dia"
    elif (str(parametros.get("granularidad") or "").lower().startswith("a")
          or (ini_a and fin_a and (ini_a.month != fin_a.month
                                   or ini_a.year != fin_a.year))):
        modo = "mes"
    else:
        modo = "semana"

    def _bucket(etiqueta):
        partes = str(etiqueta or "").split("/")
        if len(partes) == 2:
            # Serie anual agrupada por mes: "MM/YYYY".
            try:
                mes = int(partes[0])
            except ValueError:
                return None, ""
            if not 1 <= mes <= 12:
                return None, ""
            return mes, _MESES_CORTOS[mes - 1]
        if len(partes) < 3:
            return None, ""
        try:
            dia, mes = int(partes[0]), int(partes[1])
        except ValueError:
            return None, ""
        if modo == "dia":
            return dia, f"{dia:02d}/{mes:02d}"
        if modo == "mes":
            return mes, _MESES_CORTOS[mes - 1]
        semana = min((dia - 1) // 7 + 1, 5)
        return semana, (f"Sem {semana}" if semana < 5 else "Días restantes")

    mapa_a, mapa_b, etiquetas_clave = {}, {}, {}
    for filas, mapa in ((filas_a, mapa_a), (filas_b, mapa_b)):
        for fila in filas:
            if len(fila) < 2:
                continue
            clave, texto = _bucket(fila[0])
            if clave is None:
                continue
            mapa[clave] = mapa.get(clave, 0.0) + _pdf_num(fila[1])
            etiquetas_clave.setdefault(clave, texto)
    claves = sorted(set(mapa_a) | set(mapa_b))
    if not claves:
        base_payload["conclusion"] = (
            "No hay ventas reales en los periodos solicitados para armar la comparación."
        )
        return base_payload

    etiquetas, valores_a, valores_b, filas_pdf = [], [], [], []
    for clave in claves:
        valor_a, valor_b = mapa_a.get(clave, 0.0), mapa_b.get(clave, 0.0)
        etiquetas.append(etiquetas_clave[clave])
        valores_a.append(valor_a)
        valores_b.append(valor_b)
        diferencia, porcentaje = _pdf_flechas(
            valor_a - valor_b,
            abs(valor_a - valor_b) / valor_b * 100 if valor_b > 0 else None,
        )
        filas_pdf.append([etiquetas_clave[clave], _pdf_money(valor_a),
                          _pdf_money(valor_b), diferencia, porcentaje])

    total_a, total_b = round(sum(valores_a), 2), round(sum(valores_b), 2)
    dif_total, pct_total = _pdf_flechas(
        total_a - total_b,
        abs(total_a - total_b) / total_b * 100 if total_b > 0 else None,
    )
    tono_diff = "verde" if total_a >= total_b else "rojo"
    tarjetas = [
        {"etiqueta": label_a, "valor": _pdf_money(total_a), "principal": True},
        {"etiqueta": label_b, "valor": _pdf_money(total_b), "tono": "azul"},
        {"etiqueta": "Diferencia", "valor": dif_total, "tono": tono_diff},
    ]
    texto = str(comparacion.get("respuesta_texto") or "").split("\n")[0]
    texto = _re.sub(r"\*\*", "", texto).strip()
    return {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal,
        "periodo": f"{label_a} vs {label_b}",
        "tarjetas": tarjetas,
        "etiquetas": etiquetas,
        "series": [
            {"nombre": label_a, "valores": valores_a},
            {"nombre": label_b, "valores": valores_b},
        ],
        "columnas": ["Periodo", label_a, label_b, "Diferencia", "Variación"],
        "filas": filas_pdf,
        "total": ["TOTAL", _pdf_money(total_a), _pdf_money(total_b),
                  dif_total, pct_total],
        "conclusion": texto or "Comparación construida con ventas reales de ambos periodos.",
    }


def _payload_resumen_anual(pregunta: str, respuesta: dict, sucursal: str = "") -> dict:
    """Empaqueta el resumen anual ya calculado en Python (sin nuevas SQL)."""
    totales = dict(respuesta.get("totales") or {})
    columnas = [str(c) for c in (respuesta.get("columnas") or [])]
    filas = [list(f) for f in (respuesta.get("filas") or [])]
    fila_total = filas[-1] if filas and str(filas[-1][0]).upper().startswith("TOTAL") else None
    filas_tabla = filas[:-1] if fila_total else filas

    def _num(clave):
        return _pdf_num(totales.get(clave, 0))

    total = _pdf_money(totales.get("Total", 0))
    comprobantes = int(_num("Comprobantes"))
    facturas = int(_num("Facturas"))
    boletas = int(_num("Boletas"))
    tarjetas = [
        {"etiqueta": "Total ventas", "valor": total, "principal": True},
        {"etiqueta": "Comprobantes", "valor": f"{comprobantes:,}", "tono": "azul"},
        {"etiqueta": "Facturas", "valor": f"{facturas:,}", "tono": "verde"},
        {"etiqueta": "Boletas", "valor": f"{boletas:,}", "tono": "azul"},
    ]
    puntos = [
        f"Venta total del periodo: {total}.",
        f"{comprobantes:,} comprobantes ({facturas:,} facturas y {boletas:,} boletas).",
        f"Venta neta {_pdf_money(totales.get('Venta neta (sin IGV)', 0))} "
        f"e IGV {_pdf_money(totales.get('IGV', 0))}.",
    ]
    inicio, fin = _pdf_rango_fechas(pregunta, respuesta)
    etiqueta = _pdf_etiqueta_periodo(inicio, fin, pregunta)
    anio = str(fin.year if fin else date.today().year)
    titulo = f"Resumen anual de ventas — {etiqueta or anio}"
    texto = str(respuesta.get("respuesta") or "").split(". ")[0]
    return {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal or str(respuesta.get("sucursal") or ""),
        "periodo": _pdf_periodo_rango(inicio, fin)
                   or _pdf_periodo(respuesta)
                   or _pdf_periodo_desde_pregunta(pregunta),
        "tarjetas": tarjetas,
        "puntos": puntos,
        "tabla": {
            "titulo": "Detalle mensual",
            "columnas": columnas,
            "filas": filas_tabla,
            "total": fila_total,
        },
        "conclusion": texto + ("." if texto and not texto.endswith(".") else ""),
    }
