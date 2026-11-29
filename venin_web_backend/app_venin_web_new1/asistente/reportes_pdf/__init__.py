"""Paquete de PDFs del Asistente con diseño común (Serpico).

Registro tipo → función que arma el PDF. Por ahora: resumen y alertas.
Listado, comparativo, tendencia, ranking, distribución, detallado y Excel
quedan para la siguiente fase.
"""
from . import base
from .resumen import generar as _generar_resumen
from .alertas import generar as _generar_alertas

# Los tipos 6 y 8 de la propuesta visual.
_TIPOS = {
    "resumen": _generar_resumen,
    "alertas": _generar_alertas,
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
