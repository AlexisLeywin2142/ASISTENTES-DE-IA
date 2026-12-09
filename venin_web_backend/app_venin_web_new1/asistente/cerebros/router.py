"""Router incremental de los cerebros del asistente.

Cada etapa reproduce el punto exacto del flujo principal donde vivía el bloque
antes de moverlo, de modo que el orden de decisión no cambia. Dentro de una
etapa se prueban los cerebros en el orden actual y gana el primero que devuelve
una respuesta distinta de ``None``.

Etapas (en el mismo orden que tienen hoy en ``flujo_principal``):

- ``ventas_inicio``: ventas por mes y conteo de comprobantes.
- ``marcas``: consultas sobre ``articulos.marca``.
- ``clientes``: pendientes, lista detallada, conteo y clientes nuevos.
- ``consultas_python``: ranking de clientes, top de productos y ventas por
  vendedor.

Por ahora el router solo llama a los cerebros movidos en esta parte; el resto
sigue en ``flujo_principal``.
"""
from __future__ import annotations

from . import ventas, marcas


def procesar_router(
    etapa: str,
    *,
    context: dict,
    pregunta: str = "",
    pregunta_original: str = "",
    accion=None,
    contexto_activo: dict | None = None,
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

    elif etapa == "consultas_python":
        if ventas.detectar_ventas_vendedor(
                pregunta_original, accion, es_reporte_vago):
            return ventas.responder_ventas_vendedor(
                context, pregunta_original, accion, es_reporte_vago,
                max_rows, start_time)

    return None
