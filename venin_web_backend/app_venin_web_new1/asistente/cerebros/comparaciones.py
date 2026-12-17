"""Funciones de comparación de periodos y series de gráfico de comparación."""
from __future__ import annotations

import json as _json_global
import logging
import re as _re
import time
from datetime import date, datetime

from django.db import connection

from ..audit_logger import (
    log_query, upsert_contexto, get_contexto_activo, crear_conversacion,
    get_conversacion_activa, actualizar_conversacion,
)
from ..comun.calculos import calcular_totales_y_kpis
from ..comun.estado import _AFIRMATIVAS_RESULTADO, _tema_reciente
from .periodos import (
    _MESES_NOMBRE, _MESES_ESP,
    _qt, _parsear_periodo_libre, _parsear_con_contexto_a,
    _texto_comparando_cronologico, _detectar_comparacion_libre,
    _detectar_periodo_simple,
)
from .formato import _label_mes_anio
from .intent import _AFIRMATIVAS_VISTAPREVIA
from .seguimiento import _RE_COMPARACION_CONTINUACION
from .vagos import _resp_vaga
from .grafico import _RE_COMPARAR_CON, _MOSTRAR_ESOS_RE

logger = logging.getLogger(__name__)

# Detecta "solo los días comparados" (Opción A del gráfico mes en curso)
_RE_SOLO_DIAS_CMP = _re.compile(
    r"\b("
    r"solo\s+(?:los\s+)?d[ií]as?\s+comparad[oa]s?"
    r"|quiero\s+(?:ver\s+)?solo\s+(?:los\s+)?d[ií]as?(?:\s+comparad[oa]s?)?"
    r"|mu[eé]strame?\s+solo\s+(?:los\s+)?d[ií]as?\s+comparad[oa]s?"
    r"|solo\s+(?:los\s+)?comparad[oa]s?"
    r")\b",
    _re.IGNORECASE
)

# «compara» / «compáralo» sueltos: sin periodo ni tema escrito. Deben resolverse
# con el historial de los 2 últimos periodos de ventas globales, no con estados
# de comparaciones anteriores que queden en tema_activo.
_RE_COMPARA_SOLO = _re.compile(
    r"^\s*(?:comp[aá]ralo|compara|comparar)\s*[.?!¡¿]*\s*$",
    _re.IGNORECASE,
)


def _es_diseno_comparacion(diseno: dict | None) -> bool:
    """True cuando el diseño guardado corresponde al reporte de comparación."""
    if not isinstance(diseno, dict):
        return False
    return (
        diseno.get("tipo_reporte") == "comparacion"
        or (diseno.get("tipo_grafico") == "comparacion"
            and isinstance(diseno.get("comparacion"), dict))
    )


def _filas_comparacion_desde_diseno(diseno: dict) -> tuple:
    """Devuelve (columnas, filas) de la tabla de variación guardada."""
    columnas = list(diseno.get("columnas") or [])
    filas = [list(f) for f in (diseno.get("filas_comparacion") or [])]
    if not filas:
        tabla = (diseno.get("comparacion") or {}).get("tabla_variacion") or {}
        columnas = list(tabla.get("columnas") or columnas)
        filas = [list(f) for f in (tabla.get("filas") or [])]
    return columnas, filas


