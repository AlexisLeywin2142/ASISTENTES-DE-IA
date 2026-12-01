"""Deteccion de preguntas sobre clientes (conteo y clientes nuevos)."""
import re as _re

from .periodos import _qt


def _es_clientes_tengo(texto):
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if _re.match(
            r"^(?:(?:cuantos?|cauntos?)\s+clientes?\s+(?:tengo|hay|tenemos|registrados?)"
            r"|total\s+de\s+clientes?|clientes?\s+registrados?)\b.*$", t):
        return True
    # «puedes decir nuestros clientes que tenemos» / «nuestros clientes tenemos»
    if (_re.search(r"\bnuestros?\s+clientes?\b", t)
            and _re.search(r"\b(?:tenemos|tengo|hay|registrados?)\b", t)):
        return True
    # «cuántas empresas trabajan con nosotros» es el mismo conteo directo.
    # Se toleran faltas habituales: «cauntas emoresas…».
    return bool(_re.match(
        r"^(?:(?:cuantas?|cauntas?)\s+(?:empresas?|emoresas?)\s+"
        r"(?:tengo|hay|tenemos|trabajan|registradas)"
        r"|total\s+de\s+(?:empresas?|emoresas?)"
        r"|(?:empresas?|emoresas?)\s+registradas)\b.*$", t))


def _es_clientes_nuevos(texto):
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    return bool(_re.search(
        r"\b(?:nuevos?\s+clientes?|clientes?\s+(?:nuevos?|ganados?|fgane|gane"
        r"|adquiridos?|captados?)|fgane)\b", t))


def _tema_activo_clientes_nuevos(tema_actual: dict | None,
                                 respuesta: dict | None) -> dict:
    """Deja en tema_activo la consulta exacta de la lista de clientes nuevos."""
    _ta = {k: v for k, v in (tema_actual or {}).items() if k != "reporte_conv"}
    if not isinstance(respuesta, dict) or not respuesta.get("sql"):
        return _ta
    _ta.update({
        "categoria": "clientes_nuevos",
        "sql": respuesta.get("sql"),
        "periodo": respuesta.get("periodo") or "",
        "periodo_etiqueta": respuesta.get("periodo_etiqueta") or "",
        "fecha_inicio": respuesta.get("fecha_inicio") or "",
        "fecha_fin": respuesta.get("fecha_fin") or "",
        "filtros": respuesta.get("filtros") or {},
        "columnas": respuesta.get("columnas") or [],
        "filas_devueltas": int(respuesta.get("total_filas") or 0),
        "idclientes": respuesta.get("idclientes") or [],
        "grafico_tipo": respuesta.get("grafico_tipo") or "ninguno",
        "grafico_activo": bool(respuesta.get("tiene_grafico")),
    })
    return _ta


def _resumen_detallado_clientes(filas: list, etiqueta: str) -> str:
    """Texto de resumen general para un listado detallado de clientes."""
    _n = len(filas)
    _compras = sum(int(f[5] or 0) for f in filas)
    _monto = sum(float(f[6] or 0) for f in filas)
    return (
        f"Estos son los datos de los **{_n} cliente{'s' if _n != 1 else ''}** "
        f"del mismo periodo ({etiqueta}).\n"
        "Resumen general:"
        + f"\n• **{_n} cliente{'s' if _n != 1 else ''}** con compras"
        + f"\n• **{_compras} compras** realizadas"
        + f"\n• **S/ {_monto:,.2f}** en total"
    )
