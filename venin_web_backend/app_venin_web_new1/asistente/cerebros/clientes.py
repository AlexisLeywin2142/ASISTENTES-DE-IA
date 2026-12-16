"""Deteccion de preguntas sobre clientes (conteo y clientes nuevos)."""
import json as _json_global
import logging
import re as _re
import time
from datetime import date, datetime
from django.db import connection

from ..audit_logger import (log_query, crear_conversacion, actualizar_conversacion,
                             upsert_contexto)
from ..comun.diseno import construir_vista_previa
from ..comun.calculos import calcular_totales_y_kpis
from ..comun.estado import (_armar_pendiente_resultado,
                            _PENDIENTE_CLIENTES_NUEVOS_HANDLER)
from .periodos import (
    _qt, _rango_desde_etiqueta, _HISTORIAL_DESDE, _MESES_NOMBRE,
    _anio_solicitado, _es_anio, _detectar_periodo_simple,
)
from .vagos import _periodo_en_respuesta_vago, _resp_vaga, _es_mejores_clientes
from .local import _es_ranking_clientes
from .intent import _pregunta_periodo_vago
from .helpers import (
    _ids_y_rucs_desde_pendiente, _periodo_del_pendiente,
    serialize_cell_value, _construir_lista_ranking,
    _fecha_ddmmaaaa, _construir_tarjetas, _detectar_limite_pedido,
)

logger = logging.getLogger(__name__)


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


def _respuesta_clientes_tengo(context: dict, pregunta: str,
                              start_time: float) -> dict:
    """Conteo directo de clientes/empresas, sin pedir periodo ni ofrecer tabla."""
    from .. import services as _svc
    _revalidar_y_ejecutar = _svc._revalidar_y_ejecutar
    _elapsed = round((time.time() - start_time) * 1000, 2)
    _es_empresa = "empresa" in _qt(pregunta or "").lower()
    _solo_empresa = " AND CHAR_LENGTH(COALESCE(c.ruc,'')) = 11" if _es_empresa else ""
    if context.get("is_admin"):
        sql = ("SELECT COUNT(*) AS total_clientes FROM clientes c WHERE 1=1"
               + _solo_empresa)
        base = "registrados en el directorio"
    else:
        _sid = int(context["sucursal_id"])
        sql = "\n".join([
            "SELECT COUNT(DISTINCT c.idcliente) AS total_clientes",
            "FROM clientes c",
            "WHERE EXISTS (",
            "  SELECT 1 FROM factura f WHERE f.idcliente = c.idcliente",
            "  AND f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
            f"  AND f.idsucursal = {_sid} AND DATE(f.fecha) <= CURDATE()",
            ")" + _solo_empresa,
        ])
        base = f"con compras en tu sucursal ({context.get('sucursal_nombre') or ''})"
    _cols, _filas = _revalidar_y_ejecutar(sql, context, 1, pregunta)
    n = int(_filas[0][0]) if _filas else 0
    if _es_empresa:
        texto = (
            f"Tienes **{n} empresas** {base}. "
            "¿Quieres ver sus nombres o las que más compraron?"
        )
    else:
        texto = (
            f"Tienes **{n} clientes** {base}. "
            "¿Quieres ver el listado o los que más compraron?"
        )
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=sql, estado="OK", filas_devueltas=1,
        tiempo_ejecucion_ms=_elapsed, categoria="conteo", resumen=texto,
    )
    return {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "respuesta": texto, "explicacion": "Total de clientes",
        "mostrar": "texto", "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": ["Total de clientes"], "filas": [[n]], "total_filas": 1,
        "totales": {}, "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "log_id": _log, "tiempo_ms": _elapsed,
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "opciones": None,
    }


