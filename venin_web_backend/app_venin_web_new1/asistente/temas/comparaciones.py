"""Funciones de comparación de periodos y series de gráfico de comparación."""
import logging
from datetime import date
from django.db import connection

from .periodos import _MESES_NOMBRE

logger = logging.getLogger(__name__)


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
    sucursal = context.get("sucursal_nombre") or "Todas las sucursales"
    # Texto cronológico: primero el mes anterior y luego el mes consultado.
    titulo = (f"Comparación de ventas: {meses_b} (al {corte_b}) vs "
              f"{meses_a} (al {corte_a}) – {sucursal}")
    diff = round(total_a - total_b, 2)
    pct = round(abs(diff) / total_b * 100, 1) if total_b > 0 else 0.0
    resumen = (f"Comparando del 1 al {dia_tope} de cada mes: "
               f"{meses_b} S/ {total_b:,.2f} y {meses_a} S/ {total_a:,.2f}; "
               f"diferencia de S/ {abs(diff):,.2f} ({pct:.1f} %).")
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