def _construir_serie_grafico(columnas, filas, context, tipo_reporte,
                             fecha_inicio, fecha_fin, periodo_tipo):
    """Serie del gráfico agrupada por día con SUM y comparación del periodo anterior.

    Las consultas de ventas devuelven una fila por comprobante; sin agrupar,
    un mismo día aparece repetido y el total sale partido (24/11 = 192.93 en
    vez de 889.13). La comparación se alinea Lun–Dom y usa el mismo filtro
    por sucursal que el reporte.
    """
    if not columnas or not filas:
        return None
    _cl = [str(c).lower() for c in columnas]
    _label_idx = next(
        (i for i, c in enumerate(_cl)
         if any(k in c for k in ("fecha", "dia", "semana", "mes", "periodo"))),
        0,
    )
    _num_idx = next(
        (i for i, c in enumerate(_cl)
         if i != _label_idx and any(
             k in c for k in ("total", "subtotal", "igv", "monto",
                              "importe", "cantidad", "saldo", "stock"))),
        None,
    )
    if _num_idx is None:
        return None

    def _valor(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0

    _por_dia = {}
    for _fila in filas:
        _dia = str(_fila[_label_idx])
        _por_dia[_dia] = _por_dia.get(_dia, 0.0) + _valor(_fila[_num_idx])
    _labels = list(_por_dia.keys())
    _valores = [round(v, 2) for v in _por_dia.values()]
    _serie = {
        "labels": _labels,
        "valores": _valores,
        "titulo": str(columnas[_num_idx]),
    }

    if str(tipo_reporte or "").lower() == "ventas" and fecha_inicio and fecha_fin:
        try:
            from datetime import datetime as _dt_cmp, timedelta as _td_cmp
            import calendar as _cal_cmp
            _fi_dt = _dt_cmp.strptime(str(fecha_inicio), "%Y-%m-%d").date()
            _ff_dt = _dt_cmp.strptime(str(fecha_fin), "%Y-%m-%d").date()
            if periodo_tipo == "semana":
                _ini_act = _fi_dt - _td_cmp(days=_fi_dt.weekday())
                _ini_ant = _ini_act - _td_cmp(days=7)
                _pares = [
                    (_ini_act + _td_cmp(days=i), _ini_ant + _td_cmp(days=i))
                    for i in range(7)
                ]
                _etiquetas = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
                _lbl_a, _lbl_b = 'Esta semana', 'Semana anterior'
            else:
                _mes_ant = _fi_dt.month - 1 or 12
                _anio_ant = _fi_dt.year if _fi_dt.month > 1 else _fi_dt.year - 1
                _ult_dia_ant = _cal_cmp.monthrange(_anio_ant, _mes_ant)[1]
                # Recortar al día de hoy: no mostrar días futuros en el eje X
                _ff_dt = min(_ff_dt, date.today())
                _n_dias = (_ff_dt - _fi_dt).days + 1
                _pares = [
                    (_fi_dt + _td_cmp(days=i),
                     _dt_cmp(_anio_ant, _mes_ant, min(i + 1, _ult_dia_ant)).date())
                    for i in range(_n_dias)
                ]
                _etiquetas = [str(i + 1) for i in range(_n_dias)]
                _lbl_a, _lbl_b = 'Este mes', 'Mes anterior'

            _sql_ant = [
                "SELECT DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS dia,",
                "       SUM(f.total) AS total_vendido",
                "FROM factura f",
                "WHERE f.estado != 'ANU'",
                "  AND f.documen IN ('FAC', 'BOL')",
                "  AND f.fecha BETWEEN %s AND %s",
            ]
            _par_ant = [str(_pares[0][1]), str(_pares[-1][1])]
            if not context.get("is_admin") and context.get("sucursal_id"):
                _sql_ant.append("  AND f.idsucursal = %s")
                _par_ant.append(context["sucursal_id"])
            _sql_ant.append("GROUP BY f.fecha ORDER BY f.fecha ASC")
            with connection.cursor() as _cur_ant:
                _cur_ant.execute("\n".join(_sql_ant), _par_ant)
                _filas_ant = _cur_ant.fetchall()
            _mapa_ant = {
                str(f[0]): round(float(f[1] or 0), 2) for f in _filas_ant
            }
            _fmt = lambda d: d.strftime('%d/%m/%Y')
            _act_fechas = [_fmt(p[0]) for p in _pares]
            _ant_fechas = [_fmt(p[1]) for p in _pares]
            _mapa_act = dict(zip(_labels, _valores))
            # Los días de la serie actual posteriores a hoy se envían como None
            # para que Chart.js corte la línea/barras en el día de corte.
            _hoy_serie = date.today()
            _act_vals = [
                None if _dt_cmp.strptime(f, "%d/%m/%Y").date() > _hoy_serie
                else _mapa_act.get(f, 0.0)
                for f in _act_fechas
            ]
            _ant_vals = [_mapa_ant.get(f, 0.0) for f in _ant_fechas]
            _serie["comparacion"] = {
                "labels_display": _etiquetas,
                "actual": {"fechas": _act_fechas, "valores": _act_vals},
                "anterior": {"fechas": _ant_fechas, "valores": _ant_vals},
                "total_actual": round(sum(v or 0 for v in _act_vals), 2),
                "total_anterior": round(sum(_ant_vals), 2),
                "label_actual": _lbl_a,
                "label_anterior": _lbl_b,
            }
        except Exception:
            logger.exception("No se pudo armar la comparación del gráfico")
    return _serie


def _armar_comparacion_reporte(tema: dict, context: dict) -> dict:
    """Devuelve título, resumen, tabla y serie para el reporte de comparación.

    Compara siempre los mismos días de ambos meses (hoy inclusive). Los datos
    salen de ``factura`` con el filtro de sucursal de los usuarios no admin.
    """
    from datetime import date as _d_cmp
    hoy = _d_cmp.today()

    def _fecha(valor):
        try:
            return _d_cmp.fromisoformat(str(valor)[:10])
        except (TypeError, ValueError):
            return None

    fi_a = _fecha(tema.get("fecha_inicio"))
    ff_a = _fecha(tema.get("fecha_fin"))
    fi_b = _fecha(tema.get("inicio_b"))
    ff_b = _fecha(tema.get("fin_b"))
    if not (fi_a and ff_a and fi_b and ff_b):
        raise ValueError("Faltan fechas para la comparación")
    ff_a = min(ff_a, hoy)
    ff_b = min(ff_b, hoy)
    if fi_a > ff_a or fi_b > ff_b:
        raise ValueError("Rango de comparación inválido")

    # Solo comparar meses completos hasta el mismo día del mes en curso.
    dia_tope = min(ff_a.day, ff_b.day)
    if fi_a.month == hoy.month and fi_a.year == hoy.year:
        dia_tope = min(dia_tope, hoy.day)
    if fi_b.month == hoy.month and fi_b.year == hoy.year:
        dia_tope = min(dia_tope, hoy.day)
    if dia_tope < 1:
        raise ValueError("No hay días comparables")

    def _totales_por_dia(fi, ff):
        sql = "\n".join([
            "SELECT DAY(f.fecha) AS dia, SUM(f.total) AS total_vendido",
            "FROM factura f",
            "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
            "  AND f.fecha BETWEEN %s AND %s",
        ])
        params = [str(fi), str(ff)]
        if not context.get("is_admin") and context.get("sucursal_id"):
            sql += "\n  AND f.idsucursal = %s"
            params.append(context["sucursal_id"])
        sql += "\nGROUP BY DAY(f.fecha) ORDER BY dia"
        with connection.cursor() as cur:
            cur.execute(sql, params)
            filas = cur.fetchall()
        return {int(f[0]): round(float(f[1] or 0), 2) for f in filas if f[0]}

    _fmt = lambda n: f"S/ {n:,.2f}"

    def _variacion(va, vb):
        if va == 0 and vb == 0:
            return "—", "—"
        d = round(va - vb, 2)
        f = "▲ " if d >= 0 else "▼ "
        if vb == 0:
            return f + _fmt(abs(d)), "nuevo"
        p = round(abs(d) / vb * 100, 1)
        return f + _fmt(abs(d)), f + f"{p:.1f} %"

    sucursal = context.get("sucursal_nombre") or "Todas las sucursales"

    # ── Comparación anual: agrupación mensual (12 puntos) ────────────────────
    if tema.get("granularidad") == "año":
        _MESES_ES_CORTOS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
                            "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

        def _totales_por_mes(fi, ff):
            _sql_m = "\n".join([
                "SELECT MONTH(f.fecha) AS mes, SUM(f.total) AS total_vendido",
                "FROM factura f",
                "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
                "  AND f.fecha BETWEEN %s AND %s",
            ])
            _par_m = [str(fi), str(ff)]
            if not context.get("is_admin") and context.get("sucursal_id"):
                _sql_m += "\n  AND f.idsucursal = %s"
                _par_m.append(context["sucursal_id"])
            _sql_m += "\nGROUP BY MONTH(f.fecha) ORDER BY mes"
            with connection.cursor() as _cur_m:
                _cur_m.execute(_sql_m, _par_m)
                return {int(r[0]): round(float(r[1] or 0), 2)
                        for r in _cur_m.fetchall() if r[0]}

        _año_a, _año_b = fi_a.year, fi_b.year
        map_a = _totales_por_mes(fi_a, ff_a)
        map_b = _totales_por_mes(fi_b, ff_b)
        # Si alguno de los años es el año actual, mostrar solo hasta el mes en curso
        _n_meses = min(ff_a.month, 12) if hoy.year in (_año_a, _año_b) else 12
        meses_range = list(range(1, _n_meses + 1))
        labels  = list(_MESES_ES_CORTOS[:_n_meses])
        if hoy.year in (_año_a, _año_b):
            labels[-1] = labels[-1] + f" (hasta el {hoy.day:02d}/{hoy.month:02d})"
        actual   = [round(map_a.get(m, 0.0), 2) for m in meses_range]
        anterior = [round(map_b.get(m, 0.0), 2) for m in meses_range]
        total_a = round(sum(actual), 2)
        total_b = round(sum(anterior), 2)
        diff = round(total_a - total_b, 2)
        pct = round(abs(diff) / total_b * 100, 1) if total_b > 0 else 0.0
        titulo = f"Comparación de ventas {_año_a} vs {_año_b} – {sucursal}"
        if hoy.year in (_año_a, _año_b):
            titulo += f" (hasta {hoy.strftime('%m/%Y')})"
        resumen = (
            f"Comparando {_año_a} vs {_año_b} ({_n_meses} meses): "
            f"{_año_a} S/ {total_a:,.2f} y {_año_b} S/ {total_b:,.2f}; "
            f"diferencia de S/ {abs(diff):,.2f} ({pct:.1f} %)."
        )
        columnas = ["Mes", str(_año_a), str(_año_b), "Variación S/", "Variación %"]
        filas = []
        for i, lbl in enumerate(labels):
            va, vb = actual[i], anterior[i]
            ds, ps = _variacion(va, vb)
            filas.append([lbl, _fmt(va), _fmt(vb), ds, ps])
        d_total, p_total = _variacion(total_a, total_b)
        filas.append(["TOTAL", _fmt(total_a), _fmt(total_b), d_total, p_total])
        comparacion = {
            "labels": labels,
            "labels_display": labels,
            "actual": actual,
            "anterior": anterior,
            "fechas_actual": labels,
            "fechas_anterior": labels,
            "label_a": str(_año_a),
            "label_b": str(_año_b),
            "total_actual": total_a,
            "total_anterior": total_b,
            "tabla_variacion": {"columnas": columnas, "filas": filas},
        }
        return {
            "titulo": titulo,
            "resumen": resumen,
            "columnas": columnas,
            "filas": filas,
            "comparacion": comparacion,
            "inicio": str(fi_a),
            "fin": str(ff_a),
        }

    # ── Comparación mensual: agrupación diaria (hasta dia_tope) ──────────────
    map_a = _totales_por_dia(fi_a, ff_a)
    map_b = _totales_por_dia(fi_b, ff_b)
    labels = [str(d) for d in range(1, dia_tope + 1)]
    actual   = [round(map_a.get(d, 0.0), 2) for d in range(1, dia_tope + 1)]
    anterior = [round(map_b.get(d, 0.0), 2) for d in range(1, dia_tope + 1)]
    total_a = round(sum(actual), 2)
    total_b = round(sum(anterior), 2)

    nombre_a = _MESES_NOMBRE[fi_a.month - 1].capitalize()
    nombre_b = _MESES_NOMBRE[fi_b.month - 1].capitalize()
    meses_a  = nombre_a.lower()
    meses_b  = nombre_b.lower()
    corte_a = f"{ff_a.day:02d}/{ff_a.month:02d}"
    corte_b = f"{ff_b.day:02d}/{ff_b.month:02d}"
    # Texto cronológico: primero el mes anterior y luego el mes consultado.
    titulo = (f"Comparación de ventas: {meses_b} (al {corte_b}) vs "
              f"{meses_a} (al {corte_a}) – {sucursal}")
    diff = round(total_a - total_b, 2)
    pct = round(abs(diff) / total_b * 100, 1) if total_b > 0 else 0.0
    resumen = (f"Comparando del 1 al {dia_tope} de cada mes: "
               f"{meses_b} S/ {total_b:,.2f} y {meses_a} S/ {total_a:,.2f}; "
               f"diferencia de S/ {abs(diff):,.2f} ({pct:.1f} %).")

    columnas = [f"Día", f"{nombre_a} {fi_a.year}", f"{nombre_b} {fi_b.year}",
                "Variación S/", "Variación %"]
    filas = []
    for i, dia in enumerate(labels):
        va, vb = actual[i], anterior[i]
        ds, ps = _variacion(va, vb)
        filas.append([dia, _fmt(va), _fmt(vb), ds, ps])
    d_total, p_total = _variacion(total_a, total_b)
    filas.append(["TOTAL", _fmt(total_a), _fmt(total_b), d_total, p_total])
    comparacion = {
        "labels": labels,
        "labels_display": labels,
        "actual": actual,
        "anterior": anterior,
        "fechas_actual": labels,
        "fechas_anterior": labels,
        "label_a": f"{nombre_a} {fi_a.year}",
        "label_b": f"{nombre_b} {fi_b.year}",
        "total_actual": total_a,
        "total_anterior": total_b,
        "tabla_variacion": {"columnas": columnas, "filas": filas},
    }
    return {
        "titulo": titulo,
        "resumen": resumen,
        "columnas": columnas,
        "filas": filas,
        "comparacion": comparacion,
        "inicio": str(fi_a),
        "fin": str(ff_a),
    }


def _responder_comparar_con(context, pregunta, contexto_activo, start_time):
    """Python-first: «compáralo con X» / «vs X» usando contexto activo.
    Devuelve la respuesta o None si no aplica.
    """
    _m_compara_con = _RE_COMPARAR_CON.match(pregunta)
    if not _m_compara_con or not contexto_activo:
        return None

    _ta_cc = (contexto_activo or {}).get("tema_activo") or {}
    _ta_fi_cc = _ta_cc.get("fecha_inicio") or ""
    _ta_ff_cc = _ta_cc.get("fecha_fin") or ""
    _ta_lbl_cc = _ta_cc.get("periodo_etiqueta") or ""
    # Consultas relativas ("semana pasada") guardan el rango solo en la etiqueta
    # y dejan fechas explícitas vacías. Recuperar el rango desde la etiqueta
    # para que "compáralo con..." sea relativo al periodo activo, no a hoy.
    _per_a_inf = None
    if not (_ta_fi_cc and _ta_ff_cc) and _ta_lbl_cc:
        _per_a_inf = _parsear_periodo_libre(_ta_lbl_cc)
        if _per_a_inf:
            _ta_fi_cc = _per_a_inf["inicio"]
            _ta_ff_cc = _per_a_inf["fin"]

    def _gran_cc_desde_contexto():
        """La etiqueta manda; si no, se infiere del rango (mes en curso < 25 días)."""
        import calendar as _cal_cc2
        from datetime import date as _d_cc2
        _lbl = _qt(_ta_lbl_cc)
        if "año en curso" in _lbl:
            return "año"
        if "semana en curso" in _lbl:
            return "semana"
        if "mes en curso" in _lbl:
            return "mes"
        try:
            _d1 = _d_cc2.fromisoformat(_ta_fi_cc)
            _d2 = _d_cc2.fromisoformat(_ta_ff_cc)
            if _d1.month == 1 and _d1.day == 1 and _d2.month == 12:
                return "año"
            if _d1.day == 1 and _d2.day == _cal_cc2.monthrange(_d1.year, _d1.month)[1]:
                return "mes"
            return "semana" if (_d2 - _d1).days <= 7 else "mes"
        except Exception:
            return "mes"

    def _lbl_corto_cc(fi, ff, gran, etiqueta):
        """Etiqueta breve y legible para la leyenda del gráfico."""
        try:
            from datetime import date as _d_lbl
            _fi_l = _d_lbl.fromisoformat(fi)
            if gran == "año":
                return str(_fi_l.year)
            if gran == "mes":
                return f"{_MESES_NOMBRE[_fi_l.month - 1].capitalize()} {_fi_l.year}"
            _ff_l = _d_lbl.fromisoformat(ff)
            _et = _qt(etiqueta or "")
            if any(k in _et for k in ("pasad", "anterior", "antepas")):
                return "Semana anterior"
            if any(k in _et for k in ("esta", "actual", "en curso")):
                return "Semana actual"
            return f"{_fi_l.strftime('%d/%m')}–{_ff_l.strftime('%d/%m')}"
        except Exception:
            return etiqueta or "Período"

    if not (_ta_fi_cc and _ta_ff_cc):
        return None

    # Contextos guardados antes de esta corrección pueden traer el fin
    # del mes completo; se recorta al día de hoy si el periodo sigue abierto.
    try:
        from datetime import date as _d_cc
        _fi_cc_d = _d_cc.fromisoformat(_ta_fi_cc)
        _ff_cc_d = _d_cc.fromisoformat(_ta_ff_cc)
        if _fi_cc_d <= _d_cc.today() < _ff_cc_d:
            _ta_ff_cc = str(_d_cc.today())
    except Exception:
        pass
    _target_txt_cc = _m_compara_con.group(1).strip()
    _target_norm_cc = _qt(_target_txt_cc.lower())
    _per_b_cc = None
    # "anterior/pasada/pasado" relativo al período A (no a hoy)
    _es_rel_anterior = bool(_re.search(r"\b(anterior|pasad[ao])\b", _target_norm_cc))
    _gran_a_cc_pre = _gran_cc_desde_contexto()
    if _es_rel_anterior:
        try:
            import calendar as _cal_cc
            from datetime import date as _d_ccr, timedelta as _td_ccr
            _fi_a = _d_ccr.fromisoformat(_ta_fi_cc)
            _ff_a = _d_ccr.fromisoformat(_ta_ff_cc)
            if "semana" in _target_norm_cc or _gran_a_cc_pre == "semana":
                _fi_b = _fi_a - _td_ccr(days=7)
                # La semana anterior ya terminó: mostrar sus 7 días reales
                # en el gráfico, aunque la actual esté en curso.
                _ff_b = _fi_b + _td_ccr(days=6)
                _per_b_cc = {
                    "inicio": str(_fi_b), "fin": str(_ff_b),
                    "label": f"semana anterior ({_fi_b.strftime('%d/%m')}–{_ff_b.strftime('%d/%m')})",
                    "label_corto": "Semana anterior",
                    "granularidad": "semana",
                    "fin_comparado": str(_ff_a - _td_ccr(days=7)),
                }
            elif "mes" in _target_norm_cc or _gran_a_cc_pre == "mes":
                _m_b = _fi_a.month - 1 or 12
                _y_b = _fi_a.year if _fi_a.month > 1 else _fi_a.year - 1
                _ult_b = _cal_cc.monthrange(_y_b, _m_b)[1]
                # misma regla de "mismo día" si A es mes en curso
                _hoy_ccr = _d_ccr.today()
                _dia_fin_b = _ult_b
                if _fi_a.year == _hoy_ccr.year and _fi_a.month == _hoy_ccr.month and _ff_a.day < _ult_b:
                    _dia_fin_b = min(_ff_a.day, _ult_b)
                _per_b_cc = {
                    "inicio": str(_d_ccr(_y_b, _m_b, 1)),
                    "fin": str(_d_ccr(_y_b, _m_b, _dia_fin_b)),
                    "label": f"{_MESES_NOMBRE[_m_b - 1].capitalize()} {_y_b}",
                    "label_corto": f"{_MESES_NOMBRE[_m_b - 1].capitalize()} {_y_b}",
                    "granularidad": "mes",
                }
            elif "año" in _target_norm_cc or "anio" in _target_norm_cc or _gran_a_cc_pre == "año":
                _y_b = _fi_a.year - 1
                _per_b_cc = {
                    "inicio": str(_d_ccr(_y_b, 1, 1)), "fin": str(_d_ccr(_y_b, 12, 31)),
                    "label": str(_y_b), "label_corto": str(_y_b),
                    "granularidad": "año",
                }
        except Exception:
            _per_b_cc = None
    if not _per_b_cc:
        _per_b_cc = _parsear_periodo_libre(_target_txt_cc)
    if not _per_b_cc:
        # Intentar con contexto de granularidad de período A
        try:
            from datetime import datetime as _dtcc
            _d_fi_cc = _dtcc.strptime(_ta_fi_cc, "%Y-%m-%d").date()
            _d_ff_cc = _dtcc.strptime(_ta_ff_cc, "%Y-%m-%d").date()
            _gran_a_cc = _gran_cc_desde_contexto()
            _per_a_ctx = {
                "inicio": _ta_fi_cc, "fin": _ta_ff_cc,
                "label": _ta_lbl_cc, "granularidad": _gran_a_cc,
            }
            _per_b_cc = _parsear_con_contexto_a(_target_txt_cc, _per_a_ctx)
        except Exception:
            pass
    if not _per_b_cc:
        return None

    _gran_cc = _gran_cc_desde_contexto()
    # Mes en curso vs mes completo: usar el mismo día de corte en B.
    try:
        import calendar as _cal_align
        from datetime import date as _d_align
        _fi_a_al = _d_align.fromisoformat(_ta_fi_cc)
        _ff_a_al = _d_align.fromisoformat(_ta_ff_cc)
        _fi_b_al = _d_align.fromisoformat(_per_b_cc["inicio"])
        _ff_b_al = _d_align.fromisoformat(_per_b_cc["fin"])
        _ult_a_al = _cal_align.monthrange(_fi_a_al.year, _fi_a_al.month)[1]
        _ult_b_al = _cal_align.monthrange(_fi_b_al.year, _fi_b_al.month)[1]
        if (
            _gran_cc == "mes"
            and _fi_a_al.day == 1
            and _ff_a_al.day < _ult_a_al
            and _fi_b_al.day == 1
            and _ff_b_al.day == _ult_b_al
        ):
            _dia_al = min(_ff_a_al.day, _ult_b_al)
            _per_b_cc["fin"] = str(_d_align(_fi_b_al.year, _fi_b_al.month, _dia_al))
            _mes_al = _MESES_NOMBRE[_fi_b_al.month - 1].capitalize()
            _per_b_cc["label"] = (
                f"{_mes_al} {_fi_b_al.year} "
                f"(01/{_fi_b_al.month:02d}–{_dia_al:02d}/{_fi_b_al.month:02d})"
            )
    except Exception:
        pass
    _lbl_largo_a_cc = _ta_lbl_cc or _ta_fi_cc
    _lbl_a_cc = (
        (_per_a_inf or {}).get("label_corto")
        or _lbl_corto_cc(_ta_fi_cc, _ta_ff_cc, _gran_cc, _lbl_largo_a_cc)
    )
    _lbl_b_cc = _lbl_corto_cc(
        _per_b_cc["inicio"], _per_b_cc["fin"], _gran_cc,
        _per_b_cc.get("label_corto") or _per_b_cc["label"],
    )
    # Capitalizar nombres de mes en las etiquetas
    _lbl_a_cc = " ".join(w.capitalize() if w.lower() in _MESES_ESP else w for w in _lbl_a_cc.split())
    _lbl_b_cc = " ".join(w.capitalize() if w.lower() in _MESES_ESP else w for w in _lbl_b_cc.split())
    # Orden cronológico y fechas exactas: el usuario pidió comparar
    # con el mes anterior, no anteponer el mes en curso.
    _cmp_txt_cc = _texto_comparando_cronologico({
        "inicio_a": _ta_fi_cc, "fin_a": _ta_ff_cc,
        "inicio_b": _per_b_cc["inicio"], "fin_b": _per_b_cc["fin"],
        "label_a": _lbl_a_cc, "label_b": _lbl_b_cc,
    })
    log_query(
        user_id=context["user_id"],
        username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta,
        estado="OK",
        categoria="comparacion_libre",
        sql_generado="",
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    # Guardar comparación en tema_activo para "en lineal"/"en tabla" posteriores
    try:
        from datetime import date as _d_mec
        _hoy_mec = _d_mec.today()
        _mes_en_curso_cc = (
            bool(_ta_fi_cc)
            and _d_mec.fromisoformat(_ta_fi_cc[:10]).year == _hoy_mec.year
            and _d_mec.fromisoformat(_ta_fi_cc[:10]).month == _hoy_mec.month
        )
    except Exception:
        _mes_en_curso_cc = False
    _ctx_tema_cc = {
        "es_comparacion": True,
        "fecha_inicio":   _ta_fi_cc,
        "fecha_fin":      _ta_ff_cc,
        "periodo_etiqueta": _lbl_largo_a_cc,
        "inicio_b":       _per_b_cc["inicio"],
        "fin_b":          _per_b_cc["fin"],
        "fin_b_comparado": _per_b_cc.get("fin_comparado"),
        "label_a":        _lbl_a_cc,
        "label_b":        _lbl_b_cc,
        "label_largo_a":  _lbl_largo_a_cc,
        "label_largo_b":  _per_b_cc["label"],
        "granularidad":   _gran_cc,
        "categoria":      (_ta_cc.get("categoria") or "ventas"),
        "columnas":       [],
        "filtros_activos": (_ta_cc.get("filtros_activos") or {}),
        "mes_en_curso":   _mes_en_curso_cc,
    }
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300], "resumen": _cmp_txt_cc[:300], "ts": datetime.now().isoformat()},
        tema_activo=_ctx_tema_cc,
        pregunta_pendiente=None,
    )
    return {
        "success": True,
        "tipo_respuesta": "comparacion_libre",
        "respuesta": _cmp_txt_cc,
        "grafico_tipo":   "barras",
        "inicio_a":      _ta_fi_cc,
        "fin_a":         _ta_ff_cc,
        "label_a":       _lbl_a_cc,
        "label_largo_a": _lbl_largo_a_cc,
        "inicio_b":      _per_b_cc["inicio"],
        "fin_b":         _per_b_cc["fin"],
        "fin_b_comparado": _per_b_cc.get("fin_comparado"),
        "label_b":       _lbl_b_cc,
        "label_largo_b": _per_b_cc["label"],
        "granularidad":  _gran_cc,
        "puede_generar_reporte": False,
        "sugerencia":    None,
        "plantilla_disponible": None,
        "columnas": [], "filas": [], "total_filas": 0,
        "totales": {}, "tiene_grafico": True,
        "log_id": None,
    }


