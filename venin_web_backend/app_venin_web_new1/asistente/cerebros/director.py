"""Director del flujo principal: encadena las etapas del asistente.

Recibe el contexto ya preparado por ``flujo_principal`` y recorre, en el mismo
orden de siempre, los cerebros de cada tema (router). Al final delega en
``gemini_flujo`` para ENTENDER + Gemini + dispatch.
"""
from __future__ import annotations

import json as _json_global
import logging
import re as _re
import time
from datetime import datetime

from django.db import connection

from ..audit_logger import (
    actualizar_conversacion, get_contexto_activo, get_conversacion_activa,
    get_log_by_id, get_plantilla_by_id, guardar_o_actualizar_plantilla,
    log_query, upsert_contexto,
)
from ..comun.calculos import calcular_totales_y_kpis
from ..comun.diseno import construir_vista_previa, diseno_por_defecto
from ..comun.estado import (
    _PENDIENTE_INTENCION_GRAFICO_HANDLER, _PENDIENTE_RESULTADO_HANDLER,
    _es_pedido_nuevo_para_pendiente, _responder_pendiente_resultado,
)
from ..comun.formatos import formatear_encabezado
from ..comun.utilidades import _enriquecer_filas, _revalidar_y_ejecutar
from ..config_loader import load_assistant_config
from ..tipos.financiero import ReporteFinanciero
from .clientes import _es_clientes_nuevos, _respuesta_lista_nombres
from .comparaciones import (
    _es_diseno_comparacion, _filas_comparacion_desde_diseno,
    _respuesta_comparar_sobre_resultado,
)
from .formato import _limpiar_titulo_plantilla
from .gemini_flujo import procesar_entender_y_dispatch
from .helpers import _OPCIONALES_TABLA
from .intent import (
    _AFIRMATIVAS_RESPONDIDO, _AFIRMATIVAS_VISTAPREVIA, _NUEVO_DISENO,
    _REPORTE_CATEGORIAS_SING, _REPORTE_KEYWORDS, _REPORTE_SINONIMOS_SUELTOS,
    _RE_CATEGORIA_SUELTA, _RE_REPORTE_CATEGORIA, _USAR_PLANTILLA,
    _detectar_mostrar_ambos,
)
from .local import _es_pedido_nombres, _es_seguimiento_reporte_datos
from .periodos import _es_anio, _qt, _respuesta_mes_futuro, _detectar_periodo_simple
from .reportes import (
    _diseno_desde_conversacion, _generar_archivos_reporte,
    _intencion_descarga, _modelo_reporte_desde_texto,
)
from .resumen import _respuesta_resumen_anual, es_resumen as _es_resumen
from .router import procesar_router
from .vagos import _resp_vaga

logger = logging.getLogger(__name__)

# Detecta en texto plano peticiones de escritura sobre registros de la base.
# Tiene prioridad sobre cualquier estado pendiente (menús, confirmaciones).
_RE_ACCION_BLOQUEADA_TEXTO = _re.compile(
    r"\b(?:borra[r]?|elimin[ae][r]?|suprim[ei][r]?|modific[ae][r]?|"
    r"actualiz[ae][r]?)\b.{0,40}"
    r"\b(?:clientes?|productos?|facturas?|boletas?|ventas?|compras?|"
    r"proveedores?|registros?|datos?|tablas?|pedidos?|stock|inventario|"
    r"usuarios?|empleados?|vendedores?)\b",
    _re.IGNORECASE | _re.DOTALL,
)


