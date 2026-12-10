"""Detección y respuesta para notas de crédito emitidas (documen='NCR')."""
import json
import time
import logging
from datetime import datetime
from django.db import connection

from ..audit_logger import log_query, crear_conversacion, upsert_contexto
from ..comun.estado import _armar_pendiente_resultado
from .periodos import _qt, _detectar_periodo_simple
from .vagos import _resp_vaga, _periodo_en_respuesta_vago

logger = logging.getLogger(__name__)


def _es_nc_emitida(texto: str) -> bool:
    """Notas de crédito emitidas (comprobante NCR), no créditos pendientes."""
    t = _qt(texto or "").lower()
    # No interceptar consultas de crédito pendiente/cobranza
    if any(k in t for k in ("pendiente", "por cobrar", "deuda", "nos debe")):
        return False
    if any(k in t for k in ("nota de credito", "notas de credito",
                            "nota credito", "notas credito")):
        return True
    if any(k in t for k in (" nc ", "ncr", "nota de cred", "notas de cred")):
        return True
    return False


def _respuesta_nc_emitida_vago(context: dict, max_rows: int,
                                start_time: float,
                                periodo_texto: str = "",
                                pregunta: str = "") -> dict:
    """Notas de crédito (NCR) emitidas, con filtro de periodo y sucursal."""
    hoy_str = __import__("datetime").date.today().isoformat()
    _per = _detectar_periodo_simple(_qt(periodo_texto or pregunta or "").lower())
    if _per:
        _ini_nc, _fin_nc = _per[0].isoformat(), _per[1].isoformat()
        _etq_nc = str(_per[2])
    else:
        from datetime import date
        _hoy = date.today()
        _ini_nc = _hoy.replace(day=1).isoformat()
        _fin_nc = hoy_str
        _etq_nc = "este mes"

    _filtro_nc = (
        f"WHERE f.documen = 'NCR' AND f.estado != 'ANU' "
        f"AND f.fecha BETWEEN %s AND %s "
        f"AND DATE(f.fecha) <= CURDATE()"
    )
    _params = [_ini_nc, _fin_nc]
    if not context.get("is_admin") and context.get("sucursal_id"):
        _filtro_nc += f" AND f.idsucursal = {int(context['sucursal_id'])}"

    _sql_count = (
        "SELECT COUNT(*), COALESCE(SUM(f.total), 0) "
        f"FROM factura f {_filtro_nc}"
    )
    _sql = "\n".join([
        "SELECT TRIM(CONCAT(c.nombre, ' ', COALESCE(c.apellidos, ''))) AS cliente,",
        "       DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS fecha,",
        "       f.serie, f.numero,",
        "       ROUND(f.total, 2) AS total",
        "FROM factura f",
        "LEFT JOIN clientes c ON c.idcliente = f.idcliente",
        _filtro_nc,
        "ORDER BY f.fecha DESC, f.idfactura DESC",
        f"LIMIT {int(max_rows)}",
    ])
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql_count, _params)
            _agg = _cur.fetchone() or (0, 0)
            _n_nc = int(_agg[0] or 0)
            _suma_nc = float(_agg[1] or 0)
            _cols_nc = []
            _filas_nc = []
            if _n_nc:
                _cur.execute(_sql, _params)
                _cols_nc = [d[0] for d in _cur.description]
                _filas_nc = [list(r) for r in _cur.fetchall()]
    except Exception as _e:
        logger.error("NC emitidas: falló la consulta: %s", _e)
        return _resp_vaga(
            "No pude obtener las notas de crédito en este momento. ¿Lo intentamos de nuevo?"
        )

    if not _n_nc:
        return _resp_vaga(
            f"No hay notas de crédito emitidas en {_etq_nc}. ¿Quieres consultar otro periodo?"
        )

    _nota_txt = "nota de crédito" if _n_nc == 1 else "notas de crédito"
    _n_clientes = len({str(f[0] or "").strip() for f in _filas_nc
                       if str(f[0] or "").strip()})
    _txt = (
        f"En {_etq_nc} se emitieron {_n_nc} {_nota_txt} "
        f"por un total de **S/ {_suma_nc:,.2f}**. "
        f"¿{'La' if _n_nc == 1 else 'Las'} quieres ver en tabla?"
    )
    _tarjetas = [
        {"etiqueta": "Total NC",        "valor": f"S/ {_suma_nc:,.2f}", "tono": "rojo"},
        {"etiqueta": "N.\u00b0 notas",  "valor": str(_n_nc),            "tono": "naranja"},
        {"etiqueta": "Clientes",        "valor": str(_n_clientes),      "tono": "azul"},
    ]
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta="notas de credito emitidas",
        sql_generado=_sql_count + "\n" + _sql, estado="OK", categoria="ventas",
        filas_devueltas=_n_nc,
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    if _log and _log > 0:
        crear_conversacion(context["user_id"], _log)
    return {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt,
        "titulo": f"Notas de crédito — {_etq_nc}",
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": _cols_nc, "filas": _filas_nc[:max_rows],
        "total_filas": _n_nc, "totales": {}, "tiene_grafico": False,
        "tarjetas": _tarjetas,
        "log_id": _log,
    }


def _responder_nc_emitida(context, pregunta, accion, max_rows, start_time,
                           _es_reporte_vago, _pend_vago, _ta_vago):
    """F5: notas de crédito emitidas (Python-first, sin Gemini)."""
    if accion or _es_reporte_vago or _pend_vago or not _es_nc_emitida(pregunta):
        return None
    _resp_nc = _respuesta_nc_emitida_vago(
        context, max_rows, start_time,
        _periodo_en_respuesta_vago(pregunta) or "", pregunta)
    _pend_nc = _armar_pendiente_resultado(
        _resp_nc, ["tabla"],
        sujeto="las notas de crédito emitidas", categoria="ventas")
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300],
                     "resumen": _resp_nc.get("respuesta", "")[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_ta_vago,
        pregunta_pendiente=(json.dumps(_pend_nc, ensure_ascii=False) if _pend_nc else None),
    )
    return _resp_nc



def responder_nc_emitida(context, pregunta, accion, max_rows, start_time,
                         es_reporte_vago, pend_vago, ta_vago):
    """F5: notas de crédito emitidas (Python-first, sin Gemini)."""
    return _responder_nc_emitida(
        context, pregunta, accion, max_rows, start_time,
        es_reporte_vago, pend_vago, ta_vago)