# ── Python-first: "en tabla" después de comparación libre activa (F13) ────────
def _responder_tabla_comparacion(context, pregunta, contexto_activo, start_time):
    """F13: tabla comparativa de dos períodos cuando hay comparación libre activa."""
    if not _MOSTRAR_ESOS_RE.match(pregunta):
        return None
    _ta_et = (contexto_activo or {}).get("tema_activo") or {}
    if not _ta_et.get("es_comparacion"):
        return None
    _ia_et = _ta_et.get("fecha_inicio") or ""
    _fa_et = _ta_et.get("fecha_fin") or ""
    _ib_et = _ta_et.get("inicio_b") or ""
    _fb_et = _ta_et.get("fin_b") or ""
    _fb_comp_et = _ta_et.get("fin_b_comparado") or _fb_et
    _lbl_a_et = _ta_et.get("label_a") or "Período A"
    _lbl_b_et = _ta_et.get("label_b") or "Período B"
    _gran_et = _ta_et.get("granularidad") or "mes"
    if not (_ia_et and _fa_et and _ib_et and _fb_et):
        return None
    try:
        if _gran_et == "año":
            _clave_sel_et = "MONTH(f.fecha)"
        elif _gran_et == "semana":
            _clave_sel_et = "WEEKDAY(f.fecha)"
        else:
            _clave_sel_et = "DAY(f.fecha)"

        def _run_et(fi, ff):
            _parts_et = [
                f"SELECT {_clave_sel_et} AS clave,",
                "       SUM(f.total) AS total_vendido",
                "FROM factura f",
                "WHERE f.estado != 'ANU'",
                "  AND f.documen IN ('FAC', 'BOL')",
                "  AND f.fecha BETWEEN %s AND %s",
            ]
            _p_et = [fi, ff]
            if not context.get("is_admin") and context.get("sucursal_id"):
                _parts_et.append("  AND f.idsucursal = %s")
                _p_et.append(context["sucursal_id"])
            _parts_et.append(f"GROUP BY {_clave_sel_et} ORDER BY {_clave_sel_et} LIMIT 500")
            with connection.cursor() as _cur_et:
                _cur_et.execute("\n".join(_parts_et), _p_et)
                _rows_et = _cur_et.fetchall()
            return {int(r[0]): float(r[1] or 0) for r in _rows_et}

        _map_a_et = _run_et(_ia_et, _fa_et)
        _map_b_et = _run_et(_ib_et, _fb_comp_et)

        _DIAS_SEM_ET = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
        _MESES_ABR_ET = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
                         "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
        if _gran_et == "semana":
            _claves_et = list(range(7))
            _lbl_clave_et = lambda k: _DIAS_SEM_ET[k]
        elif _gran_et == "año":
            _claves_et = list(range(1, 13))
            _lbl_clave_et = lambda k: _MESES_ABR_ET[k - 1]
        else:
            import calendar as _cal_et
            _ia_p = [int(x) for x in _ia_et.split("-")]
            _ib_p = [int(x) for x in _ib_et.split("-")]
            _last_a_et = _cal_et.monthrange(_ia_p[0], _ia_p[1])[1]
            _last_b_et = _cal_et.monthrange(_ib_p[0], _ib_p[1])[1]
            _claves_et = list(range(1, max(_last_a_et, _last_b_et) + 1))
            _lbl_clave_et = lambda k: str(k)

        def _fmt_et(n):
            return f"S/ {n:,.2f}"

        def _vars_et(va, vb):
            if va == 0 and vb == 0:
                return "—", "—"
            _diff_et = va - vb
            _flecha_et = "▲ " if _diff_et >= 0 else "▼ "
            _diff_txt_et = _flecha_et + f"S/ {abs(_diff_et):,.2f}"
            if vb == 0:
                return _diff_txt_et, "nuevo"
            _pct_et = round(_diff_et / vb * 100, 1)
            return _diff_txt_et, _flecha_et + f"{abs(_pct_et)} %"

        from datetime import date as _date_et, timedelta as _td_et
        _fi_a_d = _date_et.fromisoformat(_ia_et)
        _ff_a_d = _date_et.fromisoformat(_fa_et)
        _fi_b_d = _date_et.fromisoformat(_ib_et)
        _ff_b_d = _date_et.fromisoformat(_fb_comp_et)

        def _valida_clave_et(clave, inicio, fin):
            try:
                if _gran_et == "semana":
                    _dia = inicio + _td_et(days=int(clave))
                elif _gran_et == "año":
                    _dia = _date_et(inicio.year, int(clave), 1)
                else:
                    _dia = _date_et(inicio.year, inicio.month, int(clave))
            except ValueError:
                return False
            return inicio <= _dia <= fin

        _filas_et = []
        for _k_et in _claves_et:
            _ok_a_et = _valida_clave_et(_k_et, _fi_a_d, _ff_a_d)
            _ok_b_et = _valida_clave_et(_k_et, _fi_b_d, _ff_b_d)
            if not _ok_a_et and not _ok_b_et:
                continue
            _va_et = _map_a_et.get(_k_et, 0.0) if _ok_a_et else 0.0
            _vb_et = _map_b_et.get(_k_et, 0.0) if _ok_b_et else 0.0
            if _ok_a_et and _ok_b_et:
                _d_et, _p_et = _vars_et(_va_et, _vb_et)
            else:
                _d_et, _p_et = "—", "—"
            _filas_et.append([
                _lbl_clave_et(_k_et),
                _fmt_et(_va_et) if _ok_a_et else "—",
                _fmt_et(_vb_et) if _ok_b_et else "—",
                _d_et, _p_et,
            ])
        _tot_a_et = sum(_map_a_et.values())
        _tot_b_et = sum(_map_b_et.values())
        _d_tot_et, _p_tot_et = _vars_et(_tot_a_et, _tot_b_et)
        _filas_et.append(["TOTAL", _fmt_et(_tot_a_et), _fmt_et(_tot_b_et),
                           _d_tot_et, _p_tot_et])
        _cols_et = ["Día", _lbl_a_et, _lbl_b_et, "Variación S/", "Variación %"]
        _rc_et = len(_filas_et)
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="OK",
            categoria="comparacion_libre",
            sql_generado="",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            filas_devueltas=_rc_et,
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": f"Tabla {_lbl_a_et} vs {_lbl_b_et}",
                         "ts": datetime.now().isoformat()},
            tema_activo=None,
            pregunta_pendiente=None,
        )
        return {
            "success": True,
            "tipo_respuesta": "consulta",
            "respuesta": (
                f"Tabla comparativa {_lbl_a_et} vs {_lbl_b_et}."
                "\n¿Te lo preparo como reporte en PDF o Excel?"
            ),
            "explicacion": f"Comparación {_lbl_a_et} vs {_lbl_b_et}",
            "mostrar": "tabla",
            "mostrar_tabla": True,
            "ofrecer_reporte": False,
            "sugerencia": None,
            "puede_generar_reporte": False,
            "plantilla_disponible": None,
            "sql": None,
            "columnas": _cols_et,
            "filas": _filas_et,
            "total_filas": _rc_et,
            "totales": {},
            "tiene_grafico": False,
            "log_id": None,
        }
    except Exception as _e_et:
        logger.warning("comparacion en tabla error: %s", _e_et)
        return None


