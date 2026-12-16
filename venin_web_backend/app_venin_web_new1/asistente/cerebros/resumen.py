"""Resumen de ventas en Python, con datos reales y sin Gemini.

Periodos admitidos: hoy, esta semana, este mes, la semana pasada.
Siempre con filtro de sucursal y sin fechas futuras.
"""
from __future__ import annotations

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
    from .seguimiento import _RE_FRASE_VENTAS_GENERAL as _re_vg_calc
    _t_calc = _qt(pregunta or "").lower()
    if not es_resumen(pregunta) and not _re_vg_calc.search(_t_calc):
        return None
    rango = _rango(pregunta)
    if not rango:
        # "como vamos/nos va/estamos" sin periodo → mes actual
        if _re_vg_calc.search(_t_calc) and not es_resumen(pregunta):
            rango = _rango("este mes")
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

    # Comparación: mes completo → mes anterior completo;
    # mes en curso (parcial) → mismos días del mes anterior; otro → mismo nº de días.
    _es_mes_completo = (
        gran == "mes" and inicio.day == 1 and
        (fin + timedelta(days=1)).month != fin.month
    )
    _es_mes_parcial = (
        gran == "mes" and inicio.day == 1 and
        fin == hoy and not _es_mes_completo
    )
    if _es_mes_completo:
        fin_ant = inicio - timedelta(days=1)
        ini_ant = fin_ant.replace(day=1)
        _label_comp = "mes anterior"
    elif _es_mes_parcial:
        _prev_fin = inicio - timedelta(days=1)
        ini_ant = _prev_fin.replace(day=1)
        fin_ant = _prev_fin.replace(day=fin.day)
        _MESES_NOMBRES_RES = ["enero", "febrero", "marzo", "abril", "mayo", "junio",
                              "julio", "agosto", "septiembre", "octubre", "noviembre",
                              "diciembre"]
        _label_comp = f"mismos días de {_MESES_NOMBRES_RES[ini_ant.month - 1]}"
    else:
        ini_ant = inicio - timedelta(days=n_dias)
        fin_ant = inicio - timedelta(days=1)
        _label_comp = "periodo anterior"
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
        variacion = f"{'Subió' if pct >= 0 else 'Bajó'} {abs(pct):.1f}% vs {_label_comp}"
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
    _variacion_corta = variacion.split(" vs ", 1)[0]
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

    _nota_dias = " (mismo número de días)" if _label_comp == "periodo anterior" else ""
    puntos = [
        f"Ventas {fecha_txt} ({dia_txt}): {_fmt_money(total)}.",
        f"{variacion}{_nota_dias}.",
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
        "gran": gran,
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


_RE_PDF_RESUMEN = _re.compile(
    r"\b(?:en\s+pdf|genera(?:r)?\s+(?:el\s+)?(?:reporte|pdf|resumen|alertas?)"
    r"|reporte\s+en\s+pdf|descarga(?:r)?\s+(?:el\s+)?pdf|en\s+archivo)\b",
    _re.IGNORECASE,
)


def _procesar_resumen_alertas(user, pregunta: str, context: dict,
                              contexto_activo: dict, max_rows: int,
                              start_time: float):
    """Responde resúmenes y alertas con datos reales; PDF si se pide.

    Se llama ANTES de la maquina de reportes conversada para que 'resumen' no
    dispare el '¿Quieres el reporte de «tema anterior»?' y para que 'alertas'
    no pida un periodo (el stock es al dia de hoy).
    """
    if not context.get("is_authorized"):
        return None
    ta = dict((contexto_activo or {}).get("tema_activo") or {})
    texto = str(pregunta or "")
    pendiente = (contexto_activo or {}).get("pregunta_pendiente")
    quiere_pdf = bool(_RE_PDF_RESUMEN.search(texto))

    # Un turno pendiente de resumen/alertas: "en pdf" genera el archivo con los
    # mismos datos que ya se mostraron (no se vuelve a consultar nada).
    if pendiente == "resumen_alertas_pdf" and (
            quiere_pdf or _re.search(r"\b(?:reporte|pdf|generar|descargar)\b",
                                     _qt(texto).lower())):
        clase = str(ta.get("ra_tipo") or "")
        if clase in ("resumen", "alertas"):
            try:
                from ..reportes_pdf import generar_pdf
                datos = {}
                for k in ("titulo", "pregunta", "sucursal", "periodo", "tarjetas",
                          "puntos", "conclusion", "grafico", "columnas", "filas",
                          "vencidas", "nota"):
                    valor = ta.get("ra_" + k)
                    if valor is not None:
                        try:
                            datos[k] = (_json_global.loads(valor)
                                        if isinstance(valor, str) else valor)
                        except (TypeError, ValueError):
                            datos[k] = valor
                datos["nombre_archivo"] = f"reporte_{clase}_{datetime.now():%Y%m%d_%H%M%S}.pdf"
                archivo = generar_pdf(clase, datos)
            except Exception as exc:
                logger.error("resumen/alertas: falló el PDF: %s", exc)
                return _resp_vaga("No pude generar el PDF en este momento. ¿Lo intentamos de nuevo?")
            texto_ok = f"Listo. Generé el PDF de {clase} con datos reales de tu sucursal."
            tema_pdf = {k: v for k, v in ta.items() if not k.startswith("ra_")}
            tema_pdf = _pdf_edit_iniciar_estado(tema_pdf, clase, datos, user_id=user.id)
            upsert_contexto(user.id,
                            nuevo_turno={"pregunta": texto[:300], "resumen": texto_ok,
                                         "ts": datetime.now().isoformat()},
                            tema_activo=tema_pdf,
                            pregunta_pendiente=_PDF_EDIT_PENDIENTE)
            return {
                "success": True, "tipo_respuesta": "reporte_generado",
                "respuesta": texto_ok, "mostrar": "texto",
                "mostrar_tabla": False, "puede_generar_reporte": False,
                "columnas": [], "filas": [], "total_filas": 0,
                "pregunta": _PDF_PREGUNTA_EDITAR,
                "pdf_url": archivo["url"], "pdf_nombre": archivo["filename"],
            }

    # «resumen/ventas del año» lo resuelve el handler anual con SQL mensual real.
    # Si llegara aquí, _calcular_resumen no reconoce el periodo y respondería
    # con un menú que no corresponde a lo pedido.
    if (_es_anio(texto) and not quiere_pdf
            and pendiente != "resumen_alertas_pdf"):
        return None

    datos = _calcular_resumen(context, texto)
    clase = "resumen"
    if datos is None:
        datos = _calcular_alertas(context, texto)
        clase = "alertas"
    if datos is None:
        # «resumen + periodo» es siempre un resumen, nunca un reporte pendiente.
        if _es_resumen(texto):
            return _resp_vaga(
                "No reconocí el periodo del resumen. "
                "¿Quieres el de hoy, el de esta semana o el de este mes?")
        return None

    if datos.get("error"):
        return _resp_vaga(datos["error"])
    if datos.get("sin_datos"):
        _msg_sd = str(datos["sin_datos"])
        return {
            "success": True, "tipo_respuesta": "conversacion",
            "respuesta": _msg_sd, "mostrar": "texto",
            "mostrar_tabla": False, "puede_generar_reporte": False,
            "columnas": [], "filas": [], "total_filas": 0,
            "pregunta": "",
            "tarjetas": [], "tiene_grafico": False,
        }

    if quiere_pdf:
        try:
            from ..reportes_pdf import generar_pdf
            payload = dict(datos)
            payload["nombre_archivo"] = f"reporte_{clase}_{datetime.now():%Y%m%d_%H%M%S}.pdf"
            archivo = generar_pdf(clase, payload)
        except Exception as exc:
            logger.error("resumen/alertas: falló el PDF directo: %s", exc)
            return _resp_vaga("No pude generar el PDF en este momento. ¿Lo intentamos de nuevo?")
        texto_ok = f"Listo. Generé el PDF de {clase} con datos reales de tu sucursal."
        upsert_contexto(user.id,
                        nuevo_turno={"pregunta": texto[:300], "resumen": texto_ok,
                                     "ts": datetime.now().isoformat()},
                        tema_activo=_pdf_edit_iniciar_estado({}, clase, payload, user_id=user.id),
                        pregunta_pendiente=_PDF_EDIT_PENDIENTE)
        return {
            "success": True, "tipo_respuesta": "reporte_generado",
            "respuesta": texto_ok, "mostrar": "texto",
            "mostrar_tabla": False, "puede_generar_reporte": False,
            "columnas": [], "filas": [], "total_filas": 0,
            "pregunta": _PDF_PREGUNTA_EDITAR,
            "pdf_url": archivo["url"], "pdf_nombre": archivo["filename"],
        }

    _elapsed = round((time.time() - start_time) * 1000, 2)
    log_id = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=texto,
        sql_generado=datos.get("sql", ""), estado="OK",
        categoria="financiero" if clase == "resumen" else "inventario",
        filas_devueltas=len(datos.get("filas") or []),
        tiempo_ejecucion_ms=_elapsed,
        explicacion=datos["titulo"], resumen=datos["respuesta"][:300],
    )
    if log_id and log_id > 0:
        crear_conversacion(context["user_id"], log_id)

    # Guardar los datos (serializados) para un posible "en pdf" posterior.
    # Excluir es_marca para que el resumen de ventas no herede el contexto de marcas.
    tema_guardar = {k: v for k, v in ta.items()
                    if not k.startswith("ra_") and k not in (
                        "reporte_conv", "es_marca", "marca", "marca_detectada",
                        "cliente", "producto", "ranking_marcas", "ranking_clientes",
                        "idclientes", "vendedor", "ranking_productos")}
    tema_guardar["ra_tipo"] = clase
    claves_pdf = ("titulo", "pregunta", "sucursal", "periodo", "tarjetas",
                  "puntos", "conclusion", "grafico", "columnas", "filas",
                  "vencidas", "nota")
    for k in claves_pdf:
        if k in datos:
            tema_guardar["ra_" + k] = _json_global.dumps(datos[k], ensure_ascii=False,
                                                          default=str)
    # Establecer contexto de periodo ventas para que «compáralo con X» funcione.
    if clase == "resumen" and datos.get("inicio") and datos.get("fin"):
        tema_guardar["categoria"] = "financiero"
        tema_guardar["fecha_inicio"] = str(datos["inicio"])
        tema_guardar["fecha_fin"] = str(datos["fin"])
        tema_guardar["periodo_etiqueta"] = str(datos.get("etiqueta") or "")
        tema_guardar["granularidad"] = str(datos.get("gran") or "")
    upsert_contexto(
        user.id,
        nuevo_turno={"pregunta": texto[:300], "resumen": datos["respuesta"][:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=tema_guardar,
        pregunta_pendiente="resumen_alertas_pdf",
    )

    _tabla_ra = {"columnas": [], "filas": []}
    if clase == "alertas" and datos.get("filas"):
        _tabla_ra = {"columnas": datos["columnas"], "filas": datos["filas"]}
    respuesta = _resp_vaga(datos["respuesta"], _tabla_ra)
    respuesta.update({
        "success": True, "tipo_respuesta": "consulta", "titulo": datos["titulo"],
        "mostrar": "texto", "mostrar_tabla": bool(_tabla_ra["filas"]),
        "ofrecer_reporte": False, "puede_generar_reporte": False,
        "sugerencia": None, "plantilla_disponible": None,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
        "tiene_grafico": False, "log_id": log_id,
        "tarjetas": datos["tarjetas"],
        "pregunta": datos["pregunta_final"],
        "tiempo_ms": _elapsed, "sucursal": context.get("sucursal_nombre") or "",
    })
    return respuesta


_MESES_CORTOS = ("Ene", "Feb", "Mar", "Abr", "May", "Jun",
                 "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")


def _respuesta_resumen_anual(context: dict, pregunta: str, max_rows: int,
                             start_time: float, con_grafico: bool = False) -> dict:
    """Resumen mensual del año hasta hoy: tabla cronológica + TOTAL GENERAL."""
    hoy = date.today()
    anio = _anio_solicitado(pregunta)
    fin = hoy if anio == hoy.year else date(anio, 12, 31)
    _suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        _suc = f"\n  AND f.idsucursal = {int(context['sucursal_id'])}"
    sql = "\n".join([
        "SELECT DATE_FORMAT(f.fecha, '%m') AS mes_num,",
        "       COUNT(*) AS comprobantes,",
        "       SUM(f.documen='FAC') AS facturas,",
        "       SUM(f.documen='BOL') AS boletas,",
        "       ROUND(SUM(COALESCE(f.valorvta, 0)), 2) AS venta_neta,",
        "       ROUND(SUM(COALESCE(f.igvt, 0)), 2) AS igv,",
        "       ROUND(SUM(COALESCE(f.total, 0)), 2) AS total",
        "FROM factura f",
        "WHERE f.estado != 'ANU'",
        "  AND f.documen IN ('FAC', 'BOL')",
        f"  AND f.fecha BETWEEN '{anio}-01-01' AND '{fin.isoformat()}'",
        "  AND DATE(f.fecha) <= CURDATE()" + _suc,
        "GROUP BY DATE_FORMAT(f.fecha, '%m')",
        "ORDER BY mes_num ASC",
        f"LIMIT {int(max_rows)}",
    ])
    _cols_sql, _filas_sql = _revalidar_y_ejecutar(sql, context, max_rows, pregunta)
    _por_mes = {}
    for fila in _filas_sql:
        try:
            _mes = int(fila[0])
        except (TypeError, ValueError):
            continue
        _por_mes[_mes] = [float(fila[i] or 0) for i in range(1, 7)]

    columnas = ["Mes", "Comprobantes", "Facturas", "Boletas",
                "Venta neta (sin IGV)", "IGV", "Total"]
    _ultimo_mes = fin.month
    filas = []
    acumulado = [0.0] * 6
    for mes in range(1, _ultimo_mes + 1):
        vals = _por_mes.get(mes, [0.0] * 6)
        filas.append([_MESES_CORTOS[mes - 1]] + [round(v, 2) for v in vals])
        acumulado = [a + v for a, v in zip(acumulado, vals)]
    filas.append(["TOTAL GENERAL"] + [round(v, 2) for v in acumulado])
    totales = {
        "Comprobantes": round(acumulado[0], 2),
        "Facturas": round(acumulado[1], 2),
        "Boletas": round(acumulado[2], 2),
        "Venta neta (sin IGV)": round(acumulado[3], 2),
        "IGV": round(acumulado[4], 2),
        "Total": round(acumulado[5], 2),
    }

    def _fmt(v):
        return f"S/ {v:,.2f}"

    texto = (
        f"Ventas de {anio} del 01/01 al {fin.day:02d}/{fin.month:02d}: "
        f"total {_fmt(acumulado[5])} (neto {_fmt(acumulado[3])}, IGV {_fmt(acumulado[4])}) "
        f"en {int(acumulado[0])} comprobantes "
        f"({int(acumulado[1])} facturas y {int(acumulado[2])} boletas). "
        "¿Lo comparo con el año anterior o prefieres otro periodo?"
    )
    _elapsed = round((time.time() - start_time) * 1000, 2)
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=sql, estado="OK", filas_devueltas=len(filas) - 1,
        tiempo_ejecucion_ms=_elapsed, categoria="financiero",
        explicacion=f"Resumen mensual de ventas de {anio} hasta hoy",
        resumen=texto,
    )
    if _log and _log > 0:
        crear_conversacion(context["user_id"], _log)
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300], "resumen": texto[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo={"categoria": "financiero", "sql": sql,
                     "fecha_inicio": f"{anio}-01-01", "fecha_fin": str(fin),
                     "periodo_etiqueta": f"año {anio}", "granularidad": "anio",
                     "columnas": columnas, "filas_devueltas": len(filas) - 1,
                     "grafico_tipo": "lineas" if con_grafico else "ninguno"},
        pregunta_pendiente=None,
    )
    return {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "titulo": f"Resumen de ventas {anio}",
        "respuesta": texto, "explicacion": f"Resumen mensual de ventas de {anio}",
        "mostrar": "grafico" if con_grafico else "tabla", "mostrar_tabla": True,
        "ofrecer_reporte": False, "sugerencia": None,
        "puede_generar_reporte": False, "plantilla_disponible": None,
        "columnas": columnas, "filas": filas, "total_filas": len(filas) - 1,
        "totales": totales, "tiene_grafico": con_grafico,
        "grafico_tipo": "lineas" if con_grafico else "ninguno",
        "grafico_solicitado": con_grafico, "log_id": _log,
        "tiempo_ms": _elapsed, "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "opciones": None,
    }


def responder_resumen_alertas(user, pregunta: str, context: dict,
                              contexto_activo: dict, accion, max_rows: int,
                              start_time: float):
    """Resumen / alertas con datos reales (Python, sin Gemini ni periodo)."""
    if not accion:
        return _procesar_resumen_alertas(
            user, pregunta, context, contexto_activo, max_rows, start_time)
    return None