def _respuesta_clientes_nuevos(context: dict, pregunta: str, inicio, fin,
                               etiqueta: str, start_time: float,
                               max_rows: int = 500,
                               con_grafico: bool = False) -> dict:
    """Lista de clientes cuya primera compra en la sucursal cae en el periodo.

    La respuesta trae la lista (no solo el conteo). Las columnas visibles son
    RUC/DNI, cliente, fecha de primera compra, comprobante, monto de esa
    primera compra y total comprado en el periodo. También se guardan columnas
    ocultas (dirección, teléfono e idcliente) para los seguimientos «sus datos».
    """
    from .. import services as _svc
    _revalidar_y_ejecutar = _svc._revalidar_y_ejecutar
    _elapsed = round((time.time() - start_time) * 1000, 2)
    # Clientes nuevos se miden por primera compra (tabla factura): usar rango de ventas.
    from .periodos import msg_periodo_sin_datos as _msg_psd_cn
    _sin_cn = _msg_psd_cn(context, "ventas", inicio, fin)
    if _sin_cn:
        return _resp_vaga(_sin_cn)
    _limite = max(1, min(int(max_rows or 500), 500))
    _suc_f = ""
    _suc_sub = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        _sid = int(context["sucursal_id"])
        _suc_f = (f"\n  AND fp.idsucursal = {_sid}"
                  f"\n  AND f.idsucursal = {_sid}")
        _suc_sub = f"\n      AND f2.idsucursal = {_sid}"
    sql = "\n".join([
        "SELECT",
        "  COALESCE(NULLIF(c.ruc,''), NULLIF(c.documento,''), '') AS ruc_dni,",
        "  TRIM(CONCAT_WS(' ', NULLIF(c.nombre,''), NULLIF(c.apellidos,''))) AS cliente,",
        "  fp.fecha AS fecha_primera_compra,",
        "  CONCAT(fp.documen, ' ', fp.serie, '-', fp.numero) AS comprobante,",
        "  ROUND(fp.total,2) AS monto_primera_compra,",
        "  ROUND(SUM(f.total),2) AS total_comprado_periodo,",
        "  COALESCE(c.direccion,'') AS direccion,",
        "  COALESCE(c.telefono,'') AS telefono,",
        "  c.idcliente AS idcliente",
        "FROM factura fp",
        "JOIN clientes c ON c.idcliente = fp.idcliente",
        "JOIN factura f ON f.idcliente = c.idcliente",
        "WHERE fp.estado != 'ANU' AND fp.documen IN ('FAC','BOL')" + _suc_f,
        f"  AND fp.fecha BETWEEN '{inicio.isoformat()}' AND '{fin.isoformat()}'",
        "  AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')" + _suc_f,
        f"  AND f.fecha BETWEEN '{inicio.isoformat()}' AND '{fin.isoformat()}'",
        "  AND fp.idfactura = (",
        "    SELECT f2.idfactura FROM factura f2",
        "    WHERE f2.idcliente = c.idcliente",
        "      AND f2.estado != 'ANU' AND f2.documen IN ('FAC','BOL')" + _suc_sub,
        "    ORDER BY f2.fecha ASC, f2.idfactura ASC",
        "    LIMIT 1",
        "  )",
        "GROUP BY c.idcliente, c.nombre, c.apellidos, c.ruc, c.documento,",
        "         c.direccion, c.telefono, fp.fecha, fp.documen, fp.serie,",
        "         fp.numero, fp.total",
        "ORDER BY fp.fecha, c.idcliente",
        f"LIMIT {_limite}",
    ])
    try:
        _cols_full, _filas_full = _revalidar_y_ejecutar(sql, context, _limite, pregunta)
    except Exception as _e_cn:
        logger.error("clientes nuevos: falló la consulta: %s", _e_cn)
        return _resp_vaga(
            "No pude obtener los clientes nuevos en este momento. "
            "¿Lo intentamos de nuevo?"
        )
    _cols = _cols_full[:6]
    _filas = [list(fila[:6]) for fila in _filas_full]
    n = len(_filas)
    _base = (
        f"El directorio no asocia clientes a sucursales, así que cuento como "
        "ganados los que hicieron su primera compra en tu sucursal en ese periodo."
    )
    if n:
        _pag = ("¿Lo quieres en tabla o comparado con el periodo anterior?"
                if con_grafico else
                "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?")
        texto = (
            f"Ganaste {n} cliente{'s' if n != 1 else ''} nuevo"
            f"{'s' if n != 1 else ''} del {inicio.day:02d}/{inicio.month:02d} "
            f"al {fin.day:02d}/{fin.month:02d} ({etiqueta}). {_base} {_pag}"
        )
    else:
        texto = (
            f"No hay clientes nuevos del {inicio.day:02d}/{inicio.month:02d} "
            f"al {fin.day:02d}/{fin.month:02d} ({etiqueta}). {_base} "
            "¿Quieres probar con otro periodo?"
        )
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=sql, estado="OK", filas_devueltas=n,
        tiempo_ejecucion_ms=_elapsed, categoria="clientes_nuevos", resumen=texto,
    )
    _filtros = {
        "tipo": "primera_compra_en_periodo",
        "estado": "distinto de ANU",
        "documen": ["FAC", "BOL"],
        "sucursal_id": context.get("sucursal_id"),
        "sucursal_nombre": context.get("sucursal_nombre") or "",
    }
    if context.get("is_admin"):
        _filtros["sucursal_id"] = None
    _lista_ranking_cn = _construir_lista_ranking(
        f"Clientes nuevos — {etiqueta}",
        ["Cliente", "Primera compra"],
        [[str(_f[1] or "").strip() or "Cliente", _fecha_ddmmaaaa(_f[2])]
         for _f in _filas[:20]],
    ) if n else None
    _tarjetas_cn = _construir_tarjetas("clientes_nuevos", _cols, _filas, {})
    return {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "respuesta": texto, "explicacion": "Clientes nuevos en el periodo",
        "mostrar": "texto", "mostrar_tabla": False,
        "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": _cols, "filas": _filas, "total_filas": n,
        "columnas_completas": _cols_full, "filas_completas": _filas_full,
        "idclientes": [fila[-1] for fila in _filas_full],
        "sql": sql, "categoria": "clientes_nuevos",
        "periodo": etiqueta, "periodo_etiqueta": etiqueta,
        "fecha_inicio": inicio.isoformat(), "fecha_fin": fin.isoformat(),
        "filtros": _filtros,
        "totales": {}, "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "log_id": _log, "tiempo_ms": _elapsed,
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": n >= _limite, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "opciones": None,
        "lista_ranking": _lista_ranking_cn,
        "tarjetas": _tarjetas_cn,
    }