def _resp_comparacion_chat(context: dict, pregunta: str, ini_a, fin_a,
                           ini_b, fin_b, label_a: str, label_b: str,
                           granularidad: str, start_time: float) -> dict:
    """Arma la respuesta de comparación en el chat con el corte de días válido."""
    from datetime import date as _d_chat, timedelta as _td_chat
    hoy = _d_chat.today()
    if ini_a < ini_b:
        # El más reciente se dibuja en naranja; el corte solo aplica al anterior.
        fin_cmp = None
    elif granularidad == "semana":
        fin_cmp = min(fin_b, hoy - _td_chat(days=7))
    else:
        # Corte comparable en el periodo B: mismo día que el corte de A (evita mezclar años).
        _corte_ref = min(fin_a, hoy)
        try:
            import calendar as _cal_cmp
            _ult_b_cmp = _cal_cmp.monthrange(ini_b.year, ini_b.month)[1]
            fin_cmp = ini_b.replace(day=min(_corte_ref.day, _ult_b_cmp))
            fin_cmp = min(fin_cmp, fin_b)
        except Exception:
            fin_cmp = min(fin_b, _corte_ref)
    def _en_frase_chat(valor: str) -> str:
        _txt = str(valor or "").strip()
        if not _txt:
            return _txt
        _bajo = _txt.lower()
        if _bajo.startswith("semana "):
            return "la " + _bajo
        if _bajo.startswith("mes "):
            return "el " + _bajo
        return _txt[:1].lower() + _txt[1:]

    # Mes en curso (Opción B): A es el mes actual parcial y B es un mes completo.
    _mes_en_curso_resp = False
    _corte_dia_resp = None
    try:
        import calendar as _cal_chat
        _hoy_chat = _d_chat.today()
        _ult_a_chat = _cal_chat.monthrange(ini_a.year, ini_a.month)[1]
        _ult_b_chat = _cal_chat.monthrange(ini_b.year, ini_b.month)[1]
        _mes_en_curso_resp = (
            granularidad == "mes"
            and ini_a.year == _hoy_chat.year and ini_a.month == _hoy_chat.month
            and ini_a.day == 1 and fin_a.day < _ult_a_chat
            and ini_b.day == 1 and fin_b.day == _ult_b_chat
        )
        if _mes_en_curso_resp:
            _corte_dia_resp = fin_a.day
    except Exception:
        _mes_en_curso_resp = False
        _corte_dia_resp = None

    _pregunta_final = "¿Quieres la tabla de variación o preparar el reporte?"
    if _mes_en_curso_resp and _corte_dia_resp:
        _pregunta_final = (
            f"¿Quieres ver solo los días comparados (1 al {_corte_dia_resp})"
            f" o lo prefieres en línea, en tabla o como reporte?"
        )
    if granularidad in ('dia', 'mes'):
        _desglose_chat = 'día por día'
    elif granularidad == 'producto':
        _desglose_chat = 'producto por producto'
    else:
        _desglose_chat = 'por semana'
    texto = (
        f"Aquí tienes la comparación de {_en_frase_chat(label_a)} con "
        f"{_en_frase_chat(label_b)}, "
        f"{_desglose_chat}. "
        f"{_pregunta_final}"
    )
    _ta_act = {k: v for k, v in (
        (get_contexto_activo(context["user_id"]) or {}).get("tema_activo") or {}
    ).items() if k != "reporte_conv"}
    _ta_act.update({
        "es_comparacion": True,
        "fecha_inicio": str(ini_a), "fecha_fin": str(fin_a),
        "inicio_b": str(ini_b), "fin_b": str(fin_b),
        "fin_b_comparado": str(fin_cmp),
        "label_a": label_a, "label_b": label_b,
        "granularidad": granularidad,
        "categoria": _ta_act.get("categoria") or "ventas",
        "grafico_activo": True,
        "mes_en_curso": bool(_mes_en_curso_resp),
    })
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": str(pregunta)[:300],
                     "resumen": texto[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_ta_act,
        pregunta_pendiente=None,
    )
    return {
        "success": True,
        "tipo_respuesta": "comparacion_libre",
        "respuesta": texto,
        "mostrar": "tabla_grafico",
        "mostrar_tabla": True,
        "inicio_a": str(ini_a), "fin_a": str(fin_a),
        "inicio_b": str(ini_b), "fin_b": str(fin_b),
        "fin_b_comparado": str(fin_cmp),
        "label_a": label_a, "label_b": label_b,
        "granularidad": granularidad,
        "comparacion_solicitada": True,
        "grafico_solicitado": True,
        "puede_generar_reporte": False,
        "sugerencia": None,
        "plantilla_disponible": None,
        "columnas": [], "filas": [], "total_filas": 0,
        "totales": {}, "tiene_grafico": True,
        "log_id": None,
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
        "sucursal": context.get("sucursal_nombre") or "",
    }


def _respuesta_comparar_sobre_resultado(context: dict, pregunta: str,
                                        tema_activo: dict | None,
                                        pendiente: dict | None,
                                        start_time: float) -> dict | None:
    """Compara el resultado anterior con el periodo anterior inmediato."""
    import logging as _log_cmp
    _logger_cmp = _log_cmp.getLogger(__name__)
    t = _qt(pregunta or "").lower()
    pide_comparar = bool(_RE_COMPARAR_SEGUIMIENTO.search(t))
    por_dia = bool(_RE_POR_DIA_SEGUIMIENTO.search(t))
    if not pide_comparar and not por_dia:
        return None
    tema = tema_activo or {}
    _logger_cmp.info(
        "[CMP_SEG-ENTRY] pregunta='%s' es_cmp=%s es_marca=%s marca='%s'",
        (pregunta or "")[:60], tema.get("es_comparacion"), tema.get("es_marca"), tema.get("marca"))
    # "solo los dias comparados" / "si" en contexto de mes_en_curso (Opción B):
    # lo maneja _responder_solo_dias_comparados para no rehacer la comparación completa.
    if tema.get("mes_en_curso") and (
            _RE_SOLO_DIAS_CMP.search(t)
            or _re.match(r'^s[ií][\s,.!]*$', t)):
        return None

    # Fix historial: un «compara» suelto usa SOLO los 2 últimos periodos de
    # ventas globales. Cada entry guarda junta su etiqueta y sus fechas, así que
    # etiqueta y monto salen del mismo periodo (nunca de una comparación vieja).
    if _RE_COMPARA_SOLO.match(t) and not tema.get("es_marca"):
        _hist_cmp = [
            h for h in (tema.get("historial_periodos_ventas") or [])
            if isinstance(h, dict) and h.get("inicio") and h.get("fin")
        ]
        if len(_hist_cmp) >= 2:
            _per_a_cmp, _per_b_cmp = _hist_cmp[-2], _hist_cmp[-1]

            def _etq_hist(_per, _clave):
                _etq = str(_per.get("etiqueta") or "").strip()
                if _etq:
                    return _etq
                # Si la etiqueta no se guardó, se deriva de las fechas del
                # MISMO periodo: nunca se usa "Período A/B" genérico.
                try:
                    return _label_mes_anio(date.fromisoformat(
                        str(_per[_clave])[:10]))
                except Exception:
                    return _etq

            _params_hist = {
                "inicio_a": str(_per_a_cmp["inicio"])[:10],
                "fin_a": str(_per_a_cmp["fin"])[:10],
                "inicio_b": str(_per_b_cmp["inicio"])[:10],
                "fin_b": str(_per_b_cmp["fin"])[:10],
                "label_a": _etq_hist(_per_a_cmp, "inicio"),
                "label_b": _etq_hist(_per_b_cmp, "inicio"),
                "granularidad": "mes",
            }
            _resp_hist = responder_comparar_libre(
                context, _json_global.dumps(_params_hist, ensure_ascii=False))
            if isinstance(_resp_hist, dict) and _resp_hist.get("success"):
                _txt_hist = str(_resp_hist.get("respuesta_texto") or "").strip()
                _resp_hist["respuesta"] = _txt_hist
                _resp_hist["respuesta_texto"] = _txt_hist
                _resp_hist["pregunta"] = (
                    "¿Quieres comparar con otro periodo, o te lo preparo "
                    "como documento (PDF/Excel)?"
                )
                _resp_hist["comparacion_solicitada"] = True
                _resp_hist["grafico_solicitado"] = True
                _resp_hist["mostrar"] = "tabla_grafico"
                _resp_hist["mostrar_tabla"] = True
                # La comparación activa pasa a ser esta; se limpia el estado
                # viejo para que un seguimiento no recupere periodos anteriores.
                _ta_hist = {
                    k: v for k, v in (
                        (get_contexto_activo(context["user_id"]) or {})
                        .get("tema_activo") or {}).items()
                    if k != "reporte_conv"
                }
                _ta_hist.update({
                    "es_comparacion": True,
                    "fecha_inicio": _params_hist["inicio_a"],
                    "fecha_fin": _params_hist["fin_a"],
                    "inicio_b": _params_hist["inicio_b"],
                    "fin_b": _params_hist["fin_b"],
                    "label_a": _params_hist["label_a"],
                    "label_b": _params_hist["label_b"],
                    "categoria": _ta_hist.get("categoria") or "ventas",
                    "grafico_activo": True,
                    "periodo_anterior_inicio": "",
                    "periodo_anterior_fin": "",
                    "periodo_anterior_etq": "",
                })
                upsert_contexto(context["user_id"], nuevo_turno=None,
                                tema_activo=_ta_hist, pregunta_pendiente=None)
                _logger_cmp.info(
                    "[CMP_HIST] a=%s (%s..%s) b=%s (%s..%s)",
                    _params_hist["label_a"], _params_hist["inicio_a"],
                    _params_hist["fin_a"], _params_hist["label_b"],
                    _params_hist["inicio_b"], _params_hist["fin_b"],
                )
                return _resp_hist

    # «ventas del mes pasado por dia» es un pedido nuevo, no un seguimiento.
    if por_dia and not pide_comparar and not (
            tema.get("es_comparacion") or _RE_INICIO_SEGUIMIENTO.match(t)):
        return None

    from datetime import date as _d_cmp, timedelta as _td_cmp
    import calendar as _cal_cmp
    hoy = _d_cmp.today()

    def _fecha(valor):
        try:
            return _d_cmp.fromisoformat(str(valor)[:10])
        except (TypeError, ValueError):
            return None

    if tema.get("es_comparacion"):
        fi, ff = _fecha(tema.get("fecha_inicio")), _fecha(tema.get("fecha_fin"))
        ib, bf = _fecha(tema.get("inicio_b")), _fecha(tema.get("fin_b"))
        _logger_cmp.info("[CMP_SEG-ESCMP] fi=%s ff=%s ib=%s bf=%s", fi, ff, ib, bf)
        if fi and ff and ib and bf:
            _gran_tema = str(tema.get("granularidad") or "mes")
            # Una semana ya se compara día por día (Lun–Dom): «por día» no la
            # convierte en una comparación de días del mes.
            _gran_salida = _gran_tema if _gran_tema == "semana" else (
                "dia" if por_dia else _gran_tema)
            return _resp_comparacion_chat(
                context, pregunta, fi, ff, ib, bf,
                str(tema.get("label_a") or "Período actual"),
                str(tema.get("label_b") or "Período anterior"),
                _gran_salida, start_time)

    pend = pendiente or {}
    fi, ff = _fecha(pend.get("fecha_inicio")), _fecha(pend.get("fecha_fin"))
    _etq_pend = str(pend.get("periodo_etiqueta") or "").strip()
    if not (fi and ff):
        # El periodo visible puede estar solo en tema_activo (seguimientos de texto).
        fi = fi or _fecha(tema.get("fecha_inicio"))
        ff = ff or _fecha(tema.get("fecha_fin"))
        if not _etq_pend:
            _etq_pend = str(tema.get("periodo_etiqueta") or "").strip()
    _logger_cmp.info(
        "[CMP_SEG-LOG] pregunta='%s' fi=%s ff=%s pend_etq='%s' "
        "per_ant_ini=%s per_ant_etq='%s' es_cmp=%s",
        (pregunta or "")[:60], fi, ff,
        _etq_pend or pend.get("periodo_etiqueta"), tema.get("periodo_anterior_inicio"),
        tema.get("periodo_anterior_etq"), tema.get("es_comparacion"),
    )
    if not (fi and ff):
        return None
    # Fix 5: si hay un periodo_anterior guardado en tema (ej.: setiembre tras
    # "y agosto"), usarlo como periodo B en lugar de calcular el mes previo.
    # No aplica cuando el usuario pide explícitamente "mes/semana anterior/pasado":
    # en ese caso se respeta el cálculo relativo (ej. noviembre -> octubre).
    _pide_anterior_explicito = bool(_re.search(
        r"\b(?:mes|semana|a[nñ]o)\s+(?:anteri(?:or|ora)|pasad[oa]|ante\s+pasad[oa])\b",
        t))
    _per_ant_ini = _fecha(tema.get("periodo_anterior_inicio") or pend.get("periodo_anterior_inicio"))
    _per_ant_fin = _fecha(tema.get("periodo_anterior_fin") or pend.get("periodo_anterior_fin"))
    _per_ant_etq = str(tema.get("periodo_anterior_etq") or pend.get("periodo_anterior_etq") or "").strip()
    if _per_ant_ini and _per_ant_etq.lower() in ("este mes", "mes actual", "del mes", "este mes "):
        _per_ant_etq = f"{_MESES_NOMBRE[_per_ant_ini.month - 1].capitalize()} {_per_ant_ini.year}"
    if _per_ant_ini and _per_ant_fin and _per_ant_etq and not _pide_anterior_explicito:
        label_a = _etq_pend or "Este mes"
        _marca_cmp = str(tema.get("marca") or tema.get("marca_detectada") or "").strip()
        _cat_cmp = str(tema.get("categoria") or pend.get("categoria") or "")
        _es_ctx_marca = bool(_marca_cmp) or _cat_cmp in ("ventas_marca", "stock_marca", "productos_marca", "top_marca") or bool(tema.get("es_marca"))
        if _es_ctx_marca and _marca_cmp:
            _params_prd = {
                "inicio_a": fi.isoformat(), "fin_a": ff.isoformat(),
                "inicio_b": _per_ant_ini.isoformat(), "fin_b": _per_ant_fin.isoformat(),
            }
            return _responder_comparar_libre_producto(context, _params_prd, label_a, _per_ant_etq)
        _gran_final = "dia" if por_dia else "mes"
        return _resp_comparacion_chat(
            context, pregunta, fi, ff, _per_ant_ini, _per_ant_fin,
            label_a, _per_ant_etq, _gran_final, start_time)
    _gran_texto = f"{tema.get('granularidad') or ''} {pend.get('periodo_etiqueta') or ''} {t}"
    es_semana = "semana" in _gran_texto.lower()
    if es_semana:
        ini_b, fin_b = fi - _td_cmp(days=7), ff - _td_cmp(days=7)
        label_b = "Semana anterior"
        label_a = "Esta semana"
    else:
        anio_b, mes_b = (fi.year - 1, 12) if fi.month == 1 else (fi.year, fi.month - 1)
        ultimo_b = _cal_cmp.monthrange(anio_b, mes_b)[1]
        ultimo_a = _cal_cmp.monthrange(fi.year, fi.month)[1]
        ini_b = _d_cmp(anio_b, mes_b, min(fi.day, ultimo_b))
        # Si mes A es completo (1→último día), mes B también debe ser completo.
        # El min solo aplica para meses parciales (mes en curso).
        _a_completo = (fi.day == 1 and ff.day == ultimo_a)
        fin_b = _d_cmp(anio_b, mes_b, ultimo_b if _a_completo else min(ff.day, ultimo_b))
        label_b = f"{_MESES_NOMBRE[mes_b - 1].capitalize()} {anio_b}"
        label_a = _etq_pend or "Este mes"
    _marca_cmp = str(tema.get("marca") or tema.get("marca_detectada") or "").strip()
    _cat_cmp = str(tema.get("categoria") or pend.get("categoria") or "")
    _es_ctx_marca = bool(_marca_cmp) or _cat_cmp in ("ventas_marca", "stock_marca", "productos_marca", "top_marca") or bool(tema.get("es_marca"))
    if _es_ctx_marca and _marca_cmp:
        _params_prd = {
            "inicio_a": fi.isoformat(), "fin_a": ff.isoformat(),
            "inicio_b": ini_b.isoformat(), "fin_b": fin_b.isoformat(),
        }
        return _responder_comparar_libre_producto(context, _params_prd, label_a, label_b)
    _gran_final = "semana" if es_semana else ("dia" if por_dia else "mes")
    return _resp_comparacion_chat(
        context, pregunta, fi, ff, ini_b, fin_b, label_a, label_b,
        _gran_final, start_time)


