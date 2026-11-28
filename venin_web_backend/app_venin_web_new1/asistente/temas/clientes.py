"""Deteccion de preguntas sobre clientes (conteo y clientes nuevos)."""
import re as _re

from .periodos import _qt


def _es_clientes_tengo(texto):
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if _re.match(
            r"^(?:cuantos?\s+clientes?\s+(?:tengo|hay|tenemos|registrados?)"
            r"|total\s+de\s+clientes?|clientes?\s+registrados?)\b.*$", t):
        return True
    # «cuántas empresas trabajan con nosotros» es el mismo conteo directo.
    return bool(_re.match(
        r"^(?:cuantas?\s+empresas?\s+(?:tengo|hay|tenemos|trabajan|registradas)"
        r"|total\s+de\s+empresas?|empresas?\s+registradas)\b.*$", t))


def _es_clientes_nuevos(texto):
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    return bool(_re.search(
        r"\b(?:nuevos?\s+clientes?|clientes?\s+(?:nuevos?|ganados?|fgane|gane"
        r"|adquiridos?|captados?)|fgane)\b", t))