def _respuesta_top_clientes_vago(context: dict, max_rows: int, start_time: float,
                                 periodo: str = "", con_grafico: bool = False,
                                 tipo_grafico: str = "barras",
                                 por_cantidad: bool = False,
                                 limite: int = 10) -> dict:
    """Top de clientes por MONTO o por NÚMERO de compras.

    con_grafico=True entrega YA el gráfico (el usuario lo pidió en un turno
    anterior). Sin periodo, nunca se suma todo el historial en silencio: se
    dice explícitamente desde qué fecha se está contando.
    """
    from .. import services as _svc
    _pdf_cortar = _svc._pdf_cortar
    _hoy = date.today()
    # La etiqueta del pendiente puede ser "Desde el 01/07/2026 hasta hoy";
    # no debe reinterpretarse como "hoy".
    _per = _detectar_periodo_simple(_qt(periodo or "").lower()) if periodo else None
    _periodo_txt = _qt(periodo or "").lower()
    if _periodo_txt and "historial" not in _periodo_txt and any(
            k in _periodo_txt for k in ("ano", "año", "anio")):
        _anio_tc = _anio_solicitado(_periodo_txt)
        if _anio_tc:
            _fin_tc = _hoy if _anio_tc == _hoy.year else date(_anio_tc, 12, 31)
            _per = (date(_anio_tc, 1, 1), _fin_tc, f"año {_anio_tc}", "año")
    if periodo and ("01/07/2026" in periodo or "historial" in periodo.lower()):
        _per = (_HISTORIAL_DESDE, _hoy, "Desde el 01/07/2026 hasta hoy", "historial")
    _es_historial = bool(_per and _per[3] == "historial")
    if _per:
        _ini, _fin = _per[0], _per[1]
        _etq = (f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
                if _per[2] == "este mes" else _per[2])
    else:
        _ini, _fin = _HISTORIAL_DESDE, _hoy
        _etq = "Desde el 01/07/2026 hasta hoy"
        _es_historial = True
    _hasta = ""
    if _fin >= _hoy and not _es_historial:
        _fin = _hoy
        _hasta = f" (hasta {_hoy.day:02d}/{_hoy.month:02d})"
    # Humanizar etiquetas relativas a nombre concreto de periodo
    _en_etq = "en "
    if _per:
        import calendar as _cal_etq
        _ult_etq = _cal_etq.monthrange(_ini.year, _ini.month)[1]
        if (_ini.day == 1 and _ini.month == _fin.month
                and _ini.year == _fin.year and _fin.day == _ult_etq):
            # Mes completo pasado: "mes pasado" → "noviembre 2026"
            _etq = f"{_MESES_NOMBRE[_ini.month - 1].lower()} {_ini.year}"
        elif _etq.startswith("año "):
            # "año 2026" → "2026"
            _etq = _etq[4:]
        if _ini == _fin:
            # Día único: "hoy (DD/MM)" sin preposición "en"
            _etq = (f"hoy ({_ini.day:02d}/{_ini.month:02d})"
                    if _ini == _hoy else f"el {_ini.day:02d}/{_ini.month:02d}/{_ini.year}")
            _hasta = ""
            _en_etq = ""
    _sql = (
        "SELECT COALESCE(c.nombre,'') AS nombre, COALESCE(c.apellidos,'') AS apellidos, "
        "COUNT(*) AS comprobantes, ROUND(SUM(f.total),2) AS total_comprado, "
        "c.idcliente AS idcliente "
        "FROM factura f JOIN clientes c ON c.idcliente = f.idcliente "
        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL') "
        "AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()"
    )
    _params = [_ini.isoformat(), _fin.isoformat()]
    if not context.get("is_admin") and context.get("sucursal_id"):
        _sql += " AND f.idsucursal = %s"
        _params.append(context["sucursal_id"])
    _orden = ("ORDER BY comprobantes DESC, total_comprado DESC, c.idcliente"
              if por_cantidad else
              "ORDER BY total_comprado DESC, comprobantes DESC, c.idcliente")
    _lim_tc = max(1, min(int(limite or 10), 50))
    _sql += f" GROUP BY c.idcliente, c.nombre, c.apellidos {_orden} LIMIT {_lim_tc}"
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _params)
            _filas = _cur.fetchall()
    except Exception as _e_tc:
        logger.error("top clientes vago: falló la consulta: %s", _e_tc)
        return _resp_vaga("No pude obtener los clientes en este momento. ¿Lo intentamos de nuevo?")
    if not _filas:
        return _resp_vaga(
            f"No hay clientes con compras {_en_etq}{_etq}{_hasta} en tu sucursal. "
            "¿Quieres probar con otro periodo?"
        )
    _encabezado = ("clientes que hicieron más compras" if por_cantidad
                   else "clientes que más compraron")
    _prefijo = (
        f"Desde el 01/07/2026 hasta hoy, los {_encabezado} son:"
        if _es_historial else f"Los {_encabezado} {_en_etq}{_etq}{_hasta} son:"
    )
    _pag = ("¿Lo quieres en tabla o comparado con el periodo anterior?" if con_grafico
            else "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?")
    _total_monto = sum(float(f[3] or 0) for f in _filas)
    _total_compras = sum(int(f[2] or 0) for f in _filas)
    _de_periodo = (
        "desde el 01/07/2026 hasta hoy"
        if _es_historial else f"{_en_etq}{_etq}{_hasta}".strip()
    )
    _txt = (
        f"Los {len(_filas)} {_encabezado} {_de_periodo} generaron "
        f"**S/ {_total_monto:,.2f}** en {_total_compras} compras. "
        + _pag
    )
    if limite == 1 and _filas:
        _nombre1 = " ".join(
            str(x or "").strip() for x in (_filas[0][0], _filas[0][1])
        ).strip() or "Cliente"
        _monto1 = float(_filas[0][3] or 0)
        _compras1 = int(_filas[0][2] or 0)
        _verbo1 = "que hizo más compras" if por_cantidad else "que más compró"
        _periodo1 = f"{_en_etq}{_etq}{_hasta}".strip() or "en el periodo"
        _txt = (
            f"El cliente {_verbo1} {_periodo1} fue **{_nombre1}**, "
            f"con **S/ {_monto1:,.2f}** "
            f"en {_compras1} compra{'s' if _compras1 != 1 else ''}. "
            "¿Lo quieres en tabla o ver su detalle?"
        )
    _nombre_top = " ".join(
        str(x or "").strip() for x in (_filas[0][0], _filas[0][1])
    ).strip() or "Cliente"
    _monto_top = float(_filas[0][3] or 0)
    _tarjetas_tc = [
        {"etiqueta": "Cliente N.º 1", "valor": _pdf_cortar(_nombre_top, 18),
         "detalle": f"S/ {_monto_top:,.2f}", "principal": True},
        {"etiqueta": "Total", "valor": f"S/ {_total_monto:,.2f}"},
        {"etiqueta": "Compras", "valor": f"{_total_compras:,}"},
    ]
    _nombre_cli = lambda f: (" ".join(str(x or "").strip() for x in (f[0], f[1])).strip()
                              or "Cliente")
    _filas_rank = (
        [[_nombre_cli(f), str(int(f[2] or 0)), f"S/ {float(f[3] or 0):,.2f}"]
         for f in _filas]
        if por_cantidad else
        [[_nombre_cli(f), f"S/ {float(f[3] or 0):,.2f}", str(int(f[2] or 0))]
         for f in _filas]
    )
    _lista_ranking_tc = _construir_lista_ranking(
        _encabezado.capitalize(),
        ["Cliente", "Compras", "Total"] if por_cantidad else ["Cliente", "Total", "Compras"],
        _filas_rank,
    ) if _filas else None
    _log_tc = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=f"clientes que mas compran {periodo}",
        sql_generado=_sql, estado="OK", categoria="clientes",
        filas_devueltas=len(_filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    _resp = {
        "success": True, "tipo_respuesta": "consulta", "respuesta": _txt,
        "mostrar": "grafico" if con_grafico else "texto",
        "mostrar_tabla": False, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": ["Cliente", "Apellidos", "comprobantes", "total_comprado"],
        "columnas_completas": ["Cliente", "Apellidos", "comprobantes",
                               "total_comprado", "idcliente"],
        "filas": [list(r[:4]) for r in _filas[:max_rows]],
        "filas_completas": [list(r) for r in _filas],
        "idclientes": [r[4] for r in _filas],
        "total_filas": len(_filas), "totales": {}, "tiene_grafico": con_grafico,
        "grafico_solicitado": con_grafico, "log_id": _log_tc,
        "sql": _sql, "categoria": "clientes", "periodo": _etq,
        "periodo_etiqueta": _etq, "fecha_inicio": _ini.isoformat(),
        "fecha_fin": _fin.isoformat(),
        "filtros": {
            "tipo": "top_clientes", "estado": "distinto de ANU",
            "documen": ["FAC", "BOL"],
            "orden": "comprobantes" if por_cantidad else "total_comprado",
            "sucursal_id": (None if context.get("is_admin")
                            else context.get("sucursal_id")),
        },
        "lista_ranking": _lista_ranking_tc,
        "tarjetas": _tarjetas_tc,
    }
    if con_grafico:
        # Los nombres de cliente van en barras horizontales (ver _prepararSerieBarra).
        _resp["grafico_tipo"] = ("lineas" if str(tipo_grafico).lower() in ("lineas", "lineal")
                                 else "barras_h")
    _armar_pendiente_resultado(
        _resp,
        ["tabla", "comparacion"] if con_grafico else ["tabla", "grafico", "comparacion"],
        sujeto="los clientes que más compraron", categoria="clientes",
    )
    return _resp


def _respuesta_lista_nombres(context: dict, categoria: str, pregunta: str,
                             start_time: float) -> dict:
    """Lista numerada de TODOS los nombres (máx. 50), sin tabla de datos."""
    from .. import services as _svc
    _tabla_desde_opciones = _svc._tabla_desde_opciones
    _opciones_struct = _svc._opciones_struct
    _params = []
    if categoria in ("empresas", "clientes", "personas"):
        _where = "WHERE 1=1"
        if categoria == "empresas":
            _where += " AND CHAR_LENGTH(COALESCE(c.ruc,'')) = 11"
        elif categoria == "personas":
            _where += (" AND (CHAR_LENGTH(COALESCE(c.ruc,'')) != 11"
                       " OR c.ruc IS NULL OR c.ruc = '')")
        if not context.get("is_admin") and context.get("sucursal_id"):
            _where += (
                " AND EXISTS (SELECT 1 FROM factura f WHERE f.idcliente = c.idcliente"
                " AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')"
                " AND f.idsucursal = %s AND DATE(f.fecha) <= CURDATE())"
            )
            _params.append(context["sucursal_id"])
        _base = ("FROM clientes c " + _where)
        _sql = (
            "SELECT TRIM(CONCAT_WS(' ', NULLIF(c.nombre,''), NULLIF(c.apellidos,''))) "
            "AS nombre " + _base + " ORDER BY nombre LIMIT 51"
        )
        _sql_count = "SELECT COUNT(*) " + _base
        _etiqueta = ("empresas" if categoria == "empresas"
                     else "personas" if categoria == "personas"
                     else "clientes")
    elif categoria == "proveedores":
        _sql = "SELECT razonsocial AS nombre FROM proveedor ORDER BY razonsocial LIMIT 51"
        _sql_count = "SELECT COUNT(*) FROM proveedor"
        _etiqueta = "proveedores"
    else:
        _sql = "SELECT nombre FROM articulos ORDER BY nombre LIMIT 51"
        _sql_count = "SELECT COUNT(*) FROM articulos"
        _etiqueta = "productos"
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _params)
            _filas = _cur.fetchall()
            _cur.execute(_sql_count, _params)
            _total = int((_cur.fetchone() or [0])[0])
    except Exception as _e_ln:
        logger.error("lista de nombres: falló la consulta: %s", _e_ln)
        return _resp_vaga("No pude obtener los nombres en este momento. ¿Lo intentamos de nuevo?")
    _items = [[str(f[0] or "")] for f in _filas[:50]]
    _resto = _total > 50
    _articulo = "las" if _etiqueta in ("empresas", "personas") else "los"
    _txt = f"Estos son los nombres de {_articulo} {_etiqueta}:"
    if _resto:
        _txt += (f"\nMostrando los primeros 50 de **{_total} {_etiqueta}**. "
                 "¿Quieres el resto o filtrar?")
    else:
        _txt += f"\nTotal: **{_total} {_etiqueta}**."
    _resp = _resp_vaga(_txt, _tabla_desde_opciones(_items, intro=""),
                       _opciones_struct(_items, intro=""))
    # Estas filas son registros reales, no opciones de un menú: sirven para
    # ofrecer el documento y para convertirlas en PDF/Excel después.
    _resp["_datos_tabla"] = True
    # Una lista de nombres no se compara ni se grafica: solo se ofrece el
    # documento (o pedir otra cosa).
    _resp["_solo_lista"] = True
    _resp["titulo"] = f"Nombres de {_etiqueta}"
    log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=_sql, estado="OK", categoria="conversacion",
        filas_devueltas=len(_filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    return _resp


def _es_lista_detallada_clientes(texto: str) -> bool:
    """«lista de todos los clientes con sus datos» (nombre, RUC/DNI, etc.)."""
    t = _qt(texto or "").lower()
    if "cliente" not in t and "directorio" not in t:
        return False
    # Nunca debe activarse en pedidos de modificación/eliminación: esos casos
    # los bloquea el guard de solo lectura antes de llegar aquí.
    if any(k in t for k in (
            "elimina", "eliminar", "borra", "borrar", "delete", "drop",
            "insert", "update", "actualiza", "actualizar", "modifica",
            "modificar", "truncat", "crea ", "crear ", "registra ")):
        return False
    if any(k in t for k in ("cuantos", "cuantas", "cuántos", "cuántas")):
        return False
    _pide_datos = any(k in t for k in (
        "sus datos", "con datos", "datos", "informacion", "información",
        "directorio", "ruc", "dni", "telefono", "teléfono", "direccion",
        "dirección"))
    _pide_lista = any(k in t for k in (
        "lista", "listado", "todos", "todas", "directorio"))
    return bool(_pide_datos and _pide_lista)


def _responder_lista_detallada_clientes(context: dict, pregunta: str,
                                        start_time: float):
    """Tabla de TODOS los clientes con nombre, RUC/DNI, dirección y teléfono."""
    if not _es_lista_detallada_clientes(pregunta):
        return None
    _where = "WHERE 1=1"
    _params = []
    if not context.get("is_admin") and context.get("sucursal_id"):
        _where += (
            " AND EXISTS (SELECT 1 FROM factura f WHERE f.idcliente = c.idcliente"
            " AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')"
            " AND f.idsucursal = %s AND DATE(f.fecha) <= CURDATE())"
        )
        _params.append(context["sucursal_id"])
    _sql = "\n".join([
        "SELECT TRIM(CONCAT_WS(' ', NULLIF(c.nombre,''), NULLIF(c.apellidos,''))) AS cliente,",
        "  COALESCE(c.ruc,'') AS ruc_dni,",
        "  COALESCE(c.direccion,'') AS direccion,",
        "  COALESCE(c.telefono,'') AS telefono",
        "FROM clientes c " + _where,
        "ORDER BY cliente LIMIT 500",
    ])
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _params)
            _filas = [list(r) for r in _cur.fetchall()]
    except Exception as _e:
        logger.error("lista detallada de clientes: falló la consulta: %s", _e)
        return None
    _elapsed = round((time.time() - start_time) * 1000, 2)
    _n = len(_filas)
    _texto = (
        f"Estos son los **{_n} clientes** registrados con sus datos "
        "(nombre, RUC/DNI, dirección y teléfono)."
    )
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=_sql, estado="OK", categoria="clientes",
        filas_devueltas=_n, tiempo_ejecucion_ms=_elapsed, resumen=_texto,
    )
    return {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "respuesta": _texto, "explicacion": "Listado de clientes con sus datos",
        "mostrar": "tabla", "mostrar_tabla": True, "ofrecer_reporte": False,
        "sugerencia": None, "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": ["Cliente", "RUC/DNI", "Dirección", "Teléfono"],
        "filas": _filas, "total_filas": _n, "totales": {},
        "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "log_id": _log, "tiempo_ms": _elapsed,
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": _n >= 500, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "opciones": None,
        "categoria": "clientes", "titulo": "Clientes con sus datos",
        "_datos_tabla": True, "_solo_lista": True,
    }


