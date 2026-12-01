"""Resumen de ventas en Python, con datos reales y sin Gemini.

Periodos admitidos: hoy, esta semana, este mes, la semana pasada.
Siempre con filtro de sucursal y sin fechas futuras.
"""
import logging
import re as _re
from datetime import date, timedelta

from django.db import connection

from .periodos import _qt, _detectar_periodo_simple, msg_periodo_sin_datos
from .vagos import _resp_vaga

logger = logging.getLogger(__name__)

_RE_RESUMEN = _re.compile(
    r"\bresumen\b|\bresumir\b|\bresumenes\b", _re.IGNORECASE)


def es_resumen(texto: str) -> bool:
    """Solo 'resumen' como pedido de síntesis, no 'generar reporte'."""
    t = _qt(texto or "").lower()
    if not _RE_RESUMEN.search(t):
        return False
    # Este resumen es de VENTAS: no secuestrar resúmenes de compras, clientes,
    # inventario, stock ni cobranzas (los atiende su propio flujo).
    otros = ("compra", "proveedor", "cliente", "inventario", "stock",
             "cobranza", "nota de credito", "credito", "gasto")
    habla_ventas = any(k in t for k in ("venta", "vendid", "factura", "boleta"))
    if not habla_ventas and any(k in t for k in otros):
        return False
    return True


def _rango(texto: str):
    """(inicio, fin, etiqueta, gran) o None. Rechaza fechas futuras."""
    per = _detectar_periodo_simple(texto or "")
    if not per:
        return None
    inicio, fin, etiqueta = per[0], per[1], str(per[2])
    gran = per[3] if len(per) > 3 else ""
    hoy = date.today()
    if fin > hoy:
        fin = hoy
    if inicio > fin:
        return None
    return inicio, fin, etiqueta, gran


def _dias(inicio: date, fin: date) -> int:
    return (fin - inicio).days + 1


def _sql_ventas(inicio: date, fin: date, sucursal: str = "") -> tuple:
    """SELECT agregado por día + totales, con filtro de sucursal."""
    i, f = inicio.isoformat(), fin.isoformat()
    sql = "\n".join([
        "SELECT DATE(f.fecha) AS dia,",
        "       COUNT(*) AS comprobantes,",
        "       SUM(f.documen='FAC') AS facturas,",
        "       SUM(f.documen='BOL') AS boletas,",
        "       COUNT(DISTINCT f.idcliente) AS clientes,",
        "       ROUND(SUM(COALESCE(f.total, 0)), 2) AS total",
        "FROM factura f",
        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
        f"  AND f.fecha BETWEEN '{i}' AND '{f}'",
        "  AND DATE(f.fecha) <= CURDATE()" + sucursal,
        "GROUP BY DATE(f.fecha)",
        "ORDER BY dia ASC",
        "LIMIT 400",
    ])
    return sql


def _fmt_money(valor) -> str:
    return f"S/ {float(valor or 0):,.2f}"


