"""Funciones de diseño, modelo y generación de reportes descargables."""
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