def _tabla_detallada_clientes(context: dict, ids, rucs, ini=None, fin=None):
    """Tabla detallada de LOS MISMOS clientes, sin fechas futuras."""
    ids = list(dict.fromkeys(int(v) for v in ids if str(v).isdigit()))[:100]
    rucs = list(dict.fromkeys(str(v).strip() for v in rucs if str(v).strip()))[:100]
    if not ids and not rucs:
        return [], [], ""
    _cond, _cond_params = [], []
    if ids:
        _cond.append("c.idcliente IN (" + ",".join(["%s"] * len(ids)) + ")")
        _cond_params.extend(ids)
    if rucs:
        _cond.append("(c.ruc IN (" + ",".join(["%s"] * len(rucs)) + ")"
                     " OR c.documento IN (" + ",".join(["%s"] * len(rucs)) + "))")
        _cond_params.extend(rucs)
        _cond_params.extend(rucs)
    # Los parámetros del JOIN van antes en el SQL (sucursal/fecha) que los del
    # WHERE (ids/rucs): respetar ese orden evita filtrar por valores cruzados.
    _join, _join_params = "", []
    if not context.get("is_admin") and context.get("sucursal_id"):
        _join += " AND f.idsucursal = %s"
        _join_params.append(int(context["sucursal_id"]))
    if ini and fin:
        _join += " AND DATE(f.fecha) BETWEEN %s AND %s"
        _join_params.extend([str(ini)[:10], str(fin)[:10]])
    _params = _join_params + _cond_params
    _sql = "\n".join([
        "SELECT COALESCE(c.ruc,'') AS ruc_dni,",
        "  CASE WHEN c.tip_iden = '6' OR CHAR_LENGTH(COALESCE(c.ruc,'')) = 11",
        "       THEN 'Empresa'",
        "       WHEN c.tip_iden = '1' OR CHAR_LENGTH(COALESCE(c.ruc,'')) = 8",
        "       THEN 'Persona' ELSE COALESCE(c.tip_iden,'') END AS tipo,",
        "  TRIM(CONCAT_WS(' ',NULLIF(c.nombre,''),NULLIF(c.apellidos,''))) AS cliente,",
        "  COALESCE(c.direccion,'') AS direccion,",
        "  COALESCE(c.telefono,'') AS telefono,",
        "  COUNT(f.idfactura) AS num_compras,",
        "  ROUND(COALESCE(SUM(f.total),0),2) AS monto,",
        # %% para que cursor.execute no interprete %d/%m como parámetros.
        "  DATE_FORMAT(MAX(f.fecha),'%%d/%%m/%%Y') AS ultima_compra",
        "FROM clientes c",
        "LEFT JOIN factura f ON f.idcliente = c.idcliente",
        "  AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')",
        "  AND DATE(f.fecha) <= CURDATE()" + _join,
        "WHERE (" + " OR ".join(_cond) + ")",
        "GROUP BY c.idcliente, c.ruc, c.tip_iden, c.nombre, c.apellidos,",
        "  c.direccion, c.telefono",
        "ORDER BY monto DESC, num_compras DESC LIMIT 100",
    ])
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _params)
            _filas = [[serialize_cell_value(v) for v in r]
                      for r in _cur.fetchall()]
    except Exception as _e_td:
        logger.error("tabla detallada de clientes: %s", _e_td)
        return [], [], _sql
    return ["RUC/DNI", "tipo", "cliente", "dirección", "teléfono",
            "N° compras", "monto", "última compra"], _filas, _sql


