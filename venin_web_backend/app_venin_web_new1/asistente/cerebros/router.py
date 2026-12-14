"""Router incremental de los cerebros del asistente.

Cada etapa reproduce el punto exacto del flujo principal donde vivía el bloque
antes de moverlo, de modo que el orden de decisión no cambia. Dentro de una
etapa se prueban los cerebros en el orden actual y gana el primero que devuelve
una respuesta distinta de ``None``.

Etapas (en el mismo orden que tienen hoy en ``flujo_principal``):

- ``ventas_inicio``: ventas por mes y conteo de comprobantes.
- ``marcas``: consultas sobre ``articulos.marca``.
- ``clientes``: pendientes, lista detallada, conteo y clientes nuevos.
- ``ranking_clientes``: clientes que más compraron / más compras hicieron.
- ``consultas_python``: top de productos y ventas por vendedor.
- ``comparaciones_accion``: acciones del wizard ``comparar_libre`` y
  ``comparar_periodo``.
- ``comparaciones_precheck``: comparación libre pedida en lenguaje natural.
- ``comparaciones_continuacion``: «y comparado con…» sobre la última consulta.
- ``comparaciones_otro_anio``: «de otro año» / «qué año».
- ``comparaciones_si``: «sí» tras una comparación ofrecida.
- ``grafico_cambio``: cambio de tipo del gráfico ya mostrado.
- ``grafico_intencion``: menú completo de intención de gráfico.
- ``grafico_suelta``: intención suelta de gráfico antes del tema.
- ``seguimiento_d``: seguimientos de la sección D sobre los últimos temas.
- ``seguimiento_periodo``: periodo suelto («y del año pasado», «en 2025»).
- ``vagos_pendiente``: resolución de un pendiente de tema vago.
- ``vagos_tema``: tema vago suelto (preguntar qué quiere ver).
- ``credito``: ventas al crédito pendientes de cobro (F4).
- ``nc``: notas de crédito emitidas (F5).
- ``cobranza``: cobranzas (F6).
- ``periodo_simple``: periodo pedido sin Gemini.
- ``ultimas``: «últimas N ventas/compras/clientes».
- ``respuestas_rapidas``: saludos, agradecimientos y bloqueo de credenciales.
- ``documentos``: menú de documentos, generación directa PDF/Excel y su
  confirmación por números.
- ``reporte_conversado``: máquina de estados B0→B5 del reporte por chat.
- ``lista_plantillas``: «mis reportes guardados».
- ``plantillas_descarga``: guardar/usar plantillas y descargas por texto.
- ``prechecks_cancelar``: «cancela» cuando hay un reporte en curso.
- ``prechecks_python``: deshacer, mensajes ambiguos y atajos F9–F14.
- ``resumen_alertas``: resumen y alertas con datos reales.
- ``capacidades_ayuda``: menú de áreas, área elegida y ayuda general.

El orden exacto de las etapas lo fija ``director.py`` (antes vivía inline en
``flujo_principal``).
"""
from __future__ import annotations

from . import (
    ventas, marcas, clientes, productos, comparaciones, grafico, seguimiento,
    vagos, notas_credito, notas_credito_nc, cobranzas, periodos, ultimas,
    local, resumen, documentos, reporte_conversado, plantillas, prechecks,
)


