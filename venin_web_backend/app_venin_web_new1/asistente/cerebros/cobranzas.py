"""Detección y respuesta para cobros/cobranzas de clientes."""
import json
import time
import logging
from datetime import datetime
from django.db import connection

from ..audit_logger import log_query, crear_conversacion, upsert_contexto
from ..comun.estado import _armar_pendiente_resultado
from .periodos import _qt, _detectar_periodo_simple, _MESES_NOMBRE, msg_periodo_sin_datos
from .vagos import _resp_vaga, _periodo_en_respuesta_vago

logger = logging.getLogger(__name__)


def _es_cobranza(texto: str) -> bool:
    """Cobros/cobranzas de clientes (no confundir con deuda al crédito)."""
    t = _qt(texto or "").lower()
    if any(k in t for k in ("credito", "crédito")) and any(
            k in t for k in ("pendiente", "por cobrar", "deuda", "deben")):
        return False
    return any(k in t for k in (
        "cuanto cobramos", "cobranzas", "cobranza", "cobramos", "cobro",
        "cobrado", "pagos de clientes",
    ))


def _respuesta_cobranza_vago(context: dict, max_rows: int, start_time: float,
                             periodo: str = "", pregunta: str = "") -> dict:
    """Cobros reales de ingreso + detcajaing, con sucursal y tope de hoy."""
    from datetime import date as _d_cob
    hoy = _d_cob.today()
    _per = _detectar_periodo_simple(periodo) if periodo else None
    if _per:
        _ini, _fin, _etq = _per[0], _per[1], _per[2]
    else:
        _ini, _fin = hoy.replace(day=1), hoy
        _etq = f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
    _fin = min(_fin, hoy)
    _sin_cob = msg_periodo_sin_datos(context, "cobranzas", _ini, _fin)
    if _sin_cob:
        return _resp_vaga(_sin_cob)
    _hasta = ""
    if _fin == hoy and _ini.month == hoy.month and _ini.year == hoy.year:
        _hasta = f" (hasta {hoy.day:02d}/{hoy.month:02d})"
    _suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        _suc = f" AND i.idsucursal = {int(context['sucursal_id'])}"
    _sql = "\n".join([
        "SELECT DATE_FORMAT(i.fecha, '%d/%m/%Y') AS fecha,",
        "       TRIM(CONCAT(COALESCE(c.nombre,''), ' ', COALESCE(c.apellidos,''))) AS cliente,",
        "       ROUND(i.total, 2) AS total_cobrado,",
        "       GROUP_CONCAT(DISTINCT CONCAT(f.serie, '-', f.numero)",
        "                    ORDER BY f.fecha SEPARATOR ', ') AS facturas_cobradas,",
        "       COUNT(DISTINCT d.idfactura) AS comprobantes",
        "FROM ingreso i",
        "JOIN detcajaing d ON d.idingreso = i.idingreso",
        "LEFT JOIN factura f ON f.idfactura = d.idfactura",
        "LEFT JOIN clientes c ON c.idcliente = i.idcliente",
        # Los comprobantes de caja pueden tener habilitado=0 en la BD real;
        # el filtro válido es estado EMI, más sucursal y fecha hasta hoy.
        "WHERE i.estado = 'EMI'",
        f"  AND i.fecha BETWEEN '{_ini.isoformat()}' AND '{_fin.isoformat()}'",
        "  AND DATE(i.fecha) <= CURDATE()" + _suc,
        "GROUP BY i.idingreso, i.fecha, i.total, c.nombre, c.apellidos",
        "ORDER BY i.fecha DESC, i.idingreso DESC",
        f"LIMIT {int(max_rows)}",
    ])
    try:
        with connection.cursor() as _cur_cob:
            _cur_cob.execute(_sql)
            _cols_cob = [d[0] for d in _cur_cob.description]
            _filas_cob = [list(r) for r in _cur_cob.fetchall()]
    except Exception as _e_cob:
        logger.error("cobranza vago: falló la consulta: %s", _e_cob)
        return _resp_vaga("No pude obtener las cobranzas en este momento. ¿Lo intentamos de nuevo?")
    if not _filas_cob:
        return _resp_vaga(
            f"No hay cobranzas registradas en {_etq.lower()}{_hasta} en tu sucursal. "
            "¿Quieres consultar otro periodo?"
        )
    _total_cob = sum(float(f[2] or 0) for f in _filas_cob)
    _n_clientes_cob = len({str(f[1] or "").strip()
                           for f in _filas_cob if str(f[1] or "").strip()})
    _n_cob = len(_filas_cob)
    _txt_cob = (
        f"Cobramos S/ {_total_cob:,.2f} en {_etq.lower()}{_hasta}, en {_n_cob} "
        f"cobranza{'s' if _n_cob != 1 else ''} de {_n_clientes_cob} "
        f"cliente{'s' if _n_clientes_cob != 1 else ''}. ¿Lo quieres en tabla?"
    )
    _titulo_cob = f"Cobranzas de {_etq.lower()}"
    _tarjetas_cob = [
        {"etiqueta": "Total cobrado",  "valor": f"S/ {_total_cob:,.2f}", "tono": "azul"},
        {"etiqueta": "N.\u00b0 cobranzas", "valor": str(_n_cob),          "tono": "verde"},
        {"etiqueta": "Clientes",       "valor": str(_n_clientes_cob),    "tono": "naranja"},
    ]
    _log_cob = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta or "cuanto cobramos este mes",
        sql_generado=_sql, estado="OK", categoria="cobranzas",
        filas_devueltas=_n_cob,
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    if _log_cob and _log_cob > 0:
        crear_conversacion(context["user_id"], _log_cob)
    return {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt_cob,
        "titulo": _titulo_cob,
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": _cols_cob, "filas": _filas_cob,
        "total_filas": _n_cob, "totales": {}, "tiene_grafico": False,
        "tarjetas": _tarjetas_cob,
        "log_id": _log_cob,
    }


def _responder_cobranza(context, pregunta, accion, max_rows, start_time,
                        _es_reporte_vago, _pend_vago, _ta_vago):
    """F6: cobranzas (Python-first, sin Gemini)."""
    if accion or _es_reporte_vago or _pend_vago or not _es_cobranza(pregunta):
        return None
    _resp_cob = _respuesta_cobranza_vago(
        context, max_rows, start_time,
        _periodo_en_respuesta_vago(pregunta) or "", pregunta)
    _pend_cob = _armar_pendiente_resultado(
        _resp_cob, ["tabla"],
        sujeto="las cobranzas", categoria="cobranzas")
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300],
                     "resumen": _resp_cob.get("respuesta", "")[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_ta_vago,
        pregunta_pendiente=(json.dumps(_pend_cob, ensure_ascii=False) if _pend_cob else None),
    )
    return _resp_cob



def responder_cobranza(context, pregunta, accion, max_rows, start_time,
                       es_reporte_vago, pend_vago, ta_vago):
    """F6: cobranzas (Python-first, sin Gemini)."""
    return _responder_cobranza(
        context, pregunta, accion, max_rows, start_time,
        es_reporte_vago, pend_vago, ta_vago)
