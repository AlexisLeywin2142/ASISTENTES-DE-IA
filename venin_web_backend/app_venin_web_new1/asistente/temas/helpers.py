"""Funciones auxiliares puras: serialización, extracción de pendiente."""
from datetime import datetime, date
from decimal import Decimal

from .periodos import _qt, _detectar_periodo_simple


def serialize_cell_value(val):
    """
    Serializa tipos Decimal, Date y DateTime para compatibilidad JSON.
    """
    if val is None:
        return ""
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    return val


def _ids_y_rucs_desde_pendiente(pendiente: dict):
    ids, rucs = [], []
    for _v in (pendiente.get("idclientes") or []):
        try:
            ids.append(int(_v))
        except (TypeError, ValueError):
            continue
    _cols = [str(c).lower() for c in (
        pendiente.get("columnas") or pendiente.get("columnas_completas") or [])]
    _filas = pendiente.get("filas_completas") or pendiente.get("filas") or []
    _idx_id = next((i for i, c in enumerate(_cols) if "idcliente" in c), -1)
    _idx_ruc = next((i for i, c in enumerate(_cols)
                     if any(k in c for k in ("ruc", "dni", "documento", "identidad"))), -1)
    for _f in _filas:
        if _idx_id >= 0 and _idx_id < len(_f):
            try:
                ids.append(int(_f[_idx_id]))
            except (TypeError, ValueError):
                pass
        if _idx_ruc >= 0 and _idx_ruc < len(_f):
            _r = str(_f[_idx_ruc] or "").strip()
            if _r and _r.lower() not in ("none", "null"):
                rucs.append(_r)
    return list(dict.fromkeys(ids)), list(dict.fromkeys(rucs))


def _periodo_del_pendiente(pendiente: dict, tema_activo: dict | None = None,
                           pregunta: str = ""):
    _ta = tema_activo or {}
    _ini = str(pendiente.get("fecha_inicio") or _ta.get("fecha_inicio") or "")[:10]
    _fin = str(pendiente.get("fecha_fin") or _ta.get("fecha_fin") or "")[:10]
    _etq = (pendiente.get("periodo_etiqueta") or pendiente.get("periodo")
            or _ta.get("periodo_etiqueta") or _ta.get("periodo") or "")
    if not _ini or not _fin:
        _per = _detectar_periodo_simple(_qt(str(_etq or pregunta or "")).lower())
        if _per:
            _ini, _fin = _per[0].isoformat(), _per[1].isoformat()
            _etq = _etq or _per[2]
    _hoy = date.today().isoformat()
    if not _ini or not _fin:
        _hoy_date = date.today()
        _ini = date(_hoy_date.year, _hoy_date.month, 1).isoformat()
        _fin = _hoy
        _etq = _etq or "este mes"
    if _fin > _hoy:
        _fin = _hoy
    return _ini, _fin, str(_etq)
