"""Paquete de PDFs del Asistente con diseño común (Serpico).

Registro tipo → función que arma el PDF. Todos comparten ``base.py``:
listado, comparativo, resumen, ranking y alertas.
"""
from . import base
from .resumen import generar as _generar_resumen
from .alertas import generar as _generar_alertas
from .listado import generar as _generar_listado
from .comparativo import generar as _generar_comparativo
from .ranking import generar as _generar_ranking
from .ventas import generar as _generar_ventas

# Tipos 1, 2, 4, 6 y 8 de la propuesta visual + ventas (comprobantes).
_TIPOS = {
    "listado": _generar_listado,
    "comparativo": _generar_comparativo,
    "ranking": _generar_ranking,
    "resumen": _generar_resumen,
    "alertas": _generar_alertas,
    "ventas": _generar_ventas,
}


def generar_pdf(tipo: str, datos: dict) -> dict:
    """Genera el PDF del tipo pedido. Devuelve filename/filepath/url."""
    fn = _TIPOS.get(str(tipo or "").lower())
    if fn is None:
        raise ValueError(f"Tipo de PDF no registrado: {tipo}")
    return fn(datos or {})


def tipos_disponibles():
    return tuple(_TIPOS)


__all__ = ["base", "generar_pdf", "tipos_disponibles"]
