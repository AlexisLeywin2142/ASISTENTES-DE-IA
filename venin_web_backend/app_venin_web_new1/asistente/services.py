"""Asistente conversacional: orquestador y punto de entrada.

El flujo principal vive en `flujo_principal.py` y cada tema en `cerebros/`.
Este módulo conserva solo las funciones públicas que usa `views.py`, los
re-exports de compatibilidad (`services.<nombre>`) y el espejo de globals que
permite a los módulos movidos seguir resolviendo los nombres de siempre.
"""
from __future__ import annotations

import logging

from . import imports_compat as _ic

globals().update({
    _clave: _valor for _clave, _valor in vars(_ic).items()
    if not _clave.startswith("__")
})

from django.contrib.auth.models import User
from django.db import connection
from app_venin_web_new1.models import Personal

from .cerebros.periodos import (
    _RE_PERIODO_SIMPLE, _RE_CONTEO_VENTAS, _RE_PERIODO_SIMPLE_ULTIMOS,
    _responder_periodo_simple,
)

logger = logging.getLogger(__name__)


_TIPOS_REPORTE = {
    "financiero": ReporteFinanciero,
    "inventario": ReporteInventario,
    "compras":    ReporteCompras,
    "conteo":     ReporteConteo,
    "clientes":   ReporteClientes,
    "comparacion": ReporteComparacion,
}


def get_user_context(user: User) -> dict:
    """
    Determina los permisos, pertenencia a grupos y sucursal asignada del usuario.
    """
    is_admin = user.is_superuser or user.groups.filter(name="Admin").exists()
    sucursal_id = None
    sucursal_nombre = ""

    try:
        personal = Personal.objects.select_related("idsucursal").filter(idusuario=user).first()
        if personal and personal.idsucursal:
            try:
                _raw_suc_id = int(personal.idsucursal.idsucursal)
                with connection.cursor() as _cv:
                    _cv.execute("SELECT COUNT(*) FROM sucursal WHERE idsucursal = %s", [_raw_suc_id])
                    if _cv.fetchone()[0] > 0:
                        sucursal_id = _raw_suc_id
                        sucursal_nombre = personal.idsucursal.nombre or f"Sucursal {sucursal_id}"
                    else:
                        logger.warning(
                            "get_user_context: sucursal_id=%s no existe en tabla sucursal (usuario=%s)",
                            _raw_suc_id, user.username,
                        )
            except (ValueError, TypeError) as _e_id:
                logger.warning(
                    "get_user_context: sucursal_id inválido para usuario %s: %s", user.username, _e_id,
                )
    except Exception as e:
        logger.error("Error al obtener datos de personal para usuario %s: %s", user.username, e)

    is_asistente_authorized = (
        is_admin or
        user.groups.filter(name="Asistente").exists() or
        user.is_staff
    )

    return {
        "user_id": user.id,
        "username": user.username,
        "is_admin": is_admin,
        "sucursal_id": sucursal_id,
        "sucursal_nombre": sucursal_nombre,
        "is_authorized": is_asistente_authorized,
    }