def responder_solo_dias_comparados(context, pregunta, contexto_activo, start_time):
    """Etapa temprana: «solo los días comparados» sobre una comparación activa.

    Debe correr antes de ``_respuesta_comparar_sobre_resultado`` para que el
    pedido explícito recorte el eje al periodo comparable en vez de rehacer la
    comparación completa.
    """
    _t = _qt(pregunta or "").lower().strip()
    if not _RE_SOLO_DIAS_CMP.search(_t):
        return None
    return _responder_solo_dias_comparados(
        context, pregunta, contexto_activo, start_time)


def _responder_solo_dias_comparados(context, pregunta, contexto_activo, start_time):
    """Opción A: re-muestra la comparación recortada al período comparable.

    Se activa cuando el usuario responde "sí" o "solo los días comparados"
    después de ver el gráfico de mes en curso con el eje completo (Opción B).
    """
    t = _qt(pregunta or "").lower().strip()
    _es_solo_dias = bool(_RE_SOLO_DIAS_CMP.search(t))
    _es_afirmativa = bool(_re.match(r'^s[ií][\s,.!]*$', t))
    if not _es_solo_dias and not _es_afirmativa:
        return None
    tema = (contexto_activo or {}).get("tema_activo") or {}
    _ia = str(tema.get("fecha_inicio") or "")
    _fa = str(tema.get("fecha_fin") or "")
    _ib = str(tema.get("inicio_b") or "")
    # fin_b_comparado tiene el corte alineado; fin_b puede ser el mes completo
    _fb = str(tema.get("fin_b_comparado") or tema.get("fin_b") or "")
    if not all([_ia, _fa, _ib, _fb]):
        return None

    from datetime import date as _d_sd
    import calendar as _cal_sd

    def _fecha_sd(s):
        try:
            return _d_sd.fromisoformat(s[:10])
        except (TypeError, ValueError):
            return None

    fi = _fecha_sd(_ia)
    ff = _fecha_sd(_fa)
    ib = _fecha_sd(_ib)
    fb = _fecha_sd(_fb)
    if not all([fi, ff, ib, fb]):
        return None

    # La bandera mes_en_curso puede perderse al cambiar el gráfico («en línea»).
    # Se infiere de las fechas: A empieza el día 1 del mes actual y corta antes
    # de fin de mes. Así «solo los días comparados» sigue recortando el eje.
    _mes_en_curso = bool(tema.get("mes_en_curso"))
    if not _mes_en_curso:
        _hoy_sd = _d_sd.today()
        try:
            _ult_a_sd = _cal_sd.monthrange(fi.year, fi.month)[1]
            _mes_en_curso = (
                fi.year == _hoy_sd.year and fi.month == _hoy_sd.month
                and fi.day == 1 and ff <= _hoy_sd and ff.day < _ult_a_sd
            )
        except Exception:
            _mes_en_curso = False
    if not _mes_en_curso:
        return None

    # Si fin_b no estaba alineado (mes completo), alinear al mismo día que fin_a
    if fb.day > ff.day:
        _ult_b_sd = _cal_sd.monthrange(ib.year, ib.month)[1]
        try:
            fb = fb.replace(day=min(ff.day, _ult_b_sd))
        except ValueError:
            pass

    label_a = str(tema.get("label_a") or "Período actual")
    label_b = str(tema.get("label_b") or "Período anterior")
    gran = str(tema.get("granularidad") or "dia")
    result = _resp_comparacion_chat(
        context, pregunta, fi, ff, ib, fb, label_a, label_b, gran, start_time
    )
    if result is not None:
        result["solo_dias"] = True  # indica al frontend que pase solo_dias=true
    return result


# ══════════════════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════════════════
# Parte 2 · Área 1: comparaciones (acciones, pre-check, continuaciones)
# Bloques movidos tal cual desde flujo_principal.py, sin cambios de lógica.
# ══════════════════════════════════════════════════════════════════════════

_OTRO_ANIO_TEXTOS = frozenset({
    "de otro año", "de otro ano", "otro año", "otro ano",
    "en otro año", "en otro ano", "a otro año", "a otro ano",
    "de que año", "de que ano", "que año", "que ano",
})


def _responder_comparar_libre_producto(context: dict, params: dict,
                                       label_a: str, label_b: str) -> dict:
    """Compara los productos de una marca entre dos periodos."""
    from django.db import connection as _conn_prd
    _ia_str = params["inicio_a"]
    _fa_str = params["fin_a"]
    _ib_str = params["inicio_b"]
    _fb_str = params["fin_b"]
    _ta_prd = (get_contexto_activo(context["user_id"]) or {}).get("tema_activo") or {}
    _marca_prd = str(_ta_prd.get("marca") or _ta_prd.get("marca_detectada") or "").strip()
    if not _marca_prd:
        return {"success": False, "error": "No hay marca en contexto.", "status_code": 400}

    def _run_prd(fi, ff):
        _parts = [
            "SELECT a.nombre AS producto,",
            "       ROUND(SUM(df.cantidad * df.preuni), 2) AS monto_total",
            "FROM detfactu df",
            "JOIN factura f ON f.idfactura = df.idfactura",
            "JOIN articulos a ON a.idproduct = df.idproduct",
            "WHERE f.estado != 'ANU'",
            "  AND f.documen IN ('FAC', 'BOL')",
            "  AND f.fecha BETWEEN %s AND %s",
            "  AND TRIM(a.marca) = %s",
        ]
        _p = [fi, ff, _marca_prd]
        if not context.get("is_admin") and context.get("sucursal_id"):
            _parts.append("  AND f.idsucursal = %s")
            _p.append(context["sucursal_id"])
        _parts.append("GROUP BY a.idproduct, a.nombre ORDER BY monto_total DESC LIMIT 100")
        with _conn_prd.cursor() as _cur:
            _cur.execute("\n".join(_parts), _p)
            _rows = _cur.fetchall()
            _cols = [d[0] for d in _cur.description]
        return _cols, [list(r) for r in _rows]

    try:
        _cols_a, _rows_a = _run_prd(_ia_str, _fa_str)
        _cols_b, _rows_b = _run_prd(_ib_str, _fb_str)
    except Exception as _e_prd:
        logger.exception("comparar_libre_producto SQL error: %s", _e_prd)
        return {"success": False, "error": "Error al consultar los periodos.", "status_code": 500}

    _total_a = round(sum(float(r[1] or 0) for r in _rows_a), 2)
    _total_b = round(sum(float(r[1] or 0) for r in _rows_b), 2)
    _diff = round(_total_a - _total_b, 2)
    _pct = round(abs(_diff) / _total_b * 100, 1) if _total_b > 0 else 0.0
    _signo = "+" if _diff >= 0 else "-"
    _mas = "más" if _diff >= 0 else "menos"

    def _fmt_label_periodo(label, fi_str, ff_str):
        lbl = str(label or "").strip()
        if not lbl:
            return lbl
        lbl = lbl[0].upper() + lbl[1:] if len(lbl) > 1 else lbl.upper()
        try:
            import calendar as _cal
            fi_d = date.fromisoformat(str(fi_str)[:10])
            ff_d = date.fromisoformat(str(ff_str)[:10])
            ultimo = _cal.monthrange(ff_d.year, ff_d.month)[1]
            if not (fi_d.day == 1 and ff_d.day == ultimo):
                if "(hasta" not in lbl.lower():
                    lbl = f"{lbl} (hasta {ff_d.day:02d}/{ff_d.month:02d})"
        except Exception:
            pass
        return lbl

    _label_a_fmt = _fmt_label_periodo(label_a, _ia_str, _fa_str)
    _label_b_fmt = _fmt_label_periodo(label_b, _ib_str, _fb_str)

    _resp_txt = (
        f"{_marca_prd} vendió S/ {_total_a:,.2f} en {_label_a_fmt.lower()}, "
        f"un {_pct:.1f} % {_mas} que en {_label_b_fmt.lower()} (S/ {_total_b:,.2f})."
    ).replace("  ", " ")
    _resp_txt = _resp_txt[0].upper() + _resp_txt[1:] if _resp_txt else _resp_txt

    _fmt_p = lambda n: f"S/ {n:,.2f}"
    _tono = "verde" if _diff >= 0 else "rojo"
    _signo_t = "+" if _diff >= 0 else "-"
    return {
        "success": True,
        "tipo_respuesta": "comparacion_libre",
        "titulo": f"Comparación de {_marca_prd} — {_label_a_fmt.lower()} vs {_label_b_fmt.lower()}",
        "respuesta": _resp_txt,
        "respuesta_texto": _resp_txt,
        "texto": _resp_txt,
        "label_a": _label_a_fmt,
        "label_b": _label_b_fmt,
        "periodo_a": {"columnas": _cols_a, "filas": _rows_a},
        "periodo_b": {"columnas": _cols_b, "filas": _rows_b},
        "inicio_a": _ia_str, "fin_a": _fa_str,
        "inicio_b": _ib_str, "fin_b": _fb_str,
        "granularidad": "producto",
        "mes_en_curso": False,
        "hoy_dia": None,
        "total_resto_anterior": None,
        "fin_b_completo": None,
        "periodo_b_completo": None,
        "tarjetas": [
            {"etiqueta": _label_a_fmt, "valor": _fmt_p(_total_a), "tono": "azul"},
            {"etiqueta": _label_b_fmt, "valor": _fmt_p(_total_b), "tono": "naranja"},
            {"etiqueta": "Diferencia",
             "valor": f"{_signo_t}{_fmt_p(abs(_diff))}", "tono": _tono},
            {"etiqueta": "Variación",
             "valor": f"{_signo_t}{_pct} %", "tono": _tono},
        ],
    }


def detectar_comparar_libre(accion) -> bool:
    """La acción del wizard pide comparar dos períodos arbitrarios."""
    return accion == "comparar_libre"


