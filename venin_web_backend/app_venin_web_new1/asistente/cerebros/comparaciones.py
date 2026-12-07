"""Funciones de comparación de periodos y series de gráfico de comparación."""
from __future__ import annotations

import logging
import re as _re
import time
from datetime import date, datetime

from django.db import connection

from ..audit_logger import log_query, upsert_contexto
from .periodos import (
    _MESES_NOMBRE, _MESES_ESP,
    _qt, _parsear_periodo_libre, _parsear_con_contexto_a,
    _texto_comparando_cronologico,
)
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
    texto = (
        f"Aquí tienes la comparación de {_en_frase_chat(label_a)} con "
        f"{_en_frase_chat(label_b)}, "
        f"{'día por día' if granularidad in ('dia', 'mes') else 'por semana'}. "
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
    t = _qt(pregunta or "").lower()
    pide_comparar = bool(_RE_COMPARAR_SEGUIMIENTO.search(t))
    por_dia = bool(_RE_POR_DIA_SEGUIMIENTO.search(t))
    if not pide_comparar and not por_dia:
        return None
    tema = tema_activo or {}
    # "solo los dias comparados" / "si" en contexto de mes_en_curso (Opción B):
    # lo maneja _responder_solo_dias_comparados para no rehacer la comparación completa.
    if tema.get("mes_en_curso") and (
            _RE_SOLO_DIAS_CMP.search(t)
            or _re.match(r'^s[ií][\s,.!]*$', t)):
        return None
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
    if not (fi and ff):
        return None
    _gran_texto = f"{tema.get('granularidad') or ''} {pend.get('periodo_etiqueta') or ''} {t}"
    es_semana = "semana" in _gran_texto.lower()
    if es_semana:
        ini_b, fin_b = fi - _td_cmp(days=7), ff - _td_cmp(days=7)
        label_b = "Semana anterior"
        label_a = "Esta semana"
    else:
        anio_b, mes_b = (fi.year - 1, 12) if fi.month == 1 else (fi.year, fi.month - 1)
        ultimo_b = _cal_cmp.monthrange(anio_b, mes_b)[1]
        ini_b = _d_cmp(anio_b, mes_b, min(fi.day, ultimo_b))
        fin_b = _d_cmp(anio_b, mes_b, min(ff.day, ultimo_b))
        label_b = f"{_MESES_NOMBRE[mes_b - 1].capitalize()} {anio_b}"
        label_a = str(pend.get("periodo_etiqueta") or "").strip() or "Este mes"
    _gran_final = "semana" if es_semana else ("dia" if por_dia else "mes")
    return _resp_comparacion_chat(
        context, pregunta, fi, ff, ini_b, fin_b, label_a, label_b,
        _gran_final, start_time)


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
    if not tema.get("mes_en_curso"):
        return None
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
