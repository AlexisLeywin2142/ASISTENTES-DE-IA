"""Acciones directas del wizard y del diseño estándar (sin NLU)."""
from __future__ import annotations

import logging

from ..audit_logger import (
    actualizar_conversacion, get_conversacion_activa, get_log_by_id,
    guardar_o_actualizar_plantilla,
)
from ..comun.calculos import calcular_totales_y_kpis
from ..comun.diseno import construir_vista_previa
from ..comun.utilidades import _enriquecer_filas, _revalidar_y_ejecutar
from ..config_loader import load_assistant_config
from ..tipos.financiero import ReporteFinanciero
from .formato import _limpiar_titulo_plantilla
from .reportes import _aplicar_diseno_config, _generar_archivos_reporte

logger = logging.getLogger(__name__)


def procesar_acciones_directas(context, accion, diseno_config, guardar_plantilla):
    """Atiende ``wizard_generar`` y ``estandar`` sin pasar por Gemini.

    Devuelve el dict de respuesta o ``None`` cuando la acción es otra.
    """
    from ..services import _TIPOS_REPORTE  # lazy: services importa este módulo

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

    return None