def responder_comparar_libre(context: dict, pregunta: str) -> dict:
    """Bloque original de la acción ``comparar_libre``."""
    import json as _json_cl
    from datetime import datetime as _dt_cl
    _corte_dia_cl = None  # último día válido del mes en curso (oculta 26–31)
    try:
        _params_cl = _json_cl.loads(pregunta)
        _ia_str = _params_cl["inicio_a"]
        _fa_str = _params_cl["fin_a"]
        _ib_str = _params_cl["inicio_b"]
        _fb_str = _params_cl["fin_b"]
        _gran_cl = _params_cl.get("granularidad", "mes")
        _label_a_cl = _params_cl.get("label_a", "Período A")
        _label_b_cl = _params_cl.get("label_b", "Período B")
        # Si la semana actual va en curso, B cubre la semana completa para
        # el gráfico, pero el texto compara solo los mismos días.
        _fb_comparado_cl = _params_cl.get("fin_b_comparado")
    except Exception:
        return {"success": False, "error": "Parámetros inválidos para comparar_libre.", "status_code": 400}
    try:
        _dt_cl.strptime(_ia_str, "%Y-%m-%d")
        _dt_cl.strptime(_fa_str, "%Y-%m-%d")
        _dt_cl.strptime(_ib_str, "%Y-%m-%d")
        _dt_cl.strptime(_fb_str, "%Y-%m-%d")
    except ValueError:
        return {"success": False, "error": "Fechas inválidas para comparar_libre.", "status_code": 400}
    if _gran_cl == "producto":
        return _responder_comparar_libre_producto(context, _params_cl, _label_a_cl, _label_b_cl)
    # Ningún periodo puede consultar días posteriores a hoy.
    _hoy_cl = _dt_cl.now().date()
    for _clave_fin in ("fin_a", "fin_b"):
        _valor_fin = _params_cl[_clave_fin]
        if _dt_cl.strptime(_valor_fin, "%Y-%m-%d").date() > _hoy_cl:
            _params_cl[_clave_fin] = str(_hoy_cl)
    _fa_str = _params_cl["fin_a"]
    _fb_str = _params_cl["fin_b"]
    _fb_original_cl = _fb_str  # fin_b antes de alineación (mes completo)
    _mes_en_curso_cl = False
    if _gran_cl == "mes" and _fa_str[:7] == str(_hoy_cl)[:7]:
        _corte_dia_cl = int(_fa_str[8:10])
    # Mes en curso vs mes completo: comparar hasta el mismo día.
    if _gran_cl == "mes":
        try:
            import calendar as _cal_cl
            _ia_d = _dt_cl.strptime(_ia_str, "%Y-%m-%d").date()
            _fa_d = _dt_cl.strptime(_fa_str, "%Y-%m-%d").date()
            _ib_d = _dt_cl.strptime(_ib_str, "%Y-%m-%d").date()
            _fb_d = _dt_cl.strptime(_fb_str, "%Y-%m-%d").date()
            _ult_a = _cal_cl.monthrange(_ia_d.year, _ia_d.month)[1]
            _ult_b = _cal_cl.monthrange(_ib_d.year, _ib_d.month)[1]
            _a_parcial = (_ia_d.day == 1 and _fa_d.day < _ult_a and _ia_d.year == _hoy_cl.year and _ia_d.month == _hoy_cl.month)
            _b_parcial = (_ib_d.day == 1 and _fb_d.day < _ult_b and _ib_d.year == _hoy_cl.year and _ib_d.month == _hoy_cl.month)
            if _a_parcial and not _b_parcial:
                _fb_d = _fb_d.replace(day=min(_fa_d.day, _ult_b))
                _fb_str = str(_fb_d)
                _params_cl["fin_b"] = _fb_str
                _corte_dia_cl = _fa_d.day
                _mes_en_curso_cl = True
            elif _b_parcial and not _a_parcial:
                _fa_d = _fa_d.replace(day=min(_fb_d.day, _ult_a))
                _fa_str = str(_fa_d)
                _params_cl["fin_a"] = _fa_str
                _corte_dia_cl = _fa_d.day
        except Exception:
            pass
    if _gran_cl == "año":
        _dfmt_cl = "%%m/%%Y"
        _grp_cl  = "YEAR(f.fecha), MONTH(f.fecha)"
        _ord_cl  = "YEAR(f.fecha), MONTH(f.fecha)"
    else:
        _dfmt_cl = "%%d/%%m/%%Y"
        _grp_cl  = "f.fecha"
        _ord_cl  = "f.fecha"

    def _run_cl(fi, ff):
        _parts_cl = [
            f"SELECT DATE_FORMAT(f.fecha, '{_dfmt_cl}') AS dia,",
            "       SUM(f.total) AS total_vendido",
            "FROM factura f",
            "WHERE f.estado != 'ANU'",
            "  AND f.documen IN ('FAC', 'BOL')",
            "  AND f.fecha BETWEEN %s AND %s",
        ]
        _p_cl = [fi, ff]
        if not context.get("is_admin") and context.get("sucursal_id"):
            _parts_cl.append("  AND f.idsucursal = %s")
            _p_cl.append(context["sucursal_id"])
        _parts_cl.append(f"GROUP BY {_grp_cl} ORDER BY {_ord_cl} LIMIT 500")
        with connection.cursor() as _cur:
            _cur.execute("\n".join(_parts_cl), _p_cl)
            _rows = _cur.fetchall()
            _cols = [d[0] for d in _cur.description]
        return _cols, [list(r) for r in _rows]

    try:
        _cols_a, _rows_a = _run_cl(_ia_str, _fa_str)
        _cols_b, _rows_b = _run_cl(_ib_str, _fb_str)
        # Mes en curso: descartar días posteriores al corte que pudiera
        # haber cargado la base por error (la tabla no debe mostrarlos).
        if _corte_dia_cl:
            def _dia_cl(r):
                _s = str(r[0])
                return int(_s.split("/")[0]) if "/" in _s else None
            _rows_a = [r for r in _rows_a if (_dia_cl(r) or 0) <= _corte_dia_cl]
            _rows_b = [r for r in _rows_b if (_dia_cl(r) or 0) <= _corte_dia_cl]
        # Mes en curso vs año anterior: consulta adicional del mes completo
        _cols_b_full, _rows_b_full, _total_b_resto_cl = None, [], 0.0
        if _mes_en_curso_cl and not _params_cl.get("solo_dias"):
            _cols_b_full, _rows_b_full = _run_cl(_ib_str, _fb_original_cl)
            _total_b_resto_cl = round(sum(
                float(r[1] or 0) for r in _rows_b_full
                if (_dia_cl(r) or 0) > _corte_dia_cl
            ), 2)
    except Exception as _e_cl:
        logger.exception("comparar_libre SQL error: %s", _e_cl)
        return {"success": False, "error": "Error al consultar los períodos.", "status_code": 500}

    # ── Período vacío: si uno de los dos no tiene datos ───────────────────
    _a_vacio = len(_rows_a) == 0 or all((r[1] or 0) == 0 for r in _rows_a)
    _b_vacio = len(_rows_b) == 0 or all((r[1] or 0) == 0 for r in _rows_b)
    if _a_vacio or _b_vacio:
        # Obtener la fecha mínima con ventas reales (filtro de sucursal incluido)
        try:
            _min_parts = [
                "SELECT MIN(fecha) FROM factura",
                "WHERE estado != 'ANU'",
                "  AND documen IN ('FAC', 'BOL')",
                "  AND total > 0",
            ]
            _min_p = []
            if not context.get("is_admin") and context.get("sucursal_id"):
                _min_parts.append("  AND idsucursal = %s")
                _min_p.append(context["sucursal_id"])
            with connection.cursor() as _cur_min:
                _cur_min.execute("\n".join(_min_parts), _min_p)
                _min_row = _cur_min.fetchone()
            _min_fecha_cl = str(_min_row[0]) if _min_row and _min_row[0] else None
        except Exception:
            _min_fecha_cl = None

        if _a_vacio and not _b_vacio:
            _which_cl = "a"
            _label_vacio_cl  = _label_a_cl
            _label_datos_cl  = _label_b_cl
            _unico_cols = _cols_b
            _unico_rows = _rows_b
        elif _b_vacio and not _a_vacio:
            _which_cl = "b"
            _label_vacio_cl  = _label_b_cl
            _label_datos_cl  = _label_a_cl
            _unico_cols = _cols_a
            _unico_rows = _rows_a
        else:
            # Ambos vacíos
            return {
                "success": True,
                "tipo_respuesta": "comparacion_libre",
                "periodo_vacio": {
                    "which": "both",
                    "label_vacio":    _label_a_cl,
                    "label_con_datos": None,
                    "min_fecha":      _min_fecha_cl,
                },
                "granularidad": _gran_cl,
            }

        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "periodo_vacio": {
                "which":          _which_cl,
                "label_vacio":    _label_vacio_cl,
                "label_con_datos": _label_datos_cl,
                "min_fecha":      _min_fecha_cl,
            },
            "periodo_unico": {"columnas": _unico_cols, "filas": _unico_rows},
            "granularidad": _gran_cl,
        }

    # ── Texto enriquecido de comparación ─────────────────────────────────
    _rows_b_txt = _rows_b
    if _fb_comparado_cl and _gran_cl == "semana":
        _dia_limite_txt = int(_fb_comparado_cl[8:10])
        _filtradas = [
            r for r in _rows_b
            if int(str(r[0]).split("/")[0]) <= _dia_limite_txt
        ]
        if _filtradas:
            _rows_b_txt = _filtradas
    if not _rows_b_txt:
        _rows_b_txt = _rows_b
    _total_a_cl = round(sum(float(r[1] or 0) for r in _rows_a), 2)
    _total_b_cl = round(sum(float(r[1] or 0) for r in _rows_b_txt), 2)
    def _fmt_sol(n):
        return f"S/ {n:,.2f}"
    _diff_cl   = round(_total_a_cl - _total_b_cl, 2)
    _pct_cl    = round(abs(_diff_cl) / _total_b_cl * 100, 1) if _total_b_cl > 0 else 0.0
    _signo_cl  = "+" if _diff_cl >= 0 else "-"
    _mas_cl    = "más" if _diff_cl >= 0 else "menos"

    def _cap_label_txt_cl(valor):
        _txt = " ".join(
            w.capitalize() if w.lower() in _MESES_ESP else w
            for w in str(valor or "").split()
        )
        return (_txt[:1].upper() + _txt[1:]) if _txt else str(valor or "")

    _label_a_cl = _cap_label_txt_cl(_label_a_cl)
    _label_b_cl = _cap_label_txt_cl(_label_b_cl)

    def _en_frase_label_cl(valor):
        _txt = str(valor or "").strip()
        # Evita «a favor de del 01/11…»: los rangos se nombran sin el "del".
        _txt = _re.sub(r"^del\s+", "", _txt, flags=_re.IGNORECASE)
        return (_txt[:1].lower() + _txt[1:]) if _txt else _txt

    def _con_articulo_label_cl(valor, mayuscula=False):
        _txt = _en_frase_label_cl(valor)
        _bajo = _txt.lower()
        if _bajo.startswith("semana "):
            return ("La " if mayuscula else "la ") + _bajo
        if _bajo.startswith("mes "):
            return ("El " if mayuscula else "el ") + _bajo
        return (_txt[:1].upper() + _txt[1:]) if mayuscula else _txt

    # El texto empieza por el periodo más reciente y nombra el anterior
    # en minúscula a mitad de frase ("... más que la semana anterior").
    try:
        _a_es_reciente_cl = (
            _dt_cl.strptime(_ia_str, "%Y-%m-%d").date()
            >= _dt_cl.strptime(_ib_str, "%Y-%m-%d").date()
        )
    except ValueError:
        _a_es_reciente_cl = True
    if _a_es_reciente_cl:
        _lbl_reciente_cl, _tot_reciente_cl = (
            _con_articulo_label_cl(_label_a_cl, mayuscula=True), _total_a_cl)
        _lbl_anterior_cl, _tot_anterior_cl = (
            _con_articulo_label_cl(_label_b_cl), _total_b_cl)
    else:
        _lbl_reciente_cl, _tot_reciente_cl = (
            _con_articulo_label_cl(_label_b_cl, mayuscula=True), _total_b_cl)
        _lbl_anterior_cl, _tot_anterior_cl = (
            _con_articulo_label_cl(_label_a_cl), _total_a_cl)
    _diff_rec_cl = round(_tot_reciente_cl - _tot_anterior_cl, 2)
    _pct_rec_cl = (
        round(abs(_diff_rec_cl) / _tot_anterior_cl * 100, 1)
        if _tot_anterior_cl > 0 else 0.0
    )
    _mas_rec_cl = "más" if _diff_rec_cl >= 0 else "menos"
    # Aclarar el corte real con fechas exactas, en orden cronológico.
    # Antes se decía "del 1 al 26 de cada mes", lo cual ocultaba que el
    # mes anterior también se corta el día 26 y no estaba completo.
    _comparar_hasta_cl = ""
    if _ia_str and _fa_str and _ib_str and _fb_str:
        def _ddmm_cl(_iso_cl):
            try:
                _f_cl = _dt_cl.strptime(str(_iso_cl)[:10], "%Y-%m-%d").date()
                return f"{_f_cl.day:02d}/{_f_cl.month:02d}"
            except (TypeError, ValueError):
                return str(_iso_cl or "")[:10]

        # Mismo orden que la frase: primero el período reciente, luego el
        # anterior (antes se imprimían en orden cronológico, al revés).
        if _a_es_reciente_cl:
            _ini_reciente_cl, _fin_reciente_cl = _ia_str, _fa_str
            _ini_anterior_cl, _fin_anterior_cl = _ib_str, _fb_str
        else:
            _ini_reciente_cl, _fin_reciente_cl = _ib_str, _fb_str
            _ini_anterior_cl, _fin_anterior_cl = _ia_str, _fa_str
        if (_ini_reciente_cl[:4] != _ini_anterior_cl[:4]
                and _ini_reciente_cl[5:] == _ini_anterior_cl[5:]
                and _fin_reciente_cl[5:] == _fin_anterior_cl[5:]):
            # Dos años comparados con el mismo corte: 01/01–05/12 de cada año.
            _comparar_hasta_cl = (
                f" ({_ddmm_cl(_ini_reciente_cl)}–"
                f"{_ddmm_cl(_fin_reciente_cl)} de cada año)"
            )
        else:
            _comparar_hasta_cl = (
                f" ({_ddmm_cl(_ini_reciente_cl)}–{_ddmm_cl(_fin_reciente_cl)} vs "
                f"{_ddmm_cl(_ini_anterior_cl)}–{_ddmm_cl(_fin_anterior_cl)})"
            )
    if _tot_anterior_cl > 0:
        _resp_txt_cl = (
            f"{_lbl_reciente_cl} vendió {_fmt_sol(_tot_reciente_cl)}, "
            f"un {_pct_rec_cl} % {_mas_rec_cl} que {_lbl_anterior_cl} "
            f"({_fmt_sol(_tot_anterior_cl)}){_comparar_hasta_cl}."
        )
    else:
        _resp_txt_cl = (
            f"{_lbl_reciente_cl} vendió {_fmt_sol(_tot_reciente_cl)}, "
            f"sin ventas en {_lbl_anterior_cl}{_comparar_hasta_cl}."
        )
    # Día de mayor diferencia — alinear por número de día del mes (1..31)
    if _gran_cl == "mes" and _rows_a and _rows_b:
        _map_a_txt = {}
        for r in _rows_a:
            _dk = int(str(r[0]).split('/')[0]) if '/' in str(r[0]) else int(r[0] or 0)
            _map_a_txt[_dk] = float(r[1] or 0)
        _map_b_txt = {}
        for r in _rows_b:
            _dk = int(str(r[0]).split('/')[0]) if '/' in str(r[0]) else int(r[0] or 0)
            _map_b_txt[_dk] = float(r[1] or 0)
        _map_reciente_txt = _map_a_txt if _a_es_reciente_cl else _map_b_txt
        _map_anterior_txt = _map_b_txt if _a_es_reciente_cl else _map_a_txt
        _lbl_reciente_dk_cl = _con_articulo_label_cl(
            _label_a_cl if _a_es_reciente_cl else _label_b_cl, mayuscula=True)
        _lbl_anterior_dk_cl = _con_articulo_label_cl(
            _label_b_cl if _a_es_reciente_cl else _label_a_cl)
        _max_dv_cl, _max_dk_cl = 0.0, 0
        for _k_cl in set(list(_map_reciente_txt.keys()) + list(_map_anterior_txt.keys())):
            _dv_cl = abs(
                _map_reciente_txt.get(_k_cl, 0) - _map_anterior_txt.get(_k_cl, 0))
            if _dv_cl > _max_dv_cl:
                _max_dv_cl, _max_dk_cl = _dv_cl, _k_cl
        if _max_dk_cl:
            _v_rec_cl = _map_reciente_txt.get(_max_dk_cl, 0)
            _v_ant_cl = _map_anterior_txt.get(_max_dk_cl, 0)
            _lbl_favor_cl = (
                _lbl_reciente_dk_cl if _v_rec_cl >= _v_ant_cl
                else _lbl_anterior_dk_cl
            )
            _resp_txt_cl += (
                f"\nEl día {_max_dk_cl} fue el de mayor diferencia: "
                f"+{_fmt_sol(_max_dv_cl)} a favor de "
                f"{_en_frase_label_cl(_lbl_favor_cl)}."
            )
    if _mes_en_curso_cl and not _params_cl.get("solo_dias"):
        _resp_txt_cl += (
            f"\n¿Quieres ver solo los días comparados (1 al {_corte_dia_cl})"
            f" o lo prefieres en línea, en tabla o como reporte?"
        )
    else:
        _resp_txt_cl += "\n¿Lo quieres en línea, en tabla o te lo preparo como reporte?"
    # Tarjetas con el MISMO sentido que el texto y la fila TOTAL: primero el
    # período más reciente, luego el anterior; diferencia = reciente - anterior
    # y variación % calculada sobre el anterior (no sobre el reciente).
    _tono_diff_cl = "verde" if _diff_rec_cl >= 0 else "rojo"
    _signo_tarj_cl = "+" if _diff_rec_cl >= 0 else "-"

    def _nombre_tarjeta_cl(valor):
        _txt = str(valor or "").strip()
        for _art in ("La ", "El ", "la ", "el "):
            if _txt.startswith(_art):
                _txt = _txt[len(_art):]
                break
        return (_txt[:1].upper() + _txt[1:]) if _txt else str(valor or "")

    _devolver_mes_completo = (
        _mes_en_curso_cl and not _params_cl.get("solo_dias") and _cols_b_full
    )
    # Persistir mes_en_curso para que _responder_solo_dias_comparados lo lea.
    if _devolver_mes_completo:
        _ta_mec = (get_contexto_activo(context["user_id"]) or {}).get("tema_activo") or {}
        _ta_mec = {k: v for k, v in _ta_mec.items() if k != "reporte_conv"}
        _ta_mec["mes_en_curso"] = True
        upsert_contexto(context["user_id"], nuevo_turno=None,
                        tema_activo=_ta_mec, pregunta_pendiente=None)
    return {
        "success": True,
        "tipo_respuesta": "comparacion_libre",
        "periodo_a": {"columnas": _cols_a, "filas": _rows_a},
        "periodo_b": {"columnas": _cols_b, "filas": _rows_b},
        "inicio_a": _ia_str, "fin_a": _fa_str,
        "inicio_b": _ib_str, "fin_b": _fb_str,
        "granularidad": _gran_cl,
        # El frontend necesita las etiquetas reales: si faltan, vuelve a
        # pedir la comparación con "Período A/B" y sobrescribe el texto.
        "label_a": _label_a_cl, "label_b": _label_b_cl,
        "label_largo_a": _label_a_cl, "label_largo_b": _label_b_cl,
        "respuesta_texto": _resp_txt_cl,
        "mes_en_curso": bool(_devolver_mes_completo),
        "hoy_dia": _corte_dia_cl if _devolver_mes_completo else None,
        "total_resto_anterior": _total_b_resto_cl if _devolver_mes_completo else None,
        "fin_b_completo": _fb_original_cl if _devolver_mes_completo else None,
        "periodo_b_completo": (
            {"columnas": _cols_b_full, "filas": _rows_b_full}
            if _devolver_mes_completo else None
        ),
        "tarjetas": [
            {"etiqueta": _nombre_tarjeta_cl(_lbl_reciente_cl),
             "valor": _fmt_sol(_tot_reciente_cl), "tono": "azul"},
            {"etiqueta": _nombre_tarjeta_cl(_lbl_anterior_cl),
             "valor": _fmt_sol(_tot_anterior_cl), "tono": "naranja"},
            {"etiqueta": "Diferencia",
             "valor": f"{_signo_tarj_cl}{_fmt_sol(abs(_diff_rec_cl))}",
             "tono": _tono_diff_cl},
            {"etiqueta": "Variación",
             "valor": f"{_signo_tarj_cl}{_pct_rec_cl} %",
             "tono": _tono_diff_cl},
        ],
    }