def procesar_consulta_asistente(user: User, pregunta: str, columnas_config=None, diseno_config=None, guardar_plantilla=True, accion=None) -> dict:
    """Entrada pública: ejecuta la consulta y aplica el formato estándar."""
    if not accion:
        _ctx_edicion = get_contexto_activo(user.id) or {}
        _pend_inicial = str(_ctx_edicion.get("pregunta_pendiente") or "")
        _pend_doc = _pend_inicial in (
            "doc_elegir_tipo", "doc_datos", "doc_confirmar", "doc_nombre",
            _PDF_EDIT_PENDIENTE,
        )
        if _pend_doc and _temas_documentos._es_cancelar(pregunta):
            _temas_documentos._limpiar_estados_reporte(
                user.id, _ctx_edicion.get("tema_activo"))
            _resp_cancelar = _temas_documentos._respuesta_cancelar()
            _registrar_tema_reciente(user, pregunta, _resp_cancelar)
            return _formatear_respuesta_estandar(_resp_cancelar, pregunta)
        if _RE_COMO_EDITAR_DOC.search(str(pregunta or "")):
            _resp_ayuda = _respuesta_como_editar_documento(_ctx_edicion)
            _registrar_tema_reciente(user, pregunta, _resp_ayuda)
            return _formatear_respuesta_estandar(_resp_ayuda, pregunta)
        _resp_edicion = _procesar_edicion_pdf_chat(user, pregunta, _ctx_edicion)
        if _resp_edicion is not None:
            _registrar_tema_reciente(user, pregunta, _resp_edicion)
            return _formatear_respuesta_estandar(_resp_edicion, pregunta)
        # Una comparación avanzada que ya pide PDF/Excel se resuelve en Python
        # ANTES del pre-check de comparación libre: debe mostrar el menú único.
        _txt_av = _qt(str(pregunta or "")).lower()
        if (_temas_documentos._RE_COMPARAR_AVANZADO.search(_txt_av)
                and _temas_documentos.detectar_formato(_txt_av)):
            _ctx_av = get_contexto_activo(user.id) or {}
            _resp_av = _temas_documentos.procesar_documentos(
                user, pregunta, get_user_context(user), _ctx_av, 500, time.time())
            if _resp_av is not None:
                _registrar_tema_reciente(user, pregunta, _resp_av)
                return _formatear_respuesta_estandar(_resp_av, pregunta)
        # Cualquier resultado reciente (ventas, comparación, clientes, stock,
        # compras…) puede pasar a documento. Se comprueba aquí, antes de los
        # flujos que generaban archivos sin confirmación.
        _resp_gen = _temas_documentos.procesar_documento_generico(
            user, pregunta, _ctx_edicion)
        if _resp_gen is not None:
            _registrar_tema_reciente(user, pregunta, _resp_gen)
            return _formatear_respuesta_estandar(_resp_gen, pregunta)
        # Tras una consulta general de ventas, «en pdf» confirma antes de crear
        # el archivo; los flujos tipados anteriores siguen generando directo.
        _resp_conf = _temas_documentos.confirmar_desde_contexto(
            user, pregunta, _ctx_edicion)
        if _resp_conf is not None:
            _registrar_tema_reciente(user, pregunta, _resp_conf)
            return _formatear_respuesta_estandar(_resp_conf, pregunta)
        _ctx_antes_pdf = _ctx_edicion
        _resp_pdf_tipado = _generar_pdf_tipado_desde_contexto(
            user, pregunta, _ctx_antes_pdf)
        if _resp_pdf_tipado is None:
            _resp_pdf_tipado = _generar_pdf_desde_pendiente(
                user, pregunta, _ctx_antes_pdf)
        if _resp_pdf_tipado is not None:
            _registrar_tema_reciente(user, pregunta, _resp_pdf_tipado)
            return _formatear_respuesta_estandar(_resp_pdf_tipado, pregunta)
    # Normalizar ANTES de cualquier detección de intención: todas las intenciones
    # (periodos, gráficos, clientes, compras, reportes…) ven el mismo texto.
    _pregunta_norm = _normalizar_pregunta(pregunta) if not accion else (pregunta or "")
    _resp = _procesar_consulta_asistente_raw(
        user, _pregunta_norm, columnas_config, diseno_config, guardar_plantilla, accion
    )
    if not accion:
        _resp = _preparar_pdf_tipado(user, pregunta, _resp)
    if _resp.get("success") is False and _es_seguimiento_D(pregunta):
        # Un seguimiento nunca debe terminar en «No pude completar».
        _ctx_seg = get_contexto_activo(user.id) or {}
        _ultimo = _tema_reciente(
            (_ctx_seg.get("tema_activo") or {}).get("temas_recientes"), ())
        _resumen_seg = ((_ultimo or {}).get("sujeto")
                        or (_ultimo or {}).get("pregunta") or "el resultado anterior")
        _resp = _resp_vaga(
            f"Sigo con {_resumen_seg}. No encontré ese detalle en la consulta "
            "anterior. ¿Quieres que lo busque en la tabla o en un gráfico?")
    _registrar_tema_reciente(user, pregunta, _resp)
    return _formatear_respuesta_estandar(_resp, pregunta)


