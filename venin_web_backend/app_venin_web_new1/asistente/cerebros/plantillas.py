"""Plantillas guardadas: listar, guardar y usar diseños, y descargas por texto.

Se movió tal cual desde ``flujo_principal.py`` (etapa 4 y bloque "Parte 2").
"""
from __future__ import annotations

import json as _json
import logging
from datetime import datetime

from ..audit_logger import (
    upsert_contexto, get_log_by_id, actualizar_conversacion,
    guardar_o_actualizar_plantilla, listar_plantillas,
)
from ..comun.calculos import calcular_totales_y_kpis
from ..comun.diseno import (
    diseno_por_defecto, construir_vista_previa, resumen_diseno,
)
from ..comun.utilidades import _revalidar_y_ejecutar, _enriquecer_filas
from .formato import _limpiar_titulo_plantilla
from .intent import _AFIRMATIVAS_RESPONDIDO, _AFIRMATIVAS_VISTAPREVIA
from .periodos import _qt
from .reportes import (
    _intencion_descarga, _modelo_reporte_desde_texto,
    _aplicar_modelo_a_diseno, _generar_archivos_reporte,
)

logger = logging.getLogger(__name__)


def procesar_lista_plantillas(context, pregunta):
    """Muestra los reportes guardados del usuario. Devuelve dict o None."""
    _pregunta_lower_pt = pregunta.lower()
    if any(k in _pregunta_lower_pt for k in ("mis reportes guardados", "mis plantillas", "reportes guardados")):
        _lista_pt = listar_plantillas(context["user_id"])
        if not _lista_pt:
            _resp_pt = "No tienes reportes guardados todavía. Genera uno para que lo recuerde."
            _items_pt = []
        else:
            _items_pt = []
            for _pt in _lista_pt:
                _cols_pt = _pt["firma_columnas"].split("|")
                _rsm_pt = resumen_diseno(_pt["diseno"], _cols_pt)
                _fecha_pt = _pt["ultima_vez"][:10]
                try:
                    _fecha_pt = datetime.fromisoformat(_fecha_pt).strftime("%d/%m/%Y")
                except Exception:
                    pass
                _items_pt.append({
                    "id": _pt["id"],
                    "nombre": _pt["diseno"].get("titulo") or _pt["nombre"],
                    "categoria": _pt["categoria"],
                    "resumen": _rsm_pt,
                    "ultima_vez": _fecha_pt,
                    "veces_usada": _pt["veces_usada"],
                })
            _resp_pt = "Aquí están tus reportes guardados:"
        return {
            "success": True,
            "tipo_respuesta": "lista_plantillas",
            "respuesta": _resp_pt,
            "lista_plantillas": _items_pt,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    return None


def procesar_plantillas_descarga(context, pregunta, contexto_activo, conv,
                                 max_rows):
    """Guardado/uso de plantillas y descarga por texto. Devuelve dict o None."""
    from ..services import _TIPOS_REPORTE, ReporteFinanciero  # import diferido

    # ── Parte 2: descarga y plantillas por texto (después de la vista previa) ──
    def _resp_texto_p2(texto: str, log_id=None) -> dict:
        return {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": texto,
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False,
            "log_id": log_id,
        }

    def _diseno_conv_p2(conversacion: dict) -> dict | None:
        if not conversacion.get("diseno_json"):
            return None
        try:
            return _json.loads(conversacion["diseno_json"])
        except Exception:
            return None

    _ta_p2 = (contexto_activo or {}).get("tema_activo") or {}
    _pendiente_nombre_pt = _ta_p2.get("guardar_plantilla_pendiente")

    # (a) Flujo de guardado de plantilla: confirmación → nombre → guardado
    # El guardado de plantilla tiene prioridad aunque quede estado de wizard activo.
    if isinstance(_pendiente_nombre_pt, dict):
        _log_pt_actual = conv["log_id"] if conv else None
        _nombre_pt = pregunta.strip().strip('"«»').strip()[:60]
        _norm_pt = _qt(_nombre_pt.lower())
        if not _nombre_pt or any(w in _norm_pt for w in ("cancela", "cancelar", "olvidalo")):
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in _ta_p2.items()
                             if k != "guardar_plantilla_pendiente"},
                pregunta_pendiente=None,
            )
            return _resp_texto_p2("No guardé la plantilla. Dime «guárdalo como plantilla» si quieres intentarlo de nuevo.",
                                  _log_pt_actual)
        _afirma_pt = _norm_pt in (_AFIRMATIVAS_RESPONDIDO | _AFIRMATIVAS_VISTAPREVIA)
        if _afirma_pt and not _pendiente_nombre_pt.get("solicitado_nombre"):
            # El usuario confirmó: ahora sí pedimos el nombre (flujo tras "en excel").
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta,
                             "respuesta": "¿Qué nombre le pongo a la plantilla?"},
                tema_activo={**_ta_p2, "guardar_plantilla_pendiente": {
                    **_pendiente_nombre_pt, "solicitado_nombre": True}},
                pregunta_pendiente=None,
            )
            return _resp_texto_p2("¿Qué nombre le pongo a la plantilla?", _log_pt_actual)
        _diseno_guardar = dict(_pendiente_nombre_pt.get("diseno") or {})
        _diseno_guardar["titulo"] = _nombre_pt
        _id_pt = guardar_o_actualizar_plantilla(
            user_id=context["user_id"],
            categoria=_pendiente_nombre_pt.get("categoria") or "",
            firma=_pendiente_nombre_pt.get("firma") or "",
            nombre=_limpiar_titulo_plantilla(_nombre_pt),
            diseno=_diseno_guardar,
            pregunta=_pendiente_nombre_pt.get("pregunta") or "",
        )
        upsert_contexto(
            context["user_id"], nuevo_turno=None,
            tema_activo={k: v for k, v in _ta_p2.items()
                         if k != "guardar_plantilla_pendiente"},
            pregunta_pendiente=None,
        )
        _msg_pt = (f"Guardé la plantilla «{_nombre_pt}». Puedes usarla diciendo «usa mi plantilla {_nombre_pt}»."
                   if _id_pt and _id_pt > 0
                   else "No pude guardar la plantilla. Inténtalo de nuevo.")
        return _resp_texto_p2(_msg_pt, _log_pt_actual)

    # (b) "guárdalo como plantilla" → pedir el nombre
    _pide_guardar_pt = any(k in _qt(pregunta.lower()) for k in (
        "guarda lo como plantilla", "guardalo como plantilla",
        "guardar como plantilla", "guárdalo como plantilla",
        "guarda como plantilla", "salvalo como plantilla",
    ))
    if (_pide_guardar_pt and conv and conv.get("estado") in ("vista_previa", "generado")
            and not isinstance(_ta_p2.get("reporte_conv"), dict)):
        _cols_pt = []
        try:
            _log_pt = get_log_by_id(conv["log_id"])
            if _log_pt:
                _cols_pt, _ = _revalidar_y_ejecutar(_log_pt["sql_generado"], context, max_rows)
        except Exception:
            _cols_pt = []
        if not _cols_pt:
            _cols_pt = list((_diseno_conv_p2(conv) or {}).get("columnas") or [])
        _diseno_pt = _diseno_conv_p2(conv) or diseno_por_defecto(
            "", _cols_pt, conv.get("explicacion") or ""
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta,
                         "respuesta": "¿Qué nombre le pongo a la plantilla?"},
            tema_activo={**_ta_p2, "guardar_plantilla_pendiente": {
                "firma": "|".join(sorted(_cols_pt)),
                "categoria": _log_pt.get("categoria") or "" if _log_pt else "",
                "diseno": _diseno_pt,
                "pregunta": _log_pt.get("pregunta") or "" if _log_pt else "",
                "solicitado_nombre": True,
            }},
            pregunta_pendiente=None,
        )
        return _resp_texto_p2("¿Qué nombre le pongo a la plantilla?", conv["log_id"])

    # (c) "usa mi plantilla X" → aplicar el diseño guardado a la consulta activa
    _pide_usar_pt = any(k in _qt(pregunta.lower()) for k in (
        "usa mi plantilla", "usar mi plantilla", "usa la plantilla",
        "usar la plantilla", "usa mi reporte guardado",
    ))
    if _pide_usar_pt and not isinstance(_ta_p2.get("reporte_conv"), dict):
        _lista_usar = listar_plantillas(context["user_id"])
        _tn_usar = _qt(pregunta.lower())
        _nombre_bus = _tn_usar.split("plantilla", 1)[-1].split("reporte guardado", 1)[-1]
        _nombre_bus = _nombre_bus.strip().strip('"«».,').strip()
        _coinc = [
            p for p in _lista_usar
            if (not _nombre_bus
                or _qt((p.get("nombre") or "").lower()) == _qt(_nombre_bus.lower())
                or _qt(_nombre_bus.lower()) in _qt((p.get("nombre") or "").lower()))
        ]
        if not _coinc:
            _msg = ("No encontré esa plantilla. Di «mis plantillas» para ver las que tienes guardadas."
                    if _lista_usar else
                    "No tienes plantillas guardadas todavía. Di «guárdalo como plantilla» después de generar un reporte.")
            return _resp_texto_p2(_msg, conv["log_id"] if conv else None)
        if len(_coinc) > 1:
            _nombres = ", ".join(f"«{p['nombre']}»" for p in _coinc)
            return _resp_texto_p2(f"Hay varias plantillas que coinciden: {_nombres}. Escribe el nombre exacto.",
                                  conv["log_id"] if conv else None)
        if not conv or conv.get("estado") not in ("vista_previa", "generado"):
            return _resp_texto_p2(
                f"Encontré la plantilla «{_coinc[0]['nombre']}». Haz una consulta de datos y luego dime «usa mi plantilla {_coinc[0]['nombre']}»."
            )
        _pt_elegida = _coinc[0]
        try:
            _log_upt = get_log_by_id(conv["log_id"])
            _cols_upt, _rows_upt = _revalidar_y_ejecutar(
                _log_upt["sql_generado"], context, max_rows
            )
            _cols_upe, _rows_upe, _ = _enriquecer_filas(
                _log_upt.get("categoria") or "", _cols_upt, _rows_upt,
                sucursal_id=context.get("sucursal_id"),
                is_admin=context.get("is_admin", False),
            )
        except Exception as _e_upt:
            logger.error("usa_plantilla: no se pudo re-ejecutar: %s", _e_upt)
            return _resp_texto_p2("No pude aplicar la plantilla. Intenta de nuevo.", conv["log_id"])
        _diseno_upt = dict(_pt_elegida.get("diseno") or {})
        actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_upt)
        _tot_upt = calcular_totales_y_kpis(_cols_upe, _rows_upe)
        _cls_upt = _TIPOS_REPORTE.get(_log_upt.get("categoria") or "", ReporteFinanciero)
        _hall_upt = _cls_upt().hallazgos(_cols_upe, _rows_upe) if _rows_upe else ""
        _vista_upt = construir_vista_previa(_diseno_upt, _cols_upe, _rows_upe, _tot_upt, _hall_upt)
        _vista_upt["tipo_grafico"] = _diseno_upt.get("tipo_grafico", "ninguno")
        return {
            "success": True, "tipo_respuesta": "vista_previa",
            "respuesta": f"Apliqué la plantilla «{_pt_elegida['nombre']}». Puedes descargarla en PDF o Excel desde la vista previa.",
            "vista_previa": _vista_upt, "puede_generar_reporte": False,
            "sugerencia": None, "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": len(_rows_upe),
            "totales": {}, "tiene_grafico": _vista_upt["tipo_grafico"] != "ninguno",
            "log_id": conv["log_id"], "reporte_conv_vp": True,
        }

    # (d) "en pdf", "en excel", "pdf sin gráfico", "excel solo la tabla", "descárgalo"
    _desc_p2 = _intencion_descarga(pregunta)
    if (_desc_p2 and conv and conv.get("estado") in ("vista_previa", "generado")
            and not isinstance(_ta_p2.get("reporte_conv"), dict)):
        if _desc_p2["ambiguo"]:
            _ta_amb = dict(_ta_p2)
            if _desc_p2["grafico"] is not None:
                _ta_amb["preferencia_grafico"] = _desc_p2["grafico"]
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_amb, pregunta_pendiente=None)
            return _resp_texto_p2("¿En PDF o Excel?", conv["log_id"])
        _log_d = get_log_by_id(conv["log_id"])
        if not _log_d:
            return _resp_texto_p2("No encontré los datos de ese reporte. Haz la consulta de nuevo.",
                                  conv["log_id"])
        try:
            _cols_d, _rows_d = _revalidar_y_ejecutar(_log_d["sql_generado"], context, max_rows)
        except Exception as _e_d:
            logger.error("descarga_por_texto: re-ejecución falló: %s", _e_d)
            return _resp_texto_p2("No pude recuperar los datos. Intenta de nuevo.", conv["log_id"])
        _diseno_d = _diseno_conv_p2(conv)
        _modelo_d = (_modelo_reporte_desde_texto(pregunta)
                     or _ta_p2.get("modelo_reporte")
                     or (_diseno_d or {}).get("modelo"))
        _diseno_d = _aplicar_modelo_a_diseno(_diseno_d, _modelo_d, _desc_p2["grafico"])
        _grafico_gen_d = _desc_p2["grafico"]
        if _modelo_d == "listado":
            _grafico_gen_d = False  # el listado es solo tabla: sin totales ni gráfico
        try:
            _archivos_d = _generar_archivos_reporte(
                _log_d, context, _cols_d, _rows_d, max_rows,
                diseno=_diseno_d, incluir_grafico=_grafico_gen_d,
            )
        except Exception as _e_gen:
            logger.error("descarga_por_texto: generación falló: %s", _e_gen)
            return _resp_texto_p2("No pude generar el archivo. Intenta de nuevo.", conv["log_id"])
        actualizar_conversacion(conv["id"], estado="generado", diseno=_diseno_d)
        _con_grafico = _desc_p2["grafico"]
        if _modelo_d == "listado":
            _con_grafico = False
        if _con_grafico is None:
            _con_grafico = _ta_p2.get("preferencia_grafico")
        if _con_grafico is None:
            _con_grafico = bool(
                (_diseno_d.get("secciones") or {}).get("grafico")
                and _diseno_d.get("tipo_grafico") not in (None, "", "ninguno")
            )
        if "preferencia_grafico" in _ta_p2:
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in _ta_p2.items() if k != "preferencia_grafico"},
                pregunta_pendiente=None,
            )
        _fmt = _desc_p2["formato"]
        _pref = "pdf" if _fmt == "pdf" else "excel"
        _pref_salida = f"{_pref}_grafico" if _con_grafico else _pref
        _archivo_d = {
            f"{_pref_salida}_url": _archivos_d.get(f"{_pref_salida}_url"),
            f"{_pref_salida}_nombre": _archivos_d.get(f"{_pref_salida}_nombre"),
        }
        _etiqueta = "PDF" if _fmt == "pdf" else "Excel"
        _detalle = " con gráfico" if _con_grafico else " sin gráfico"
        # Marcar el guardado como pendiente ANTES de responder: el bloque posterior
        # era inalcanzable y hacía que «sí» cayera en el flujo de generar_reporte.
        try:
            _ta_pt_desc = dict(_ta_p2)
            _ta_pt_desc["guardar_plantilla_pendiente"] = {
                "firma": "|".join(sorted(_cols_d)),
                "nombre": _limpiar_titulo_plantilla(
                    _diseno_d.get("titulo") or _log_d.get("explicacion") or "Reporte"
                ),
                "categoria": _log_d.get("categoria") or "",
                "pregunta": _log_d.get("pregunta") or "",
                "diseno": _diseno_d,
                "solicitado_nombre": False,
            }
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_pt_desc, pregunta_pendiente=None)
        except Exception as _e_pt_desc:
            logger.warning("descarga_por_texto: no se pudo marcar plantilla pendiente: %s", _e_pt_desc)
        return {
            "success": True, "tipo_respuesta": "reporte_generado",
            "respuesta": f"Listo, aquí tienes el {_etiqueta}{_detalle}. ¿Quieres guardarlo como plantilla?",
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": _con_grafico,
            "log_id": conv["log_id"],
            "solicitar_guardar_plantilla": True,
            "plantilla_data": {
                "firma": "|".join(sorted(_cols_d)),
                "nombre": _limpiar_titulo_plantilla(
                    _diseno_d.get("titulo") or _log_d.get("explicacion") or "Reporte"
                ),
                "categoria": _log_d.get("categoria") or "",
                "pregunta": _log_d.get("pregunta") or "",
                "diseno": _diseno_d,
            },
            **_archivo_d,
        }

    return None
