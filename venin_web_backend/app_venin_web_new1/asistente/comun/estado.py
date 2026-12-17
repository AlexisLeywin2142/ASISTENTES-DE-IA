from __future__ import annotations

# comun/estado.py – Gestión del estado pendiente (último resultado ofrecido)
# y funciones de seguimiento conversacional.
# Movido desde services.py en DIVISION FASE 2.

import re as _re
import json as _json_global
import time
from datetime import date, datetime

from ..audit_logger import get_contexto_activo, upsert_contexto
from ..cerebros.periodos import (
    _qt, _numero_opcion, _periodo_desde_opcion,
    _es_anio, _anio_solicitado, _rango_desde_etiqueta,
    _detectar_periodo_simple,
)
from ..cerebros.vagos import (
    _GRAFICO_PALABRAS, _detectar_tema_vago,
    _periodo_en_respuesta_vago, _detectar_tipo_grafico,
)
from ..cerebros.grafico import (
    _pide_agregar_grafico, _MOSTRAR_ESOS_RE,
    _tipo_cambio_grafico, _preparar_serie_grafico,
)
from ..cerebros.intent import _AFIRMATIVAS_VISTAPREVIA, _REPORTE_KEYWORDS
from ..cerebros.helpers import (
    serialize_cell_value, _ids_y_rucs_desde_pendiente, _periodo_del_pendiente,
)


# ── Memoria del último resultado ofrecido ────────────────────────────────────
# El usuario puede responder «sí», «en tabla», «en gráfico» o «en barras» sobre
# LOS DATOS del mensaje anterior. Esos datos se guardan en pregunta_pendiente
# para que nunca se vuelvan a ejecutar consultas stale de una conversación vieja.
_PENDIENTE_RESULTADO_HANDLER = "resultado_ofrecido"
# El usuario pidió "un gráfico" antes de decir de qué tema/periodo.
_PENDIENTE_INTENCION_GRAFICO_HANDLER = "intencion_grafico"
# Preguntamos el periodo para contar clientes nuevos.
_PENDIENTE_CLIENTES_NUEVOS_HANDLER = "clientes_nuevos"
_AFIRMATIVAS_RESULTADO = frozenset({
    "sí", "si", "sip", "dale", "ok", "okay", "claro", "va", "vale",
    "por favor", "porfavor", "sí dale", "si dale", "dale ok",
})
_VER_RESULTADO_TABLA_RE = _re.compile(
    r"^\s*(?:en|sen|pon|muestra?me?|dame|quiero\s+ver|ver)\s+"
    r"(?:la\s+)?(?:tabla|listado|detalle|registro|filas?|datos?)\b.*$",
    _re.IGNORECASE,
)
_VER_RESULTADO_GRAFICO_RE = _re.compile(
    r"^\s*(?:en|sen|pon|muestra?me?|dame|quiero\s+ver|ver|agrega|agregar|a[ñn]ade)\s+"
    r"(?:la\s+)?(?:grafic[oa]|gr[aá]fic[oa]|barras?|lineas?|l[ií]neas?|lineal|puntos)\b.*$",
    _re.IGNORECASE,
)
_VER_RESULTADO_COMP_RE = _re.compile(
    r"^\s*(?:en\s+)?(?:comparad[oa]|comparar|compara|comparaci[oó]n|comparacion)\b.*$",
    _re.IGNORECASE,
)


# Seguimientos sobre el último resultado: «me puedes mostrar en tabla»,
# «esos/eso/esos 5», «los nuevos», «sus datos», etc. Nunca cambian el periodo.
_SEGUIMIENTO_TABLA_RE = _re.compile(
    r"^\s*(?:me\s+)?(?:puedes?\s+)?(?:"
    r"(?:mu[eé]strame|muestrame)(?:lo|la|los|las)?"
    r"|mostrar|pasar|p[áa]same|pasame|dame|dar|pon|ver|quiero\s+ver)"
    r"\b.*\b(?:tabla|listado|detalle|registro|filas?|datos?)\b.*$",
    _re.IGNORECASE,
)
_SEGUIMIENTO_ESOS_RE = _re.compile(
    r"^\s*(?:esos?|eso|estos?|esta|los\s+nuevos?|las\s+nuevas?|"
    r"los\s+de\s+esos?|las\s+de\s+esas?)\b.*$",
    _re.IGNORECASE,
)
_SEGUIMIENTO_DATOS_RE = _re.compile(
    r"\b(?:datos?|informaci[oó]n|ficha|contacto|direcci[oó]n|tel[eé]fono)\b",
    _re.IGNORECASE,
)


def _armar_pendiente_resultado(respuesta: dict, ofrecido, sujeto: str = "",
                               categoria: str = "") -> dict | None:
    """Construye el pendiente con los datos ya calculados (nunca re-ejecuta SQL)."""
    if not isinstance(respuesta, dict):
        return None
    columnas_vis = [str(c) for c in (respuesta.get("columnas") or [])]
    filas_crudas_vis = respuesta.get("filas") or []
    columnas = [str(c) for c in (respuesta.get("columnas_completas")
                                 or columnas_vis)]
    filas_crudas = respuesta.get("filas_completas") or filas_crudas_vis
    filas = []
    for fila in filas_crudas:
        if isinstance(fila, (list, tuple)):
            filas.append([serialize_cell_value(v) for v in fila])
    filas_vis = []
    for fila in filas_crudas_vis:
        if isinstance(fila, (list, tuple)):
            filas_vis.append([serialize_cell_value(v) for v in fila])
    if not columnas or not filas:
        return None
    ofrecido_lista = [str(x) for x in (ofrecido or ["tabla"])]
    pendiente = {
        "handler": _PENDIENTE_RESULTADO_HANDLER,
        "ofrecido": ofrecido_lista,
        "sujeto": str(sujeto or "los datos"),
        "columnas": columnas,
        "filas": filas,
        "columnas_visibles": columnas_vis or columnas,
        "filas_visibles": filas_vis or filas,
        "total_filas": int(respuesta.get("total_filas") or len(filas)),
        "totales": {str(k): serialize_cell_value(v)
                    for k, v in (respuesta.get("totales") or {}).items()},
        "respuesta": str(respuesta.get("respuesta") or "")[:300],
        "categoria": str(categoria or respuesta.get("categoria") or ""),
        "log_id": respuesta.get("log_id") or None,
        "mostrar": respuesta.get("mostrar") or "texto",
        "sql": respuesta.get("sql") or "",
        "periodo": respuesta.get("periodo") or "",
        "periodo_etiqueta": respuesta.get("periodo_etiqueta") or "",
        "fecha_inicio": respuesta.get("fecha_inicio") or "",
        "fecha_fin": respuesta.get("fecha_fin") or "",
        "filtros": respuesta.get("filtros") or {},
        "idclientes": [serialize_cell_value(v)
                       for v in (respuesta.get("idclientes") or [])],
    }
    respuesta["pendiente_resultado"] = pendiente
    return pendiente