def generar_alertas_proactivas(user: User) -> list:
    """
    Ejecuta 2 consultas rápidas a MySQL y devuelve una lista de alertas
    para mostrar al usuario al cargar el chat del asistente.
    """
    context = get_user_context(user)
    alertas = []

    if not context["is_authorized"]:
        return alertas

    try:
        with connection.cursor() as cursor:
            # Alerta 1: Comprobantes anulados HOY en la sucursal del usuario
            if context["sucursal_id"]:
                cursor.execute(
                    """
                    SELECT COUNT(*) FROM factura
                    WHERE estado = 'ANU'
                      AND documen IN ('FAC', 'BOL')
                      AND fecha = CURDATE()
                      AND idsucursal = %s
                    """,
                    [context["sucursal_id"]]
                )
                count_anuladas = cursor.fetchone()[0]
                if count_anuladas > 0:
                    alertas.append({
                        "tipo": "warning",
                        "mensaje": (
                            f"Hay {count_anuladas} comprobante"
                            f"{'s' if count_anuladas != 1 else ''} anulado"
                            f"{'s' if count_anuladas != 1 else ''} hoy en tu sucursal."
                        )
                    })

            # Alerta 2: Artículos con stock por debajo del mínimo (columna de sucursal del usuario)
            if not context["is_admin"] and context["sucursal_id"]:
                _saldo_alerta = f"saldo{int(context['sucursal_id']):05d}"
            else:
                # Admin: suma dinámica de todas las sucursales
                try:
                    cursor.execute("SELECT idsucursal FROM sucursal ORDER BY idsucursal")
                    _suc_ids_al = [row[0] for row in cursor.fetchall()]
                except Exception:
                    _suc_ids_al = [1]
                if not _suc_ids_al:
                    _suc_ids_al = [1]
                _saldo_alerta = "(" + " + ".join(f"saldo{sid:05d}" for sid in _suc_ids_al) + ")"
            cursor.execute(
                f"SELECT COUNT(*) FROM articulos WHERE stockmin > 0 AND {_saldo_alerta} < stockmin"
            )
            count_stock_bajo = cursor.fetchone()[0]
            if count_stock_bajo > 0:
                alertas.append({
                    "tipo": "danger",
                    "mensaje": (
                        f"Hay {count_stock_bajo} producto"
                        f"{'s' if count_stock_bajo != 1 else ''} con stock "
                        f"por debajo del mínimo."
                    )
                })

    except Exception as e:
        logger.error("Error al generar alertas proactivas para %s: %s", user.username, e)

    return alertas


# ── Re-exports de compatibilidad ──────────────────────────────────────
# Los nombres siguen disponibles como services.<nombre>.
import importlib as _importlib