def dirigir_flujo_principal(
    *,
    context,
    user,
    pregunta,
    pregunta_original,
    accion,
    start_time,
    columnas_config,
    guardar_plantilla,
    _grafico_vago_resuelto,
):
    """Recorre las etapas del flujo en el orden original."""
    from ..services import _TIPOS_REPORTE  # lazy: services importa este módulo

    # ── Acción: comparar_libre (dos períodos arbitrarios) ────────────────────
    _r_cmp_accion = procesar_router(
        "comparaciones_accion", context=context, pregunta=pregunta, accion=accion)
    if _r_cmp_accion is not None:
        return _r_cmp_accion

    # ── Etapa 4: consulta de plantillas guardadas ────────────────────────────
    _resp_lista_pt = procesar_router(
        "lista_plantillas", context=context, pregunta=pregunta)
    if _resp_lista_pt is not None:
        return _resp_lista_pt

    # ── Respuestas rápidas locales (sin llamar a Gemini) ────────────────────
    _respuesta_rapida = procesar_router(
        "respuestas_rapidas", context=context, user=user, pregunta=pregunta,
        start_time=start_time)
    if _respuesta_rapida is not None:
        return _respuesta_rapida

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

    _resp_cmp_pre = procesar_router(
        "comparaciones_precheck", context=context, pregunta=pregunta,
        start_time=start_time)
    if _resp_cmp_pre is not None:
        return _resp_cmp_pre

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
        _r_ventas_inicio = procesar_router(
            "ventas_inicio", context=context, pregunta=pregunta, accion=accion,
            max_rows=max_rows, start_time=start_time)
        if _r_ventas_inicio is not None:
            return _r_ventas_inicio

        _r_cmp_cont = procesar_router(
            "comparaciones_continuacion", context=context, pregunta=pregunta,
            accion=accion, contexto_activo=contexto_activo,
            start_time=start_time)
        if _r_cmp_cont is not None:
            return _r_cmp_cont

        # «solo los días comparados» explícito: recorta el eje antes de que la
        # comparación normal lo rehaga completo (la bandera mes_en_curso puede
        # haberse perdido al cambiar a «en línea»).
        _r_solo_dias = procesar_router(
            "comparaciones_solo_dias", context=context, pregunta=pregunta,
            contexto_activo=contexto_activo, start_time=start_time)
        if _r_solo_dias is not None:
            return _r_solo_dias

    # ── Bloqueo de seguridad: prioridad sobre cualquier estado pendiente ───────
    # Detecta peticiones de escritura antes de que el handler de pendientes
    # (doc_confirmar, doc_nombre…) las capture y las reinterprete como opciones.
    if _RE_ACCION_BLOQUEADA_TEXTO.search(pregunta):
        # Si había un pendiente de documento a medias, limpiarlo para que el
        # próximo turno empiece en estado limpio (evita respuesta vacía / corrida).
        _pp_blq = (contexto_activo or {}).get("pregunta_pendiente")
        if _pp_blq in ("doc_confirmar", "doc_nombre", "doc_elegir_tipo", "doc_datos"):
            _ta_blq = dict((contexto_activo or {}).get("tema_activo") or {})
            _DOC_CLAVES_BLQ = (
                "doc_tipo", "doc_formato", "doc_inicio", "doc_fin",
                "doc_etiqueta", "doc_nombre", "doc_grafico", "doc_conf",
                "doc_menu", "pdf_tipo", "pdf_datos", "pdf_edit",
                "reporte_conv", "modelo_reporte", "guardar_plantilla_pendiente",
            )
            _ta_limpio_blq = {k: v for k, v in _ta_blq.items()
                              if k not in _DOC_CLAVES_BLQ}
            upsert_contexto(context["user_id"], None, _ta_limpio_blq, None)
            contexto_activo = dict(contexto_activo or {})
            contexto_activo["pregunta_pendiente"] = None
            contexto_activo["tema_activo"] = _ta_limpio_blq
        _r_blq = _resp_vaga(
            "Solo puedo consultar información, no modificarla ni eliminarla.")
        _r_blq["titulo"] = "Consulta no permitida"
        _r_blq["solo_lectura"] = True
        _r_blq["pregunta"] = "¿Qué datos quieres consultar?"
        return _r_blq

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
    _resp_documentos = procesar_router(
        "documentos", user=user, pregunta=pregunta, context=context,
        accion=accion, contexto_activo=contexto_activo, max_rows=max_rows,
        start_time=start_time)
    if _resp_documentos is not None:
        return _resp_documentos

    # ── Resumen / alertas: Python con datos reales, sin Gemini ni periodo ────
    _resp_ra = procesar_router(
        "resumen_alertas", context=context, user=user, pregunta=pregunta,
        accion=accion, contexto_activo=contexto_activo, max_rows=max_rows,
        start_time=start_time)
    if _resp_ra is not None:
        return _resp_ra

    # ── Capacidades, área elegida y ayuda general (sin tabla ni datos) ───────
    _resp_ayuda = procesar_router(
        "capacidades_ayuda", context=context, user=user, pregunta=pregunta,
        accion=accion, contexto_activo=contexto_activo, start_time=start_time)
    if _resp_ayuda is not None:
        return _resp_ayuda

    # ── "de otro año" → preguntar año real disponible ─────────────────────────
    _resp_otro_anio = procesar_router(
        "comparaciones_otro_anio", context=context,
        pregunta=pregunta, accion=accion, contexto_activo=contexto_activo)
    if _resp_otro_anio is not None:
        return _resp_otro_anio

    # ── Seguimiento del ranking de productos (periodo o cantidad) ─────────────
    # «pero de noviembre», «quiero los 5», «todos» sobre un ranking de productos
    # ya mostrado conservan el tema; no abren ventas, cobranzas ni inventario.
    _resp_rank_seg = procesar_router(
        "ranking_productos_seguimiento", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, start_time=start_time,
        max_rows=max_rows)
    if _resp_rank_seg is not None:
        return _resp_rank_seg

    # «quiero los 5», «todos», «del mes pasado» sobre un ranking de clientes
    _resp_rank_cl_seg = procesar_router(
        "ranking_clientes_seguimiento", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, start_time=start_time,
        max_rows=max_rows)
    if _resp_rank_cl_seg is not None:
        return _resp_rank_cl_seg

    # «quiero las 3», «todas», «del mes pasado» sobre un ranking de marcas
    _resp_rank_m_seg = procesar_router(
        "ranking_marcas_seguimiento", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, start_time=start_time,
        max_rows=max_rows)
    if _resp_rank_m_seg is not None:
        return _resp_rank_m_seg

    # ── Seguimiento corto de periodo (ej. "y del año pasado", "en 2025") ─────
    _resp_seg = procesar_router(
        "seguimiento_periodo", context=context, pregunta=pregunta,
        accion=accion, contexto_activo=contexto_activo)
    if _resp_seg is not None:
        return _resp_seg

    # ── Marcas reales (articulos.marca): handler Python, sin Gemini ────────────
    # Va ANTES de la lista genérica de nombres de productos: «nombre de las
    # marcas de producto» debe devolver marcas, no el catálogo de artículos.
    _resp_marcas = procesar_router(
        "marcas", context=context, pregunta=pregunta, accion=accion,
        max_rows=max_rows, start_time=start_time)
    if _resp_marcas is not None:
        return _resp_marcas

    _resp_d = procesar_router(
        "seguimiento_d", context=context, pregunta=pregunta, accion=accion,
        contexto_activo=contexto_activo, start_time=start_time,
        max_rows=max_rows)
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
    _resp_cmp_si = procesar_router(
        "comparaciones_si", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, start_time=start_time)
    if _resp_cmp_si is not None:
        return _resp_cmp_si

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

    # ── Clientes: pendientes de clientes nuevos, lista detallada, conteo y
    #    clientes nuevos (cerebro clientes) ─────────────────────────────────
    _r_clientes = procesar_router(
        "clientes", context=context, pregunta=pregunta, accion=accion,
        max_rows=max_rows, start_time=start_time, pendiente_raw=_pend_raw_pend,
        pend_intencion=_pend_intencion,
        grafico_vago_resuelto=_grafico_vago_resuelto, ta_int=_ta_int)
    if _r_clientes is not None:
        return _r_clientes

    # ── Cambio de tipo del gráfico ya mostrado (sin volver al menú de temas) ───
    _resp_cg = procesar_router(
        "grafico_cambio", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, accion=accion, max_rows=max_rows,
        start_time=start_time, pend_intencion=_pend_intencion)
    if _resp_cg is not None:
        return _resp_cg

    # ── Flujo completo de la intención de gráfico ──────────────────────────────
    # Va antes de las ramas de clientes/periodo sueltos: mientras el menú del
    # gráfico está abierto, cualquier respuesta pertenece a ese menú.
    _estado_ig = {"pregunta": pregunta, "pend_vago": _pend_vago,
                  "pend_intencion": _pend_intencion}
    _resp_ig = procesar_router(
        "grafico_intencion", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, start_time=start_time,
        pend_intencion=_pend_intencion, pend_vago=_pend_vago,
        ta_int=_ta_int, state=_estado_ig)
    pregunta = _estado_ig["pregunta"]
    _pend_vago = _estado_ig["pend_vago"]
    _pend_intencion = _estado_ig.get("pend_intencion", _pend_intencion)
    if _resp_ig is not None:
        return _resp_ig

    # ── Intención suelta de gráfico: se memoriza antes de preguntar el tema ────
    _resp_ig_suelta = procesar_router(
        "grafico_suelta", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, ta_int=_ta_int,
        es_pedido_nuevo=_pedido_nuevo_detectado,
        pend_intencion=_pend_intencion)
    if _resp_ig_suelta is not None:
        return _resp_ig_suelta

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

    _estado_vago = {"pregunta": pregunta, "pend_vago": _pend_vago,
                    "vago_resuelto": False, "grafico_vago_resuelto": ""}

    def _guardar_turno_vago(texto_resp: str, pendiente: dict | None,
                            tema_resp: dict | None = None) -> None:
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": _estado_vago["pregunta"][:300],
                         "respuesta": (texto_resp or "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=tema_resp if tema_resp is not None else _ta_vago,
            pregunta_pendiente=(_json_vago.dumps(pendiente, ensure_ascii=False)
                                if pendiente else None),
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=_estado_vago["pregunta"],
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )

    # La intención de gráfico ya se resolvió arriba, en su propio flujo.

    _resp_vago_pend = procesar_router(
        "vagos_pendiente", context=context, pregunta=pregunta, accion=accion,
        max_rows=max_rows, start_time=start_time, pend_vago=_pend_vago,
        ta_vago=_ta_vago, es_reporte_vago=_es_reporte_vago,
        guardar_turno_vago=_guardar_turno_vago, state=_estado_vago)
    pregunta = _estado_vago["pregunta"]
    _pend_vago = _estado_vago["pend_vago"]
    _vago_resuelto = _estado_vago["vago_resuelto"]
    _grafico_vago_resuelto = _estado_vago["grafico_vago_resuelto"]
    if _resp_vago_pend is not None:
        return _resp_vago_pend

    # ── Año completo (hasta hoy), con tabla mensual y gráfico si se pidió ─────
    # Se coloca después del flujo vagos para que "gráfico → ventas → todo el año"
    # llegue aquí con la intención de gráfico ya resuelta.
    _ps_anio_check = _detectar_periodo_simple(pregunta)
    if (_es_anio(pregunta) and not accion
            and (not _es_reporte_vago or _es_resumen(pregunta))
            and not _es_clientes_nuevos(pregunta_original)
            and not (_ps_anio_check and _ps_anio_check[3] in ('mes', 'semana', 'dia'))):
        _con_grafico_anual = bool(
            _grafico_vago_resuelto
            or any(k in _qt(pregunta_original).lower() for k in (
                "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
        )
        return _respuesta_resumen_anual(
            context, pregunta, max_rows, start_time, _con_grafico_anual)

    # ── Ranking de clientes: por monto o por número de compras ──────────────
    _r_rank_clientes = procesar_router(
        "ranking_clientes", context=context, pregunta=pregunta,
        pregunta_original=pregunta_original, accion=accion,
        contexto_activo=contexto_activo, max_rows=max_rows,
        start_time=start_time, pend_vago=_pend_vago,
        vago_resuelto=_vago_resuelto, es_reporte_vago=_es_reporte_vago,
        ta_vago=_ta_vago, guardar_turno_vago=_guardar_turno_vago)
    if _r_rank_clientes is not None:
        return _r_rank_clientes

    # ── Python-first: top de productos (F2) y ventas por vendedor (F3) ────────
    _r_consultas_python = procesar_router(
        "consultas_python", context=context, pregunta=pregunta, accion=accion,
        pregunta_original=pregunta_original, es_reporte_vago=_es_reporte_vago,
        norm_vago=_norm_vago, ta_vago=_ta_vago,
        max_rows=max_rows, start_time=start_time)
    if _r_consultas_python is not None:
        return _r_consultas_python

    _resp_vago_tema = procesar_router(
        "vagos_tema", context=context, pregunta=pregunta, accion=accion,
        es_reporte_vago=_es_reporte_vago, pend_vago=_pend_vago,
        vago_resuelto=_vago_resuelto,
        guardar_turno_vago=_guardar_turno_vago)
    if _resp_vago_tema is not None:
        return _resp_vago_tema

    # ── Python-first: crédito pendiente (F4) ─────────────────────────────────
    _r_credito = procesar_router(
        "credito", context=context, pregunta=pregunta, accion=accion,
        max_rows=max_rows, start_time=start_time,
        es_reporte_vago=_es_reporte_vago, pend_vago=_pend_vago,
        ta_vago=_ta_vago)
    if _r_credito is not None:
        return _r_credito

    # ── Python-first: notas de crédito emitidas (F5) ─────────────────────────
    _r_nc = procesar_router(
        "nc", context=context, pregunta=pregunta, accion=accion,
        max_rows=max_rows, start_time=start_time,
        es_reporte_vago=_es_reporte_vago, pend_vago=_pend_vago,
        ta_vago=_ta_vago)
    if _r_nc is not None:
        return _r_nc

    # ── Python-first: cobranzas (F6) ─────────────────────────────────────────
    _r_cobranza = procesar_router(
        "cobranza", context=context, pregunta=pregunta, accion=accion,
        max_rows=max_rows, start_time=start_time,
        es_reporte_vago=_es_reporte_vago, pend_vago=_pend_vago,
        ta_vago=_ta_vago)
    if _r_cobranza is not None:
        return _r_cobranza

    # ── Python-first: periodos simples (sin llamar a Gemini) ────────────────
    _r_periodo_simple = procesar_router(
        "periodo_simple", context=context, pregunta=pregunta,
        pregunta_original=pregunta_original, contexto_activo=contexto_activo,
        accion=accion, max_rows=max_rows, start_time=start_time,
        grafico_vago_resuelto=_grafico_vago_resuelto)
    if _r_periodo_simple is not None:
        return _r_periodo_simple

    # ── Python-first: "últimas N ventas/compras/clientes" ────────────────────
    _r_ultimas = procesar_router(
        "ultimas", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, max_rows=max_rows,
        start_time=start_time)
    if _r_ultimas is not None:
        return _r_ultimas

    # ── Pre-checks Python (cancelar / plantilla) antes de llamar a Gemini ────
    _norm_pre = pregunta.strip().lower().rstrip(".")

    _r_cancelar = procesar_router(
        "prechecks_cancelar", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, conv=conv)
    if _r_cancelar is not None:
        return _r_cancelar

    # ── Parte 2: descarga y plantillas por texto (después de la vista previa) ──
    _resp_pt2 = procesar_router(
        "plantillas_descarga", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, conv=conv, max_rows=max_rows)
    if _resp_pt2 is not None:
        return _resp_pt2

    # ── Máquina de estados: creación conversacional de reporte (B1 a B5) ─────────
    _resp_rc = procesar_router(
        "reporte_conversado", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, conv=conv, max_rows=max_rows,
        start_time=start_time)
    if _resp_rc is not None:
        return _resp_rc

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

    # ── Pre-checks Python: deshacer, ambiguos y atajos F9–F14 ─────────────────
    _pre_resp, _entender_directo, _pf_pregunta_override = procesar_router(
        "prechecks_python", context=context, pregunta=pregunta,
        contexto_activo=contexto_activo, conv=conv, max_rows=max_rows,
        start_time=start_time, es_pedido_nuevo=_pedido_nuevo_detectado)
    if _pre_resp is not None:
        return _pre_resp


    # ── ENTENDER + Gemini + dispatch por tipo ────────────────────────────────
    return procesar_entender_y_dispatch(
        context=context, contexto_activo=contexto_activo, pregunta=pregunta,
        conv=conv, max_rows=max_rows, start_time=start_time,
        sucursales=sucursales,
        _nombre_usuario_display=_nombre_usuario_display,
        _turnos_previos=_turnos_previos,
        _entender_directo=_entender_directo,
        _pf_pregunta_override=_pf_pregunta_override,
        _grafico_vago_resuelto=_grafico_vago_resuelto,
        columnas_config=columnas_config, guardar_plantilla=guardar_plantilla,
    )