def _guardar_pendiente_resultado(context: dict, respuesta: dict, ofrecido,
                                 sujeto: str = "", categoria: str = "",
                                 nuevo_turno: dict | None = None,
                                 tema_activo: dict | None = None) -> dict | None:
    """Guarda el pendiente del resultado y deja constancia en la respuesta."""
    pendiente = _armar_pendiente_resultado(
        respuesta, ofrecido, sujeto=sujeto, categoria=categoria,
    )
    upsert_contexto(
        context["user_id"],
        nuevo_turno=nuevo_turno,
        tema_activo=tema_activo or {},
        pregunta_pendiente=(_json_global.dumps(pendiente, ensure_ascii=False)
                            if pendiente else None),
    )
    return pendiente


def _responder_pendiente_resultado(pendiente: dict, pregunta: str,
                                   context: dict, start_time: float,
                                   tema_activo: dict | None = None) -> dict | None:
    """Atiende afirmativas y seguimientos sobre el ÚLTIMO resultado.

    «en tabla», «esos», «sus datos» y similares reutilizan las mismas filas sin
    volver a preguntar el periodo. Solo un periodo explícito («en octubre»)
    ejecuta una consulta nueva sobre los mismos clientes.
    """
    # Lazy imports para evitar importación circular con services.py
    from ..cerebros.clientes import (
        _respuesta_top_clientes_vago,
        _reporte_desde_pendiente_clientes,
        _tabla_detallada_clientes,
    )
    from .. import services as _svc
    _detectar_mostrar_ambos = _svc._detectar_mostrar_ambos
    if (not isinstance(pendiente, dict)
            or pendiente.get("handler") != _PENDIENTE_RESULTADO_HANDLER):
        return None
    columnas_full = pendiente.get("columnas") or []
    filas_full = pendiente.get("filas") or []
    if not columnas_full or not filas_full:
        return None
    columnas_vis = pendiente.get("columnas_visibles") or columnas_full
    filas_vis = pendiente.get("filas_visibles") or filas_full
    t = _qt(pregunta or "").lower().strip().rstrip(".!?")
    t = _re.sub(r"\bdaots\b", "datos", t)
    if not t:
        return None

    # Un periodo suelto («este año», «del mes pasado») sobre el último ranking
    # de clientes cambia el periodo de ESE tema; no abre ventas ni el asistente
    # de columnas. Conserva el mismo tipo de ranking (monto o compras).
    if str(pendiente.get("categoria") or "") == "clientes":
        _per_cl = _periodo_en_respuesta_vago(t)
        _rango_cl = _rango_desde_etiqueta(_per_cl) if _per_cl else None
        if (not _rango_cl and _es_anio(t)
                and not any(p in t for p in ("anterior", "pasado", "compar"))):
            _anio_cl = _anio_solicitado(t)
            if _anio_cl:
                _fin_cl = date.today() if _anio_cl == date.today().year \
                    else date(_anio_cl, 12, 31)
                _rango_cl = (date(_anio_cl, 1, 1), _fin_cl, f"año {_anio_cl}")
        _palabras_cl = t.split()
        _excluidas_cl = (
            "tabla", "grafic", "barras", "linea", "compar", "esos", "estos",
            "cuanto", "cliente", "venta", "factura", "boleta", "producto",
            "reporte", "pdf", "excel", "detalle", "muestra", "muesta",
        )
        _solo_periodo_cl = (
            bool(_rango_cl)
            and len(_palabras_cl) <= 6
            and not any(p in t for p in _excluidas_cl)
        )
        if _solo_periodo_cl:
            _filtros_cl = pendiente.get("filtros") or {}
            _resp_cl = _respuesta_top_clientes_vago(
                context,
                max(int(pendiente.get("total_filas") or 10), len(filas_full)),
                start_time,
                _rango_cl[2],
                por_cantidad=str(_filtros_cl.get("orden") or "") == "comprobantes",
                limite=int(pendiente.get("total_filas") or 10),
            )
            if _resp_cl.get("success"):
                _pend_cl = (_resp_cl.get("pendiente_resultado")
                            or _armar_pendiente_resultado(
                                _resp_cl, ["tabla", "grafico", "comparacion"],
                                sujeto="los clientes que más compraron",
                                categoria="clientes"))
                _ta_cl = {k: v for k, v in (tema_activo or {}).items()
                          if k not in ("reporte_conv", "pdf_tipo", "pdf_datos")}
                _ta_cl.update({
                    "categoria": "clientes", "sql": _resp_cl.get("sql") or "",
                    "periodo": _resp_cl.get("periodo") or "",
                    "periodo_etiqueta": _resp_cl.get("periodo_etiqueta") or "",
                    "fecha_inicio": _resp_cl.get("fecha_inicio") or "",
                    "fecha_fin": _resp_cl.get("fecha_fin") or "",
                    "idclientes": _resp_cl.get("idclientes") or [],
                    "ranking_clientes": {
                        "por_cantidad": str(_filtros_cl.get("orden") or "") == "comprobantes",
                        "limite": int(pendiente.get("total_filas") or 10),
                    },
                })
                upsert_contexto(
                    context["user_id"],
                    nuevo_turno={"pregunta": pregunta[:300],
                                 "resumen": _resp_cl.get("respuesta", "")[:300],
                                 "ts": datetime.now().isoformat()},
                    tema_activo=_ta_cl,
                    pregunta_pendiente=(_json_global.dumps(_pend_cl, ensure_ascii=False)
                                        if _pend_cl else None),
                )
                return _resp_cl

    # «muéstrame en reporte sus datos» sobre clientes: vista previa SOLO lectura
    # de LOS MISMOS clientes y periodo, sin volver a preguntar nada.
    if (str(pendiente.get("categoria") or "") in ("clientes", "clientes_nuevos")
            and _SEGUIMIENTO_DATOS_RE.search(t)
            and any(k in t for k in ("reporte", "report", "informe", "documento"))):
        return _reporte_desde_pendiente_clientes(
            pendiente, pregunta, context, start_time, tema_activo)

    # Gráfico + tabla sobre el resultado que ya está en pantalla. No ejecuta
    # SQL nueva y, sobre todo, no abre la tarjeta de reporte.
    _ambos = _detectar_mostrar_ambos(pregunta, tema_activo)
    if _ambos and any(k in t for k in ("cuanto", "compraron", "monto", "gastaron")):
        _ambos = None  # «esos cuánto compraron…» pide datos nuevos, no solo ver

    # "esos cuánto compraron en octubre" SÍ cambia el periodo, pero conserva
    # a los clientes del último resultado.
    # "cuanto vendimos hoy" es ventas globales (sujeto: nosotros), no clientes.
    _es_ventas_propias = any(k in t for k in (
        "vendimos", "vendidos", "vendido", "vendio", "vendieron",
        "facturamos", "facturados", "facturado", "facturaron", "facturacion",
    ))
    _pide_cuanto = not _es_ventas_propias and any(k in t for k in (
        "cuanto", "compraron", "compro", "monto", "total", "gastaron",
    ))
    _per_nuevo = _periodo_en_respuesta_vago(pregunta) if _pide_cuanto else None
    if _per_nuevo:
        _rango_per = _rango_desde_etiqueta(_per_nuevo)
        _ids = []
        for _v in (pendiente.get("idclientes") or []):
            try:
                _ids.append(int(_v))
            except (TypeError, ValueError):
                continue
        if not _ids:
            _idx_id = [str(c).lower() for c in columnas_full].index("idcliente") \
                if "idcliente" in [str(c).lower() for c in columnas_full] else -1
            if _idx_id >= 0:
                for _f in filas_full:
                    try:
                        _ids.append(int(_f[_idx_id]))
                    except (TypeError, ValueError, IndexError):
                        continue
        if _rango_per and _ids:
            _ini_per, _fin_per, _etq_per = _rango_per
            from ..cerebros.periodos import msg_periodo_sin_datos as _msg_psd_per
            _sin_per = _msg_psd_per(context, "ventas", _ini_per, _fin_per)
            if _sin_per:
                return {
                    "success": True, "tipo_respuesta": "conversacion",
                    "respuesta": _sin_per, "mostrar": "texto",
                    "mostrar_tabla": False, "puede_generar_reporte": False,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "pregunta": "", "tarjetas": [], "tiene_grafico": False,
                }
            _ids_csv = ",".join(str(int(v)) for v in dict.fromkeys(_ids))
            _join_suc = (
                " AND f.idsucursal = " + str(int(context["sucursal_id"]))
                if not context.get("is_admin") and context.get("sucursal_id") else ""
            )
            # LEFT JOIN para incluir a los clientes del resultado anterior que
            # no compraron en el nuevo periodo (total 0, sin inventar datos).
            _sql_per = "\n".join([
                "SELECT COALESCE(c.nombre,'') AS nombre,",
                "  COALESCE(c.apellidos,'') AS apellidos,",
                "  COUNT(f.idfactura) AS comprobantes,",
                "  ROUND(COALESCE(SUM(f.total),0),2) AS total_comprado,",
                "  c.idcliente AS idcliente",
                "FROM clientes c",
                "LEFT JOIN factura f ON f.idcliente = c.idcliente",
                "  AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')",
                f"  AND f.fecha BETWEEN '{_ini_per.isoformat()}' "
                f"AND '{_fin_per.isoformat()}'" + _join_suc,
                f"WHERE c.idcliente IN ({_ids_csv})",
                ("  AND (f.idsucursal = " + str(int(context["sucursal_id"]))
                 + " OR f.idfactura IS NULL)"
                 if not context.get("is_admin") and context.get("sucursal_id") else ""),
                "GROUP BY c.idcliente, c.nombre, c.apellidos",
                "ORDER BY total_comprado DESC, c.idcliente LIMIT 500",
            ])
            try:
                _cols_per, _filas_per = _revalidar_y_ejecutar(
                    _sql_per, context, 500, pregunta)
            except Exception as _e_per:
                logger.warning("seguimiento con otro periodo falló: %s", _e_per)
                return None
            _total_per = sum(float(f[3] or 0) for f in _filas_per)
            _compr_per = sum(int(f[2] or 0) for f in _filas_per)
            _rango_txt = (f"del {_ini_per.day:02d}/{_ini_per.month:02d} "
                          f"al {_fin_per.day:02d}/{_fin_per.month:02d} ({_etq_per})")
            if _filas_per:
                _txt_per = (
                    f"De esos {len(_ids)} clientes, {_rango_txt} compraron "
                    f"S/ {_total_per:,.2f} en {_compr_per} comprobantes. "
                    "¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?"
                )
            else:
                _txt_per = (
                    f"En {_rango_txt} esos clientes no tienen compras registradas "
                    "en tu sucursal. ¿Quieres probar con otro periodo?"
                )
            _resp_per = {
                "success": True, "tipo_respuesta": "consulta",
                "respuesta": _txt_per, "mostrar": "texto",
                "mostrar_tabla": False, "ofrecer_reporte": False,
                "sugerencia": None, "puede_generar_reporte": False,
                "plantilla_disponible": None,
                "columnas": _cols_per[:4],
                "filas": [list(f[:4]) for f in _filas_per],
                "columnas_completas": _cols_per,
                "filas_completas": [list(f) for f in _filas_per],
                "total_filas": len(_filas_per), "totales": {},
                "tiene_grafico": False, "grafico_tipo": "ninguno",
                "grafico_solicitado": False, "opciones": None,
                "log_id": None,
                "tiempo_ms": round((time.time() - start_time) * 1000, 2),
                "sucursal": context.get("sucursal_nombre") or "",
                "max_rows_alcanzado": False, "columnas_opcionales": [],
                "preguntas_relacionadas": [],
                "sql": _sql_per, "categoria": "clientes",
                "periodo": _etq_per, "periodo_etiqueta": _etq_per,
                "fecha_inicio": _ini_per.isoformat(),
                "fecha_fin": _fin_per.isoformat(),
                "filtros": pendiente.get("filtros") or {},
                "idclientes": _ids,
            }
            _pend_per = _armar_pendiente_resultado(
                _resp_per, ["tabla", "grafico", "comparacion"],
                sujeto="los clientes seleccionados", categoria="clientes")
            _ta_per = {k: v for k, v in (tema_activo or {}).items()
                       if k != "reporte_conv"}
            _ta_per.update({
                "categoria": "clientes", "sql": _sql_per,
                "periodo": _etq_per, "periodo_etiqueta": _etq_per,
                "fecha_inicio": _ini_per.isoformat(),
                "fecha_fin": _fin_per.isoformat(),
            })
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300],
                             "resumen": _txt_per[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_per,
                pregunta_pendiente=(_json_global.dumps(_pend_per, ensure_ascii=False)
                                    if _pend_per else None),
            )
            return _resp_per

    es_datos = bool(
        _SEGUIMIENTO_DATOS_RE.search(t)
        and (
            any(k in t for k in (
                "esos", "eso", "sus", "su ", "nuevos", "clientes", "datos",
                "informacion", "empresa", "detallada", "completos",
            ))
            or t.startswith(("me pasas", "me puede pasar", "puedes pasar",
                             "pasame", "pasa ", "dame", "muestrame", "muéstrame"))
        )
    )
    objetivo = None
    grafico_tipo = "ninguno"
    _g_etiqueta = None
    _g_valor = None
    _grafico_listo = False
    _orden_ambos = (_ambos or {}).get("orden") or "grafico_tabla"
    _cols_serie = None
    _filas_serie = None
    if _ambos:
        objetivo = "ambos"
    elif t in _AFIRMATIVAS_RESULTADO:
        ofrecido = pendiente.get("ofrecido") or ["tabla"]
        objetivo = str(ofrecido[0]) if ofrecido else "tabla"
    elif es_datos and str(pendiente.get("categoria") or "") in (
            "clientes", "clientes_nuevos"):
        objetivo = "datos"
    elif es_datos and str(pendiente.get("categoria") or "") in (
            "inventario", "productos"):
        # «detallado los datos de los productos»: tabla completa del inventario,
        # nunca la plantilla de datos de clientes.
        objetivo = "tabla"
    elif (_VER_RESULTADO_TABLA_RE.match(t)
          or _MOSTRAR_ESOS_RE.match(pregunta or "")
          or _SEGUIMIENTO_TABLA_RE.match(t)
          or _SEGUIMIENTO_ESOS_RE.match(t)):
        objetivo = "tabla"
    elif _tipo_cambio_grafico(pregunta):
        objetivo = "grafico"
        # Si son nombres, _preparar_serie_grafico lo convierte en barras_h.
        grafico_tipo = ("lineas" if _tipo_cambio_grafico(pregunta) == "lineas"
                        else "barras_h")
    elif _VER_RESULTADO_GRAFICO_RE.match(t) or _pide_agregar_grafico(pregunta):
        objetivo = "grafico"
        _tipo_texto = _detectar_tipo_grafico(pregunta)
        if _tipo_texto == "lineas":
            grafico_tipo = "lineas"
        elif _tipo_texto == "barras" or any(
                k in str(c).lower() for c in columnas_vis
                for k in ("cliente", "proveedor", "producto", "articulo")):
            grafico_tipo = "barras_h"
        else:
            grafico_tipo = "barras"
    elif _VER_RESULTADO_COMP_RE.match(t):
        _cat_cmp = str(pendiente.get("categoria") or "")
        _tiene_periodo_cmp = bool(pendiente.get("fecha_inicio") and pendiente.get("fecha_fin"))
        _es_ventas_periodo = _cat_cmp in ("ventas", "financiero") and _tiene_periodo_cmp
        _es_marca_o_producto = (
            _cat_cmp in _CATEGORIAS_MARCA
            or _cat_cmp in ("productos", "inventario", "top_productos", "top_marca")
            or bool((tema_activo or {}).get("es_marca"))
            or bool(str((tema_activo or {}).get("marca") or "").strip())
        )
        # Comparación real la resuelve comparaciones.py; este handler solo
        # re-muestra el resultado anterior y no debe interceptar estos casos.
        if _es_ventas_periodo or _es_marca_o_producto:
            return None
        objetivo = "comparacion"

    # «sus datos» sobre un resultado de marcas es la tabla completa, no un
    # reporte: se resuelve aquí con las filas que ya estaban en el pendiente.
    if objetivo is None and str(pendiente.get("categoria") or "") in _CATEGORIAS_MARCA:
        if any(k in t for k in ("sus datos", "datos completos", "tabla completa",
                                "los datos", "ver todo", "ver todos")):
            objetivo = "tabla"

    if objetivo is None:
        return None

    sujeto = pendiente.get("sujeto") or "los datos"
    n = int(pendiente.get("total_filas") or len(filas_full))
    cols_out = list(columnas_vis)
    filas_out = [list(f) for f in filas_vis]
    if objetivo == "datos":
        if str(pendiente.get("categoria") or "") == "clientes":
            # Mismos clientes y mismo periodo, con la tabla detallada completa.
            _ids_det, _rucs_det = _ids_y_rucs_desde_pendiente(pendiente)
            if _re.search(r"\b(?:dos|2)\s+(?:empresas?|clientes?)\b", t):
                # «los datos de las dos empresas»: los dos primeros del ranking
                # que ya estaba en pantalla, no una consulta nueva.
                _ids_det, _rucs_det = _ids_det[:2], _rucs_det[:2]
            _ini_det, _fin_det, _etq_det = _periodo_del_pendiente(
                pendiente, tema_activo, pregunta)
            cols_out, filas_out, _sql_det = _tabla_detallada_clientes(
                context, _ids_det, _rucs_det, _ini_det, _fin_det)
            if not filas_out:
                return None
            from ..cerebros.clientes import _resumen_detallado_clientes
            texto = (_resumen_detallado_clientes(filas_out, _etq_det)
                     + "\n¿Los quieres en gráfico o comparados con el periodo anterior?")
        else:
            _full_low = [str(c).lower() for c in columnas_full]
            _buscadas = ("ruc_dni", "cliente", "direccion", "telefono",
                         "fecha_primera_compra", "monto_primera_compra")
            _idxs = [_full_low.index(c) if c in _full_low else -1 for c in _buscadas]
            cols_out = list(_buscadas)
            filas_out = [[fila[i] if 0 <= i < len(fila) else ""
                          for i in _idxs] for fila in filas_full]
            texto = (
                f"Estos son los datos de los {n} cliente"
                f"{'s' if n != 1 else ''} nuevos. "
                "¿Los quieres también en gráfico o comparados con el periodo anterior?"
            )
        mostrar = "tabla"
    elif objetivo == "ambos":
        _tipo_ambos = ("lineas" if _detectar_tipo_grafico(pregunta) == "lineas"
                       else "barras_h" if _detectar_tipo_grafico(pregunta) == "barras"
                       else "")
        _serie = _preparar_serie_grafico(
            columnas_vis, filas_vis, _tipo_ambos, pendiente.get("categoria"))
        if _serie is None:
            texto = ("Puedo mostrarte la tabla, pero estas filas no tienen "
                     "una serie numérica para dibujar el gráfico. "
                     "¿Quieres la tabla sola?")
            objetivo = "tabla"
            mostrar = "tabla"
        else:
            _cols_serie, _filas_serie, grafico_tipo, _g_etiqueta, _g_valor, _aviso = _serie
            _grafico_listo = True
            mostrar = "tabla_grafico"
            texto = (f"Aquí tienes el gráfico y la tabla de {sujeto}. {_aviso}"
                     "¿Los quieres comparados con el mes anterior?")
    elif objetivo == "grafico":
        _serie = _preparar_serie_grafico(
            columnas_vis, filas_vis, grafico_tipo, pendiente.get("categoria"))
        if _serie is None:
            texto = ("Esta lista no tiene montos ni cantidades para graficar. "
                     "Dime qué columna quieres comparar o pide el total por "
                     "cliente. ¿Lo dejamos en tabla?")
            mostrar = "texto"
            grafico_tipo = "ninguno"
        else:
            cols_out, filas_out, grafico_tipo, _g_etiqueta, _g_valor, _aviso = _serie
            _grafico_listo = True
            texto = (f"Aquí tienes el gráfico de {sujeto}. {_aviso}"
                     "¿Lo quieres en tabla o comparado con el mes anterior?")
            mostrar = "grafico"
    elif objetivo == "comparacion":
        texto = (f"Aquí tienes la comparación de {sujeto}. "
                 "¿Lo quieres en tabla o en gráfico?")
        mostrar = "tabla_grafico"
    else:
        texto = (f"Aquí tienes la tabla de {sujeto} "
                 f"({n} fila{'s' if n != 1 else ''}). "
                 "¿Lo quieres en gráfico o comparado con el mes anterior?")
        mostrar = "tabla"

    respuesta = {
        "success": True,
        "tipo_respuesta": "consulta",
        "respuesta": texto,
        "mostrar": mostrar,
        "mostrar_tabla": objetivo in ("tabla", "datos", "ambos", "comparacion"),
        "orden_mostrar": _orden_ambos if objetivo == "ambos" else None,
        "grafico_columnas": _cols_serie or [],
        "grafico_filas": _filas_serie or [],
        "ofrecer_reporte": False,
        "sugerencia": None,
        "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": cols_out,
        "filas": filas_out,
        "total_filas": n,
        "totales": pendiente.get("totales") or {},
        "tiene_grafico": _grafico_listo,
        "grafico_tipo": grafico_tipo,
        "grafico_etiqueta": _g_etiqueta,
        "grafico_valor": _g_valor,
        "grafico_solicitado": objetivo in ("grafico", "comparacion", "ambos"),
        "opciones": None,
        "log_id": pendiente.get("log_id"),
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False,
        "columnas_opcionales": [],
        "preguntas_relacionadas": [],
    }
    if str(pendiente.get("categoria") or "") in _CATEGORIAS_MARCA:
        respuesta["titulo"] = pendiente.get("sujeto") or "Marcas de productos"
    # Conserva el pendiente original (con las columnas ocultas y el periodo).
    _pend_para_guardar = dict(respuesta)
    _pend_para_guardar["columnas"] = columnas_full
    _pend_para_guardar["filas"] = filas_full
    _pend_para_guardar["columnas_completas"] = columnas_full
    _pend_para_guardar["filas_completas"] = filas_full
    _pend_para_guardar["sql"] = pendiente.get("sql") or ""
    _pend_para_guardar["periodo"] = pendiente.get("periodo") or ""
    _pend_para_guardar["periodo_etiqueta"] = pendiente.get("periodo_etiqueta") or ""
    _pend_para_guardar["fecha_inicio"] = pendiente.get("fecha_inicio") or ""
    _pend_para_guardar["fecha_fin"] = pendiente.get("fecha_fin") or ""
    _pend_para_guardar["filtros"] = pendiente.get("filtros") or {}
    _pend_para_guardar["idclientes"] = pendiente.get("idclientes") or []
    if (objetivo == "datos"
            and str(pendiente.get("categoria") or "") == "clientes"):
        # Tras «los datos de las dos empresas», el siguiente seguimiento debe
        # seguir sobre esas dos filas, no volver al ranking completo.
        _pend_para_guardar["columnas"] = cols_out
        _pend_para_guardar["filas"] = filas_out
        _pend_para_guardar["columnas_completas"] = cols_out
        _pend_para_guardar["filas_completas"] = filas_out
        _pend_para_guardar["idclientes"] = []
    _pend_actualizado = _armar_pendiente_resultado(
        _pend_para_guardar, pendiente.get("ofrecido") or ["tabla"],
        sujeto=sujeto, categoria=pendiente.get("categoria") or "",
    )
    if _grafico_listo or (objetivo == "datos"
                          and str(pendiente.get("categoria") or "") == "clientes"):
        _ta_mostrar = {k: v for k, v in (tema_activo or {}).items()
                       if k != "reporte_conv"}
        _ta_mostrar.update({
            "grafico_activo": True,
            "grafico_tipo": grafico_tipo,
            "orden_mostrar": _orden_ambos if mostrar == "tabla_grafico" else None,
        })
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": texto[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_mostrar,
            pregunta_pendiente=(_json_global.dumps(_pend_actualizado, ensure_ascii=False)
                                if _pend_actualizado else None),
        )
    return respuesta


