"""ENTENDER + Gemini + dispatch por tipo (movido de flujo_principal).

Se movió tal cual el tramo final del flujo principal: construcción del contexto
enriquecido, llamada a Gemini (ENTENDER), fallback Python y dispatch por tipo.
El orden de decisión no cambia.
"""
from __future__ import annotations

import json as _json
import json as _json_global
import logging
import re as _re
import time
from datetime import datetime

from django.db import connection

from ..audit_logger import (
    actualizar_conversacion, crear_conversacion, get_log_by_id,
    get_ultima_conv_cancelada, get_ultimas_consultas,
    guardar_o_actualizar_plantilla, log_query, upsert_contexto,
)
from ..comun.calculos import calcular_totales_y_kpis
from ..comun.deteccion import _TIME_KEYS
from ..comun.diseno import (
    aplicar_operaciones, construir_vista_previa, diseno_por_defecto,
    parsear_operaciones_python,
)
from ..comun.estado import _armar_pendiente_resultado
from ..comun.formatos import formatear_celda, formatear_encabezado
from ..comun.utilidades import (
    _call_gemini_con_reintento, _enriquecer_filas, _fallback_tipo,
    _llamar_responder, _revalidar_y_ejecutar, _sanitizar_sql_stock,
)
from ..gemini_client import GeminiClientError
from ..schema_context import DISENO_PROMPT, build_system_prompt
from ..sql_guard import SQLValidationError, validate_and_sanitize_sql
from ..tipos.financiero import ReporteFinanciero
from .formato import (
    _fallback_texto_natural, _limpiar_texto_respuesta,
    _limpiar_titulo_plantilla, _resumen_claro_o_total,
)
from .helpers import _construir_tarjetas, serialize_cell_value
from .intent import _STOCK_BAJO_KEYS
from .local import _quitar_saludo
from .periodos import (
    _detectar_periodo_en_curso, _detectar_periodo_simple, _limitar_sql_a_hoy,
    _qt,
)
from .productos import _build_stock_bajo_sql, _texto_stock_bajo_natural
from .reportes import _generar_archivos_reporte
from .sugerencias import _generar_preguntas_relacionadas
from .vagos import _resp_vaga
from .ventas import _texto_ventas_por_vendedor

logger = logging.getLogger(__name__)


def procesar_entender_y_dispatch(
    *,
    context,
    contexto_activo,
    pregunta,
    conv,
    max_rows,
    start_time,
    sucursales,
    _nombre_usuario_display,
    _turnos_previos,
    _entender_directo,
    _pf_pregunta_override,
    _grafico_vago_resuelto,
    columnas_config,
    guardar_plantilla,
):
    """Construye contexto, llama a Gemini y despacha según el tipo entendido."""
    from ..services import _TIPOS_REPORTE  # lazy: services importa este módulo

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
