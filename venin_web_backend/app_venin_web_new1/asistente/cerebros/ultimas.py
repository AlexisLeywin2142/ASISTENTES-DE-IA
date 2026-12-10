"""
Python-first: "últimas N ventas/compras/clientes".
SQL determinista: el filtro de sucursal va como literal porque sql_guard
no acepta marcadores %s para verificar el aislamiento de no-admin.
"""
import json as _json_global
import logging
import time
from datetime import datetime

from ..audit_logger import log_query, crear_conversacion, upsert_contexto
from ..comun.calculos import calcular_totales_y_kpis
from ..comun.estado import _armar_pendiente_resultado
from .intent import _RE_ULTIMAS_N
from .periodos import _qt

logger = logging.getLogger(__name__)


def _responder_ultimas_n(context, pregunta, contexto_activo, max_rows, start_time):
    """Devuelve la respuesta para «últimas N ventas/compras/clientes» o None."""
    from .. import services as _svc
    _revalidar_y_ejecutar = _svc._revalidar_y_ejecutar

    _m_ultimas = _RE_ULTIMAS_N.match(_qt(pregunta.strip()))
    if not _m_ultimas:
        return None

    _n_txt = _m_ultimas.group("n_antes") or _m_ultimas.group("n_despues")
    _n_explicita = bool(_n_txt)
    _un_n = int(_n_txt) if _n_txt else 10
    _un_n = max(1, min(_un_n, max_rows))
    _un_cat = _m_ultimas.group("categoria").lower()
    _un_sing = _un_cat.rstrip("s")
    _un_suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        _un_suc = f" AND {{alias}}.idsucursal = {int(context['sucursal_id'])}"

    if _un_sing in ("venta", "factura", "boleta", "comprobante"):
        _un_alias = "f"
        _un_doc = (" AND f.documen = 'FAC'" if _un_sing == "factura"
                   else " AND f.documen = 'BOL'" if _un_sing == "boleta"
                   else " AND f.documen IN ('FAC', 'BOL')")
        _un_sql = "\n".join([
            "SELECT DATE_FORMAT(f.fecha, '%d/%m/%Y') AS fecha,",
            "       f.documen AS tipo_comprobante,",
            "       CONCAT(f.serie, '-', LPAD(f.numero, 8, '0')) AS numero_comprobante,",
            "       CONCAT(c.nombre, ' ', COALESCE(c.apellidos, '')) AS cliente,",
            "       f.total AS total",
            "FROM factura f",
            "LEFT JOIN clientes c ON c.idcliente = f.idcliente",
            "WHERE f.estado != 'ANU'"
            + " AND DATE(f.fecha) <= CURDATE()"
            + _un_doc + _un_suc.format(alias=_un_alias),
            "ORDER BY f.fecha DESC, f.idfactura DESC",
            f"LIMIT {_un_n}",
        ])
        _un_categoria = "ventas"
        _un_cat_txt = _un_cat
    elif _un_sing == "compra":
        _un_sql = "\n".join([
            "SELECT DATE_FORMAT(c.fecemi, '%d/%m/%Y') AS fecha,",
            "       pr.razonsocial AS proveedor,",
            "       CONCAT(c.serie, '-', LPAD(c.numero, 8, '0')) AS numero_comprobante,",
            "       c.total AS total",
            "FROM compras c",
            "LEFT JOIN proveedor pr ON pr.idprovee = c.idprovee",
            "WHERE DATE(c.fecemi) <= CURDATE()" + _un_suc.format(alias="c"),
            "ORDER BY c.fecemi DESC, c.idcompra DESC",
            f"LIMIT {_un_n}",
        ])
        _un_categoria = "compras"
        _un_cat_txt = _un_cat
    else:  # clientes: la tabla clientes no tiene columna idsucursal
        _un_sql = "\n".join([
            "SELECT DATE_FORMAT(cl.fecha_crea, '%d/%m/%Y') AS fecha_registro,",
            "       CONCAT(cl.nombre, ' ', COALESCE(cl.apellidos, '')) AS cliente,",
            "       cl.ruc, cl.distrito, cl.idcliente",
            "FROM clientes cl",
            "WHERE DATE(cl.fecha_crea) <= CURDATE()",
            "ORDER BY cl.fecha_crea DESC, cl.idcliente DESC",
            f"LIMIT {_un_n}",
        ])
        _un_categoria = "clientes"
        _un_cat_txt = _un_cat

    try:
        _un_cols, _un_rows = _revalidar_y_ejecutar(_un_sql, context, max_rows)
        _un_rc = len(_un_rows)
        _un_elapsed = round((time.time() - start_time) * 1000, 2)
        _un_es_cliente = _un_cat_txt.startswith("cliente")
        _un_art = "los últimos" if _un_es_cliente else "las últimas"
        if _n_explicita or _un_categoria == "ventas":
            _un_pref = ""
        else:
            _un_pref = ("No indicaste cuántos; te muestro " if _un_es_cliente
                        else "No indicaste cuántas; te muestro ")
        _un_resp = (
            f"{_un_pref}{'Estos son' if _un_es_cliente else 'Estas son'} "
            f"{_un_art} {_un_n} {_un_cat_txt} "
            "(de la más reciente a la más antigua)."
        )
        if _un_cat_txt.startswith("cliente"):
            _un_resp += " La tabla clientes no tiene columna de sucursal, así que no hay filtro por sede."
        if _un_rc == 0:
            _un_resp += " No encontré registros con esos criterios."
        if _un_categoria == "ventas" and not _n_explicita:
            _un_resp += " ¿Quieres ver más o filtrar por fecha?"
        else:
            _un_resp += " ¿Lo quieres también en gráfico o comparado con el periodo anterior?"
        _un_log_id = log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado=_un_sql, estado="OK", filas_devueltas=_un_rc,
            tiempo_ejecucion_ms=_un_elapsed, categoria=_un_categoria,
            resumen=_un_resp,
        )
        if _un_rc > 0 and _un_log_id and _un_log_id > 0:
            crear_conversacion(context["user_id"], _un_log_id)
        _ta_un = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                  if k != "reporte_conv"}
        _un_totales = calcular_totales_y_kpis(_un_cols, _un_rows)
        _pend_un = _armar_pendiente_resultado(
            {"respuesta": _un_resp, "columnas": _un_cols, "filas": _un_rows,
             "total_filas": _un_rc, "totales": _un_totales, "log_id": _un_log_id},
            ["tabla", "grafico", "comparacion"],
            sujeto=f"las últimas {_un_n} {_un_cat_txt}", categoria=_un_categoria)
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _un_resp[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={**_ta_un, "categoria": _un_categoria, "sql": _un_sql,
                         "columnas": _un_cols, "filas_devueltas": _un_rc},
            pregunta_pendiente=(_json_global.dumps(_pend_un, ensure_ascii=False)
                                if _pend_un else None),
        )
        return {
            "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
            "pendiente_resultado": _pend_un,
            "explicacion": f"Últimas {_un_n} {_un_cat_txt}", "respuesta": _un_resp,
            "mostrar": "tabla", "mostrar_tabla": True, "ofrecer_reporte": False,
            "sugerencia": None, "puede_generar_reporte": _un_rc > 0,
            "plantilla_disponible": None,
            "sql": _un_sql if context["is_admin"] else None,
            "columnas": _un_cols, "filas": _un_rows, "total_filas": _un_rc,
            "tiempo_ms": _un_elapsed, "sucursal": context["sucursal_nombre"],
            "max_rows_alcanzado": _un_rc >= max_rows,
            "totales": _un_totales,
            "tiene_grafico": False, "log_id": _un_log_id,
            "columnas_opcionales": [], "preguntas_relacionadas": [],
        }
    except Exception as _e_un:
        logger.warning("Python-first últimas N falló, siguiendo flujo normal: %s", _e_un)
        return None



def responder_ultimas_n(context, pregunta, contexto_activo, max_rows,
                        start_time):
    """«Últimas N ventas/compras/clientes» sin Gemini."""
    return _responder_ultimas_n(
        context, pregunta, contexto_activo, max_rows, start_time)