# Un mensaje que empieza una tarea nueva debe descartar la pregunta pendiente.
# Las respuestas cortas (número, periodo, opción del menú, sí/no, «en tabla»)
# pertenecen a lo que el asistente acaba de preguntar y NO reinician nada.
_REINICIO_CONVERSACION_RE = _re.compile(
    r"\b(?:nueva|nuevo)\s+(?:consulta|pregunta|tarea)\b"
    r"|\b(?:empecemos|empezamos|comencemos)\s+(?:de\s+nuevo|otra\s+vez)\b"
    r"|\botra\s+cosa\b"
    r"|\b(?:olvida|ignora)\s+(?:eso|lo\s+anterior|lo\s+que\s+dije)\b",
    _re.IGNORECASE,
)
_ACCION_PEDIDO_NUEVO = (
    "quiero", "hazme", "hacer", "genera", "generar", "crea", "crear",
    "necesito", "dame", "muestrame", "muestra", "ver", "cuanto", "cual",
    "cuales", "quien", "quienes", "listado", "lista", "detalle", "compara",
    "comparar", "resumen", "total",
)
# «y esos cuánto compraron en octubre» sigue siendo un seguimiento, aunque
# traiga un periodo nuevo: conserva a los clientes del último resultado.
_SEGUIMIENTO_ESOS_CON_Y_RE = _re.compile(
    r"^\s*(?:y\s+|ahora\s+)?(?:esos?|estos?|los\s+nuevos?|las\s+nuevas?)\b.*$",
    _re.IGNORECASE,
)


