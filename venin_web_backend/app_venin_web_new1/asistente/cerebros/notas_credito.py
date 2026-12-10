"""Detección y respuesta para ventas al crédito pendientes de cobro."""
import json
import time
import logging
from datetime import datetime
from django.db import connection

from ..audit_logger import log_query, crear_conversacion, upsert_contexto
from ..comun.estado import _armar_pendiente_resultado
from .periodos import _qt
from .vagos import _resp_vaga

logger = logging.getLogger(__name__)


def _es_credito_pendente(texto: str) -> bool:
    """Ventas al crédito con saldo por cobrar (no confundir con clientes)."""
    t = _qt(texto or "").lower()
    if "cliente" in t or "proveedor" in t:
        return False
    if any(k in t for k in ("ventas al credito", "facturas al credito",
                            "comprobantes al credito")):
        return True
    if any(k in t for k in ("quien nos debe", "quienes nos deben", "nos debe",
                            "nos deb", "deudas", "deben", "deuda pendiente")):
        return True
    return "credito" in t and any(k in t for k in (
        "pendiente", "por cobrar", "deuda", "deudas"))


def _respuesta_credito_pendiente_vago(context: dict, max_rows: int,
                                      start_time: float) -> dict:
    """Ventas CRE emitidas y no cobradas, con saldo o total como pendiente."""
    _filtro_cr = (
        "WHERE f.clasepago = 'CRE' AND f.estado = 'EMI' "
        "AND f.documen IN ('FAC', 'BOL') "
        "AND COALESCE(f.saldo, f.total) > 0 "
        "AND DATE(f.fecha) <= CURDATE()"
    )
    if not context.get("is_admin") and context.get("sucursal_id"):
        _filtro_cr += f" AND f.idsucursal = {int(context['sucursal_id'])}"
    _sql_count = (
        "SELECT COUNT(*), COALESCE(SUM(COALESCE(f.saldo, f.total)), 0) "
        f"FROM factura f {_filtro_cr}"
    )
    _sql = "\n".join([
        "SELECT TRIM(CONCAT(c.nombre, ' ', COALESCE(c.apellidos, ''))) AS cliente,",
        "       DATE_FORMAT(f.fecha, '%d/%m/%Y') AS fecha,",
        "       ROUND(f.total, 2) AS total,",
        "       ROUND(COALESCE(f.saldo, f.total), 2) AS pendiente",
        "FROM factura f",
        "LEFT JOIN clientes c ON c.idcliente = f.idcliente",
        _filtro_cr,
        "ORDER BY f.fecha ASC, f.idfactura ASC",
        f"LIMIT {int(max_rows)}",
    ])
    try:
        with connection.cursor() as _cur_cr:
            _cur_cr.execute(_sql_count)
            _agg_cr = _cur_cr.fetchone() or (0, 0)
            _n_cr = int(_agg_cr[0] or 0)
            _suma_cr = float(_agg_cr[1] or 0)
            _cols_cr = []
            _filas_cr = []
            if _n_cr:
                _cur_cr.execute(_sql)
                _cols_cr = [d[0] for d in _cur_cr.description]
                _filas_cr = [list(r) for r in _cur_cr.fetchall()]
    except Exception as _e_cr:
        logger.error("crédito pendiente vago: falló la consulta: %s", _e_cr)
        return _resp_vaga("No pude obtener los comprobantes al crédito en este momento. ¿Lo intentamos de nuevo?")
    if not _n_cr or not _filas_cr:
        return _resp_vaga(
            "No hay ventas al crédito por cobrar en tu sucursal. ¿Quieres filtrar por fecha?"
        )
    _mas_cr = _filas_cr[0]
    _cliente_cr = str(_mas_cr[0] or "").strip() or "un cliente sin nombre"
    _fecha_cr = str(_mas_cr[1] or "")[:5]
    _venta_cr = "venta" if _n_cr == 1 else "ventas"
    _txt_cr = (
        f"Hay {_n_cr} {_venta_cr} al crédito por cobrar por "
        f"S/ {_suma_cr:,.2f}. La más antigua es del {_fecha_cr} de {_cliente_cr}. "
        f"¿{'La' if _n_cr == 1 else 'Las'} quieres ver en tabla?"
    )
    _n_clientes_cr = len({str(f[0] or "").strip() for f in _filas_cr
                          if str(f[0] or "").strip()})
    _titulo_nc = "Ventas al crédito pendientes"
    _tarjetas_nc = [
        {"etiqueta": "Total pendiente",   "valor": f"S/ {_suma_cr:,.2f}", "tono": "rojo"},
        {"etiqueta": "N.\u00b0 comprobantes", "valor": str(_n_cr),        "tono": "naranja"},
        {"etiqueta": "Clientes",          "valor": str(_n_clientes_cr),   "tono": "azul"},
    ]
    _log_cr = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta="ventas al credito pendientes de cobro",
        sql_generado=_sql_count + "\n" + _sql, estado="OK", categoria="ventas",
        filas_devueltas=_n_cr,
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    if _log_cr and _log_cr > 0:
        crear_conversacion(context["user_id"], _log_cr)
    return {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt_cr,
        "titulo": _titulo_nc,
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": _cols_cr, "filas": _filas_cr[:max_rows],
        "total_filas": _n_cr, "totales": {}, "tiene_grafico": False,
        "tarjetas": _tarjetas_nc,
        "log_id": _log_cr,
    }


def _responder_credito_pendiente(context, pregunta, accion, max_rows, start_time,
                                  _es_reporte_vago, _pend_vago, _ta_vago):
    """F4: crédito pendiente vago (Python-first, sin Gemini)."""
    if accion or _es_reporte_vago or _pend_vago or not _es_credito_pendente(pregunta):
        return None
    _resp_cr = _respuesta_credito_pendiente_vago(context, max_rows, start_time)
    _pend_cr = _armar_pendiente_resultado(
        _resp_cr, ["tabla"],
        sujeto="las ventas al crédito por cobrar", categoria="ventas")
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300],
                     "resumen": _resp_cr.get("respuesta", "")[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_ta_vago,
        pregunta_pendiente=(json.dumps(_pend_cr, ensure_ascii=False) if _pend_cr else None),
    )
    return _resp_cr



def responder_credito_pendiente(context, pregunta, accion, max_rows, start_time,
                                es_reporte_vago, pend_vago, ta_vago):
    """F4: crédito pendiente vago (Python-first, sin Gemini)."""
    return _responder_credito_pendiente(
        context, pregunta, accion, max_rows, start_time,
        es_reporte_vago, pend_vago, ta_vago)