def _reporte_desde_pendiente_clientes(pendiente: dict, pregunta: str,
                                      context: dict, start_time: float,
                                      tema_activo: dict | None = None) -> dict | None:
    """Vista previa de solo lectura a partir del último resultado de clientes."""
    _ids, _rucs = _ids_y_rucs_desde_pendiente(pendiente)
    _ini, _fin, _etq = _periodo_del_pendiente(pendiente, tema_activo, pregunta)
    _cols, _filas, _sql = _tabla_detallada_clientes(context, _ids, _rucs, _ini, _fin)
    if not _filas:
        return None
    _resumen = _resumen_detallado_clientes(_filas, _etq)
    _titulo = f"Datos de clientes ({_etq})"
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=_sql, estado="OK", categoria="clientes",
        filas_devueltas=len(_filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        explicacion=_titulo, resumen=_resumen,
    )
    _conv_id = crear_conversacion(context["user_id"], _log) if _log else None
    _diseno = {
        "titulo": _titulo, "columnas": list(_cols),
        "secciones": {"tabla": True, "resumen": True, "kpis": False,
                      "totales": False, "grafico": False},
        "tipo_grafico": "ninguno",
    }
    if _conv_id:
        actualizar_conversacion(_conv_id, estado="vista_previa", diseno=_diseno)
    _vista = construir_vista_previa(
        _diseno, _cols, _filas, calcular_totales_y_kpis(_cols, _filas), _resumen)
    _ta = {k: v for k, v in (tema_activo or {}).items() if k != "reporte_conv"}
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300], "resumen": _resumen[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_ta, pregunta_pendiente=None,
    )
    return {
        "success": True, "tipo_respuesta": "vista_previa",
        "reporte_conv_vp": True,
        "respuesta": "Puedes descargarlo en PDF o Excel desde la vista previa.",
        "vista_previa": _vista,
        "modo_editor": False, "solo_lectura": True,
        "puede_generar_reporte": False, "sugerencia": None,
        "plantilla_disponible": None,
        "columnas": [], "filas": [], "total_filas": len(_filas),
        "totales": {}, "tiene_grafico": False,
        "log_id": _log,
    }


