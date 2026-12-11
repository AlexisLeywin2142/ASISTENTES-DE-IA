"""Flujo principal del asistente, movido desde services.py."""

from __future__ import annotations

from .acciones import procesar_acciones_directas
from .director import dirigir_flujo_principal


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

    # ── Acciones directas (wizard_generar / estandar) ─────────────────────────
    _resp_accion = procesar_acciones_directas(
        context, accion, diseno_config, guardar_plantilla)
    if _resp_accion is not None:
        return _resp_accion

    # ── Director del flujo: etapas, router y ENTENDER/Gemini ──────────────────
    return dirigir_flujo_principal(
        context=context, user=user, pregunta=pregunta,
        pregunta_original=pregunta_original, accion=accion,
        start_time=start_time, columnas_config=columnas_config,
        guardar_plantilla=guardar_plantilla,
        _grafico_vago_resuelto=_grafico_vago_resuelto,
    )