_REEXPORTS = {
    'comun.estado': ('_registrar_tema_reciente',),
    'comun.utilidades': ('_call_gemini_con_reintento', '_enriquecer_filas', '_fallback_tipo', '_llamar_responder', '_revalidar_y_ejecutar', '_sanitizar_sql_stock'),
    'cerebros.flujo_principal': ('_procesar_consulta_asistente_raw',),
    'cerebros.comparaciones': ('_resp_comparacion_chat', '_respuesta_comparar_sobre_resultado'),
    'cerebros.documentos': ('_PDF_NOMBRES_TIPO', '_PDF_TIPOS_TIPADOS', '_clasificar_tipo_pdf', '_generar_pdf_desde_pendiente', '_generar_pdf_tipado_desde_contexto', '_preparar_pdf_tipado', '_sucursal_para_pdf'),
    'cerebros.edicion_documento': ('_COLORES_HEX_PDF', '_COL_EDIT_ALIAS', '_COL_EDIT_SUGERIDAS', '_RE_COMO_EDITAR_DOC', '_col_canon', '_col_norm', '_cols_disponibles_msg', '_es_pedido_nuevo_tras_pdf', '_pdf_columnas', '_pdf_cortar', '_pdf_edit_aplicar_cambio_columnas', '_pdf_edit_color_explicito', '_pdf_edit_cols_reales', '_pdf_edit_datos_por_columnas', '_pdf_edit_detectar_cambio_columnas', '_pdf_edit_extraer_titulo', '_pdf_edit_guardar_estado', '_pdf_edit_iniciar_estado', '_pdf_edit_leer_estado', '_pdf_edit_menu_color', '_pdf_edit_ordenar', '_pdf_edit_regenerar', '_pdf_edit_resolver_color', '_pdf_enriquecer_comprobantes', '_pdf_es_cantidad', '_pdf_es_moneda', '_pdf_etiqueta_columna', '_pdf_etiqueta_periodo', '_pdf_fecha_ddmmyyyy', '_pdf_indice', '_pdf_money', '_pdf_num', '_pdf_periodo', '_pdf_periodo_desde_pregunta', '_pdf_periodo_rango', '_pdf_rango_fechas', '_pdf_tipo_comprobante', '_pdf_txt', '_procesar_edicion_pdf_chat', '_resp_edicion_texto', '_responder_edicion_pdf', '_respuesta_como_editar_documento', '_slug_documento', '_PDF_EDIT_PENDIENTE', '_PDF_PREGUNTA_EDITAR', '_PDF_MENU_GENERAL', '_PDF_SOLO_TITULO_COLOR', '_PDF_MENU_EDITAR', '_PDF_OPCIONES_COLOR', '_PDF_TIPOS_TITULO_COLOR', '_PDF_MONEDA_CLAVES', '_PDF_CANTIDAD_CLAVES', '_RE_NUEVO_PEDIDO_TRAS_PDF', '_RE_EDICION_PDF_CHAT'),
    'cerebros.formato': ('_FMT_NUM_RE', '_FMT_PREGUNTA_RE', '_FMT_TITULO_CAT', '_fmt_lista_respuesta', '_fmt_negritas', '_fmt_pregunta_por_tipo', '_fmt_separar_pregunta', '_fmt_sin_markdown', '_fmt_titulo_respuesta', '_formatear_respuesta_estandar', '_label_mes_anio'),
    'cerebros.grafico': ('_es_solo_intencion_grafico', '_respuesta_opciones_grafico', '_respuesta_periodo_grafico', '_respuesta_subopciones_grafico'),
    'cerebros.helpers': ('_INTRO_OPCIONES', '_OPCIONALES_TABLA', '_OPTIONAL_COLS', '_PREGUNTA_PERIODO', '_opciones_struct', '_tabla_desde_opciones'),
    'cerebros.intent': ('_GRAFICO_PALABRA_RE', '_MOSTRAR_AMBOS_RE', '_ORDEN_AMBOS_RE', '_TABLA_PALABRA_RE', '_detectar_mostrar_ambos', '_es_pregunta_completa_vaga', '_pregunta_periodo_vago', '_respuesta_opciones_vago'),
    'cerebros.local': ('_respuesta_ayuda', '_respuesta_capacidades'),
    'cerebros.reportes': ('_payload_comparativo', '_payload_listado', '_payload_ranking', '_payload_resumen_anual', '_pdf_fechas_comparativo', '_pdf_flechas'),
    'cerebros.resumen': ('_MESES_CORTOS', '_RE_PDF_RESUMEN', '_procesar_resumen_alertas', '_respuesta_resumen_anual'),
    'cerebros.seguimiento': ('_RE_D_CLIENTE_NUEVO', '_RE_D_COMPROB', '_RE_D_ONDE', '_RE_D_TIPO_DOC', '_es_seguimiento_D', '_responder_D', '_respuesta_seguimiento_D', '_RE_COMPARAR_SEGUIMIENTO', '_RE_POR_DIA_SEGUIMIENTO', '_RE_INICIO_SEGUIMIENTO', '_RE_COMPARACION_CONTINUACION'),
    'cerebros.ventas': ('_RE_CONSULTA_VENTAS_MES', '_RE_CONTEO_COMPROBANTES'),
}

for _modulo, _nombres in _REEXPORTS.items():
    _mod = _importlib.import_module(f"{__package__}.{_modulo}")
    for _nombre in _nombres:
        globals()[_nombre] = getattr(_mod, _nombre)
del _modulo, _nombres, _mod, _nombre, _REEXPORTS, _importlib


def _espejo_globals() -> None:
    import sys

    paquete = __name__.rsplit(".", 1)[0]
    destinos = (
        "comun.utilidades",
        "comun.estado",
        "cerebros.seguimiento",
        "cerebros.edicion_documento",
        "cerebros.comparaciones",
        "cerebros.documentos",
        "cerebros.formato",
        "cerebros.grafico",
        "cerebros.helpers",
        "cerebros.intent",
        "cerebros.local",
        "cerebros.reportes",
        "cerebros.resumen",
        "cerebros.flujo_principal",
    )
    fuente = dict(globals())
    for nombre in destinos:
        modulo = sys.modules.get(f"{paquete}.{nombre}")
        if modulo is None:
            continue
        for clave, valor in fuente.items():
            if clave.startswith("__"):
                continue
            vars(modulo).setdefault(clave, valor)


_espejo_globals()