def procesar_router(
    etapa: str,
    *,
    context: dict,
    user=None,
    pregunta: str = "",
    pregunta_original: str = "",
    accion=None,
    contexto_activo: dict | None = None,
    conv: dict | None = None,
    max_rows: int = 500,
    start_time: float = 0.0,
    pendiente_raw=None,
    pend_intencion=None,
    ta_int: dict | None = None,
    grafico_vago_resuelto: str = "",
    pend_vago=None,
    vago_resuelto: bool = False,
    es_reporte_vago: bool = False,
    norm_vago: str = "",
    ta_vago: dict | None = None,
    guardar_turno_vago=None,
    state: dict | None = None,
    es_pedido_nuevo: bool = False,
):
    """Prueba los cerebros de ``etapa`` y devuelve la primera respuesta."""
    if etapa == "ventas_inicio":
        if ventas.detectar_ventas_por_mes(pregunta, accion):
            return ventas.responder_ventas_por_mes(
                context, pregunta, max_rows, start_time)
        if ventas.detectar_conteo_comprobantes(pregunta, accion):
            return ventas.responder_conteo_comprobantes(
                context, pregunta, max_rows, start_time)

    elif etapa == "marcas":
        if marcas.detectar_marcas(pregunta, accion):
            return marcas.responder_marcas(
                context, pregunta, start_time, max_rows)

    elif etapa == "clientes":
        if clientes.detectar_clientes(
                pregunta, accion, pendiente_raw, pend_intencion,
                grafico_vago_resuelto):
            return clientes.responder_clientes(
                context, pregunta, start_time, max_rows, accion,
                _pend_raw_pend=pendiente_raw,
                _pend_intencion=pend_intencion,
                _grafico_vago_resuelto=grafico_vago_resuelto,
                _ta_int=ta_int)

    elif etapa == "ranking_clientes":
        if clientes.detectar_ranking_clientes(
                pregunta_original, accion, pend_vago, vago_resuelto,
                es_reporte_vago):
            return clientes.responder_ranking_clientes(
                context, pregunta, pregunta_original, accion, contexto_activo,
                max_rows, start_time, _pend_vago=pend_vago,
                _vago_resuelto=vago_resuelto,
                _es_reporte_vago=es_reporte_vago, _ta_vago=ta_vago,
                _guardar_turno_vago=guardar_turno_vago)

    elif etapa == "consultas_python":
        if productos.detectar_productos(
                pregunta_original, accion, norm_vago, es_reporte_vago):
            return productos.responder_productos(
                context, pregunta, pregunta_original, accion, max_rows,
                start_time, _norm_vago=norm_vago,
                _es_reporte_vago=es_reporte_vago, _ta_vago=ta_vago)
        if ventas.detectar_ventas_vendedor(
                pregunta_original, accion, es_reporte_vago):
            return ventas.responder_ventas_vendedor(
                context, pregunta_original, accion, es_reporte_vago,
                max_rows, start_time)

    elif etapa == "comparaciones_accion":
        if comparaciones.detectar_comparar_libre(accion):
            return comparaciones.responder_comparar_libre(context, pregunta)
        if comparaciones.detectar_comparar_periodo(accion):
            return comparaciones.responder_comparar_periodo(context, pregunta)

    elif etapa == "comparaciones_precheck":
        comp_libre = comparaciones.detectar_comparacion_libre_pre(pregunta)
        if comp_libre:
            return comparaciones.responder_comparacion_libre_pre(
                context, pregunta, start_time, comp_libre)

    elif etapa == "comparaciones_continuacion":
        if comparaciones.detectar_comparacion_continuacion(pregunta, accion):
            return comparaciones.responder_comparacion_continuacion(
                context, pregunta, contexto_activo, start_time)

    elif etapa == "comparaciones_solo_dias":
        return comparaciones.responder_solo_dias_comparados(
            context, pregunta, contexto_activo, start_time)

    elif etapa == "comparaciones_otro_anio":
        if comparaciones.detectar_otro_anio(pregunta, accion):
            return comparaciones.responder_otro_anio(context, contexto_activo)

    elif etapa == "comparaciones_si":
        if comparaciones.detectar_comparacion_si(pregunta, contexto_activo):
            return comparaciones.responder_comparacion_si(
                context, pregunta, contexto_activo, start_time)

    elif etapa == "grafico_cambio":
        return grafico.responder_cambio_grafico(
            context, pregunta, contexto_activo, accion, max_rows, start_time,
            _pend_intencion=pend_intencion)

    elif etapa == "grafico_intencion":
        return grafico.atender_intencion_grafico(
            context, pregunta, contexto_activo, start_time,
            _pend_intencion=pend_intencion, _pend_vago=pend_vago,
            _ta_int=ta_int, state=state)

    elif etapa == "grafico_suelta":
        return grafico.responder_intencion_suelta(
            context, pregunta, contexto_activo, _ta_int=ta_int,
            _pedido_nuevo_detectado=es_pedido_nuevo,
            _pend_intencion=pend_intencion, start_time=start_time)

    elif etapa == "ranking_productos_seguimiento":
        return productos.responder_ranking_productos_seguimiento(
            context, pregunta, contexto_activo, start_time, max_rows)

    elif etapa == "ranking_clientes_seguimiento":
        return clientes.responder_ranking_clientes_seguimiento(
            context, pregunta, contexto_activo, start_time, max_rows)

    elif etapa == "ranking_marcas_seguimiento":
        return marcas.responder_ranking_marcas_seguimiento(
            context, pregunta, contexto_activo, start_time, max_rows)

    elif etapa == "seguimiento_d":
        return seguimiento.responder_seguimiento_d(
            context, pregunta, contexto_activo, accion, start_time, max_rows)

    elif etapa == "seguimiento_periodo":
        return seguimiento.responder_seguimiento_periodo(
            context, pregunta, contexto_activo, accion, start_time, max_rows)

    elif etapa == "vagos_pendiente":
        return vagos.atender_pendiente_vago(
            context, pregunta, accion, max_rows, start_time, pend_vago,
            ta_vago, es_reporte_vago, guardar_turno_vago, state)

    elif etapa == "vagos_tema":
        return vagos.responder_vagos_tema(
            context, pregunta, accion, es_reporte_vago, pend_vago,
            vago_resuelto, guardar_turno_vago)

    elif etapa == "credito":
        return notas_credito.responder_credito_pendiente(
            context, pregunta, accion, max_rows, start_time,
            es_reporte_vago, pend_vago, ta_vago)

    elif etapa == "nc":
        return notas_credito_nc.responder_nc_emitida(
            context, pregunta, accion, max_rows, start_time,
            es_reporte_vago, pend_vago, ta_vago)

    elif etapa == "cobranza":
        return cobranzas.responder_cobranza(
            context, pregunta, accion, max_rows, start_time,
            es_reporte_vago, pend_vago, ta_vago)

    elif etapa == "periodo_simple":
        return periodos.responder_periodo_simple(
            context, pregunta, pregunta_original, contexto_activo, accion,
            max_rows, start_time, grafico_vago_resuelto)

    elif etapa == "ultimas":
        return ultimas.responder_ultimas_n(
            context, pregunta, contexto_activo, max_rows, start_time)

    elif etapa == "documentos":
        if (not accion and not local._es_capacidades(pregunta)
                and not local._es_ayuda(pregunta)
                and not clientes._es_clientes_nuevos(pregunta)):
            return documentos.procesar_documentos(
                user, pregunta, context, contexto_activo, max_rows, start_time)

    elif etapa == "reporte_conversado":
        return reporte_conversado.procesar_reporte_conversado(
            context, pregunta, contexto_activo, conv, max_rows, start_time)

    elif etapa == "lista_plantillas":
        return plantillas.procesar_lista_plantillas(context, pregunta)

    elif etapa == "prechecks_cancelar":
        return prechecks.procesar_cancelar(
            context, pregunta, contexto_activo, conv)

    elif etapa == "prechecks_python":
        return prechecks.procesar_prechecks(
            context, pregunta, contexto_activo, conv, max_rows, start_time,
            es_pedido_nuevo)

    elif etapa == "plantillas_descarga":
        return plantillas.procesar_plantillas_descarga(
            context, pregunta, contexto_activo, conv, max_rows)

    elif etapa == "respuestas_rapidas":
        return local.responder_respuestas_rapidas(
            user, pregunta, context, start_time)

    elif etapa == "resumen_alertas":
        return resumen.responder_resumen_alertas(
            user, pregunta, context, contexto_activo, accion, max_rows,
            start_time)

    elif etapa == "capacidades_ayuda":
        return local.responder_capacidades_ayuda(
            user, pregunta, accion, contexto_activo, context, start_time)

    return None