def _es_respuesta_corta_pendiente(texto: str) -> bool:
    """Reconoce respuestas que encajan con una pregunta del asistente."""
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ").lstrip("¿¡ ")
    if not t:
        return True
    if t in _AFIRMATIVAS_RESULTADO or t in _AFIRMATIVAS_VISTAPREVIA:
        return True
    if t in ("no", "nop", "nope", "no gracias"):
        return True
    if _numero_opcion(texto, 7) is not None or _periodo_desde_opcion(texto):
        return True
    if any(p.match(texto) for p in (
            _VER_RESULTADO_TABLA_RE, _VER_RESULTADO_GRAFICO_RE,
            _VER_RESULTADO_COMP_RE, _SEGUIMIENTO_TABLA_RE,
            _SEGUIMIENTO_ESOS_RE, _SEGUIMIENTO_ESOS_CON_Y_RE,
            _SEGUIMIENTO_DATOS_RE)):
        return True
    if _pide_agregar_grafico(texto):
        return True
    if _detectar_tipo_grafico(texto):
        return True
    # «3», «de clientes», «los nuevos», «en barras», etc.
    if len(t.split()) <= 5 and _detectar_tema_vago(texto):
        return True
    _tema = any(p in t for palabras in _GRAFICO_PALABRAS.values()
                for p in palabras)
    # Un periodo suelto («este mes», «octubre») responde al menú; un periodo
    # acompañado de un tema («ventas de octubre») es una pregunta nueva.
    if _periodo_en_respuesta_vago(texto) and not _tema:
        return True
    return False