def detectar_comparar_periodo(accion) -> bool:
    """La acción del wizard pide comparar con el período anterior."""
    return accion == "comparar_periodo"


def responder_comparar_periodo(context: dict, pregunta: str) -> dict:
    """Bloque original de la acción ``comparar_periodo``."""
    import json as _json_cmp
    from datetime import datetime as _dt_cmp, timedelta as _td_cmp
    import calendar as _cal_cmp
    try:
        _params = _json_cmp.loads(pregunta)
        _fi_str   = _params["fecha_inicio"]
        _ff_str   = _params["fecha_fin"]
        _tipo_cmp = _params.get("tipo", "semana")
    except Exception:
        return {"success": False, "error": "Parámetros inválidos para comparar_periodo.", "status_code": 400}
    try:
        _fi = _dt_cmp.strptime(_fi_str, "%Y-%m-%d").date()
        _ff = _dt_cmp.strptime(_ff_str, "%Y-%m-%d").date()
    except ValueError:
        return {"success": False, "error": "Fechas inválidas para comparar_periodo.", "status_code": 400}
    if _tipo_cmp == "semana":
        # Align to full Monday-Sunday: find Monday of _fi's week
        _weekday = _fi.weekday()          # 0=Mon, 1=Tue, …
        _lunes   = _fi - _td_cmp(days=_weekday)
        _domingo = _lunes + _td_cmp(days=6)
        _fi_ant  = _lunes  - _td_cmp(days=7)
        # Bug3: comparar solo los mismos dias transcurridos (no semana completa).
        _ff_ant  = _fi_ant + (_ff - _lunes)
    else:
        _mes_ant    = _fi.month - 1 or 12
        _anio_ant   = _fi.year if _fi.month > 1 else _fi.year - 1
        _ultimo_dia = _cal_cmp.monthrange(_anio_ant, _mes_ant)[1]
        _fi_ant = _fi.replace(year=_anio_ant, month=_mes_ant, day=1)
        # Misma ventana de días que el mes consultado (hasta hoy), no el mes
        # anterior completo: el gráfico se corta en el mismo día (p. ej. 1–27).
        _ff_ant = _fi.replace(year=_anio_ant, month=_mes_ant,
                              day=min(_ff.day, _ultimo_dia))
    _sql_parts = [
        "SELECT DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS dia,",
        "       SUM(f.total) AS total_vendido",
        "FROM factura f",
        "WHERE f.estado != 'ANU'",
        "  AND f.documen IN ('FAC', 'BOL')",
        "  AND f.fecha BETWEEN %s AND %s",
    ]
    _sql_params = [str(_fi_ant), str(_ff_ant)]
    if not context.get("is_admin") and context.get("sucursal_id"):
        _sql_parts.append("  AND f.idsucursal = %s")
        _sql_params.append(context["sucursal_id"])
    _sql_parts.append("GROUP BY f.fecha ORDER BY f.fecha ASC LIMIT 500")
    _sql_cmp = "\n".join(_sql_parts)
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql_cmp, _sql_params)
            _rows = _cur.fetchall()
            _cols = [d[0] for d in _cur.description]
    except Exception as _e:
        logger.exception("comparar_periodo SQL error: %s", _e)
        return {"success": False, "error": "Error al consultar el período anterior.", "status_code": 500}
    _filas = [list(r) for r in _rows]
    _totales = calcular_totales_y_kpis(_cols, _filas)
    return {
        "success": True,
        "tipo_respuesta": "comparacion",
        "columnas": _cols,
        "filas": _filas,
        "total_filas": len(_filas),
        "totales": _totales,
    }

def detectar_comparacion_libre_pre(pregunta: str):
    """Pre-check: la pregunta nombra dos períodos para comparar."""
    return _detectar_comparacion_libre(pregunta)


def responder_comparacion_libre_pre(context: dict, pregunta: str,
                                    start_time: float,
                                    _comp_libre: dict):
    """Respuesta del pre-check de comparación libre."""
    if _comp_libre:
        _lca = _comp_libre.get("label_corto_a") or _comp_libre["label_a"]
        _lcb = _comp_libre.get("label_corto_b") or _comp_libre["label_b"]

        def _txt_comparando_frase_cl():
            """Mismo orden que la frase: primero A, luego B (no cronológico)."""
            from datetime import datetime as _dt_cl
            def _ddmm_cl(_iso_cl):
                try:
                    _f_cl = _dt_cl.strptime(str(_iso_cl)[:10], "%Y-%m-%d").date()
                    return f"{_f_cl.day:02d}/{_f_cl.month:02d}"
                except (TypeError, ValueError):
                    return str(_iso_cl or "")[:10]

            def _en_frase_cl(_valor_cl):
                _txt_cl = str(_valor_cl or "").strip()
                _bajo_cl = _txt_cl.lower()
                if _bajo_cl.startswith("semana "):
                    return "la " + _bajo_cl
                if _bajo_cl.startswith("mes "):
                    return "el " + _bajo_cl
                return _txt_cl[:1].lower() + _txt_cl[1:]

            return (
                f"Comparando {_en_frase_cl(_lca)} "
                f"({_ddmm_cl(_comp_libre['inicio_a'])}\u2013{_ddmm_cl(_comp_libre['fin_a'])}) con "
                f"{_en_frase_cl(_lcb)} "
                f"({_ddmm_cl(_comp_libre['inicio_b'])}\u2013{_ddmm_cl(_comp_libre['fin_b'])})."
            )

        # Bug B: calcular fin_b_cmp ANTES de construir el texto para que la frase
        # muestre el mismo día de la semana en curso (no el domingo completo).
        try:
            from datetime import date as _d_fc2, timedelta as _td_fc2
            _hoy_cmp = _d_fc2.today()
            _gran_cmp = _comp_libre.get("granularidad") or "mes"
            _fin_b_cmp = None
            if _gran_cmp == "semana":
                # Cortar fin_b al mismo día de la semana que hoy (no domingo completo).
                _fin_b_cmp = min(
                    _d_fc2.fromisoformat(_comp_libre["fin_b"][:10]),
                    _hoy_cmp - _td_fc2(days=7)).isoformat()
                _comp_libre["fin_b"] = _fin_b_cmp
            else:
                _ia_cmp = _d_fc2.fromisoformat(_comp_libre["inicio_a"][:10])
                if (_ia_cmp.year, _ia_cmp.month) == (_hoy_cmp.year, _hoy_cmp.month):
                    _fin_b_cmp = min(
                        _d_fc2.fromisoformat(_comp_libre["fin_a"][:10]),
                        _hoy_cmp).isoformat()
        except (TypeError, ValueError):
            _fin_b_cmp = None
        _txt_cmp_cl = (_comp_libre.get("texto_comparando")
                       or _txt_comparando_frase_cl())
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="OK",
            categoria="comparacion_libre",
            sql_generado="",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        # Guardar el rango para que un "en tabla" posterior use ESTOS períodos.
        _tema_actual_cl = (get_contexto_activo(context["user_id"]) or {}).get("tema_activo") or {}
        _ta_cl = {k: v for k, v in _tema_actual_cl.items() if k != "reporte_conv"}
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _txt_cmp_cl,
                         "ts": datetime.now().isoformat()},
            tema_activo={
                **_ta_cl,
                "es_comparacion": True,
                "fecha_inicio": _comp_libre["inicio_a"],
                "fecha_fin": _comp_libre["fin_a"],
                "inicio_b": _comp_libre["inicio_b"],
                "fin_b": _comp_libre["fin_b"],
                "label_a": _lca, "label_b": _lcb,
                "fin_b_comparado": _fin_b_cmp,
                "granularidad": _comp_libre.get("granularidad") or "mes",
                "categoria": _ta_cl.get("categoria") or "ventas",
                "grafico_activo": True,
            },
            pregunta_pendiente=None,
        )
        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "respuesta": _txt_cmp_cl,
            "inicio_a":    _comp_libre["inicio_a"],
            "fin_a":       _comp_libre["fin_a"],
            "label_a":     _lca,
            "label_largo_a": _comp_libre["label_a"],
            "inicio_b":    _comp_libre["inicio_b"],
            "fin_b":       _comp_libre["fin_b"],
            "label_b":     _lcb,
            "label_largo_b": _comp_libre["label_b"],
            "fin_b_comparado": _fin_b_cmp,
            "respuesta_texto": _txt_cmp_cl,
            "granularidad": _comp_libre["granularidad"],
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": True,
            "log_id": None,
        }