# ── Cerebro del bloque "clientes" de flujo_principal ─────────────────────────

def _pendiente_clientes_nuevos(pendiente_raw):
    """Devuelve el pendiente si pertenece al handler de clientes nuevos."""
    if not pendiente_raw:
        return None
    try:
        _cand_cn = _json_global.loads(pendiente_raw)
    except (TypeError, ValueError):
        return None
    if (isinstance(_cand_cn, dict)
            and _cand_cn.get("handler") == _PENDIENTE_CLIENTES_NUEVOS_HANDLER):
        return _cand_cn
    return None


def detectar_clientes(pregunta, accion, pendiente_raw, pend_intencion,
                      grafico_vago_resuelto=""):
    """True si el bloque de clientes debe responder (mismas guardas de antes)."""
    if (_pendiente_clientes_nuevos(pendiente_raw)
            and not accion and not pend_intencion):
        return True
    if _es_lista_detallada_clientes(pregunta):
        return True
    if _es_clientes_tengo(pregunta) and not accion and not pend_intencion:
        return True
    if _es_clientes_nuevos(pregunta) and not accion and not pend_intencion:
        return True
    return False


def responder_clientes(context, pregunta, start_time, max_rows, accion,
                       _pend_raw_pend=None, _pend_intencion=None,
                       _grafico_vago_resuelto="", _ta_int=None):
    """Bloque de clientes movido tal cual desde ``flujo_principal``."""
    _ta_int = _ta_int or {}
    # ── Clientes nuevos: el usuario todavía no eligió el periodo ──────────────
    _pend_clientes_nuevos = _pendiente_clientes_nuevos(_pend_raw_pend)
    if _pend_clientes_nuevos and not accion and not _pend_intencion:
        _per_cn = _periodo_en_respuesta_vago(pregunta)
        _rango_cn = _rango_desde_etiqueta(_per_cn)
        if _rango_cn:
            _ini_cn, _fin_cn, _etq_cn = _rango_cn
            _con_grafico_cn = bool(
                _grafico_vago_resuelto
                or any(k in _qt(pregunta).lower() for k in (
                    "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
            )
            _resp_cn = _respuesta_clientes_nuevos(
                context, pregunta, _ini_cn, _fin_cn, _etq_cn, start_time,
                max_rows, _con_grafico_cn)
            if _con_grafico_cn and _resp_cn.get("columnas") and _resp_cn.get("filas"):
                _resp_cn["mostrar"] = "grafico"
                _resp_cn["tiene_grafico"] = True
                _resp_cn["grafico_tipo"] = (
                    "lineas" if str(_grafico_vago_resuelto).lower() in ("lineas", "lineal")
                    else "barras_h")
                _resp_cn["grafico_solicitado"] = True
            _ta_cn = _tema_activo_clientes_nuevos(_ta_int, _resp_cn)
            _pend_cn = _resp_cn.get("pendiente_resultado") or _armar_pendiente_resultado(
                _resp_cn, ["tabla", "comparacion"] if _con_grafico_cn
                else ["tabla", "grafico", "comparacion"],
                sujeto="los clientes nuevos", categoria="clientes_nuevos")
            upsert_contexto(context["user_id"], nuevo_turno={
                "pregunta": pregunta[:300],
                "resumen": _resp_cn.get("respuesta", "")[:300],
                "ts": datetime.now().isoformat(),
            }, tema_activo=_ta_cn,
                pregunta_pendiente=(_json_global.dumps(_pend_cn, ensure_ascii=False)
                                    if _pend_cn else None))
            return _resp_cn
        _txt_cn, _tbl_cn, _ops_cn = _pregunta_periodo_vago("clientes", "nuevos")
        return _resp_vaga(_txt_cn, _tbl_cn, _ops_cn)

    # ── Lista detallada de clientes (nombre, RUC/DNI, dirección, teléfono) ────
    _r_lista_det = _responder_lista_detallada_clientes(context, pregunta, start_time)
    if _r_lista_det is not None:
        return _r_lista_det

    # ── Conteo directo de clientes (sin periodo, sin tabla de una fila) ───────
    if _es_clientes_tengo(pregunta) and not accion and not _pend_intencion:
        return _respuesta_clientes_tengo(context, pregunta, start_time)

    # ── Clientes ganados/nuevos: siempre con periodo y base explicada ─────────
    if _es_clientes_nuevos(pregunta) and not accion and not _pend_intencion:
        _per_cn2 = _periodo_en_respuesta_vago(pregunta)
        _rango_cn2 = _rango_desde_etiqueta(_per_cn2)
        if _rango_cn2:
            _ini_cn2, _fin_cn2, _etq_cn2 = _rango_cn2
            _con_grafico_cn2 = bool(
                _grafico_vago_resuelto
                or any(k in _qt(pregunta).lower() for k in (
                    "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
            )
            _resp_cn2 = _respuesta_clientes_nuevos(
                context, pregunta, _ini_cn2, _fin_cn2, _etq_cn2, start_time,
                max_rows, _con_grafico_cn2)
            if _con_grafico_cn2 and _resp_cn2.get("columnas") and _resp_cn2.get("filas"):
                _resp_cn2["mostrar"] = "grafico"
                _resp_cn2["tiene_grafico"] = True
                _resp_cn2["grafico_tipo"] = (
                    "lineas" if str(_grafico_vago_resuelto).lower() in ("lineas", "lineal")
                    else "barras_h")
                _resp_cn2["grafico_solicitado"] = True
            _ta_cn2 = _tema_activo_clientes_nuevos(_ta_int, _resp_cn2)
            _pend_cn2 = _resp_cn2.get("pendiente_resultado") or _armar_pendiente_resultado(
                _resp_cn2, ["tabla", "comparacion"] if _con_grafico_cn2
                else ["tabla", "grafico", "comparacion"],
                sujeto="los clientes nuevos", categoria="clientes_nuevos")
            upsert_contexto(context["user_id"], nuevo_turno={
                "pregunta": pregunta[:300],
                "resumen": _resp_cn2.get("respuesta", "")[:300],
                "ts": datetime.now().isoformat(),
            }, tema_activo=_ta_cn2,
                pregunta_pendiente=(_json_global.dumps(_pend_cn2, ensure_ascii=False)
                                    if _pend_cn2 else None))
            return _resp_cn2
        _txt_cn2, _tbl_cn2, _ops_cn2 = _pregunta_periodo_vago("clientes", "nuevos")
        upsert_contexto(context["user_id"], nuevo_turno={
            "pregunta": pregunta[:300], "respuesta": _txt_cn2[:300],
            "ts": datetime.now().isoformat(),
        }, tema_activo=_ta_int,
            pregunta_pendiente=_json_global.dumps({
                "handler": _PENDIENTE_CLIENTES_NUEVOS_HANDLER,
            }, ensure_ascii=False))
        return _resp_vaga(_txt_cn2, _tbl_cn2, _ops_cn2)

    return None


# ── Ranking de clientes (etapa consultas_python) ─────────────────────────────

def _rank_mc_clientes(pregunta_original):
    """«compró más» → monto; «hizo más compras» → cantidad; si no, None."""
    return (_es_ranking_clientes(pregunta_original)
            or ("monto" if _es_mejores_clientes(pregunta_original) else None))


def detectar_ranking_clientes(pregunta_original, accion, _pend_vago=None,
                              _vago_resuelto=False, _es_reporte_vago=False):
    """True si corresponde el ranking de clientes por monto o cantidad."""
    from .seguimiento import _RE_FRASE_VENTAS_GENERAL as _re_vg_det
    _q_det = _qt(pregunta_original or "").lower()
    return bool(not _pend_vago and not _vago_resuelto and not accion
                and not _es_reporte_vago
                and not _re_vg_det.search(_q_det)
                and _rank_mc_clientes(pregunta_original))


def responder_ranking_clientes(context, pregunta, pregunta_original, accion,
                               contexto_activo, max_rows, start_time,
                               _pend_vago=None, _vago_resuelto=False,
                               _es_reporte_vago=False, _ta_vago=None,
                               _guardar_turno_vago=None):
    """Ranking de clientes movido tal cual desde ``flujo_principal``."""
    _ta_vago = _ta_vago or {}
    # Ranking de clientes: «compró más» va por MONTO; «hizo más compras»
    # va por NÚMERO de compras. Sin periodo en la frase se reutiliza el
    # periodo activo (el usuario sigue hablando de los mismos datos).
    _rank_mc = _rank_mc_clientes(pregunta_original)
    if (not _pend_vago and not _vago_resuelto and not accion
            and not _es_reporte_vago and _rank_mc):
        _per_mc = _periodo_en_respuesta_vago(pregunta)
        if not _per_mc:
            _ta_rank = ((contexto_activo or {}).get("tema_activo") or {})
            _per_mc = (_ta_rank.get("periodo_etiqueta")
                       or _ta_rank.get("periodo") or None)
        _limite_mc = _detectar_limite_pedido(pregunta_original)
        if not _per_mc and _limite_mc:
            # «top 3 clientes que más compraron»: ya hay una cifra pedida; en
            # lugar de interrogar por el periodo se usa el mes en curso.
            _per_mc = "este mes"
        if not _per_mc:
            _txt_mc, _tbl_mc, _ops_mc = _pregunta_periodo_vago(
                "clientes", "mas_compran")
            _guardar_turno_vago(_txt_mc, {
                "handler": "tema_vago", "tema": "clientes", "opcion": "mas_compran",
            }, tema_resp={**_ta_vago, "ranking_clientes": {
                "por_cantidad": (_rank_mc == "cantidad"),
                "limite": int(_limite_mc or 10),
            }})
            return _resp_vaga(_txt_mc, _tbl_mc, _ops_mc)
        _por_cantidad_mc = _rank_mc == "cantidad"
        _resp_mc = _respuesta_top_clientes_vago(
            context, max_rows, start_time, _per_mc,
            por_cantidad=_por_cantidad_mc,
            limite=_detectar_limite_pedido(pregunta_original) or 10)
        _pend_mc = _resp_mc.get("pendiente_resultado") or _armar_pendiente_resultado(
            _resp_mc, ["tabla", "grafico", "comparacion"],
            sujeto=("los clientes que hicieron más compras" if _por_cantidad_mc
                    else "los clientes que más compraron"), categoria="clientes")
        _ta_mc = {k: v for k, v in _ta_vago.items()
                  if k not in ("reporte_conv", "ranking_productos", "ranking_marcas")}
        _ta_mc.update({
            "categoria": "clientes", "sql": _resp_mc.get("sql") or "",
            "periodo": _resp_mc.get("periodo") or "",
            "periodo_etiqueta": _resp_mc.get("periodo_etiqueta") or "",
            "fecha_inicio": _resp_mc.get("fecha_inicio") or "",
            "fecha_fin": _resp_mc.get("fecha_fin") or "",
            "idclientes": _resp_mc.get("idclientes") or [],
            # Marca para que un periodo suelto («este mes», «del mes pasado»)
            # vuelva a este mismo ranking en vez de abrir ventas.
            "ranking_clientes": {
                "por_cantidad": bool(_por_cantidad_mc),
                "limite": int(_limite_mc or 10),
            },
        })
        _guardar_turno_vago(_resp_mc.get("respuesta", ""), _pend_mc,
                            tema_resp=_ta_mc)
        return _resp_mc


# ── Seguimiento del ranking de clientes (periodo o cantidad) ──────────────────

_RE_TODOS_RANKING_CLIENTES = _re.compile(
    r"^\s*tod[oa]s?\s*(?:los\s+clientes?)?\s*$",
    _re.IGNORECASE,
)
_RE_RANKING_CLIENTES_NO = _re.compile(
    r"\b(?:cuant[oa]s?|vendimos|comprimos|facturamos|gastamos|compar\w*|"
    r"grafic\w*|tabla|pdf|excel|documento|reporte|resumen|alert\w*)\b",
    _re.IGNORECASE,
)


def responder_ranking_clientes_seguimiento(context, pregunta, contexto_activo,
                                           start_time, max_rows=100):
    """«pero de noviembre», «quiero los 5», «todos» sobre el ranking de clientes activo.

    Conserva el tema (clientes que más compraron) y cambia solo el periodo o la
    cantidad, en vez de caer a Gemini o abrir ventas.
    """
    from .seguimiento import _RE_CONTINUACION_PERIODO, _RE_TEMA_CONSULTA
    _ta = (contexto_activo or {}).get("tema_activo") or {}
    _marca_cl = _ta.get("ranking_clientes")
    if not isinstance(_marca_cl, dict):
        return None
    _t = _qt(pregunta or "").lower().strip().rstrip(".!?¡¿ ")
    if not _t:
        return None
    if _RE_RANKING_CLIENTES_NO.search(_t):
        return None
    # Si la frase nombra el tema explícitamente, deja que el flujo normal lo resuelva.
    if _rank_mc_clientes(_t):
        return None
    _per = _detectar_periodo_simple(_t)
    _lim = _detectar_limite_pedido(_t)
    _es_todos = bool(_RE_TODOS_RANKING_CLIENTES.match(_t))
    _nombra_otro = bool(_RE_TEMA_CONSULTA.search(_t))
    _solo_periodo = (bool(_per) and not _nombra_otro
                     and (bool(_RE_CONTINUACION_PERIODO.match(_t))
                          or len(_t.split()) <= 6))
    _solo_limite = (_lim is not None and not _per and not _nombra_otro
                    and len(_t.split()) <= 5)
    if not (_solo_periodo or _solo_limite or _es_todos):
        return None
    _por_cantidad = bool(_marca_cl.get("por_cantidad"))
    _periodo = (_per[2] if _per
                else str(_ta.get("periodo_etiqueta") or _ta.get("periodo") or ""))
    # "dame 3" tras "top clientes" sin periodo → usar este mes
    if not _periodo and _solo_limite:
        _periodo = "este mes"
    if _es_todos:
        _limite = 50
    elif _lim is not None:
        _limite = _lim
    else:
        _limite = int(_marca_cl.get("limite") or 0) or 10
    _resp = _respuesta_top_clientes_vago(
        context, max_rows, start_time, _periodo,
        por_cantidad=_por_cantidad, limite=_limite)
    if not _resp.get("success"):
        return None
    _pend = _resp.get("pendiente_resultado") or _armar_pendiente_resultado(
        _resp, ["tabla", "grafico", "comparacion"],
        sujeto=("los clientes que hicieron más compras" if _por_cantidad
                else "los clientes que más compraron"),
        categoria="clientes")
    _ta_nuevo = {k: v for k, v in _ta.items()
                 if k not in ("reporte_conv", "pdf_tipo", "pdf_datos",
                              "ranking_productos", "ranking_marcas")}
    _ta_nuevo.update({
        "categoria": "clientes",
        "sql": _resp.get("sql") or "",
        "periodo": _resp.get("periodo") or "",
        "periodo_etiqueta": _resp.get("periodo_etiqueta") or "",
        "fecha_inicio": _resp.get("fecha_inicio") or "",
        "fecha_fin": _resp.get("fecha_fin") or "",
        "idclientes": _resp.get("idclientes") or [],
        "ranking_clientes": {
            "por_cantidad": _por_cantidad,
            "limite": _limite,
        },
    })
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300],
                     "resumen": _resp.get("respuesta", "")[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_ta_nuevo,
        pregunta_pendiente=(_json_global.dumps(_pend, ensure_ascii=False)
                            if _pend else None),
    )
    return _resp

    return None