def calcular(context: dict, pregunta: str) -> dict | None:
    """Devuelve los datos reales del resumen o None si no aplica."""
    if not es_resumen(pregunta):
        return None
    rango = _rango(pregunta)
    if not rango:
        return None
    inicio, fin, etiqueta, gran = rango
    _sin = msg_periodo_sin_datos(context, "ventas", inicio, fin)
    if _sin:
        return {"sin_datos": _sin, "inicio": inicio, "fin": fin, "etiqueta": etiqueta}
    n_dias = _dias(inicio, fin)
    hoy = date.today()

    suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        suc = f"\n  AND f.idsucursal = {int(context['sucursal_id'])}"

    sql = _sql_ventas(inicio, fin, suc)
    try:
        with connection.cursor() as cur:
            cur.execute(sql)
            filas = [list(r) for r in cur.fetchall()]
    except Exception as exc:
        logger.error("resumen: falló la consulta: %s", exc)
        return {"error": "No pude obtener las ventas de ese periodo en este momento."}

    # Serie completa del periodo: los días sin ventas se muestran en 0 y nunca
    # se incluyen fechas futuras (el rango ya vino limitado por _rango).
    por_dia = {}
    for f in filas:
        dia = f[0]
        if isinstance(dia, str):
            try:
                dia = date.fromisoformat(str(dia)[:10])
            except ValueError:
                continue
        elif hasattr(dia, "date"):
            dia = dia.date()
        por_dia[dia] = f
    serie = []
    dia_actual = inicio
    while dia_actual <= fin:
        fila_dia = por_dia.get(dia_actual)
        serie.append((dia_actual, float(fila_dia[5] or 0) if fila_dia else 0.0))
        dia_actual += timedelta(days=1)

    total = sum(float(f[5] or 0) for f in filas)
    comps = sum(int(f[1] or 0) for f in filas)
    facturas = sum(int(f[2] or 0) for f in filas)
    boletas = sum(int(f[3] or 0) for f in filas)
    clientes = sum(int(f[4] or 0) for f in filas)
    ticket = total / comps if comps else 0.0
    mejor = max(filas, key=lambda f: float(f[5] or 0)) if filas else None
    mejor_txt = (f"{mejor[0]:%d/%m} · {_fmt_money(mejor[5])}" if mejor
                 else "Sin ventas en el periodo")
    mejor_valor = f"{mejor[0]:%d/%m}" if mejor else "—"
    mejor_detalle = _fmt_money(mejor[5]) if mejor else "Sin ventas"

    # Comparación con el periodo inmediatamente anterior, mismos días.
    ini_ant, fin_ant = inicio - timedelta(days=n_dias), inicio - timedelta(days=1)
    sql_ant = _sql_ventas(ini_ant, fin_ant, suc)
    try:
        with connection.cursor() as cur:
            cur.execute(sql_ant)
            filas_ant = [list(r) for r in cur.fetchall()]
        total_ant = sum(float(f[5] or 0) for f in filas_ant)
    except Exception as exc:
        logger.error("resumen: falló la comparación: %s", exc)
        total_ant = None
    if total_ant and total_ant > 0:
        pct = ((total - total_ant) / total_ant) * 100
        # Palabras en vez de flechas: reportlab/Helvetica no las renderiza bien.
        variacion = f"{'Subió' if pct >= 0 else 'Bajó'} {abs(pct):.1f}% vs periodo anterior"
    elif total_ant == 0:
        variacion = "Sin comparación: periodo anterior sin ventas"
    else:
        variacion = "Sin datos del periodo anterior"

    # Solo para el chat: en un solo día se habla del día, no de un rango.
    # 'variacion' se conserva tal cual para las tarjetas/PDF.
    if n_dias == 1:
        if inicio == hoy:
            prefijo = f"Hoy ({inicio:%d/%m})"
            dia_ant = "Ayer"
        elif inicio == hoy - timedelta(days=1):
            prefijo = f"Ayer ({inicio:%d/%m})"
            dia_ant = "El día anterior"
        else:
            prefijo = f"El {inicio:%d/%m}"
            dia_ant = "El día anterior"
        if dia_ant == "Ayer":
            comparativo = "frente a ayer"
            sin_datos = "No hay datos de ayer para comparar."
        else:
            comparativo = "frente al día anterior"
            sin_datos = "No hay datos del día anterior para comparar."
        if total_ant == 0:
            comparacion_chat = f"{dia_ant} no hubo ventas para comparar."
        elif total_ant and total_ant > 0:
            comparacion_chat = variacion.replace("vs periodo anterior", comparativo) + "."
        else:
            comparacion_chat = sin_datos
    else:
        prefijo = f"Del {inicio.day:02d}/{inicio.month:02d} al {fin.day:02d}/{fin.month:02d}"
        comparacion_chat = None

    fecha_txt = f"del {inicio.day:02d}/{inicio.month:02d} al {fin.day:02d}/{fin.month:02d}"
    fac_txt = f"{facturas} factura{'s' if facturas != 1 else ''}"
    bol_txt = f"{boletas} boleta{'s' if boletas != 1 else ''}"
    documentos = [t for t in (fac_txt if facturas else "", bol_txt if boletas else "") if t]
    doc_txt = " y ".join(documentos)
    comp_txt = f"{comps} comprobante{'s' if comps != 1 else ''}"
    cli_txt = f"{clientes:,} cliente{'s' if clientes != 1 else ''}"
    atend_txt = f"atendido{'s' if clientes != 1 else ''}"
    dia_txt = f"{n_dias} día{'s' if n_dias != 1 else ''}"
    titulo = f"Resumen de ventas — {etiqueta.lower()}"
    _variacion_corta = variacion.split(" vs periodo", 1)[0]
    tarjetas = [
        {"etiqueta": "Total vendido", "valor": _fmt_money(total),
         "detalle": _variacion_corta, "principal": True},
        {"etiqueta": "Comprobantes", "valor": str(comps),
         "detalle": " / ".join([f"{facturas} FAC", f"{boletas} BOL"]) if boletas
         else f"{facturas} FAC"},
        {"etiqueta": "Ticket promedio", "valor": _fmt_money(ticket)},
        {"etiqueta": "Clientes atendidos", "valor": f"{clientes:,}"},
    ]
    # En un solo día no hay "mejor día" entre varios: la consulta tampoco trae
    # hora ni comprobante individual, así que no se inventa esa tarjeta.
    if n_dias != 1:
        tarjetas.append({"etiqueta": "Mejor día", "valor": mejor_valor,
                         "detalle": mejor_detalle})

    puntos = [
        f"Ventas {fecha_txt} ({dia_txt}): {_fmt_money(total)}.",
        f"{variacion} (mismo número de días).",
        f"{comp_txt}" + (f" ({doc_txt})" if doc_txt else "")
        + f"; ticket promedio {_fmt_money(ticket)}.",
        f"Clientes atendidos: {cli_txt}.",
    ]
    respuesta = (
        f"{prefijo} vendimos **{_fmt_money(total)}**"
        + (f" ({variacion.lower()})" if n_dias != 1 else "")
        + f" en **{comp_txt}**" + (f" ({doc_txt})" if doc_txt else "")
        + f", con ticket promedio **{_fmt_money(ticket)}** "
        + f"y **{cli_txt} {atend_txt}**."
    )
    if comps == 0 and total == 0 and gran in ("semana", "mes") and inicio == hoy:
        # El periodo recién empieza (lunes o día 1 del mes): mostrar el anterior
        if gran == "semana":
            _prev_ini_r = inicio - timedelta(days=7)
            _prev_fin_r = inicio - timedelta(days=1)
            _prev_etq_r = f"{_prev_ini_r:%d/%m}–{_prev_fin_r:%d/%m}"
            _per_nombre_r = f"La semana recién empieza (lunes {inicio:%d/%m})"
            _prev_label_r = "La semana pasada"
        else:
            _prev_fin_r = inicio - timedelta(days=1)
            _prev_ini_r = _prev_fin_r.replace(day=1)
            _prev_etq_r = f"{_prev_ini_r:%d/%m}–{_prev_fin_r:%d/%m}"
            _per_nombre_r = f"{etiqueta.capitalize()} recién empieza ({inicio:%d/%m})"
            _prev_label_r = "El mes pasado"
        _sql_prev_r = _sql_ventas(_prev_ini_r, _prev_fin_r, suc)
        try:
            with connection.cursor() as _cur_r:
                _cur_r.execute(_sql_prev_r)
                _prev_filas_r = [list(r) for r in _cur_r.fetchall()]
            _prev_total_r = sum(float(f[5] or 0) for f in _prev_filas_r)
        except Exception:
            _prev_total_r = None
        if _prev_total_r and _prev_total_r > 0:
            respuesta = (
                f"{_per_nombre_r} y aún no hay ventas registradas. "
                f"{_prev_label_r} ({_prev_etq_r}) vendimos **{_fmt_money(_prev_total_r)}**. "
                "¿Quieres verlo en tabla o comparar con periodos anteriores?"
            )
        else:
            respuesta = f"{_per_nombre_r} y aún no hay ventas registradas."
    elif n_dias == 1 and comps == 0 and total == 0:
        respuesta = f"{prefijo} no hubo ventas."
    elif n_dias == 1:
        respuesta += f" {comparacion_chat}"
    elif mejor:
        respuesta += f" El mejor día fue {mejor_txt}."

    grafico = {
        "titulo": "Ventas por día",
        "etiquetas": [d.strftime("%d/%m") for d, _ in serie],
        "valores": [valor for _, valor in serie],
        "tipo": "barras" if len(serie) <= 10 else "linea",
    }
    return {
        "titulo": titulo,
        "respuesta": respuesta,
        "pregunta": pregunta,
        "sucursal": context.get("sucursal_nombre") or "General",
        "periodo": f"{inicio:%d/%m/%Y} – {fin:%d/%m/%Y}",
        "etiqueta": etiqueta,
        "inicio": inicio,
        "fin": fin,
        "tarjetas": tarjetas,
        "puntos": puntos,
        "conclusion": (
            f"Entre {inicio:%d/%m/%Y} y {fin:%d/%m/%Y} se vendió {_fmt_money(total)} "
            f"en {comp_txt}. {variacion}. "
            "Datos reales de la sucursal consultada, sin proyecciones."
        ),
        "grafico": grafico,
        "sql": sql,
        "total": total,
        "comprobantes": comps,
        "variacion": variacion,
        "mejor_dia": mejor_txt,
        "pregunta_final": "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior? "
                          "También puedo generarlo en PDF.",
    }