def _es_pedido_nuevo_para_pendiente(texto: str) -> bool:
    """True si el mensaje inicia una tarea nueva y debe limpiar lo pendiente.

    No confundir con una respuesta al menú: solo se cuenta como pedido nuevo
    una frase de inicio explícita, un pedido de gráfico/reporte sin tema previo
    o una pregunta completa con tema y acción («ventas de octubre»,
    «cuántos clientes tengo»).
    """
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s]+|[¿?¡!.\s]+$", "", t)
    if not t:
        return False
    if _REINICIO_CONVERSACION_RE.search(t):
        return True
    # Lazy import para evitar importación circular con services.py
    from .. import services as _svc
    _es_solo_intencion_grafico = _svc._es_solo_intencion_grafico
    if _es_solo_intencion_grafico(texto):
        return True
    if any(k in t for k in ("gener", "haz", "hacer", "crea", "quiero",
                            "necesit", "dame")) and any(
            k in t for k in _REPORTE_KEYWORDS):
        return True
    if _es_respuesta_corta_pendiente(texto):
        return False
    if len(t.split()) < 3:
        return False
    if not any(p in t for palabras in _GRAFICO_PALABRAS.values()
               for p in palabras):
        return False
    return bool(_detectar_periodo_simple(texto)
                or any(k in t for k in _ACCION_PEDIDO_NUEVO))