def detectar_comparacion_continuacion(pregunta: str, accion=None) -> bool:
    """«y comparado con…» sobre la última consulta de ventas."""
    if accion:
        return False
    _pv = _qt(str(pregunta or "")).lower()
    return bool(_RE_COMPARACION_CONTINUACION.match(_pv))


def responder_comparacion_continuacion(context: dict, pregunta: str,
                                       contexto_activo, start_time: float):
    """Comparación de continuación (mes/semana/año anterior)."""
    _pv = _qt(str(pregunta or "")).lower()

    # «y comparado con el mes pasado» / «y vs octubre» sobre la ÚLTIMA
    # consulta de ventas: comparar_libre en Python, nunca Gemini.
    if _RE_COMPARACION_CONTINUACION.match(_pv):
        _ta_comp = dict((contexto_activo or {}).get("tema_activo") or {})
        _pend_raw = (contexto_activo or {}).get("pregunta_pendiente")
        _pend_comp = {}
        if _pend_raw:
            try:
                _cand = _json_global.loads(_pend_raw)
                if isinstance(_cand, dict):
                    _pend_comp = _cand
            except (TypeError, ValueError):
                pass
        _fi_s = str(_ta_comp.get("fecha_inicio")
                    or _pend_comp.get("fecha_inicio") or "")
        _ff_s = str(_ta_comp.get("fecha_fin")
                    or _pend_comp.get("fecha_fin") or "")
        _categoria_comp = str(_ta_comp.get("categoria")
                              or _pend_comp.get("categoria") or "")
        _reciente_comp = _tema_reciente(
            _ta_comp.get("temas_recientes"), ()) or {}
        _es_ventas_comp = (
            _categoria_comp == "ventas"
            or (_categoria_comp == "financiero" and (
                "factura" in str(_ta_comp.get("sql") or "").lower()
                or str(_reciente_comp.get("categoria") or "") == "ventas"))
        )
        _marca_comp = str(_ta_comp.get("marca") or _ta_comp.get("marca_detectada") or "").strip()
        if _fi_s and _ff_s and (_es_ventas_comp or _marca_comp) and not _ta_comp.get("pdf_edit"):
            try:
                from datetime import date as _d_cc, timedelta as _td_cc
                import calendar as _cal_cc
                _fi_comp = _d_cc.fromisoformat(_fi_s[:10])
                _ff_comp = _d_cc.fromisoformat(_ff_s[:10])
                if _ff_comp > _d_cc.today():
                    _ff_comp = _d_cc.today()
                _per_b = _detectar_periodo_simple(_pv)
                _es_anio_comp = (str(_ta_comp.get("granularidad") or "")
                                 == "anio"
                                 or str(_ta_comp.get("periodo_etiqueta") or "")
                                 .lower().startswith(("año", "ano")))
                # Bug1: «el mismo mes del año pasado» → mismo mes, año-1
                _es_mismo_mes_ap = bool(
                    _re.search(r"\bmismo\s+mes\b", _pv)
                    and any(k in _pv for k in ("ano pasado", "año pasado",
                                                "ano anterior", "año anterior")))
                # Bug1: mes explícito («diciembre del año pasado») →
                # _per_b ya contiene el mes correcto en año-1 tras la corrección
                # en periodos.py; usarlo aunque "pasado" esté en el texto.
                _pv_mes_explicito = any(
                    _re.search(rf"\b{_mn_ex}\b", _pv)
                    for _mn_ex in (
                        "enero", "febrero", "marzo", "abril", "mayo", "junio",
                        "julio", "agosto", "septiembre", "octubre", "noviembre",
                        "diciembre", "ene", "feb", "mar", "abr", "may", "jun",
                        "jul", "ago", "sep", "oct", "nov", "dic"))

                if _es_mismo_mes_ap:
                    _ib_comp = _fi_comp.replace(year=_fi_comp.year - 1)
                    _bf_comp = _ff_comp.replace(year=_ff_comp.year - 1)
                elif (_per_b and not _es_anio_comp
                        and ("pasado" not in _pv and "anterior" not in _pv
                             or (_pv_mes_explicito and _per_b[3] == "mes"))):
                    _ib_comp, _bf_comp = _per_b[0], _per_b[1]
                elif _es_anio_comp:
                    _ib_comp = _fi_comp.replace(year=_fi_comp.year - 1)
                    _bf_comp = _ff_comp.replace(year=_ff_comp.year - 1)
                elif "semana" in (_ta_comp.get("periodo_etiqueta") or "").lower():
                    _ib_comp, _bf_comp = (
                        _fi_comp - _td_cc(days=7), _ff_comp - _td_cc(days=7))
                else:
                    _anio_b = (_fi_comp.year - 1 if _fi_comp.month == 1
                               else _fi_comp.year)
                    _mes_b = 12 if _fi_comp.month == 1 else _fi_comp.month - 1
                    _ult_b = _cal_cc.monthrange(_anio_b, _mes_b)[1]
                    _ult_a_cont = _cal_cc.monthrange(_fi_comp.year, _fi_comp.month)[1]
                    _a_completo_cont = (_fi_comp.day == 1 and _ff_comp.day == _ult_a_cont)
                    _ib_comp = _fi_comp.replace(
                        year=_anio_b, month=_mes_b, day=1)
                    _bf_comp = _ff_comp.replace(
                        year=_anio_b, month=_mes_b,
                        day=_ult_b if _a_completo_cont else min(_ff_comp.day, _ult_b))
                if _marca_comp:
                    _gran_comp = "producto"
                else:
                    _gran_comp = ("semana" if "semana" in (
                        _ta_comp.get("periodo_etiqueta") or "").lower() else "mes")
                if _es_anio_comp and not _marca_comp:
                    _lbl_a = f"Año {_fi_comp.year}"
                    _lbl_b = f"Año {_ib_comp.year}"
                elif _gran_comp == "producto" or _gran_comp == "mes":
                    _lbl_a = _label_mes_anio(_fi_comp)
                    _lbl_b = _label_mes_anio(_ib_comp)
                else:
                    _lbl_a = "Esta semana"
                    _lbl_b = "Semana pasada"
                return _resp_comparacion_chat(
                    context, pregunta, _fi_comp, _ff_comp,
                    _ib_comp, _bf_comp, _lbl_a, _lbl_b,
                    _gran_comp, start_time)
            except Exception:
                logger.exception("comparación de continuación falló")
    return None


def detectar_otro_anio(pregunta: str, accion=None) -> bool:
    """«de otro año» / «qué año» → preguntar el año real disponible."""
    if accion:
        return False
    _t = _qt(pregunta or "").lower().strip().rstrip("?.!")
    return _t in _OTRO_ANIO_TEXTOS


def responder_otro_anio(context: dict, contexto_activo):
    """Mensaje con los años reales disponibles para el dominio activo."""
    _t_otro_anio = _qt(pregunta or "").lower().strip().rstrip("?.!")
    if _t_otro_anio in {"de otro año", "de otro ano", "otro año", "otro ano",
                        "en otro año", "en otro ano", "a otro año", "a otro ano",
                        "de que año", "de que ano", "que año", "que ano"}:
        from .periodos import msg_de_que_anio as _msg_de_que_anio
        _ta_oa = (contexto_activo or {}).get("tema_activo") or {}
        _dom_oa = str(_ta_oa.get("categoria") or _ta_oa.get("dominio") or "ventas")
        if _dom_oa in ("financiero", "ventas"):
            _dom_oa = "ventas"
        elif _dom_oa in ("creditos", "credito", "notas_credito"):
            _dom_oa = "nc"
        elif _dom_oa not in ("ventas", "compras", "cobranzas", "nc", "clientes"):
            _dom_oa = "ventas"
        _msg_oa = _msg_de_que_anio(context, _dom_oa)
        return {
            "success": True, "tipo_respuesta": "conversacion",
            "respuesta": _msg_oa, "mostrar": "texto",
            "mostrar_tabla": False, "puede_generar_reporte": False,
            "columnas": [], "filas": [], "total_filas": 0,
            "pregunta": "", "tarjetas": [], "tiene_grafico": False,
        }

def detectar_comparacion_si(pregunta: str, contexto_activo=None) -> bool:
    """«sí» tras una comparación ofrecida (sin reporte en curso)."""
    _ta = (contexto_activo or {}).get("tema_activo") or {}
    return bool(_ta.get("es_comparacion")
                and not _ta.get("reporte_conv")
                and not _ta.get("guardar_plantilla_pendiente"))


def responder_comparacion_si(context: dict, pregunta: str,
                             contexto_activo, start_time: float):
    """Vista previa SOLO de la comparación al responder «sí»."""
    _ta_cmp_early = (contexto_activo or {}).get("tema_activo") or {}
    if (_ta_cmp_early.get("es_comparacion")
            and not _ta_cmp_early.get("reporte_conv")
            and not _ta_cmp_early.get("guardar_plantilla_pendiente")):
        _tn_cmp = _qt(pregunta or "").strip().lower().rstrip(".!¡¿? ").lstrip("¿¡ ")
        _es_si_cmp = (_tn_cmp in (_AFIRMATIVAS_RESULTADO | _AFIRMATIVAS_VISTAPREVIA)
                      or ("reporte" in _tn_cmp and any(
                          k in _tn_cmp for k in ("ese", "esta", "con", "así", "asi")))
                      or (_tn_cmp.startswith("quiero") and "reporte" in _tn_cmp))
        # Mes en curso (Opción B): "sí" debe ir a "solo los días comparados" (F13b),
        # no abrir la vista previa del reporte.
        if _es_si_cmp and _ta_cmp_early.get("mes_en_curso") and not _re.search(r"\breporte\b", _tn_cmp):
            _es_si_cmp = False
        if _es_si_cmp:
            try:
                _cmp_datos = _armar_comparacion_reporte(_ta_cmp_early, context)
            except Exception as _e_cmp:
                logger.error("comparación/reporte: %s", _e_cmp)
                return _resp_vaga("No pude preparar la comparación. Inténtalo de nuevo.")
            _sql_cmp = "\n".join([
                "SELECT DAY(f.fecha) AS dia, SUM(f.total) AS total_vendido",
                "FROM factura f",
                "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
                f"  AND f.fecha BETWEEN '{_cmp_datos['inicio']}' AND '{_cmp_datos['fin']}'",
            ])
            if not context["is_admin"] and context.get("sucursal_id"):
                _sql_cmp += f"\n  AND f.idsucursal = {int(context['sucursal_id'])}"
            _log_cmp = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_sql_cmp, estado="OK",
                filas_devueltas=len(_cmp_datos["filas"]),
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
                categoria="comparacion", explicacion=_cmp_datos["titulo"],
                resumen=_cmp_datos["resumen"],
            )
            if _log_cmp and _log_cmp > 0:
                crear_conversacion(context["user_id"], _log_cmp)
                _conv_cmp = get_conversacion_activa(context["user_id"])
                if _conv_cmp:
                    _diseno_cmp = {
                        "titulo": _cmp_datos["titulo"],
                        "columnas": _cmp_datos["columnas"],
                        "encabezados": {},
                        "secciones": {"tabla": True, "resumen": True, "kpis": False,
                                      "totales": False, "grafico": True},
                        "tipo_grafico": "comparacion",
                        "comparacion": _cmp_datos["comparacion"],
                        "filas_comparacion": _cmp_datos["filas"],
                        "tipo_reporte": "comparacion",
                    }
                    actualizar_conversacion(_conv_cmp["id"], estado="vista_previa",
                                            diseno=_diseno_cmp)
            _ta_cmp_limpio = {k: v for k, v in _ta_cmp_early.items()
                              if k != "es_comparacion"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_cmp_limpio, pregunta_pendiente=None)
            return {
                "success": True, "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": "Puedes descargarlo en PDF o Excel desde la vista previa.",
                "vista_previa": {
                    "titulo": _cmp_datos["titulo"],
                    "resumen": _cmp_datos["resumen"],
                    "columnas_visibles": _cmp_datos["columnas"],
                    "columnas": _cmp_datos["columnas"],
                    "encabezados": {},
                    "primeras_filas": _cmp_datos["filas"],
                    "totales": {},
                    "total_filas": len(_cmp_datos["filas"]),
                    "total_con_limite": len(_cmp_datos["filas"]),
                    "tipo_grafico": "comparacion",
                    "serie_grafico": {
                        "labels": _cmp_datos["comparacion"]["labels"],
                        "valores": _cmp_datos["comparacion"]["actual"],
                        "titulo": _cmp_datos["titulo"],
                    },
                    "comparacion": _cmp_datos["comparacion"],
                    "secciones": {"tabla": True, "resumen": True, "kpis": False,
                                  "totales": False, "grafico": True},
                    "periodo_inicio": _cmp_datos["inicio"],
                    "periodo_fin": _cmp_datos["fin"],
                },
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": len(_cmp_datos["filas"]),
                "totales": {}, "tiene_grafico": True,
                "log_id": _log_cmp if _log_cmp and _log_cmp > 0 else None,
            }
    return None
