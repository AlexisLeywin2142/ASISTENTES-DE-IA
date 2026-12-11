"""Pre-checks Python que corren antes de Gemini (cancelar, deshacer, ambiguos y F9–F14).

Se movió tal cual desde ``flujo_principal.py``; el orden de decisión no cambia.
"""
from __future__ import annotations

import logging
import re as _re

from ..audit_logger import actualizar_conversacion, upsert_contexto
from .comparaciones import (
    _responder_comparar_con, _responder_solo_dias_comparados,
    _responder_tabla_comparacion,
)
from .documentos import _responder_solo_tipo_doc
from .grafico import (
    _CAMBIO_GRAFICO_RE, _PIDE_GRAFICO_RE, _TEMPORAL_KEYS,
    _responder_cambio_grafico,
)
from .intent import _CANCELAR, _responder_categoria_suelta, _responder_mostrar_esos
from .periodos import _qt

logger = logging.getLogger(__name__)


def procesar_cancelar(context, pregunta, contexto_activo, conv):
    """Cancela el reporte en curso («cancela», «olvídalo»). Devuelve dict o None."""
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
    return None


def procesar_prechecks(context, pregunta, contexto_activo, conv, max_rows,
                       start_time, pedido_nuevo_detectado):
    """Deshacer, mensajes ambiguos y atajos F9–F14 antes de Gemini.

    Devuelve ``(respuesta, entender_directo, pregunta_override)``:
    - ``respuesta``: dict para devolver al usuario o ``None``.
    - ``entender_directo``: tipo que debe usar ENTENDER sin llamar a Gemini.
    - ``pregunta_override``: pregunta reescrita para ENTENDER (F14).
    """
    _norm_pre = pregunta.strip().lower().rstrip(".")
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
        }, _entender_directo, None

    # ── Python-first: cambio de gráfico (F9+F10) ─────────────────────────────
    _pf_pregunta_override = None   # usado más abajo en _pregunta_entender
    _pregunta_norm_pf = _qt(pregunta.strip().lower())
    _tiene_temporal = any(k in _pregunta_norm_pf for k in _TEMPORAL_KEYS)
    _m_grafico_a = _CAMBIO_GRAFICO_RE.search(pregunta)
    _m_grafico_b = (None if pedido_nuevo_detectado
                    else _PIDE_GRAFICO_RE.match(pregunta))

    # ── F9+F10: cambio de gráfico (reporte activo / comparación / SQL anterior) ─
    _r_cg = _responder_cambio_grafico(
        context, pregunta, start_time, conv, contexto_activo,
        max_rows, _m_grafico_a, _m_grafico_b, _tiene_temporal)
    if _r_cg is not None:
        return _r_cg, _entender_directo, None

    # ── F11: "solo facturas" / "solo boletas" ────────────────────────────────
    _r_sd = _responder_solo_tipo_doc(context, pregunta, conv, max_rows, start_time)
    if _r_sd is not None:
        return _r_sd, _entender_directo, None

    # ── F12: categoría suelta con conv activa ────────────────────────────────
    _r_cat = _responder_categoria_suelta(context, pregunta, conv, contexto_activo)
    if _r_cat is not None:
        return _r_cat, _entender_directo, None

    # ── F13: "en tabla" después de comparación libre activa ──────────────────
    _r_et = _responder_tabla_comparacion(context, pregunta, contexto_activo, start_time)
    if _r_et is not None:
        return _r_et, _entender_directo, None

    # ── F13b: "solo los días comparados" (Opción A del gráfico mes en curso) ─
    _r_sd = _responder_solo_dias_comparados(context, pregunta, contexto_activo, start_time)
    if _r_sd is not None:
        return _r_sd, _entender_directo, None

    # ── Python-first: "muéstrame esos" / "esos" (F14) ───────────────────────
    _r_me, _override_me = _responder_mostrar_esos(
        context, pregunta, conv, contexto_activo, max_rows, start_time)
    if _r_me is not None:
        return _r_me, _entender_directo, None
    if _override_me is not None:
        _pf_pregunta_override = _override_me

    # ── Python-first: "compáralo con X" / "vs X" usando contexto activo ─────
    _r_comparar_con = _responder_comparar_con(context, pregunta, contexto_activo, start_time)
    if _r_comparar_con is not None:
        return _r_comparar_con, _entender_directo, None

    return None, _entender_directo, _pf_pregunta_override