_CATEGORIAS_MARCA = (
    "marcas", "productos_marca", "stock_marca", "ventas_marca", "top_marca",
)


def _json_seguro(valor):
    """Deja el valor listo para guardarse en el JSON del contexto."""
    if isinstance(valor, dict):
        return {str(k): _json_seguro(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_json_seguro(v) for v in valor]
    if valor is None or isinstance(valor, (str, int, float, bool)):
        return valor
    convertido = serialize_cell_value(valor)
    if isinstance(convertido, (str, int, float, bool)) or convertido is None:
        return convertido
    return str(convertido)


def _inferir_categoria_tema(pregunta: str, columnas=None) -> str:
    """Categoría aproximada para temas que no la trajeron en la respuesta."""
    t = _qt(pregunta or "").lower()
    cols = " ".join(str(c) for c in (columnas or [])).lower()
    texto = f"{t} {cols}"
    # Compras y ventas antes que productos/clientes: sus columnas contienen
    # «num_productos» o «cliente» y no deben cambiar el tema.
    if any(k in texto for k in ("compra", "proveedor", "idcompra")):
        return "compras"
    if (_re.search(r"\bventas?\b", t) or any(k in texto for k in (
            "factura", "boleta", "comprobante", "vendimos", "idfactura"))):
        return "ventas"
    if any(k in texto for k in ("producto", "articulo", "stock", "inventario",
                                "marca")):
        return "productos"
    if any(k in texto for k in ("cliente", "idcliente", "ruc", "dni")):
        return "clientes_nuevos" if "nuevo" in t else "clientes"
    if any(k in texto for k in ("cobranza", "credito", "pago")):
        return "cobranzas"
    return ""


def _tipo_resultado_reciente(pregunta: str, respuesta: dict, categoria: str,
                             historial: list) -> str:
    """Clasifica el resultado para saber qué documento se puede armar."""
    t = _qt(pregunta or "").lower()
    tipo_respuesta = str(respuesta.get("tipo_respuesta") or "")
    totales = respuesta.get("totales") or {}
    texto = " ".join([t, " ".join(str(c) for c in (
        respuesta.get("columnas") or [])).lower(), str(categoria or "").lower()])
    if tipo_respuesta == "comparacion_libre" or respuesta.get("comparacion_solicitada"):
        return "comparacion"
    if any(k in t for k in ("stock", "inventario", "alerta", "sin stock")):
        return "stock"
    if ("resumen" in t or "Venta neta (sin IGV)" in totales
            or str(respuesta.get("explicacion") or "").startswith("Resumen")):
        return "resumen"
    if any(k in t for k in ("cobranz",)):
        return "cobranzas"
    if any(k in t for k in ("credito", "crédito", "nota de credito",
                            "nota de crédito")):
        return "creditos"
    if _re.search(r"\b[uú]ltim[oa]s?\s+\d+|\b[uú]ltim[oa]s?\s+ventas?", t):
        return "listado"
    if any(k in texto for k in ("top ", "ranking", "mas vendid", "más vendid",
                                "mejores", "que mas compran", "que más compran")):
        return "ranking"
    if categoria == "ventas" or _re.search(r"\bventas?\b", t) or any(
            k in texto for k in ("factura", "boleta", "comprobante", "vendimos")):
        return "ventas"
    if categoria == "compras" or any(k in texto for k in ("compra", "proveedor")):
        return "compras"
    if categoria in ("clientes", "clientes_nuevos") or any(
            k in texto for k in ("cliente", "ruc", "dni")):
        return "clientes"
    if categoria in ("productos", "inventario") or any(
            k in texto for k in ("producto", "articulo", "marca")):
        return "productos"
    # Una lista de nombres hereda el tema del resultado anterior.
    if respuesta.get("tabla_opciones") and historial:
        previo = str(historial[-1].get("tipo_resultado") or "")
        if previo:
            return previo
    return "listado"


# ── Historial de los 2 últimos periodos de VENTAS GLOBALES ───────────────────
# Un «compara» suelto debe usar SOLO esos dos periodos. Cada respuesta de ventas
# globales («ventas de X», «y X») reemplaza el historial; las consultas de marca,
# productos, resúmenes y comparaciones NO lo tocan, para que un periodo viejo no
# vuelva a aparecer como etiqueta de una comparación posterior.
_CLAVE_HISTORIAL_VENTAS = "historial_periodos_ventas"
_RE_VENTAS_GLOBALES = _re.compile(
    r"\b(?:ventas?|vendimos|vendi[oó]|vendio|vendieron|facturamos|"
    r"como\s+nos\s+fue)\b",
    _re.IGNORECASE,
)


def registrar_historial_periodos_ventas(tema: dict, respuesta: dict,
                                        pregunta: str) -> None:
    """Guarda el periodo de una respuesta de ventas globales (máximo 2).

    La etiqueta y las fechas se guardan juntas, de la misma respuesta: así el
    comparador posterior no puede mezclar la etiqueta de un periodo viejo con el
    monto de otro. Las respuestas que no son ventas globales se ignoran.
    """
    try:
        cat = (str(respuesta.get("categoria") or "").strip()
               or str(tema.get("categoria") or "").strip()).lower()
        tipo = str(respuesta.get("tipo_respuesta") or "")
        if cat not in ("ventas", "financiero") or tipo in (
                "comparacion", "comparacion_libre"):
            return
        if (tema.get("es_marca") or cat in (
                "ventas_marca", "stock_marca", "productos_marca", "top_marca")):
            return
        texto = f"{pregunta or ''} {respuesta.get('respuesta') or ''}"
        if not _RE_VENTAS_GLOBALES.search(texto):
            return
        ini = str(tema.get("fecha_inicio") or "")[:10]
        fin = str(tema.get("fecha_fin") or "")[:10]
        if not (ini and fin):
            return
        entrada = {
            "inicio": ini,
            "fin": fin,
            "etiqueta": str(tema.get("periodo_etiqueta")
                            or tema.get("periodo") or "").strip(),
        }
        historial = [
            h for h in (tema.get(_CLAVE_HISTORIAL_VENTAS) or [])
            if isinstance(h, dict) and h.get("inicio") and h.get("fin")
        ]
        if historial and (historial[-1].get("inicio"), historial[-1].get("fin")) == (
                entrada["inicio"], entrada["fin"]):
            historial[-1] = entrada
        else:
            historial.append(entrada)
        tema[_CLAVE_HISTORIAL_VENTAS] = historial[-2:]
    except Exception:
        return


def registrar_tema_reciente(user, pregunta: str, respuesta: dict) -> None:
    """Guarda el resultado completo (datos, tarjetas, gráfico y periodo).

    Además de los últimos 5 temas conversacionales, marca cuáles tienen datos
    reales para que cualquier tema pueda convertirlos en documento.
    """
    try:
        if not isinstance(respuesta, dict) or respuesta.get("success") is False:
            return
        if not respuesta.get("filas") and not respuesta.get("respuesta"):
            return
        contexto = get_contexto_activo(user.id) or {}
        tema = dict(contexto.get("tema_activo") or {})
        historial = [h for h in (tema.get("temas_recientes") or [])
                     if isinstance(h, dict) and h.get("pregunta") != pregunta]

        def _limpiar(filas, limite=200):
            return [[serialize_cell_value(v) for v in f]
                    for f in (filas or [])[:limite]]

        categoria = (str(respuesta.get("categoria") or "").strip()
                     or _inferir_categoria_tema(
                         pregunta, respuesta.get("columnas")))
        sujeto = (str(respuesta.get("titulo") or "").strip()
                  or str(respuesta.get("explicacion") or "").strip()
                  or str(pregunta)[:80])
        tipo_resultado = _tipo_resultado_reciente(
            pregunta, respuesta, categoria, historial)
        if (not categoria and respuesta.get("tabla_opciones") and historial
                and tipo_resultado == historial[-1].get("tipo_resultado")):
            categoria = str(historial[-1].get("categoria") or "")
        tabla_opciones = respuesta.get("tabla_opciones") or {}
        columnas_reporte = list(respuesta.get("columnas") or [])
        filas_reporte = respuesta.get("filas") or []
        if not filas_reporte and isinstance(tabla_opciones, dict):
            columnas_reporte = (columnas_reporte
                                or list(tabla_opciones.get("columnas") or []))
            filas_reporte = tabla_opciones.get("filas") or []
        grafico = (respuesta.get("grafico")
                   or respuesta.get("grafico_datos")
                   or respuesta.get("datos_grafico") or {})
        if not isinstance(grafico, dict):
            grafico = {}
        tarjetas = respuesta.get("tarjetas") or []
        totales = respuesta.get("totales") or {}
        con_datos = bool(filas_reporte or respuesta.get("lista") or totales
                         or tarjetas or tipo_resultado == "comparacion")
        _ini = str(respuesta.get("fecha_inicio")
                   or respuesta.get("inicio_a") or "")
        _fin = str(respuesta.get("fecha_fin")
                   or respuesta.get("fin_a") or "")
        _periodo = str(respuesta.get("periodo")
                       or respuesta.get("periodo_etiqueta") or "")
        if not _periodo and respuesta.get("label_a"):
            _periodo = (f"{respuesta.get('label_a')} vs "
                        f"{respuesta.get('label_b') or ''}").strip()
        historial.append({
            "pregunta": str(pregunta)[:200],
            "sujeto": sujeto[:80],
            "categoria": categoria,
            "tipo_resultado": tipo_resultado,
            "tipo_respuesta": str(respuesta.get("tipo_respuesta") or ""),
            "titulo": str(respuesta.get("titulo") or "")[:160],
            "columnas": [str(c) for c in (respuesta.get("columnas") or [])],
            "filas": _limpiar(respuesta.get("filas"), 30),
            "columnas_completas": [str(c) for c in (
                respuesta.get("columnas_completas")
                or respuesta.get("columnas") or [])],
            "filas_completas": _limpiar(
                respuesta.get("filas_completas") or respuesta.get("filas"), 60),
            "idclientes": [serialize_cell_value(v) for v in (
                respuesta.get("idclientes") or [])],
            "fecha_inicio": _ini,
            "fecha_fin": _fin,
            "periodo_etiqueta": str(respuesta.get("periodo_etiqueta") or ""),
            "periodo": _periodo,
            "sql": str(respuesta.get("sql") or "")[:2000],
            "log_id": respuesta.get("log_id"),
            "con_datos": con_datos,
            "columnas_reporte": [str(c) for c in columnas_reporte],
            "filas_reporte": _limpiar(filas_reporte),
            "totales": _json_seguro(totales),
            "tarjetas": _json_seguro(tarjetas),
            "grafico": _json_seguro(grafico),
            "tabla_opciones": _json_seguro(tabla_opciones),
            "lista": _json_seguro(respuesta.get("lista") or []),
            "conclusion": str(respuesta.get("conclusion") or "")[:500],
        })
        tema["temas_recientes"] = historial[-5:]
        registrar_historial_periodos_ventas(tema, respuesta, pregunta)
        upsert_contexto(user.id, None, tema,
                        contexto.get("pregunta_pendiente"))
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning(
            "no se pudo registrar el tema reciente: %s", exc)


def resultados_recientes(historial: list, limite: int = 3) -> list:
    """Últimos resultados CON datos, del más reciente al más antiguo."""
    vistos = [t for t in reversed(list(historial or []))
              if isinstance(t, dict) and t.get("con_datos")]
    return vistos[:limite]


def _tema_reciente(historial: list, categorias, palabras=()) -> dict | None:
    """Busca de más reciente a más antiguo entre los últimos 5 temas.

    Primero exige la categoría; si ningún tema la trae (los handlers Python
    antiguos no la guardaban), busca solo por las palabras de la pregunta o
    del asunto. Así «esos comprobantes» encuentra el resultado anterior.
    """
    temas = [t for t in reversed(list(historial or [])) if isinstance(t, dict)]
    for tema in temas:
        if categorias and tema.get("categoria") not in categorias:
            continue
        texto = f"{tema.get('pregunta') or ''} {tema.get('sujeto') or ''}".lower()
        if palabras and not any(p in texto for p in palabras):
            continue
        return tema
    if palabras:
        for tema in temas:
            texto = f"{tema.get('pregunta') or ''} {tema.get('sujeto') or ''}".lower()
            if any(p in texto for p in palabras):
                return tema
    return None


def _registrar_tema_reciente(user: User, pregunta: str, respuesta: dict) -> None:
    """Guarda los últimos 5 temas para seguimientos como «esos comprobantes»."""
    registrar_tema_reciente(user, pregunta, respuesta)
