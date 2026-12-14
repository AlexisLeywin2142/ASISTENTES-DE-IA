"""Documentos y reportes descargables del Asistente.

Menú numerado y pedidos directos (tipo + periodo + formato) resueltos en Python,
sin pasar por Gemini. Solo SELECT sobre datos reales y siempre con el alcance de
la sucursal del usuario (suma de saldos para administradores).
"""
from __future__ import annotations

import json
import calendar
import logging
import re
import time
from datetime import date, datetime, timedelta

from django.db import connection

from ..audit_logger import (
    crear_conversacion, get_log_by_id, log_query, upsert_contexto,
)
from ..sql_guard import validate_and_sanitize_sql
from .helpers import alinear_tabla, serialize_cell_value
from .marcas import _saldo_expr
from .periodos import _MESES_NOMBRE, _detectar_periodo_simple, _qt
from .reportes import _generar_archivos_reporte
from .grafico import _RE_SOLO_TIPO_DOC
from .vagos import _resp_vaga
from .ventas import _agg_ventas, _filas_ventas, _fmt_sol, _resumen_ventas_periodo

logger = logging.getLogger(__name__)
_re = re  # alias usado por las expresiones del flujo de confirmación

# Cierre único tras generar o editar cualquier documento (PDF, Excel o ambos).
PREGUNTA_FINAL_DOCUMENTO = (
    "Puedes pedirme, por ejemplo: «cambia el título…», «cambia el color a verde»,\n"
    " «agrega la columna cliente», «quita la columna serie» u «ordena por total».\n"
    "¿Quieres cambiar algo o generar otro documento?"
)

# Orden del menú: la opción 1 es Ventas y la opción 2 es Compras.
_DOCUMENTOS = [
    ("ventas",      "Ventas",                  "facturas y boletas",             "financiero", "Ventas"),
    ("compras",     "Compras",                 "comprobantes de proveedores",    "compras",    "Compras"),
    ("clientes",    "Clientes",                "directorio y ranking",           "clientes",   "Clientes"),
    ("inventario",  "Inventario / productos",  "stock de tu sucursal",           "inventario", "Inventario"),
    ("cobranzas",   "Cobranzas",               "cobros registrados",             "financiero", "Cobranzas"),
    ("credito",     "Notas de crédito",        "ventas al crédito por cobrar",   "financiero", "Notas de crédito"),
    ("comparacion", "Comparación de periodos", "dos periodos enfrentados",       "comparacion", "Comparación"),
    ("conteo",      "Conteos",                 "cantidad por comprobante",       "conteo",     "Conteos"),
    ("marcas",      "Marcas",                  "productos por marca y stock",    "inventario", "Marcas"),
]

_PALABRAS_TIPO = {
    "cobranzas":  ("cobranzas", "cobranza", "cobrado", "cobros", "cobro", "cobramos"),
    "credito":    ("notas de credito", "nota de credito", "credito por cobrar",
                   "creditos pendientes", "credito pendiente", "por cobrar", "deudas", "deben"),
    "comparacion": ("comparacion", "comparaciones", "comparar", "compara", "comparalo"),
    "inventario": ("inventario", "productos", "producto", "stock", "almacen", "existencias"),
    "marcas":     ("marcas", "marca"),
    "clientes":   ("clientes", "cliente", "empresas", "empresa"),
    "compras":    ("compras", "compra", "proveedores", "proveedor"),
    "ventas":     ("ventas", "venta", "facturacion", "facturas", "factura", "boletas"),
    "conteo":     ("conteos", "conteo", "cuantos comprobantes"),
}

_RE_TIPO = {k: re.compile(r"\b(?:" + "|".join(re.escape(p) for p in v) + r")\w*\b")
            for k, v in _PALABRAS_TIPO.items()}
_RE_FORMATO_PDF = re.compile(r"\b(?:pdf|pfd)\b")
_RE_FORMATO_XLS = re.compile(r"\b(?:excel|exel|xecel|xlsx|xls)\b")
_RE_FORMATO_NO = re.compile(r"\b(?:csv|word|docx|txt|html|json)\b|\bimprimir\b")
_RE_MENU = re.compile(
    r"\b(?:tipos?\s+de\s+(?:documento|reporte)|que\s+(?:tipo\s+de\s+)?(?:documentos?|reportes?)"
    r"|en\s+que\s+formatos?|formatos?\s+de\s+(?:documento|reporte|exportacion)"
    r"|que\s+puedes\s+(?:exportar|generar|hacer))\b"
)
_RE_VERBO_WIZARD = re.compile(
    r"\b(?:hazme|quiero|genera|generar|necesito|dame|armame|prepara|crea|crear|arma)\b"
    r"|\bme\s+das\b|\bpuedes\s+(?:generar|crear|hacer|armar|preparar|darme)\b"
)
_RE_ABRE_REPORTE = re.compile(r"^(?:reportes?|documentos?|listados?|cuadros?|informes?)\s+(?:de|del|sobre|para)\b")
_RE_ABRE_EXPORT = re.compile(r"^(?:exporta|exportar|descarga|descargar)\b")
_RE_NOMBRE_DOC = re.compile(r"\b(?:reportes?|documentos?|cuadros?|informes?|listados?|archivos?)\b")


def _normalizar(texto: str) -> str:
    """Quita tildes, baja a minúsculas, corrige errores frecuentes del chat."""
    t = _qt(str(texto or ""))
    t = re.sub(r"\bueq\b", "que", t)
    t = re.sub(r"\bexsel\b|\bxecel\b", "excel", t)
    return re.sub(r"\s+", " ", t).strip()


def detectar_tipo(texto: str) -> str:
    """Devuelve la clave canónica del reporte pedido, o '' si no se reconoce."""
    t = _normalizar(texto)
    for clave, patron in _RE_TIPO.items():
        if patron.search(t):
            return clave
    return ""


def detectar_formato(texto: str) -> str:
    """Devuelve 'pdf', 'excel' o '' con tolerancia a faltas de ortografía."""
    t = _normalizar(texto)
    if _RE_FORMATO_XLS.search(t):
        return "excel"
    if _RE_FORMATO_PDF.search(t):
        return "pdf"
    return ""


def formato_no_soportado(texto: str) -> str:
    """Formato pedido que el asistente no puede entregar (devuelve '' si no hay)."""
    t = _normalizar(texto)
    m = _RE_FORMATO_NO.search(t)
    return m.group(0).strip() if m else ""


def detectar_periodo(texto: str):
    """(inicio, fin, etiqueta) o None. Nunca deja fechas posteriores a hoy."""
    per = _detectar_periodo_simple(texto or "") or _periodo_anio_texto(texto)
    if not per:
        return None
    inicio, fin, etiqueta = per[0], per[1], str(per[2])
    hoy = date.today()
    if fin > hoy:
        fin = hoy
    if inicio > fin:
        return None
    return inicio, fin, etiqueta


def _es_pedido_reporte_directo(texto: str) -> bool:
    """Pedido concreto de reporte/documento con tema (y opcionalmente periodo/formato)."""
    t = _normalizar(texto)
    if not detectar_tipo(t):
        return False
    if detectar_formato(t):
        return True
    # Cualquier verbo de pedido + palabra de reporte/documento + tema => confirmación nueva.
    if _RE_VERBO_WIZARD.search(t) and (
        _RE_NOMBRE_DOC.search(t)
        or _RE_ABRE_REPORTE.match(t)
        or _RE_ABRE_EXPORT.match(t)
    ):
        return True
    if not _RE_NOMBRE_DOC.search(t):
        return False
    return bool(_RE_ABRE_REPORTE.match(t) or _RE_ABRE_EXPORT.match(t))


def es_menu_documentos(texto: str) -> bool:
    """¿Pregunta qué documentos/reportes/formatos se pueden generar?"""
    t = _normalizar(texto)
    if not t:
        return False
    # Un pedido concreto (tipo+verbo/periodo/formato) va a confirmación, no al menú genérico.
    if _es_pedido_reporte_directo(t):
        return False
    return bool(_RE_MENU.search(t)) or bool(
        re.search(r"\bpuedes\b", t)
        and re.search(r"\b(?:generar|hacer|exportar|entregar)\b", t)
        and re.search(r"\b(?:documento|reporte|excel|pdf|formato|exportar)\b", t)
    )


def es_pedido_documento(texto: str) -> bool:
    """Pedido explícito de un reporte/documento que debe ir a confirmación."""
    return _es_pedido_reporte_directo(texto)


def respuesta_menu() -> dict:
    """Menú numerado de los reportes reales, con formato y pregunta final exacta."""
    # El frontend numera la lista (<ol>): no repetir el número en el texto.
    lista = [
        f"**{nombre}** — {detalle} · PDF / Excel"
        for _, nombre, detalle, _, _ in _DOCUMENTOS
    ]
    resp = _resp_vaga(
        "Puedo generar estos documentos con datos reales de tu sucursal. "
        "Elige uno escribiendo su número o su nombre."
    )
    resp.update({
        "titulo": "Documentos que puedo generar",
        "respuesta": ("Puedo generar estos documentos con datos reales de tu sucursal. "
                      "Elige uno escribiendo su número o su nombre."),
        "lista": lista,
        "ejemplos": [],
        "pregunta": "¿Cuál quieres generar y de qué periodo?",
        "mostrar": "texto",
    })
    return resp


def respuesta_formato_no_soportado(formato: str) -> dict:
    resp = _resp_vaga(
        f"No genero archivos {formato.upper()}. Los formatos reales del asistente son PDF y Excel (.xlsx)."
    )
    resp.update({
        "titulo": "Formatos disponibles",
        "respuesta": ("No genero archivos " + formato.upper()
                      + ". Los formatos reales del asistente son PDF y Excel (.xlsx)."),
        "pregunta": "¿Quieres que lo prepare en PDF o en Excel?",
        "mostrar": "texto",
    })
    return resp


def _indice_opcion(texto: str) -> int:
    m = re.match(r"^\s*(?:el\s+|opcion\s+|numero\s+)?(\d{1,2})\s*$", _normalizar(texto))
    if not m:
        return 0
    n = int(m.group(1))
    return n if 1 <= n <= len(_DOCUMENTOS) else 0


def tipo_desde_opcion(texto: str) -> str:
    """Acepta el número del menú, el nombre del reporte o una falta de ortografía."""
    n = _indice_opcion(texto)
    if n:
        return _DOCUMENTOS[n - 1][0]
    return detectar_tipo(texto)


def _nombre_tipo(clave: str) -> str:
    return next((d[4] for d in _DOCUMENTOS if d[0] == clave), clave.capitalize())


def _pregunta_faltantes(clave: str, formato: str, periodo) -> dict:
    """Pregunta solo lo que falta antes de la confirmación."""
    falta_periodo = not periodo
    if falta_periodo:
        texto = f"Para generar el reporte de {_nombre_tipo(clave).lower()}, dime el periodo."
        pregunta = "¿De qué periodo lo quieres? (por ejemplo: este mes, noviembre, julio a noviembre)"
    else:
        # El formato se elige en la confirmación; esto solo aplica a flujos legacy.
        texto = f"Ya tengo el periodo para {_nombre_tipo(clave).lower()}."
        pregunta = "¿En qué formato lo quieres, PDF o Excel?"
    resp = _resp_vaga(texto)
    resp.update({
        "titulo": _nombre_tipo(clave),
        "respuesta": texto,
        "pregunta": pregunta,
        "mostrar": "texto",
    })
    return resp


def respuesta_opcion_no_reconocida() -> dict:
    resp = _resp_vaga(
        "No reconocí esa opción. Puedes escribir un número del 1 al 9 o el nombre del reporte."
    )
    resp.update({
        "titulo": "Documentos que puedo generar",
        "respuesta": ("No reconocí esa opción. Puedes escribir un número del 1 al 9 "
                      "o el nombre del reporte."),
        "pregunta": "¿Cuál quieres generar y de qué periodo?",
        "mostrar": "texto",
    })
    return resp


# ── SQL interno: SELECT sobre tablas reales, con filtro de sucursal ────────

def _filtro_sucursal(context: dict, alias: str) -> str:
    if context.get("is_admin") or not context.get("sucursal_id"):
        return ""
    return f" AND {alias}.idsucursal = {int(context['sucursal_id'])}"


def _fechas_sql(inicio, fin) -> tuple:
    return inicio.isoformat(), fin.isoformat()


def _sql_documento(clave: str, context: dict, inicio, fin, max_rows: int) -> tuple:
    """Devuelve (sql, categoria, titulo). El SQL se construye solo con valores validados."""
    i, f = _fechas_sql(inicio, fin)
    lim = int(max_rows)
    if clave == "ventas":
        sql = "\n".join([
            "SELECT f.fecha AS fecha, f.documen AS tipo_comprobante,",
            "       f.serie AS serie, f.numero AS numero, f.total AS total",
            "FROM factura f",
            "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
            f"  AND f.fecha BETWEEN '{i}' AND '{f}' AND DATE(f.fecha) <= CURDATE()",
            _filtro_sucursal(context, "f").strip(),
            "ORDER BY f.fecha DESC, f.numero DESC",
            f"LIMIT {lim}",
        ])
        return sql, "financiero", "Reporte de ventas"
    if clave == "compras":
        sql = "\n".join([
            "SELECT c.fecemi AS fecha, c.documento AS tipo_comprobante,",
            "       c.serie AS serie, c.numero AS numero, p.razonsocial AS proveedor,",
            "       c.total AS total, c.igv AS igv",
            "FROM compras c",
            "LEFT JOIN proveedor p ON p.idprovee = c.idprovee",
            f"WHERE c.fecemi BETWEEN '{i}' AND '{f}' AND DATE(c.fecemi) <= CURDATE()",
            _filtro_sucursal(context, "c").strip(),
            "ORDER BY c.fecemi DESC",
            f"LIMIT {lim}",
        ])
        return sql, "compras", "Reporte de compras"
    if clave == "clientes":
        extra = ""
        if not context.get("is_admin") and context.get("sucursal_id"):
            sid = int(context["sucursal_id"])
            extra = (
                f" AND EXISTS (SELECT 1 FROM factura f WHERE f.idcliente = c.idcliente"
                f" AND f.estado != 'ANU' AND f.idsucursal = {sid})"
            )
        sql = "\n".join([
            "SELECT c.nombre AS nombre, c.apellidos AS apellidos, c.ruc AS ruc",
            "FROM clientes c",
            "WHERE 1=1" + extra,
            "ORDER BY c.nombre",
            f"LIMIT {lim}",
        ])
        return sql, "clientes", "Reporte de clientes"
    if clave == "inventario":
        saldo = _saldo_expr(context)
        sql = "\n".join([
            "SELECT a.codigo AS codigo, a.nombre AS producto,",
            f" {saldo} AS stock, a.valvta AS precio_venta,",
            " COALESCE(a.stockmin, 0) AS stock_minimo,",
            f" CASE WHEN {saldo} <= COALESCE(NULLIF(a.stockmin,0), 11) THEN 'CRITICO' ELSE 'NORMAL' END AS nivel_stock",
            "FROM articulos a",
            f"WHERE {saldo} > 0",
            "ORDER BY a.nombre",
            f"LIMIT {lim}",
        ])
        return sql, "inventario", "Reporte de inventario"
    if clave == "cobranzas":
        # ingreso/detcajaing no están en la whitelist del guardián: este SQL es
        # interno y no acepta texto del usuario, pero mantiene SELECT + sucursal.
        sql = "\n".join([
            "SELECT i.fecha AS fecha, c.nombre AS cliente,",
            "       i.total AS total_cobrado, i.estado AS estado",
            "FROM ingreso i",
            "LEFT JOIN clientes c ON c.idcliente = i.idcliente",
            "WHERE i.estado = 'EMI'",
            f"  AND i.fecha BETWEEN '{i}' AND '{f}' AND DATE(i.fecha) <= CURDATE()",
            _filtro_sucursal(context, "i").strip(),
            "ORDER BY i.fecha DESC",
            f"LIMIT {lim}",
        ])
        return sql, "financiero", "Reporte de cobranzas"
    if clave == "credito":
        sql = "\n".join([
            "SELECT c.nombre AS cliente, f.fecha AS fecha, f.total AS total,",
            "       COALESCE(f.saldo, f.total) AS pendiente",
            "FROM factura f",
            "LEFT JOIN clientes c ON c.idcliente = f.idcliente",
            "WHERE f.clasepago = 'CRE' AND f.estado = 'EMI'",
            "  AND f.documen IN ('FAC', 'BOL') AND COALESCE(f.saldo, f.total) > 0",
            f"  AND f.fecha BETWEEN '{i}' AND '{f}' AND DATE(f.fecha) <= CURDATE()",
            _filtro_sucursal(context, "f").strip(),
            "ORDER BY f.fecha ASC",
            f"LIMIT {lim}",
        ])
        return sql, "financiero", "Reporte de notas de crédito"
    if clave == "conteo":
        sql = "\n".join([
            "SELECT f.documen AS tipo_comprobante, COUNT(*) AS cantidad,",
            "       ROUND(SUM(f.total), 2) AS total",
            "FROM factura f",
            "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
            f"  AND f.fecha BETWEEN '{i}' AND '{f}'",
            _filtro_sucursal(context, "f").strip(),
            "GROUP BY f.documen",
            "ORDER BY cantidad DESC",
            f"LIMIT {lim}",
        ])
        return sql, "conteo", "Reporte de conteos"
    if clave == "marcas":
        saldo = _saldo_expr(context)
        sql = "\n".join([
            "SELECT TRIM(a.marca) AS marca, COUNT(*) AS cantidad_productos,",
            f" SUM({saldo}) AS stock",
            "FROM articulos a",
            "WHERE a.marca IS NOT NULL AND TRIM(a.marca) NOT IN ('', '-')",
            "GROUP BY TRIM(a.marca)",
            "ORDER BY cantidad_productos DESC",
            f"LIMIT {lim}",
        ])
        return sql, "inventario", "Reporte de marcas"
    return "", "", ""


def _ejecutar_sql(sql: str, context: dict, max_rows: int, incluye_cobranzas: bool) -> tuple:
    """Valida el SELECT y devuelve (columnas, filas); lanza Exception si falla."""
    if incluye_cobranzas:
        if not sql.lstrip().upper().startswith("SELECT") or not re.search(r"\bLIMIT\s+\d+", sql, re.I):
            raise ValueError("SQL de documento no válido")
        if not context.get("is_admin") and context.get("sucursal_id"):
            patron = rf"idsucursal\s*=\s*{int(context['sucursal_id'])}\b"
            if not re.search(patron, sql):
                raise ValueError("Falta el filtro de sucursal")
    else:
        sql = validate_and_sanitize_sql(
            sql,
            sucursal_id=context.get("sucursal_id"),
            is_admin=bool(context.get("is_admin")),
            max_rows_limit=max_rows,
        )
    with connection.cursor() as cur:
        cur.execute(sql)
        columnas = [d[0] for d in cur.description] if cur.description else []
        filas = [list(r) for r in cur.fetchall()]
    return columnas, filas, sql


def generar_documento(context: dict, user, clave: str, inicio, fin, etiqueta: str,
                      formato: str, max_rows: int, pregunta: str, start_time: float) -> dict:
    """Genera el archivo pedido con datos reales y devuelve la respuesta estándar."""
    if clave == "comparacion":
        resp = _resp_vaga(
            "La comparación necesita dos periodos. Puedo generarla cuando me digas, por ejemplo, "
            "compara septiembre con octubre."
        )
        resp.update({
            "titulo": "Comparación de periodos",
            "respuesta": ("La comparación necesita dos periodos. Puedo generarla cuando me digas, "
                          "por ejemplo, compara septiembre con octubre."),
            "pregunta": "¿Qué dos periodos quieres comparar?",
            "mostrar": "texto",
        })
        return resp

    sql, categoria, titulo = _sql_documento(clave, context, inicio, fin, max_rows)
    if not sql:
        resp = _resp_vaga("No tengo una consulta real para ese documento.")
        resp.update({"titulo": "Documentos que puedo generar", "respuesta": "No tengo una consulta real para ese documento.",
                     "pregunta": "¿Cuál quieres generar y de qué periodo?", "mostrar": "texto"})
        return resp

    try:
        columnas, filas, sql = _ejecutar_sql(
            sql, context, max_rows, incluye_cobranzas=(clave == "cobranzas"))
    except Exception as exc:
        logger.error("documentos: falló la consulta de %s: %s", clave, exc)
        resp = _resp_vaga("No pude obtener los datos de ese documento en este momento. ¿Lo intentamos de nuevo?")
        resp.update({
            "titulo": _nombre_tipo(clave),
            "respuesta": "No pude obtener los datos de ese documento en este momento.",
            "pregunta": "¿Lo intentamos de nuevo?",
            "mostrar": "texto",
        })
        return resp

    if not filas:
        resp = _resp_vaga(f"No hay datos de {_nombre_tipo(clave).lower()} en {etiqueta.lower()} para tu sucursal.")
        resp.update({
            "titulo": _nombre_tipo(clave),
            "respuesta": f"No hay datos de {_nombre_tipo(clave).lower()} en {etiqueta.lower()} para tu sucursal.",
            "pregunta": "¿Quieres consultar otro periodo?",
            "mostrar": "texto",
        })
        return resp

    log_id = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=sql, estado="OK", categoria=categoria,
        filas_devueltas=len(filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        explicacion=titulo,
    )
    log = get_log_by_id(log_id) or {
        "id": log_id, "pregunta": pregunta, "explicacion": titulo,
        "categoria": categoria, "resumen": "",
    }
    try:
        archivos = _generar_archivos_reporte(
            log, context, columnas, filas, max_rows,
            diseno=None, incluir_grafico=False,
        )
    except Exception as exc:
        logger.error("documentos: falló la generación de %s: %s", clave, exc)
        resp = _resp_vaga("No pude generar el archivo en este momento. ¿Lo intentamos de nuevo?")
        resp.update({
            "titulo": _nombre_tipo(clave),
            "respuesta": "No pude generar el archivo en este momento.",
            "pregunta": "¿Lo intentamos de nuevo?",
            "mostrar": "texto",
        })
        return resp

    # El usuario pidió un formato concreto: no ofrecer el otro.
    if formato == "excel":
        archivos = {k: v for k, v in archivos.items() if not k.startswith("pdf")}
    else:
        archivos = {k: v for k, v in archivos.items() if not k.startswith("excel")}

    texto = (f"Listo. Generé el reporte de {_nombre_tipo(clave).lower()} de "
             f"{etiqueta.lower()} en {formato.upper()} con datos reales de tu sucursal.")
    resp = _resp_vaga(texto)
    resp.update({
        "success": True,
        "tipo_respuesta": "reporte_generado",
        "titulo": titulo,
        "respuesta": texto,
        "columnas": [], "filas": [], "total_filas": 0,
        "log_id": log_id,
        "mostrar": "texto", "mostrar_tabla": False,
        "puede_generar_reporte": False,
        "pregunta": "¿Quieres generar otro reporte?",
        **archivos,
    })
    return resp


def _es_respuesta_corta_documento(texto: str) -> bool:
    """¿Es una respuesta al menú, o una pregunta nueva que debe descartarlo?"""
    t = _normalizar(texto)
    if not t:
        return False
    if any(k in t for k in (
            "cuanto", "cómo", "como nos", "como fue", "que tal", "cuál",
            "cual ", "quien", "quién", "muestrame", "muestame", "dame",
            "hazme", "genera", "reporte de ventas", "reporte de compras")):
        return False
    return len(t.split()) <= 6


def _periodo_acumulado(texto: str, ta: dict):
    periodo = detectar_periodo(texto)
    if periodo:
        return periodo
    ini, fin = str(ta.get("doc_inicio") or ""), str(ta.get("doc_fin") or "")
    if ini and fin:
        try:
            return (date.fromisoformat(ini), date.fromisoformat(fin),
                    str(ta.get("doc_etiqueta") or ini))
        except ValueError:
            pass
    return None


def _msg_dia_sin_ventas(context: dict, inicio: date, fin: date) -> str:
    """Mensaje honesto cuando se pide un reporte de un día sin ventas."""
    if inicio != fin:
        return ""
    try:
        _params = [inicio.isoformat()]
        _filtro = ""
        if not context.get("is_admin") and context.get("sucursal_id"):
            _filtro = " AND idsucursal = %s"
            _params.append(int(context["sucursal_id"]))
        with connection.cursor() as _cur:
            _cur.execute(
                "SELECT COUNT(*) FROM factura WHERE DATE(fecha) = %s"
                " AND estado != 'ANU'" + _filtro,
                _params,
            )
            _n = int((_cur.fetchone() or [0])[0])
    except Exception:
        return ""
    if _n:
        return ""
    _ddmm = inicio.strftime("%d/%m")
    if inicio == date.today():
        return (f"Hoy ({_ddmm}) no hay ventas. "
                "¿Quieres el de ayer o el de este mes?")
    return (f"El {_ddmm} no hay ventas. "
            "¿Quieres el de ayer o el de este mes?")


def _periodo_cambiado_en_confirmacion(texto: str, cfg: dict | None = None):
    """«ahora lo quiero del mes anterior»: nuevo periodo durante la confirmación.

    Si el reporte en confirmación es de un mes concreto (p. ej. noviembre 2026),
    «el mes anterior» es el mes previo a ESE mes (octubre 2026), no el anterior
    a la fecha de hoy.
    """
    t = _normalizar(texto)
    if not t or _re.match(r"^\s*[1-5]\b", t):
        return None
    if not any(k in t for k in (
            "ahora", "mejor", "pero", "cambia", "cambiar", "cambialo",
            "cámbialo", "lo quiero", "quisiera", "hazlo", "hazmelo",
            "hazmelo", "házmelo", "de nuevo", "otra vez", "en vez",
            "mejor dicho")):
        # Sin palabras de cambio explícito: aceptar si hay un periodo
        # explícito DISTINTO al del cfg en curso (p. ej. «reporte de ventas
        # de 2026» tras confirmar un reporte de 2025, o «ventas de noviembre
        # 2026» mientras se confirma un reporte anual de 2026).
        _per_dir = detectar_periodo(texto)
        if not _per_dir:
            return None
        try:
            _ini_cfg = date.fromisoformat(str((cfg or {}).get("inicio") or "")[:10])
            _fin_cfg = date.fromisoformat(str((cfg or {}).get("fin") or "")[:10])
        except ValueError:
            return _per_dir
        if _per_dir[0] == _ini_cfg and _per_dir[1] == _fin_cfg:
            return None
        return _per_dir
    if (cfg and _re.search(r"\bmes\s+(?:anterior|pasado)\b", t)
            and not _re.search(r"\b(?:semana|a[nñ]o|d[ií]a|trimestre)\b", t)):
        try:
            ini = date.fromisoformat(str(cfg.get("inicio") or "")[:10])
            fin = date.fromisoformat(str(cfg.get("fin") or "")[:10])
        except ValueError:
            ini = fin = None
        if (ini and fin and ini.day == 1
                and ini.year == fin.year and ini.month == fin.month):
            _m = ini.month - 1 or 12
            _y = ini.year if ini.month > 1 else ini.year - 1
            _ult = calendar.monthrange(_y, _m)[1]
            return (date(_y, _m, 1), date(_y, _m, _ult),
                    f"{_MESES_NOMBRE[_m - 1].capitalize()} {_y}")
    return detectar_periodo(texto)


def _acumular_y_confirmar(user, texto: str, context: dict, ta: dict,
                          clave: str, formato: str, periodo,
                          max_rows: int, estrategia: str,
                          confirmar_directo: bool = False):
    """Guarda tipo + periodo + formato + nombre y pasa a la confirmación.

    confirmar_directo=True cuando el propio mensaje ya trae el pedido completo
    («ventas de octubre en pdf con gráfico de barras»): se genera el archivo
    sin pasar por el menú. Un seguimiento («en pdf», «pasalo a pdf») conserva
    la vista previa de siempre.
    """
    nombre = str(ta.get("doc_nombre") or "")
    m = _re.search(r"(?:ponle\s+de\s+nombre|de\s+nombre|nombre)\s+(.+)",
                   _normalizar(texto))
    if m:
        nombre = m.group(1).strip().strip('"').strip("'")[:120]
    if not nombre:
        cfg_prev = _leer_confirmacion(ta)
        if cfg_prev:
            nombre = str(cfg_prev.get("nombre") or "")
    grafico = str(ta.get("doc_grafico") or "auto")
    if "sin grafico" in _normalizar(texto) or "sin gr[aá]fico" in _normalizar(texto):
        grafico = "no"
    elif "con grafico" in _normalizar(texto) or "con gr[aá]fico" in _normalizar(texto):
        grafico = "si"
    # Se acumula en cada turno: tipo + periodo + formato + nombre + gráfico.
    upsert_contexto(
        user.id,
        nuevo_turno={"pregunta": texto[:300],
                     "resumen": f"documento: {clave}",
                     "ts": datetime.now().isoformat()},
        tema_activo={**ta, "doc_tipo": clave, "doc_formato": formato,
                     "doc_inicio": periodo[0].isoformat() if periodo else "",
                     "doc_fin": periodo[1].isoformat() if periodo else "",
                     "doc_etiqueta": periodo[2] if periodo else "",
                     "doc_nombre": nombre, "doc_grafico": grafico},
        pregunta_pendiente="doc_datos",
    )
    if not periodo:
        return _pregunta_faltantes(clave, formato or "pdf", periodo)
    if not formato:
        formato = ""  # se elige en la confirmación (1. PDF 2. Excel 3. Ambos)
    from .periodos import msg_periodo_sin_datos as _msg_psd_doc
    _dom_doc = {"ventas": "ventas", "compras": "compras", "clientes": "clientes",
                "cobranzas": "cobranzas", "credito": "nc"}.get(clave)
    if _dom_doc:
        _sin_doc = _msg_psd_doc(context, _dom_doc, periodo[0], periodo[1])
        if _sin_doc:
            _limpiar_estados_reporte(user.id, ta)
            resp = _resp_vaga(_sin_doc)
            resp.update({"tipo_respuesta": "conversacion", "pregunta": "", "mostrar": "texto"})
            return resp
    if clave == "ventas":
        _msg_dia_vacio = _msg_dia_sin_ventas(context, periodo[0], periodo[1])
        if _msg_dia_vacio:
            _limpiar_estados_reporte(user.id, ta)
            resp = _resp_vaga(_msg_dia_vacio)
            resp.update({"tipo_respuesta": "conversacion", "pregunta": "",
                         "mostrar": "texto"})
            return resp
    if clave == "comparacion":
        # Un solo periodo no basta: se pide el segundo con datos reales.
        cuerpo = (
            "La comparación necesita dos periodos. Escríbeme, por ejemplo, "
            "«compara septiembre con octubre en PDF con gráfico»."
        )
        resp = _resp_vaga(cuerpo)
        resp.update({
            "success": True, "tipo_respuesta": "confirmacion_reporte",
            "respuesta": cuerpo, "titulo": "Comparación de periodos",
            "pregunta": "¿Qué dos periodos quieres comparar?",
            "mostrar": "texto", "_texto_literal": True,
            "columnas": [], "filas": [], "total_filas": 0, "totales": {},
            "puede_generar_reporte": False,
        })
        upsert_contexto(
            user.id,
            nuevo_turno={"pregunta": texto[:300], "resumen": "comparación: falta segundo periodo",
                         "ts": datetime.now().isoformat()},
            tema_activo={**ta, "doc_tipo": clave, "doc_formato": formato,
                         "doc_inicio": periodo[0].isoformat(),
                         "doc_fin": periodo[1].isoformat(),
                         "doc_etiqueta": periodo[2]},
            pregunta_pendiente="doc_datos",
        )
        return resp
    cfg = _cfg_reporte(
        clave, context, periodo[0], periodo[1], periodo[2], max_rows,
        _tipo_grafico_texto(texto), pregunta=texto)
    if nombre:
        cfg["nombre"] = nombre
        cfg["datos_pdf"]["titulo"] = nombre
    if grafico == "no":
        cfg["incluir_grafico"] = False
        cfg["datos_pdf"]["sin_grafico"] = True
    if confirmar_directo and formato in ("pdf", "excel", "ambos"):
        archivos = _generar_archivos_confirmados(user, context, cfg, formato)
        if archivos is not None:
            return _respuesta_generado(user, cfg, formato, archivos, ta)
    _guardar_confirmacion(user, cfg, formato, texto, ta)
    return _respuesta_confirmacion(cfg, formato)


def procesar_documentos(user, pregunta: str, context: dict, contexto_activo: dict,
                        max_rows: int, start_time: float):
    """Maneja el tema documentos. Retorna una respuesta o None si no corresponde."""
    if not context.get("is_authorized"):
        return None
    ta = dict((contexto_activo or {}).get("tema_activo") or {})
    pendiente = (contexto_activo or {}).get("pregunta_pendiente")
    texto = str(pregunta or "")
    _t_doc = _normalizar(texto)
    if _t_doc in {"de otro año", "de otro ano", "otro año", "otro ano",
                  "en otro año", "en otro ano", "a otro año", "a otro ano"}:
        from .periodos import msg_de_que_anio as _msg_de_que_anio_doc
        _dom_doc0 = {"ventas": "ventas", "compras": "compras", "clientes": "clientes",
                     "cobranzas": "cobranzas", "credito": "nc"}.get(str(ta.get("doc_tipo") or ""), "ventas")
        resp = _resp_vaga(_msg_de_que_anio_doc(context, _dom_doc0))
        resp.update({"tipo_respuesta": "conversacion", "pregunta": "", "mostrar": "texto"})
        return resp

    if pendiente in (_PENDIENTE_CONFIRMAR, _PENDIENTE_NOMBRE):
        _t = _normalizar(texto)
        if _re.search(
                r"\b(?:cuanto|cu[aá]nto|como nos|como fue|que tal|cu[aá]l|"
                r"cual|quien|qui[eé]n|resumen|muestrame|muestame|"
                r"analiza|expl[ií]came)\b", _t):
            _limpiar_estados_reporte(user.id, ta)
            return None
        return _responder_confirmacion_documento(
            user, texto, context, ta, pendiente, max_rows, start_time)

    cfg_avanzado = _solicitud_avanzada(user, texto, context, max_rows)
    if cfg_avanzado:
        formato = detectar_formato(texto)
        _guardar_confirmacion(user, cfg_avanzado, formato, texto, ta)
        return _respuesta_confirmacion(cfg_avanzado, formato)

    if pendiente in ("doc_elegir_tipo", "doc_datos") and (
            not _es_respuesta_corta_documento(texto)):
        # Pregunta nueva y completa: se descarta el menú pendiente.
        for clave_limpia in _CLAVES_ESTADO_DOC + _CLAVES_ESTADO_PDF:
            ta.pop(clave_limpia, None)
        upsert_contexto(user.id, None, ta, None)
        return None

    if pendiente == "doc_elegir_tipo":
        clave = tipo_desde_opcion(texto)
        if not clave:
            return respuesta_opcion_no_reconocida()
        formato = detectar_formato(texto) or str(ta.get("doc_formato") or "")
        periodo = _periodo_acumulado(texto, ta)
        return _acumular_y_confirmar(
            user, texto, context, ta, clave, formato, periodo,
            max_rows, "nuevo")

    if pendiente == "doc_datos":
        clave = str(ta.get("doc_tipo") or "")
        if not clave:
            return None
        formato = detectar_formato(texto) or str(ta.get("doc_formato") or "")
        periodo = _periodo_acumulado(texto, ta)
        return _acumular_y_confirmar(
            user, texto, context, ta, clave, formato, periodo,
            max_rows, "actualizar")

    if es_menu_documentos(texto) and not es_pedido_documento(texto):
        resp = respuesta_menu()
        upsert_contexto(
            user.id,
            nuevo_turno={"pregunta": texto[:300], "resumen": "menú de documentos", "ts": datetime.now().isoformat()},
            tema_activo={**ta, "doc_menu": True},
            pregunta_pendiente="doc_elegir_tipo",
        )
        return resp

    no_soportado = formato_no_soportado(texto)
    if no_soportado and not detectar_formato(texto) and (
            es_pedido_documento(texto) or es_menu_documentos(texto)):
        return respuesta_formato_no_soportado(no_soportado)

    if not es_pedido_documento(texto):
        return None

    clave = detectar_tipo(texto)
    formato = detectar_formato(texto)
    periodo = detectar_periodo(texto)
    return _acumular_y_confirmar(
        user, texto, context, ta, clave, formato, periodo, max_rows, "nuevo",
        confirmar_directo=bool(formato and periodo))


# ═══════════════════════════════════════════════════════════════════════════════
# Flujo guiado: acumular datos, confirmar y recién entonces generar
# ═══════════════════════════════════════════════════════════════════════════════

_PENDIENTE_CONFIRMAR = "doc_confirmar"
_PENDIENTE_NOMBRE = "doc_nombre"
_CLAVES_ESTADO_DOC = (
    "doc_tipo", "doc_formato", "doc_inicio", "doc_fin", "doc_etiqueta",
    "doc_nombre", "doc_grafico", "doc_conf", "doc_menu",
)
_CLAVES_ESTADO_PDF = (
    "pdf_tipo", "pdf_datos", "pdf_edit", "reporte_conv", "modelo_reporte",
    "guardar_plantilla_pendiente",
)
_AFIRMATIVAS_DOC = frozenset({
    "si", "sí", "sip", "dale", "ok", "okay", "claro", "va", "vale",
    "adelante", "confirmo", "listo", "genera", "generar", "por favor",
    "pf", "sisi", "si dale", "dale ok", "hazlo", "acepto",
})
_RE_SI_NO = _re.compile(r"^\s*(?:s[ií]?|dale|ok|claro|va|vale|adelante)\b[\s.!]*$",
                        _re.IGNORECASE)


def _limpiar_estados_reporte(user_id: int, tema: dict | None = None) -> dict:
    """Deja el tema sin pendientes de reporte/documento/edición."""
    actual = dict(tema or {})
    limpio = {
        k: v for k, v in actual.items()
        if k not in _CLAVES_ESTADO_DOC + _CLAVES_ESTADO_PDF
    }
    upsert_contexto(user_id, None, limpio, None)
    return limpio


def _es_cancelar(texto: str) -> bool:
    t = _normalizar(texto)
    return bool(_re.match(
        r"^(?:cancelar|cancela|cancelo|descartar|olvida eso|no gracias)\b.*$", t))


def _respuesta_cancelar() -> dict:
    resp = _resp_vaga("Listo, cancelé ese pedido.")
    resp.update({
        "success": True, "tipo_respuesta": "conversacion",
        "respuesta": "Listo, cancelé ese pedido.",
        "titulo": "Pedido cancelado",
        "pregunta": "¿Qué quieres consultar ahora?",
        "mostrar": "texto", "_texto_literal": True,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
    })
    return resp


def _leer_confirmacion(tema: dict | None) -> dict | None:
    raw = (tema or {}).get("doc_conf")
    if not raw:
        return None
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError):
            return None
    return dict(raw) if isinstance(raw, dict) else None


def _periodo_de_tema(tema: dict | None, pendiente: dict | None = None):
    tema = tema or {}
    ini, fin = str(tema.get("fecha_inicio") or ""), str(tema.get("fecha_fin") or "")
    if pendiente:
        ini = ini or str(pendiente.get("fecha_inicio") or "")
        fin = fin or str(pendiente.get("fecha_fin") or "")
    if not ini or not fin:
        return None
    try:
        d_ini, d_fin = date.fromisoformat(ini[:10]), date.fromisoformat(fin[:10])
    except ValueError:
        return None
    if d_fin > date.today():
        d_fin = date.today()
    if d_ini > d_fin:
        return None
    etiqueta = str(tema.get("periodo_etiqueta")
                   or (pendiente or {}).get("periodo_etiqueta") or "")
    return d_ini, d_fin, etiqueta


def _pendiente_json(contexto: dict | None) -> dict:
    if isinstance(contexto, str):
        raw = contexto
    else:
        raw = (contexto or {}).get("pregunta_pendiente")
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        valor = json.loads(raw)
        return valor if isinstance(valor, dict) else {}
    except (TypeError, ValueError):
        return {}


def _etiqueta_humana(inicio: date, fin: date, etiqueta: str = "") -> str:
    t = _re.sub(r"\bano\b", "año", _qt(str(etiqueta or "")).lower())
    if inicio.day == 1 and inicio.month == fin.month:
        return f"{_MESES_NOMBRE[inicio.month - 1]} {inicio.year}"
    if "semana" in t:
        return (f"semana del {inicio.day:02d}/{inicio.month:02d} al "
                f"{fin.day:02d}/{fin.month:02d}/{fin.year}")
    if t:
        return t
    return f"{inicio.day:02d}/{inicio.month:02d} al {fin.day:02d}/{fin.month:02d}/{fin.year}"


def _rango_humano(inicio: date, fin: date) -> str:
    if inicio == fin:
        return f"{inicio.day:02d}/{inicio.month:02d}/{inicio.year}"
    return f"{inicio.day:02d}/{inicio.month:02d} al {fin.day:02d}/{fin.month:02d}/{fin.year}"


def _fecha_ddmmyyyy(valor) -> str:
    s = str(valor or "")[:10]
    try:
        d = date.fromisoformat(s)
        return f"{d.day:02d}/{d.month:02d}/{d.year}"
    except ValueError:
        return s


def _filas_tabla_desde_contexto(context: dict, clave: str, inicio: date,
                                fin: date, max_rows: int):
    sql, _, _ = _sql_documento(clave, context, inicio, fin, max_rows)
    if not sql:
        return [], []
    try:
        columnas, filas, _sql = _ejecutar_sql(
            sql, context, max_rows, incluye_cobranzas=(clave == "cobranzas"))
        return columnas, filas
    except Exception:
        logger.exception("confirmación: falló la consulta de %s", clave)
        return [], []


def _resumen_compras_periodo(context: dict, inicio: date, fin: date) -> dict:
    """Agregados REALES del periodo completo (sin límite de filas) para compras."""
    i, f = _fechas_sql(inicio, fin)
    suc = _filtro_sucursal(context, "c").strip()
    suc_sql = f" {suc}" if suc else ""
    sql = "\n".join([
        "SELECT COUNT(*) AS comprobantes,",
        "       COALESCE(SUM(c.total),0) AS total,",
        "       COALESCE(SUM(c.igv),0) AS igv",
        "FROM compras c",
        f"WHERE c.fecemi BETWEEN '{i}' AND '{f}' AND DATE(c.fecemi) <= CURDATE()",
        suc_sql,
    ])
    with connection.cursor() as cur:
        cur.execute(sql)
        row = cur.fetchone() or (0, 0, 0)
    sql_mes = "\n".join([
        "SELECT DATE_FORMAT(c.fecemi, '%Y-%m') AS ym, COALESCE(SUM(c.total),0) AS total",
        "FROM compras c",
        f"WHERE c.fecemi BETWEEN '{i}' AND '{f}' AND DATE(c.fecemi) <= CURDATE()",
        suc_sql,
        "GROUP BY ym ORDER BY ym ASC",
    ])
    por_mes = {}
    with connection.cursor() as cur:
        cur.execute(sql_mes)
        for ym, total in cur.fetchall():
            por_mes[str(ym)] = round(float(total or 0), 2)

    def _n(v):
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0

    return {
        "comprobantes": int(row[0] or 0),
        "total": round(_n(row[1]), 2),
        "igv": round(_n(row[2]), 2),
        "por_mes": por_mes,
    }


def _cfg_reporte(clave: str, context: dict, inicio: date, fin: date,
                 etiqueta: str, max_rows: int, tipo_grafico: str = "barras",
                 pregunta: str = "", docs: tuple | None = None) -> dict:
    """Prepara datos REALES para la confirmación y el archivo posterior."""
    nombre_tipo = _nombre_tipo(clave).lower()
    etq = _etiqueta_humana(inicio, fin, etiqueta)
    un_solo_dia = inicio == fin
    # Filtro de tipo de comprobante (solo ventas). Si no se pasa, se detecta de la pregunta.
    if clave == "ventas":
        if docs is None:
            docs, _titulo_doc, _etq_doc, _forzado_doc = _filtro_doc_ventas(pregunta)
        else:
            docs = tuple(docs)
            _etq_doc = _etiqueta_docs(docs)
            _titulo_doc = _nombre_tipo_ventas(docs)
        tipo_grafico = tipo_grafico or _tipo_grafico_texto(pregunta)
    else:
        docs = ("FAC", "BOL")
        _etq_doc = "facturas y boletas"
        _titulo_doc = nombre_tipo.capitalize()

    nombre_tipo_mostrar = _nombre_tipo_ventas(docs).lower() if clave == "ventas" else nombre_tipo
    cfg = {
        "clave": clave, "tipo_pdf": "listado",
        "inicio": inicio.isoformat(), "fin": fin.isoformat(),
        "etiqueta": etq,
        "titulo": f"Tu reporte de {nombre_tipo_mostrar} — {etq}",
        "nombre": f"Reporte de {_nombre_tipo_ventas(docs) if clave == 'ventas' else nombre_tipo.capitalize()} — {_rango_humano(inicio, fin)}",
        "tipo_grafico": tipo_grafico,
        "incluir_grafico": not un_solo_dia,
        "un_solo_dia": un_solo_dia,
        "sin_grafico": un_solo_dia,
        "descripcion_grafico": (
            "no aplica para un solo día" if un_solo_dia
            else _desc_grafico_ventas(tipo_grafico, "día", docs) if clave == "ventas"
            else f"{nombre_tipo} por día (barras)"),
        "sucursal": str(context.get("sucursal_nombre") or ""),
        "periodo": _rango_humano(inicio, fin),
        "docs": list(docs),
        "filtro_doc_label": _etq_doc,
    }
    if clave == "ventas":
        filas = _filas_ventas(context, inicio, fin, max_rows, docs=tuple(docs))
        try:
            agg = _resumen_ventas_periodo(context, inicio, fin, docs=tuple(docs))
        except Exception:
            logger.exception("documentos: no se pudo agregar ventas del periodo, uso filas")
            agg = _agg_ventas(filas)
        filas_excel, filas_pdf = [], []

        def _texto(valor):
            return str(valor if valor is not None else "").strip() or "—"

        def _numero(valor):
            try:
                return float(valor or 0)
            except (TypeError, ValueError):
                return 0.0

        for fila in filas:
            serie = _texto(fila[2])
            numero = _texto(fila[3])
            doc = str(fila[1] or "").upper()
            tipo = ("Factura" if doc == "FAC" else "Boleta" if doc == "BOL"
                    else "Nota de crédito" if doc in ("NC", "NCR", "NCRED")
                    else doc or "—")
            monto = _numero(fila[4])
            # Columnas reales de la consulta (no inventadas): cliente, RUC/DNI,
            # estado, forma de pago, IGV y subtotal.
            cliente = _texto(fila[5] if len(fila) > 5 else "")
            ruc_dni = _texto(fila[6] if len(fila) > 6 else "")
            estado = _texto(fila[7] if len(fila) > 7 else "")
            forma_pago = _texto(fila[8] if len(fila) > 8 else "")
            igv = _numero(fila[9] if len(fila) > 9 else 0)
            subtotal = _numero(fila[10] if len(fila) > 10 else 0)
            try:
                fecha_real = date.fromisoformat(str(fila[0])[:10])
            except (TypeError, ValueError):
                fecha_real = fila[0]
            # Excel conserva fecha y montos como valores reales; Serie/Número
            # como texto para no perder los ceros a la izquierda.
            filas_excel.append([
                fecha_real, tipo, serie, numero, monto,
                cliente, ruc_dni, estado, forma_pago, igv, subtotal,
            ])
            filas_pdf.append([
                _fecha_ddmmyyyy(fila[0]), tipo, serie, numero, _fmt_sol(monto),
                cliente, ruc_dni, estado, forma_pago, _fmt_sol(igv),
                _fmt_sol(subtotal),
            ])
        total = float(agg["total"] or 0)
        pct_f = (agg["facturas_total"] / total * 100) if total else 0.0
        pct_b = (agg["boletas_total"] / total * 100) if total else 0.0
        dias = sorted(agg["por_dia"])
        # Un año (o más de dos meses) se grafica por MES; el detalle diario se
        # vuelve ilegible y no es lo que se espera de un reporte anual.
        _dias_rango = (fin - inicio).days
        _meses_rango = (fin.year - inicio.year) * 12 + (fin.month - inicio.month) + 1
        # Preferir agregación mensual real del periodo completo (SQL GROUP BY mes).
        _por_mes = dict(agg.get("por_mes") or {})
        if not _por_mes:
            for _d_iso, _v_dia in agg["por_dia"].items():
                _clave_mes = str(_d_iso)[:7]
                _por_mes[_clave_mes] = _por_mes.get(_clave_mes, 0.0) + _v_dia
        # Periodos largos (>62 días, p. ej. un año) se grafican por mes para evitar barras ilegibles.
        _usar_mes = (not un_solo_dia) and (_dias_rango > 62 or _meses_rango > 2)
        _meses_ord = sorted(_por_mes)

        def _etq_mes(_clave_mes):
            _anio_mes, _num_mes = _clave_mes.split("-")[:2]
            try:
                return f"{_MESES_NOMBRE[int(_num_mes) - 1].capitalize()[:3]} {_anio_mes}"
            except (ValueError, IndexError):
                return _clave_mes

        # Tarjetas según filtro de comprobante (datos reales del periodo).
        _solo_fac = tuple(docs) == ("FAC",)
        _solo_bol = tuple(docs) == ("BOL",)
        if _solo_fac:
            tarjetas = [
                {"etiqueta": "Total facturas", "valor": _fmt_sol(agg["facturas_total"]),
                 "detalle": f"{agg['facturas']:,} facturas",
                 "principal": True, "borde": "naranja"},
            ]
            _conclusion = (
                f"El reporte contiene {int(agg.get('facturas') or 0):,} facturas "
                f"por {_fmt_sol(agg['facturas_total'])} en el periodo consultado."
                + (f" En la tabla se muestran {len(filas_pdf):,} de {int(agg.get('facturas') or 0):,} facturas."
                   if len(filas_pdf) < int(agg.get('facturas') or 0) else "")
            )
        elif _solo_bol:
            tarjetas = [
                {"etiqueta": "Total boletas", "valor": _fmt_sol(agg["boletas_total"]),
                 "detalle": f"{agg['boletas']:,} boletas",
                 "principal": True, "borde": "naranja"},
            ]
            _conclusion = (
                f"El reporte contiene {int(agg.get('boletas') or 0):,} boletas "
                f"por {_fmt_sol(agg['boletas_total'])} en el periodo consultado."
                + (f" En la tabla se muestran {len(filas_pdf):,} de {int(agg.get('boletas') or 0):,} boletas."
                   if len(filas_pdf) < int(agg.get('boletas') or 0) else "")
            )
        else:
            tarjetas = [
                {"etiqueta": "Total ventas", "valor": _fmt_sol(total),
                 "detalle": f"{agg['comprobantes']:,} comprobantes",
                 "principal": True, "borde": "naranja"},
                {"etiqueta": "Facturas", "valor": _fmt_sol(agg["facturas_total"]),
                 "detalle": f"{agg['facturas']:,} facturas · {pct_f:.1f}% del total",
                 "tono": "azul", "borde": "azul"},
                {"etiqueta": "Boletas", "valor": _fmt_sol(agg["boletas_total"]),
                 "detalle": f"{agg['boletas']:,} boletas · {pct_b:.1f}% del total",
                 "tono": "verde", "borde": "verde"},
            ]
            _conclusion = (
                f"El reporte contiene {int(agg.get('comprobantes') or len(filas_pdf)):,} comprobantes "
                f"por {_fmt_sol(total)} en el periodo consultado."
                + (f" En la tabla se muestran {len(filas_pdf):,} de {int(agg.get('comprobantes') or 0):,} comprobantes."
                   if len(filas_pdf) < int(agg.get('comprobantes') or 0) else "")
            )

        _tipo_g = tipo_grafico if tipo_grafico in ("linea", "barras", "torta") else "barras"
        # La torta compara Facturas vs Boletas (2 tajadas reales), no los días.
        # Si el filtro deja una sola categoría con valor, se avisa y se usan barras.
        _torta_valores = [round(_numero(agg.get("facturas_total")), 2),
                          round(_numero(agg.get("boletas_total")), 2)]
        _torta_ok = (tuple(docs) == ("FAC", "BOL")
                     and sum(1 for v in _torta_valores if v > 0) >= 2)
        _grafico_torta = ({
            "titulo": "Ventas por comprobante",
            "etiquetas": ["Facturas", "Boletas"],
            "valores": _torta_valores,
        } if _torta_ok else None)
        _aviso_torta = ""
        if _tipo_g == "torta" and not _torta_ok:
            if tuple(docs) == ("FAC",):
                _aviso_torta = ("La torta necesita al menos 2 categorías; "
                                "con solo facturas se muestra en barras.")
            elif tuple(docs) == ("BOL",):
                _aviso_torta = ("La torta necesita al menos 2 categorías; "
                                "con solo boletas se muestra en barras.")
            else:
                _aviso_torta = ("La torta necesita al menos 2 categorías con "
                                "valores; se muestra en barras.")
            _tipo_g = "barras"
        _periodo_g = "comprobante" if _tipo_g == "torta" else ("mes" if _usar_mes else "día")
        _desc_g = "no aplica para un solo día" if un_solo_dia else _desc_grafico_ventas(_tipo_g, _periodo_g, docs)
        if _aviso_torta:
            _desc_g = f"{_aviso_torta} Gráfico en barras."
        cfg.update({
            "tipo_pdf": "ventas",
            "tipo_grafico": _tipo_g,
            "grafico_torta": _grafico_torta,
            "aviso_grafico": _aviso_torta,
            "tarjetas": tarjetas,
            "columnas": ["Fecha", "Comprobante", "Serie", "Número", "Total"],
            "filas": filas_excel,
            "filas_pdf": filas_pdf,
            "total": ["TOTAL", "", "", "", total],
            # Todas las columnas reales disponibles para editar por chat.
            "columnas_todas": [
                "Fecha", "Comprobante", "Serie", "Número", "Total",
                "Cliente", "RUC/DNI", "Estado", "Forma de pago", "IGV", "Subtotal",
            ],
            "filas_excel_todas": list(filas_excel),
            "filas_pdf_todas": list(filas_pdf),
            "total_todas": ["TOTAL", "", "", "", total, "", "", "", "",
                            round(sum(f[9] for f in filas_excel), 2),
                            round(sum(f[10] for f in filas_excel), 2)],
            # El editor por chat distingue PDF (montos con «S/») de Excel.
            "total_todas_pdf": ["TOTAL", "", "", "", _fmt_sol(total), "", "",
                                "", "", _fmt_sol(sum(f[9] for f in filas_excel)),
                                _fmt_sol(sum(f[10] for f in filas_excel))],
            "total_todas_excel": ["TOTAL", "", "", "", total, "", "", "", "",
                                  round(sum(f[9] for f in filas_excel), 2),
                                  round(sum(f[10] for f in filas_excel), 2)],
            "columnas_confirmacion": [
                "Fecha", "Comprobante", "Serie", "Número", "Total"],
            "conclusion": _conclusion,
            "grafico": None if un_solo_dia else ({
                "titulo": "Ventas por mes", "tipo": _tipo_g,
                "etiquetas": [_etq_mes(m) for m in _meses_ord],
                "valores": [round(_por_mes[m], 2) for m in _meses_ord],
            } if _usar_mes else {
                "titulo": "Ventas por día", "tipo": _tipo_g,
                # Incluir TODOS los días del periodo (días sin ventas → valor 0).
                "etiquetas": [_fecha_ddmmyyyy(inicio + timedelta(days=i))
                              for i in range((fin - inicio).days + 1)],
                "valores": [round(agg["por_dia"].get(
                                (inicio + timedelta(days=i)).isoformat(), 0.0), 2)
                            for i in range((fin - inicio).days + 1)],
            }),
            "descripcion_grafico": _desc_g,
            "filtro_doc_label": _etq_doc,
        })
    elif clave == "comparacion":
        return cfg
    elif clave == "compras":
        columnas_raw, filas_raw = _filas_tabla_desde_contexto(
            context, clave, inicio, fin, max_rows)
        try:
            agg_c = _resumen_compras_periodo(context, inicio, fin)
        except Exception:
            logger.exception("documentos: no se pudo agregar compras del periodo, uso filas")
            agg_c = None
        # columnas_raw: fecha, tipo_comprobante, serie, numero, proveedor, total, igv
        filas_excel, filas_pdf = [], []
        total_detalle = 0.0
        igv_detalle = 0.0
        for fila in filas_raw:
            serie = str(fila[2] if len(fila) > 2 else "").strip()
            numero = str(fila[3] if len(fila) > 3 else "").strip()
            doc = str(fila[1] if len(fila) > 1 else "").upper()
            tipo = ("Factura" if doc in ("FAC", "01", "FACTURA") else
                    "Boleta" if doc in ("BOL", "03", "BOLETA") else
                    "Nota de crédito" if doc in ("NC", "07", "NCR", "NCRED") else
                    doc or "—")
            proveedor = str(fila[4] if len(fila) > 4 else "").strip() or "—"
            try:
                monto = float(fila[5] if len(fila) > 5 else 0)
            except (TypeError, ValueError):
                monto = 0.0
            try:
                igv = float(fila[6] if len(fila) > 6 else 0)
            except (TypeError, ValueError):
                igv = 0.0
            total_detalle += monto
            igv_detalle += igv
            try:
                fecha_real = date.fromisoformat(str(fila[0])[:10])
            except (TypeError, ValueError):
                fecha_real = fila[0]
            filas_excel.append([fecha_real, tipo, serie or "—", numero or "—",
                                proveedor, monto, igv])
            filas_pdf.append([_fecha_ddmmyyyy(fila[0]), tipo, serie or "—",
                              numero or "—", proveedor, _fmt_sol(monto),
                              _fmt_sol(igv)])
        total_compra = float((agg_c or {}).get("total") or total_detalle)
        total_igv = float((agg_c or {}).get("igv") or igv_detalle)
        total_real_c = int((agg_c or {}).get("comprobantes") or len(filas_excel))
        columnas = ["Fecha", "Comprobante", "Serie", "Número", "Proveedor", "Total"]
        columnas_todas = ["Fecha", "Comprobante", "Serie", "Número", "Proveedor",
                          "Total", "IGV"]
        _dias_rango_c = (fin - inicio).days
        _usar_mes_c = _dias_rango_c > 62
        _por_mes_c = dict((agg_c or {}).get("por_mes") or {})
        if not _por_mes_c and filas_excel:
            for f in filas_excel:
                try:
                    d = f[0].isoformat()[:10] if hasattr(f[0], "isoformat") else str(f[0])[:10]
                except Exception:
                    d = str(f[0])[:10]
                _por_mes_c[str(d)[:7]] = _por_mes_c.get(str(d)[:7], 0.0) + float(f[5] or 0)
        cfg.update({
            "columnas": columnas, "filas": filas_excel,
            "columnas_confirmacion": [
                "Fecha", "Comprobante", "Serie", "Número", "Proveedor", "Total"],
            "tarjetas_confirmacion": [
                {"etiqueta": "Total comprado"}, {"etiqueta": "N.° facturas"}],
            "filas_pdf": [f[:6] for f in filas_pdf],
            "columnas_todas": columnas_todas,
            "filas_excel_todas": filas_excel,
            "filas_pdf_todas": filas_pdf,
            "total": ["TOTAL", "", "", "", "", total_compra],
            "total_todas": ["TOTAL", "", "", "", "", total_compra, total_igv],
            "tarjetas": [
                {"etiqueta": "Total comprado", "valor": _fmt_sol(total_compra),
                 "detalle": f"{total_real_c:,} facturas",
                 "principal": True, "borde": "naranja"},
                {"etiqueta": "N.° facturas", "valor": f"{total_real_c:,}",
                 "detalle": etq.capitalize(), "tono": "azul"},
            ],
            "conclusion": (
                f"El reporte contiene {total_real_c:,} compras por {_fmt_sol(total_compra)} en el periodo consultado."
                + (f" En la tabla se muestran {len(filas_excel):,} de {total_real_c:,} compras."
                   if len(filas_excel) < total_real_c else "")
            ),
            "descripcion_grafico": (f"compras por día "
                                    f"({'línea' if 'linea' in tipo_grafico else 'barras'})"),
        })
        if not un_solo_dia and (_por_mes_c or filas_excel):
            if _usar_mes_c and _por_mes_c:
                _meses_ord_c = sorted(_por_mes_c)
                _etq_c = []
                for _k in _meses_ord_c:
                    try:
                        _yy, _mm = _k.split("-")[:2]
                        _etq_c.append(f"{_MESES_NOMBRE[int(_mm)-1].capitalize()[:3]} {_yy}")
                    except Exception:
                        _etq_c.append(_k)
                cfg["grafico"] = {
                    "titulo": "Compras por mes",
                    "tipo": "linea" if "linea" in tipo_grafico else "barras",
                    "etiquetas": _etq_c,
                    "valores": [round(_por_mes_c[m], 2) for m in _meses_ord_c],
                }
                cfg["descripcion_grafico"] = f"compras por mes ({'línea' if 'linea' in tipo_grafico else 'barras'})"
            elif filas_excel:
                por_dia = {}
                for f in filas_excel:
                    try:
                        d = f[0].isoformat()[:10] if hasattr(f[0], "isoformat") else str(f[0])[:10]
                    except Exception:
                        d = str(f[0])[:10]
                    por_dia[d] = por_dia.get(d, 0.0) + float(f[5] or 0)
                dias_c = sorted(por_dia)
                cfg["grafico"] = {
                    "titulo": "Compras por día",
                    "tipo": "linea" if "linea" in tipo_grafico else "barras",
                    "etiquetas": [_fecha_ddmmyyyy(d) for d in dias_c],
                    "valores": [round(por_dia[d], 2) for d in dias_c],
                }
    else:
        columnas, filas = _filas_tabla_desde_contexto(
            context, clave, inicio, fin, max_rows)
        cfg.update({
            "columnas": columnas, "filas": filas,
            "tarjetas": [
                {"etiqueta": "Registros", "valor": f"{len(filas):,}",
                 "principal": True, "tono": "azul"},
            ],
            "conclusion": f"El reporte contiene {len(filas):,} registros reales.",
            "descripcion_grafico": (f"{nombre_tipo} por día "
                                    f"({'línea' if 'linea' in tipo_grafico else 'barras'})"),
        })
        if not un_solo_dia and columnas and filas and any(
                "total" in str(c).lower() or "monto" in str(c).lower()
                or "importe" in str(c).lower() for c in columnas):
            idx = next(
                i for i, c in enumerate(columnas)
                if "total" in str(c).lower() or "monto" in str(c).lower()
                or "importe" in str(c).lower())
            def _num(v):
                try:
                    return float(v or 0)
                except (TypeError, ValueError):
                    return 0.0
            cfg["grafico"] = {
                "titulo": f"{_nombre_tipo(clave)} por día",
                "tipo": "linea" if "linea" in tipo_grafico else "barras",
                "etiquetas": [str(f[0])[:10] for f in filas],
                "valores": [_num(f[idx]) for f in filas],
            }
    _total_pdf = cfg.get("total")
    if _total_pdf and clave in ("ventas", "compras"):
        _total_pdf = list(_total_pdf)
        _total_pdf[-1] = _fmt_sol(_total_pdf[-1])
    _total_todas_pdf = cfg.get("total_todas")
    if _total_todas_pdf and clave in ("ventas", "compras"):
        _total_todas_pdf = list(_total_todas_pdf)
        if clave == "ventas":
            _total_todas_pdf[-1] = _fmt_sol(_total_todas_pdf[-1])
        else:
            if len(_total_todas_pdf) > 5:
                _total_todas_pdf[5] = _fmt_sol(_total_todas_pdf[5])
            if len(_total_todas_pdf) > 6:
                _total_todas_pdf[6] = _fmt_sol(_total_todas_pdf[6])
    # El PDF recibe SOLO las columnas visibles, en ese orden. Para ventas el
    # origen «filas_pdf» trae las 11 columnas reales y antes se colaban celdas
    # sin encabezado; aquí se proyectan/recortan a las columnas del reporte.
    _cols_visibles = [str(c) for c in (cfg.get("columnas") or [])]
    _filas_pdf_visibles, _ = alinear_tabla(
        _cols_visibles,
        cfg.get("columnas_todas") or _cols_visibles,
        cfg.get("filas_pdf", cfg["filas"]),
    )
    if _total_pdf:
        _total_pdf_visible, _ = alinear_tabla(
            _cols_visibles, _cols_visibles, [_total_pdf])
        _total_pdf = _total_pdf_visible[0] if _total_pdf_visible else None
    datos_pdf = {
        "titulo": cfg["nombre"], "pregunta": pregunta or cfg["titulo"],
        "sucursal": cfg["sucursal"], "periodo": cfg["periodo"],
        "tarjetas": cfg["tarjetas"], "columnas": cfg["columnas"],
        "filas": _filas_pdf_visibles, "total": _total_pdf,
        "filas_excel": cfg["filas"], "total_excel": cfg.get("total"),
        "conclusion": cfg["conclusion"],
        "grafico": cfg.get("grafico"),
        "grafico_torta": cfg.get("grafico_torta"),
        "aviso_grafico": cfg.get("aviso_grafico", ""),
        "sin_grafico": cfg.get("sin_grafico", False),
        "tipo_grafico": cfg.get("tipo_grafico", "barras"),
        "meta_reporte": {
            "clave": cfg.get("clave"),
            "inicio": cfg.get("inicio"),
            "fin": cfg.get("fin"),
            "etiqueta": cfg.get("etiqueta"),
            "docs": cfg.get("docs") or ["FAC", "BOL"],
            "tipo_grafico": cfg.get("tipo_grafico", "barras"),
            "sucursal_nombre": cfg.get("sucursal"),
            "sucursal_id": context.get("sucursal_id"),
            "is_admin": bool(context.get("is_admin")),
        },
    }
    if cfg.get("columnas_todas"):
        datos_pdf["columnas_todas"] = cfg["columnas_todas"]
        datos_pdf["filas_excel_todas"] = cfg.get("filas_excel_todas", cfg["filas"])
        datos_pdf["filas_pdf_todas"] = cfg.get("filas_pdf_todas", datos_pdf["filas"])
        datos_pdf["total_todas_pdf"] = _total_todas_pdf
        datos_pdf["total_todas_excel"] = cfg.get("total_todas")
    cfg["datos_pdf"] = datos_pdf
    return cfg


def _respuesta_confirmacion(cfg: dict, formato: str = "") -> dict:
    """Muestra QUÉ se va a generar, con nombre sugerido, antes de crear archivos."""
    grafo = cfg.get("descripcion_grafico") or "gráfico"
    if not cfg.get("incluir_grafico", True):
        grafo = "sin gráfico"
    if cfg.get("un_solo_dia"):
        linea_grafico = "3. Gráfico: no aplica para un solo día"
    else:
        linea_grafico = f"3. **Gráfico:** {grafo}"
    filas = len(cfg.get("filas") or [])
    tarjetas_conf = cfg.get("tarjetas_confirmacion") or cfg.get("tarjetas") or []
    columnas_conf = cfg.get("columnas_confirmacion") or cfg.get("columnas") or []
    _filtro = str(cfg.get("filtro_doc_label") or "").strip()
    _clave = str(cfg.get("clave") or "")
    if _clave == "ventas" and _filtro:
        _desc_tabla = f"{_filtro} ({filas:,} filas)"
    else:
        _desc_tabla = f"{', '.join(str(c).lower() for c in columnas_conf[:6])} ({filas:,} filas)"
    cuerpo = (
        "Este reporte tendrá:\n"
        f"1. **Tarjetas:** {', '.join(t['etiqueta'].lower() for t in tarjetas_conf)}\n"
        f"2. **Tabla:** {_desc_tabla}\n"
        f"{linea_grafico}\n\n"
        f"Nombre sugerido: **{cfg['nombre']}**"
    )
    marca = {formato: " (lo que pediste)"} if formato else {}
    pregunta = (
        "¿Lo genero así?\n"
        f"1. Generar en PDF{marca.get('pdf', '')}\n"
        f"2. Generar en Excel{marca.get('excel', '')}\n"
        f"3. Ambos (PDF y Excel){marca.get('ambos', '')}\n"
        "4. Cambiar el nombre\n"
        "5. Agregar/quitar el gráfico"
    )
    resp = _resp_vaga(cuerpo)
    resp.update({
        "success": True, "tipo_respuesta": "confirmacion_reporte",
        "respuesta": cuerpo, "titulo": cfg["titulo"],
        "pregunta": pregunta, "mostrar": "texto", "_texto_literal": True,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
        "tarjetas": [], "lista": [], "conclusion": "",
        "puede_generar_reporte": False,
    })
    return resp


def _guardar_confirmacion(user, cfg: dict, formato: str, pregunta: str,
                          tema_base: dict | None = None):
    tema = dict(tema_base or {})
    for clave in _CLAVES_ESTADO_DOC + _CLAVES_ESTADO_PDF:
        tema.pop(clave, None)
    tema["doc_conf"] = json.dumps(cfg, ensure_ascii=False, default=str)
    tema["doc_formato"] = formato or ""
    upsert_contexto(
        user.id,
        nuevo_turno={"pregunta": str(pregunta)[:300],
                     "resumen": f"confirmación de reporte: {cfg.get('clave')}",
                     "ts": datetime.now().isoformat()},
        tema_activo=tema,
        pregunta_pendiente=_PENDIENTE_CONFIRMAR,
    )


def _actualizar_confirmacion(user, cfg: dict, formato: str,
                             tema_base: dict | None = None) -> None:
    tema = dict(tema_base or {})
    tema["doc_conf"] = json.dumps(cfg, ensure_ascii=False, default=str)
    tema["doc_formato"] = formato or ""
    upsert_contexto(user.id, None, tema, _PENDIENTE_CONFIRMAR)


def _respuesta_nombre() -> dict:
    resp = _resp_vaga("¿Qué nombre quieres para el reporte?")
    resp.update({
        "success": True, "tipo_respuesta": "confirmacion_reporte",
        "respuesta": "¿Qué nombre quieres para el reporte?",
        "titulo": "Nombre del reporte", "pregunta": "Escríbeme el nombre.",
        "mostrar": "texto", "_texto_literal": True,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
    })
    return resp


def _resolver_formato(texto: str, permitidos=("pdf", "excel", "ambos")) -> str:
    t = _normalizar(texto)
    if any(k in t for k in ("ambos", "los dos", "pdf y excel", "excel y pdf")):
        return "ambos" if "ambos" in permitidos or "ambos" == "ambos" else ""
    formato = detectar_formato(t)
    if formato in permitidos:
        return formato
    return ""


def _resolver_opcion(texto: str, cfg: dict, formato: str) -> dict:
    """Traduce número, texto o typo a una acción de la confirmación."""
    t = _normalizar(texto)
    t = _re.sub(r"^(?:opcion|numero|el|la|d|#)\s*", "", t).strip()
    m = _re.match(r"^([1-5])\b", t)
    n = int(m.group(1)) if m else 0
    # Texto libre con significado claro.
    if (("cambiar" in t or "cambia" in t or "ponle" in t)
            and "nombre" in t) or "poner nombre" in t:
        return {"accion": "nombre"}
    if "grafico" in t or "gr[aá]fico" in t:
        return {"accion": "grafico", "valor": (
            False if any(k in t for k in ("sin", "quita", "quitar", "no "))
            else True)}
    _formato_texto = _resolver_formato(t)
    if _formato_texto:
        return {"accion": "generar", "formatos": _formato_texto}
    if _RE_SI_NO.match(t) or t in _AFIRMATIVAS_DOC:
        return {"accion": "generar", "formatos": formato or "pdf"}
    if _re.search(r"\b(?:si|sí|esta bien|está bien|correcto|perfecto|de acuerdo|asi esta|así está)\b", t) and not _re.search(
            r"\b(?:no\b|cambia|cambiar|quita|quitar|agrega|agregar|otro\b|diferente|modifica)\b", t):
        return {"accion": "generar", "formatos": formato or "pdf"}
    if not n:
        return {"accion": "repetir"}

    if n == 1:
        return {"accion": "generar", "formatos": "pdf"}
    if n == 2:
        return {"accion": "generar", "formatos": "excel"}
    if n == 3:
        return {"accion": "generar", "formatos": "ambos"}
    if n == 4:
        return {"accion": "nombre"}
    if n == 5:
        return {"accion": "grafico", "valor": not cfg.get("incluir_grafico", True)}
    return {"accion": "repetir"}


def _generar_archivos_confirmados(user, context: dict, cfg: dict,
                                  formatos: str):
    """Genera PDF/Excel con los MISMOS datos ya confirmados (sin Gemini)."""
    from ..excel_generator import generar_excel_reporte
    from ..excel_ventas import generar_excel_ventas
    from ..reportes_pdf import generar_pdf

    datos = dict(cfg.get("datos_pdf") or {})
    grafico = dict(datos.get("grafico") or {})
    if not cfg.get("incluir_grafico", True):
        datos["sin_grafico"] = True
    elif grafico:
        datos["grafico"] = grafico
    if cfg.get("tipo_grafico"):
        datos["tipo_grafico"] = cfg.get("tipo_grafico")
    tipo = str(cfg.get("tipo_pdf") or "listado")
    salida = {}
    columnas = cfg.get("columnas") or []
    filas = cfg.get("filas") or []
    ahora = datetime.now()
    try:
        if formatos in ("pdf", "ambos"):
            datos_pdf = dict(datos)
            datos_pdf["nombre_archivo"] = (
                f"reporte_{tipo}_{ahora:%Y%m%d_%H%M%S}.pdf")
            salida["pdf"] = generar_pdf(tipo, datos_pdf)
        if formatos in ("excel", "ambos"):
            if tipo == "ventas":
                salida["excel"] = generar_excel_ventas(
                    pregunta=str(datos.get("pregunta") or cfg.get("titulo") or ""),
                    titulo=str(cfg.get("nombre") or "Reporte de ventas"),
                    sucursal=str(cfg.get("sucursal") or ""),
                    periodo=str(cfg.get("periodo") or ""),
                    filas=filas, total=cfg.get("total"),
                    tarjetas=cfg.get("tarjetas") or [],
                    grafico=grafico if cfg.get("incluir_grafico", True) else {},
                    grafico_torta=cfg.get("grafico_torta") if cfg.get("incluir_grafico", True) else None,
                    username=str(context.get("username") or ""),
                )
            else:
                salida["excel"] = generar_excel_reporte(
                    pregunta=str(cfg.get("titulo") or ""),
                    explicacion=str(cfg.get("nombre") or "Reporte"),
                    columnas=columnas, filas=filas,
                    username=str(context.get("username") or ""),
                    sucursal=str(cfg.get("sucursal") or ""),
                    incluir_grafico=bool(grafico and cfg.get("incluir_grafico", True)),
                )
    except Exception as exc:
        logger.exception("generación confirmada falló: %s", exc)
        return None
    try:
        log_id = log_query(
            user_id=context["user_id"], username=context.get("username") or "",
            sucursal_id=context.get("sucursal_id"),
            pregunta=str(cfg.get("titulo") or "")[:500],
            sql_generado="", estado="OK", categoria=str(cfg.get("clave") or ""),
            filas_devueltas=len(filas), tiempo_ejecucion_ms=0.0,
            pdf_filename=(salida.get("pdf") or {}).get("filename"),
            excel_filename=(salida.get("excel") or {}).get("filename"),
            explicacion=str(cfg.get("nombre") or "")[:200],
            resumen=f"Reporte generado tras confirmación: {cfg.get('nombre')}"[:300],
        )
        if log_id and log_id > 0:
            crear_conversacion(context["user_id"], log_id)
        salida["log_id"] = log_id
    except Exception:
        logger.exception("no se pudo auditar el reporte confirmado")
    return salida


def _respuesta_generado(user, cfg: dict, formatos: str, archivos: dict,
                        tema_base: dict | None = None) -> dict:
    nombre = str(cfg.get("nombre") or "tu reporte")
    etiqueta_formatos = ("PDF y Excel" if formatos == "ambos"
                         else formatos.upper())
    texto = f"Listo. Generé **{nombre}** ({etiqueta_formatos})."
    pregunta = PREGUNTA_FINAL_DOCUMENTO
    tema = dict(tema_base or {})
    for clave in _CLAVES_ESTADO_DOC:
        tema.pop(clave, None)
    datos_pdf = dict(cfg.get("datos_pdf") or {})
    datos_pdf.setdefault("titulo", nombre)
    datos_pdf.setdefault("nombre", nombre)
    from .edicion_documento import _pdf_edit_iniciar_estado
    tema = _pdf_edit_iniciar_estado(
        tema,
        str(cfg.get("tipo_pdf") or "listado"),
        datos_pdf,
        formatos=str(formatos or "ambos"),
        user_id=user.id,
    )
    upsert_contexto(
        user.id,
        nuevo_turno={"pregunta": f"generar {formatos}", "resumen": texto,
                     "ts": datetime.now().isoformat()},
        tema_activo=tema, pregunta_pendiente="pdf_editar",
    )
    resp = _resp_vaga(texto)
    resp.update({
        "success": True, "tipo_respuesta": "reporte_generado",
        "respuesta": texto, "titulo": nombre, "pregunta": pregunta,
        "mostrar": "texto", "mostrar_tabla": False, "_texto_literal": True,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
        "puede_generar_reporte": False,
        "pdf_url": (archivos.get("pdf") or {}).get("url") or "",
        "pdf_nombre": (archivos.get("pdf") or {}).get("filename") or "",
        "excel_url": (archivos.get("excel") or {}).get("url") or "",
        "excel_nombre": (archivos.get("excel") or {}).get("filename") or "",
    })
    return resp


def _responder_confirmacion_documento(user, pregunta: str, context: dict,
                                       tema: dict, pendiente: str,
                                       max_rows: int, start_time: float):
    cfg = _leer_confirmacion(tema)
    if not cfg:
        return None
    formato = str(tema.get("doc_formato") or "")

    if pendiente == _PENDIENTE_CONFIRMAR:
        _per_nuevo = _periodo_cambiado_en_confirmacion(pregunta, cfg)
        if _per_nuevo:
            _cfg_new = _cfg_reporte(
                str(cfg.get("clave") or ""), context,
                _per_nuevo[0], _per_nuevo[1], _per_nuevo[2], max_rows,
                str(cfg.get("tipo_grafico") or "barras"), pregunta=pregunta)
            _cfg_new.setdefault("datos_pdf", {})["titulo"] = _cfg_new["nombre"]
            if not cfg.get("incluir_grafico", True):
                _cfg_new["incluir_grafico"] = False
                _cfg_new["datos_pdf"]["sin_grafico"] = True
            _guardar_confirmacion(user, _cfg_new, formato, pregunta, tema)
            return _respuesta_confirmacion(_cfg_new, formato)

    if pendiente == _PENDIENTE_NOMBRE:
        nombre = str(pregunta or "").strip().strip('"').strip("'")
        if len(nombre) < 3 or _re.match(r"^\d{1,2}$", nombre):
            return _respuesta_nombre()
        cfg["nombre"] = nombre[:120]
        datos = dict(cfg.get("datos_pdf") or {})
        datos["titulo"] = nombre[:120]
        cfg["datos_pdf"] = datos
        _actualizar_confirmacion(user, cfg, formato, tema)
        return _respuesta_confirmacion(cfg, formato)

    decision = _resolver_opcion(pregunta, cfg, formato)
    accion = decision.get("accion")
    if accion == "repetir":
        # Input no reconocido como opción del menú → abandonar confirmación
        # y procesar como pregunta nueva.
        _limpiar_estados_reporte(user.id, tema)
        return None
    if accion == "nombre":
        upsert_contexto(user.id, None, tema, _PENDIENTE_NOMBRE)
        return _respuesta_nombre()
    if accion == "grafico":
        cfg["incluir_grafico"] = bool(decision.get("valor"))
        datos = dict(cfg.get("datos_pdf") or {})
        if cfg["incluir_grafico"]:
            datos.pop("sin_grafico", None)
        else:
            datos["sin_grafico"] = True
        cfg["datos_pdf"] = datos
        _actualizar_confirmacion(user, cfg, formato, tema)
        return _respuesta_confirmacion(cfg, formato)
    if accion == "generar":
        formatos = str(decision.get("formatos") or "")
        if formatos not in ("pdf", "excel", "ambos"):
            return _respuesta_confirmacion(cfg, formato)
        archivos = _generar_archivos_confirmados(user, context, cfg, formatos)
        if archivos is None:
            resp = _resp_vaga("No pude generar los archivos en este momento. ¿Lo intentamos de nuevo?")
            resp.update({
                "success": True, "tipo_respuesta": "error_generacion",
                "respuesta": "No pude generar los archivos en este momento.",
                "pregunta": "¿Lo intentamos de nuevo?", "mostrar": "texto",
                "columnas": [], "filas": [], "total_filas": 0, "totales": {},
            })
            return resp
        return _respuesta_generado(user, cfg, formatos, archivos, tema)
    return _respuesta_confirmacion(cfg, formato)


# ── Pedidos avanzados en una sola frase ──────────────────────────────────────

_RE_COMPARAR_AVANZADO = _re.compile(
    r"\b(?:compar\w*|conpara\w*|vs|versus|contra)\b", _re.IGNORECASE)
_RE_GRAFICO_AVANZADO = _re.compile(r"\bgr[aá]fic\w*\b|\bglafic\w*\b",
                                   _re.IGNORECASE)
_RE_PEDIDO_AVANZADO = _re.compile(
    r"\b(?:reporte|report|documento|pdf|excel|genera|generar|hazme|quiero|dame)\b",
    _re.IGNORECASE)


def _tipo_avanzado(texto: str) -> str:
    t = _normalizar(texto)
    for clave in ("ventas", "compras", "clientes"):
        if _RE_TIPO.get(clave) and _RE_TIPO[clave].search(t):
            return clave
    return ""


def _periodo_anio_texto(texto: str):
    t = _qt(str(texto or "")).lower()
    if "este año" in t or "este ano" in t or "todo el año" in t or "todo el ano" in t:
        hoy = date.today()
        return date(hoy.year, 1, 1), hoy, f"año {hoy.year}"
    return None


def _partes_comparacion(texto: str):
    t = _normalizar(texto)
    m = _RE_COMPARAR_AVANZADO.search(t)
    if not m:
        return t, ""
    resto = t[m.end():].strip()
    # «compara las ventas de esta semana con la semana pasada»: el primer
    # periodo está DESPUÉS del verbo, no antes.
    partes = _re.split(r"\s+(?:con|vs|versus|contra)\s+", resto,
                       maxsplit=1, flags=_re.IGNORECASE)
    if (len(partes) == 2
            and (detectar_periodo(partes[0]) or _periodo_anio_texto(partes[0]))):
        return partes[0], partes[1]
    return t[:m.start()], resto


def _ultimo_periodo(texto: str):
    """«septiembre con octubre en pdf» → octubre, no septiembre."""
    t = str(texto or "")
    partes = _re.split(r"\s+(?:con|vs|versus|contra|y)\s+", t, flags=_re.IGNORECASE)
    for parte in reversed(partes):
        per = detectar_periodo(parte) or _periodo_anio_texto(parte)
        if per:
            return per
    return None


def _periodos_avanzados(texto: str):
    parte_a, parte_b = _partes_comparacion(texto)
    ini_a = (detectar_periodo(parte_a) or _periodo_anio_texto(parte_a)
             or detectar_periodo(texto) or _periodo_anio_texto(texto))
    ini_b = (_ultimo_periodo(parte_b) or detectar_periodo(parte_b)
             or _periodo_anio_texto(parte_b))
    return ini_a, ini_b


def _tipo_grafico_texto(texto: str) -> str:
    t = _normalizar(texto)
    # pastel/torta solo si se pide explicitamente; el default sigue siendo barras.
    if any(k in t for k in ("torta", "pastel", "pie", "circular", "dona", "donut")):
        return "torta"
    if "linea" in t or "lineal" in t:
        return "linea"
    if "barra" in t:
        return "barras"
    return "barras"


def _filtro_doc_ventas(texto: str):
    """Devuelve (docs_tuple, etiqueta_titulo, etiqueta_corta, forzado) para ventas."""
    t = _normalizar(str(texto or ""))
    pide_fac = bool(re.search(r"\b(?:factura|facturas|fac)\b", t))
    pide_bol = bool(re.search(r"\b(?:boleta|boletas|bol)\b", t))
    solo = bool(re.search(r"\b(?:solo|solamente|unicamente|unica|exclusivamente)\b", t))
    sin = bool(re.search(r"\bsin\b", t))
    ambos = bool(re.search(r"\b(?:ambos|ambas|los dos|las dos|facturas y boletas|boletas y facturas)\b", t))
    if ambos or (pide_fac and pide_bol and not (solo or sin)):
        return ("FAC", "BOL"), "Ventas", "facturas y boletas", True
    if (re.search(r"\bsolo\s+factur", t) or re.search(r"\bsin\s+bolet", t)
            or re.search(r"\bdeja\s+(?:solo\s+)?(?:las\s+)?factur", t)
            or re.search(r"\bquita\s+(?:las\s+)?bolet", t)):
        return ("FAC",), "Facturas", "solo facturas", True
    if (re.search(r"\bsolo\s+bolet", t) or re.search(r"\bsin\s+factur", t)
            or re.search(r"\bdeja\s+(?:solo\s+)?(?:las\s+)?bolet", t)
            or re.search(r"\bquita\s+(?:las\s+)?factur", t)):
        return ("BOL",), "Boletas", "solo boletas", True
    if pide_fac and not pide_bol:
        return ("FAC",), "Facturas", "solo facturas", True
    if pide_bol and not pide_fac:
        return ("BOL",), "Boletas", "solo boletas", True
    return ("FAC", "BOL"), "Ventas", "facturas y boletas", False


def _nombre_tipo_ventas(docs: tuple) -> str:
    docs = tuple(docs or ("FAC", "BOL"))
    if docs == ("FAC",):
        return "Facturas"
    if docs == ("BOL",):
        return "Boletas"
    return "Ventas"


def _etiqueta_docs(docs: tuple) -> str:
    docs = tuple(docs or ("FAC", "BOL"))
    if docs == ("FAC",):
        return "solo facturas"
    if docs == ("BOL",):
        return "solo boletas"
    return "facturas y boletas"


def _tipo_grafico_etiqueta(tipo_grafico: str) -> str:
    if tipo_grafico == "linea":
        return "líneas"
    if tipo_grafico == "torta":
        return "torta"
    return "barras"


def _desc_grafico_ventas(tipo_grafico: str, periodo: str = "día", docs: tuple = ("FAC", "BOL")) -> str:
    tipo = _tipo_grafico_etiqueta(tipo_grafico)
    return f"ventas por {periodo} ({tipo})"


def _series_desde_filas(filas_a: list, filas_b: list):
    etiquetas, mapa_a, mapa_b = [], {}, {}
    def _num(v):
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0
    for fila in filas_a or []:
        if len(fila) < 2:
            continue
        clave = str(fila[0])
        if clave not in etiquetas:
            etiquetas.append(clave)
        mapa_a[clave] = _num(fila[1])
    for fila in filas_b or []:
        if len(fila) < 2:
            continue
        clave = str(fila[0])
        if clave not in etiquetas:
            etiquetas.append(clave)
        mapa_b[clave] = _num(fila[1])
    valores_a = [round(mapa_a.get(k, 0.0), 2) for k in etiquetas]
    valores_b = [round(mapa_b.get(k, 0.0), 2) for k in etiquetas]
    filas_tabla = []
    for idx, clave in enumerate(etiquetas):
        diferencia = round(valores_a[idx] - valores_b[idx], 2)
        filas_tabla.append([
            clave, _fmt_sol(valores_a[idx]), _fmt_sol(valores_b[idx]),
            _fmt_sol(diferencia),
        ])
    return etiquetas, valores_a, valores_b, filas_tabla


def _cfg_comparacion_ventas(user, context: dict, per_a, per_b,
                            tipo_grafico: str) -> dict | None:
    from ..services import _procesar_consulta_asistente_raw
    inicio_a, fin_a, etiqueta_a = per_a
    inicio_b, fin_b, etiqueta_b = per_b
    if inicio_a < inicio_b:
        fin_b_comparado = str(fin_b)
    else:
        fin_b_comparado = str(min(fin_b, fin_a))
    params = {
        "inicio_a": inicio_a.isoformat(), "fin_a": fin_a.isoformat(),
        "inicio_b": inicio_b.isoformat(), "fin_b": fin_b.isoformat(),
        "granularidad": "semana" if "semana" in etiqueta_a.lower() else "mes",
        "label_a": _etiqueta_humana(inicio_a, fin_a, etiqueta_a).capitalize(),
        "label_b": _etiqueta_humana(inicio_b, fin_b, etiqueta_b).capitalize(),
        "fin_b_comparado": fin_b_comparado,
    }
    try:
        resp = _procesar_consulta_asistente_raw(
            user, json.dumps(params, ensure_ascii=False), accion="comparar_libre")
    except Exception:
        logger.exception("comparación avanzada: falló comparar_libre")
        return None
    if not resp.get("success") or resp.get("periodo_vacio"):
        return None
    filas_a = ((resp.get("periodo_a") or {}).get("filas") or [])
    filas_b = ((resp.get("periodo_b") or {}).get("filas") or [])
    etiquetas, valores_a, valores_b, filas_tabla = _series_desde_filas(
        filas_a, filas_b)
    lb_a = str(params["label_a"])
    lb_b = str(params["label_b"])
    etq = f"{lb_a} vs {lb_b}"
    cfg = {
        "clave": "ventas", "tipo_pdf": "comparativo",
        "inicio": inicio_a.isoformat(), "fin": fin_a.isoformat(),
        "etiqueta": etq,
        "titulo": f"Tu reporte de ventas — {etq}",
        "nombre": (f"Reporte de ventas comparativo — "
                   f"{_rango_humano(inicio_a, fin_a)} vs "
                   f"{_rango_humano(inicio_b, fin_b)}"),
        "tipo_grafico": tipo_grafico, "incluir_grafico": True,
        "descripcion_grafico": (
            "comparación en línea" if tipo_grafico == "linea"
            else "comparación en barras agrupadas"),
        "sucursal": str(context.get("sucursal_nombre") or ""),
        "periodo": _rango_humano(inicio_a, fin_a),
        "tarjetas": resp.get("tarjetas") or [],
        "columnas": ["Día", lb_a, lb_b, "Diferencia"],
        "filas": filas_tabla,
        "conclusion": str(resp.get("respuesta_texto") or "").strip()[:400],
    }
    cfg["datos_pdf"] = {
        "titulo": cfg["nombre"], "pregunta": str(resp.get("respuesta_texto") or ""),
        "sucursal": cfg["sucursal"], "periodo": cfg["periodo"],
        "tarjetas": cfg["tarjetas"], "etiquetas": etiquetas,
        "series": [{"nombre": lb_a, "valores": valores_a},
                   {"nombre": lb_b, "valores": valores_b}],
        "columnas": cfg["columnas"], "filas": cfg["filas"],
        "total": None, "conclusion": cfg["conclusion"],
        "tipo_grafico": tipo_grafico,
    }
    return cfg


def _cfg_comparacion_compras(context: dict, per_a, per_b,
                             tipo_grafico: str) -> dict | None:
    inicio_a, fin_a, etiqueta_a = per_a
    inicio_b, fin_b, etiqueta_b = per_b
    suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        suc = f" AND c.idsucursal = {int(context['sucursal_id'])}"

    def _totales(ini, fin):
        sql = "\n".join([
            "SELECT DATE_FORMAT(c.fecemi, '%m/%Y') AS mes,",
            "       ROUND(SUM(COALESCE(c.total, 0)), 2) AS total",
            "FROM compras c",
            "WHERE c.fecemi BETWEEN %s AND %s",
            "  AND DATE(c.fecemi) <= CURDATE()" + suc,
            "GROUP BY DATE_FORMAT(c.fecemi, '%m/%Y')",
            "ORDER BY MIN(c.fecemi)",
        ])
        with connection.cursor() as cur:
            cur.execute(sql, [ini.isoformat(), fin.isoformat()])
            return [list(r) for r in cur.fetchall()]

    try:
        filas_a = _totales(inicio_a, fin_a)
        filas_b = _totales(inicio_b, fin_b)
    except Exception:
        logger.exception("comparación avanzada: falló la consulta de compras")
        return None
    etiquetas, valores_a, valores_b, filas_tabla = _series_desde_filas(
        filas_a, filas_b)
    lb_a = _etiqueta_humana(inicio_a, fin_a, etiqueta_a).capitalize()
    lb_b = _etiqueta_humana(inicio_b, fin_b, etiqueta_b).capitalize()
    total_a = round(sum(valores_a), 2)
    total_b = round(sum(valores_b), 2)
    etq = f"{lb_a} vs {lb_b}"
    cfg = {
        "clave": "compras", "tipo_pdf": "comparativo",
        "inicio": inicio_a.isoformat(), "fin": fin_a.isoformat(),
        "etiqueta": etq, "titulo": f"Tu reporte de compras — {etq}",
        "nombre": (f"Reporte de compras comparativo — "
                   f"{_rango_humano(inicio_a, fin_a)} vs "
                   f"{_rango_humano(inicio_b, fin_b)}"),
        "tipo_grafico": tipo_grafico, "incluir_grafico": True,
        "descripcion_grafico": (
            "comparación en línea" if tipo_grafico == "linea"
            else "comparación en barras agrupadas"),
        "sucursal": str(context.get("sucursal_nombre") or ""),
        "periodo": _rango_humano(inicio_a, fin_a),
        "tarjetas": [
            {"etiqueta": lb_a, "valor": _fmt_sol(total_a), "principal": True},
            {"etiqueta": lb_b, "valor": _fmt_sol(total_b), "tono": "naranja"},
        ],
        "columnas": ["Mes", lb_a, lb_b, "Diferencia"],
        "filas": filas_tabla,
        "conclusion": "Comparación de compras con datos reales de tu sucursal.",
    }
    cfg["datos_pdf"] = {
        "titulo": cfg["nombre"], "pregunta": cfg["titulo"],
        "sucursal": cfg["sucursal"], "periodo": cfg["periodo"],
        "tarjetas": cfg["tarjetas"], "etiquetas": etiquetas,
        "series": [{"nombre": lb_a, "valores": valores_a},
                   {"nombre": lb_b, "valores": valores_b}],
        "columnas": cfg["columnas"], "filas": cfg["filas"],
        "total": None, "conclusion": cfg["conclusion"],
        "tipo_grafico": tipo_grafico,
    }
    return cfg


def _cfg_ranking_clientes(context: dict, per, tipo_grafico: str) -> dict | None:
    inicio, fin, etiqueta = per
    suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        suc = f" AND f.idsucursal = {int(context['sucursal_id'])}"
    sql = "\n".join([
        "SELECT cl.nombre, COUNT(*) AS comprobantes,",
        "       ROUND(SUM(f.total), 2) AS total",
        "FROM factura f JOIN clientes cl ON f.idcliente = cl.idcliente",
        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC', 'BOL')",
        "  AND f.fecha BETWEEN %s AND %s",
        "  AND DATE(f.fecha) <= CURDATE()" + suc,
        "GROUP BY cl.idcliente, cl.nombre",
        "ORDER BY total DESC LIMIT 10",
    ])
    try:
        with connection.cursor() as cur:
            cur.execute(sql, [inicio.isoformat(), fin.isoformat()])
            filas_sql = [list(r) for r in cur.fetchall()]
    except Exception:
        logger.exception("ranking avanzado: falló la consulta de clientes")
        return None
    filas = [
        [str(r[0] or "—"), str(int(r[1] or 0)), _fmt_sol(r[2])]
        for r in filas_sql
    ]
    etq = _etiqueta_humana(inicio, fin, etiqueta)
    cfg = {
        "clave": "clientes", "tipo_pdf": "ranking",
        "inicio": inicio.isoformat(), "fin": fin.isoformat(), "etiqueta": etq,
        "titulo": f"Tu reporte de clientes — {etq}",
        "nombre": f"Reporte de clientes — {_rango_humano(inicio, fin)}",
        "tipo_grafico": tipo_grafico, "incluir_grafico": True,
        "descripcion_grafico": "clientes con más compras (barras)",
        "sucursal": str(context.get("sucursal_nombre") or ""),
        "periodo": _rango_humano(inicio, fin),
        "tarjetas": [
            {"etiqueta": "Clientes", "valor": f"{len(filas):,}",
             "principal": True, "tono": "azul"},
        ],
        "columnas": ["Cliente", "Comprobantes", "Total"], "filas": filas,
        "conclusion": f"Ranking de {len(filas):,} clientes por monto real.",
    }
    cfg["datos_pdf"] = {
        "titulo": cfg["nombre"], "pregunta": cfg["titulo"],
        "sucursal": cfg["sucursal"], "periodo": cfg["periodo"],
        "tarjetas": cfg["tarjetas"], "columnas": cfg["columnas"],
        "filas": cfg["filas"], "total": None,
        "conclusion": cfg["conclusion"],
        "grafico": {
            "titulo": "Clientes con más compras", "tipo": tipo_grafico,
            "etiquetas": [f[0] for f in filas],
            "valores": [_quitar_moneda(f[2]) for f in filas],
        },
        "tipo_grafico": tipo_grafico,
    }
    return cfg


def _quitar_moneda(texto) -> float:
    try:
        return float(str(texto or "").replace("S/", "").replace(",", "").strip())
    except ValueError:
        return 0.0


def _solicitud_avanzada(user, texto: str, context: dict, max_rows: int):
    """Frase con tipo + periodo + (comparación|gráfico) propios, sin memoria."""
    t = _normalizar(texto)
    if not _RE_PEDIDO_AVANZADO.search(t):
        return None
    clave = _tipo_avanzado(t)
    if not clave:
        return None
    compara = bool(_RE_COMPARAR_AVANZADO.search(t))
    grafico = bool(_RE_GRAFICO_AVANZADO.search(t))
    formato = detectar_formato(t)
    if (not (compara and (grafico or formato))
            and not (clave == "clientes" and grafico)):
        return None
    tipo_grafico = _tipo_grafico_texto(t)
    per_a, per_b = _periodos_avanzados(t)
    if not per_a:
        return None
    if compara and not per_b:
        if "semana" in per_a[2].lower():
            per_b = (per_a[0] - timedelta(days=7), per_a[1] - timedelta(days=7),
                     "semana pasada")
        else:
            anio = per_a[0].year if per_a[0].month > 1 else per_a[0].year - 1
            mes = per_a[0].month - 1 or 12
            ultimo = calendar.monthrange(anio, mes)[1]
            per_b = (date(anio, mes, 1),
                     date(anio, mes, min(per_a[1].day, ultimo)),
                     f"{_MESES_NOMBRE[mes-1]} {anio}")
    if compara and clave == "ventas":
        cfg = _cfg_comparacion_ventas(user, context, per_a, per_b, tipo_grafico)
    elif compara and clave == "compras":
        cfg = _cfg_comparacion_compras(context, per_a, per_b, tipo_grafico)
    elif clave == "clientes":
        cfg = _cfg_ranking_clientes(context, per_a, tipo_grafico)
    else:
        cfg = _cfg_reporte(clave, context, per_a[0], per_a[1], per_a[2],
                           max_rows, tipo_grafico, pregunta=texto)
    if not cfg:
        return None
    m = _re.search(r"(?:ponle\s+de\s+nombre|de\s+nombre|nombre)\s+(.+)", t)
    if m:
        cfg["nombre"] = m.group(1).strip().strip('"').strip("'")[:120]
        cfg["datos_pdf"]["titulo"] = cfg["nombre"]
    return cfg


_RE_FORMATO_SOLO = _re.compile(
    r"^(?:en\s+|el\s+)?(?:pdf|excel|ambos|los\s+dos|pdf\s+y\s+excel)\s*[.!]?$",
    _re.IGNORECASE)
_RE_REPORTE_SOLO = _re.compile(
    r"^(?:genera|generar|hazme|quiero|dame)\s+(?:un\s+|una\s+)?"
    r"(?:reporte|informe|documento)(?:\s+en\s+(?:pdf|excel))?\s*[.!]?$",
    _re.IGNORECASE)
_RE_VENTAS_RECIENTES = _re.compile(
    r"\b(?:ventas?|vend\w*|como\s+nos\s+(?:fue|va)|como\s+fue|que\s+tal)\b",
    _re.IGNORECASE)
_RE_NO_VENTAS_RECIENTES = _re.compile(
    r"\b(?:muestrame|muestame|lista|listado|detalle|factura|boleta|nota|"
    r"credito|cr[eé]dito|cobran\w*|cobra\w*|deuda|resumen|alerta|stock|"
    r"compara\w*|ranking|top|grafic\w*|productos)\b",
    _re.IGNORECASE)


def _es_respuesta_ventas_reciente(contexto: dict | None) -> bool:
    """True si el último resultado en pantalla fue una consulta general de ventas."""
    tema = dict((contexto or {}).get("tema_activo") or {})
    turnos = (contexto or {}).get("turnos") or []
    ultima = _normalizar(str((turnos[-1] or {}).get("pregunta") or "")
                         if turnos else "")
    if not ultima or not _RE_VENTAS_RECIENTES.search(ultima):
        return False
    if _RE_NO_VENTAS_RECIENTES.search(ultima):
        return False
    if str(tema.get("categoria") or "") == "ventas":
        return True
    sql = str(tema.get("sql") or "").lower()
    if str(tema.get("categoria") or "") == "financiero" and "factura" in sql:
        return True
    recientes = tema.get("temas_recientes") or []
    ultimo_tema = recientes[-1] if recientes and isinstance(recientes[-1], dict) else {}
    return str(ultimo_tema.get("categoria") or "") == "ventas"


def confirmar_desde_contexto(user, texto: str, contexto: dict | None):
    """«en pdf» / «genera un reporte» tras una consulta general de ventas."""
    t = _normalizar(texto)
    if not (_RE_FORMATO_SOLO.match(str(texto or "").strip())
            or _RE_REPORTE_SOLO.match(t)):
        return None
    pendiente = str((contexto or {}).get("pregunta_pendiente") or "")
    if pendiente in (_PENDIENTE_CONFIRMAR, _PENDIENTE_NOMBRE, "pdf_editar",
                     "resumen_alertas_pdf", "doc_elegir_tipo", "doc_datos"):
        return None
    tema = dict((contexto or {}).get("tema_activo") or {})
    if tema.get("pdf_tipo") or not _es_respuesta_ventas_reciente(contexto):
        return None
    turnos = (contexto or {}).get("turnos") or []
    ultima_pregunta = str((turnos[-1] or {}).get("pregunta") or "") if turnos else ""
    per = _periodo_de_tema(tema, _pendiente_json(contexto))
    if not per:
        per = (detectar_periodo(ultima_pregunta)
               or _periodo_anio_texto(ultima_pregunta))
    if not per:
        return None
    from ..services import get_user_context
    context = get_user_context(user)
    cfg = _cfg_reporte("ventas", context, per[0], per[1], per[2], 500,
                       pregunta=ultima_pregunta or texto)
    formato = detectar_formato(t)
    _guardar_confirmacion(user, cfg, formato, texto, tema)
    return _respuesta_confirmacion(cfg, formato)


_RE_DOC_GENERICO = _re.compile(
    r"\b(?:documento|documentp|documeto|docuemento|document|reprote|"
    r"reporte|informe|pdf|pfd|excel|exel)\b", _re.IGNORECASE)
_RE_VERBO_DOC_GENERICO = _re.compile(
    r"^(?:pasal[oa]s?|descargal[oa]s?|bajal[oa]s?|exportal[oa]s?|"
    r"guardal[oa]s?)\b", _re.IGNORECASE)
_RE_REFERENCIA_DOC = _re.compile(
    r"\b(?:me\s+refiero|el\s+de|la\s+de|ese|esa|eso|esos|esas|"
    r"el\s+anterior|la\s+anterior|el\s+[uú]ltimo|la\s+[uú]ltima|"
    r"anterior|[uú]ltimo|[uú]ltima|gr[aá]fic\w*|comparaci[oó]n|"
    r"comparativo|clientes?|ventas?|compras?|productos?|stock|"
    r"inventario|resumen|ranking|top)\b", _re.IGNORECASE)
# Referencias inequívocas: solo al inicio y con deíctico o artículo. Así
# «Compras de octubre revisado» o «Comparativo semana 48» se aceptan como
# nombres del documento y no como un pedido nuevo.
_RE_REFERENCIA_FUERTE_DOC = _re.compile(
    r"^\s*(?:me\s+refiero|"
    r"(?:el|la)\s+(?:de\s+)?(?:anterior|[uú]ltim[oa]|gr[aá]fic\w*|"
    r"comparaci[oó]n|comparativo|ranking|listado|resumen|stock|"
    r"inventario|clientes?|ventas?|compras?|productos?)|"
    r"ese|esa|eso|esos|esas)\b", _re.IGNORECASE)
_RE_PEDIDO_DOC_EXPLICITO = _re.compile(
    r"\b(?:documento|documeto|docuemento|document|informe|pdf|pfd|"
    r"excel|exel)\b", _re.IGNORECASE)
_RE_CAPACIDADES_DOC = _re.compile(
    r"\b(?:qu[eé]|cu[aá]les)\s+(?:tipo\s+de\s+)?(?:documentos?|reportes?)\b"
    r"|\b(?:c[oó]mo)\s+(?:puedo|puedes|hacer|generar|exportar)\b"
    r"|\bqu[eé]\s+(?:puedes|puede|sabes)\s+hacer\b"
    r"|\ben\s+qu[eé]\s+formatos\b", _re.IGNORECASE)


def _json_leer(valor):
    if isinstance(valor, str):
        try:
            return json.loads(valor)
        except (TypeError, ValueError):
            return valor
    return valor


def _es_pedido_documento_generico(texto: str) -> bool:
    """Pedido de documento que debe resolverse con el último resultado."""
    t = _normalizar(texto)
    if not t:
        return False
    if _RE_CAPACIDADES_DOC.search(t):
        # «¿Qué tipo de documentos puedes hacer?» es una ayuda, no un pedido.
        return False
    if _RE_FORMATO_SOLO.match(str(texto or "").strip()):
        return True
    if _RE_VERBO_DOC_GENERICO.match(t):
        return True
    if not _RE_DOC_GENERICO.search(t):
        return False
    # Un pedido que nombra un tipo concreto («reporte de ventas», «exporta
    # clientes»…) sigue el flujo guiado de siempre, aunque falte el periodo.
    if detectar_tipo(t):
        return False
    return True


def _entradas_recientes(ta: dict) -> list:
    from ..comun.estado import resultados_recientes
    return resultados_recientes((ta or {}).get("temas_recientes"), 3)


def _entrada_coincide(entrada: dict, referencia: str) -> bool:
    tipo = str(entrada.get("tipo_resultado") or "")
    categoria = str(entrada.get("categoria") or "")
    texto = " ".join([
        str(entrada.get("pregunta") or ""), str(entrada.get("titulo") or ""),
        str(entrada.get("sujeto") or ""), categoria, tipo,
        " ".join(str(c) for c in (entrada.get("columnas_reporte") or [])),
    ]).lower()
    if referencia == "comparacion":
        return tipo == "comparacion" or "comparaci" in texto
    if referencia == "clientes":
        return tipo in ("clientes",) or categoria in ("clientes", "clientes_nuevos")
    if referencia == "productos":
        return (tipo in ("productos", "stock", "ranking")
                or categoria in ("productos", "inventario"))
    if referencia == "stock":
        return tipo == "stock" or "stock" in texto
    if referencia == "compras":
        return tipo == "compras" or categoria == "compras"
    if referencia == "ventas":
        return tipo in ("ventas", "listado") and (
            "venta" in texto or "factura" in texto or "boleta" in texto)
    if referencia == "resumen":
        return tipo == "resumen"
    if referencia == "ranking":
        return tipo == "ranking"
    if referencia == "grafico":
        grafico = entrada.get("grafico") or {}
        return bool(isinstance(grafico, dict)
                    and grafico.get("etiquetas") and grafico.get("valores"))
    return False


def _referencia_documento(texto: str) -> str:
    t = _normalizar(texto)
    if "compar" in t:
        return "comparacion"
    if "cliente" in t:
        return "clientes"
    if any(k in t for k in ("stock", "inventario")):
        return "stock"
    if any(k in t for k in ("producto", "articulo", "marca")):
        return "productos"
    if "ranking" in t or "top " in t or "mas vendid" in t:
        return "ranking"
    if "compra" in t:
        return "compras"
    if "venta" in t or "factura" in t or "boleta" in t:
        return "ventas"
    if "resumen" in t:
        return "resumen"
    if "grafic" in t or "gráfic" in t:
        return "grafico"
    return "anterior"


def _elegir_entrada(entradas: list, texto: str) -> dict | None:
    if not entradas:
        return None
    referencia = _referencia_documento(texto)
    if referencia in ("anterior", ""):
        return entradas[0]
    for entrada in entradas:
        if _entrada_coincide(entrada, referencia):
            return entrada
    return entradas[0]


def _periodo_de_entrada(entrada: dict):
    ini = str(entrada.get("fecha_inicio") or "")[:10]
    fin = str(entrada.get("fecha_fin") or "")[:10]
    if ini and fin:
        try:
            d_ini, d_fin = date.fromisoformat(ini), date.fromisoformat(fin)
            if d_ini <= d_fin:
                return (d_ini, d_fin,
                        str(entrada.get("periodo_etiqueta") or ""))
        except ValueError:
            pass
    per = detectar_periodo(str(entrada.get("pregunta") or ""))
    if per:
        return per
    return None


_MAPA_COLUMNAS = {
    "idfactura": "ID factura", "idcompra": "ID compra",
    "idcliente": "ID cliente", "idarticulo": "ID artículo",
    "documen": "Comprobante", "tipo_comprobante": "Comprobante",
    "numero_comprobante": "Número", "num_productos": "Productos",
    "igv_compra": "IGV", "monto_total": "Monto total",
    "cantidad_vendida": "Cantidad vendida", "stock_minimo": "Stock mínimo",
    "precio_venta": "Precio venta", "nivel_stock": "Nivel de stock",
}


def _etiqueta_columna(columna: str) -> str:
    texto = str(columna or "").strip()
    clave = texto.lower().replace(" ", "_")
    if clave in _MAPA_COLUMNAS:
        return _MAPA_COLUMNAS[clave]
    if texto.isupper() and "_" in texto:
        texto = texto.replace("_", " ").capitalize()
    return texto.replace("_", " ").capitalize()


def _formatear_celda(valor, columna: str) -> str:
    if valor is None or valor == "":
        return "—"
    s = str(valor)
    if _re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return _fecha_ddmmyyyy(s)
    col = str(columna or "").lower()
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        if any(k in col for k in ("total", "monto", "importe", "igv", "precio",
                                  "venta", "compra", "saldo", "pendiente")):
            return _fmt_sol(valor)
        if isinstance(valor, float) and not valor.is_integer():
            return f"{valor:,.2f}"
        return f"{valor:,}"
    return s


def _cfg_desde_pdf_tipado(ta: dict, context: dict, entrada: dict):
    tipo = str(ta.get("pdf_tipo") or "")
    datos = _json_leer(ta.get("pdf_datos"))
    if not tipo or not isinstance(datos, dict):
        return None
    datos = dict(datos)
    columnas = list(datos.get("columnas") or [])
    filas = list(datos.get("filas") or [])
    if not columnas or not filas:
        return None
    nombre = (str(datos.get("titulo") or "").strip()
              or str(entrada.get("titulo") or "").strip()
              or "Reporte")
    cfg = {
        "clave": str(entrada.get("tipo_resultado") or tipo),
        "tipo_pdf": tipo,
        "inicio": str(entrada.get("fecha_inicio") or ""),
        "fin": str(entrada.get("fecha_fin") or ""),
        "etiqueta": str(datos.get("periodo") or entrada.get("periodo") or ""),
        "titulo": nombre,
        "nombre": nombre,
        "sucursal": str(datos.get("sucursal")
                        or context.get("sucursal_nombre") or ""),
        "periodo": str(datos.get("periodo") or entrada.get("periodo") or ""),
        "tarjetas": list(datos.get("tarjetas") or []),
        "columnas": columnas, "filas": filas,
        "total": datos.get("total"),
        "conclusion": str(datos.get("conclusion") or ""),
        "incluir_grafico": bool(datos.get("etiquetas") or datos.get("grafico")),
        "tipo_grafico": str(datos.get("tipo_grafico") or "barras"),
        "descripcion_grafico": (
            "comparación de periodos" if tipo == "comparativo"
            else "ranking con barras" if tipo == "ranking"
            else "evolución de los datos"),
        "datos_pdf": datos,
    }
    if datos.get("columnas_todas"):
        cfg["columnas_todas"] = datos["columnas_todas"]
    return cfg


def _cfg_desde_resumen_alertas(ta: dict, context: dict, entrada: dict):
    clase = str(ta.get("ra_tipo") or "")
    if clase not in ("resumen", "alertas"):
        return None
    datos = {}
    for clave in ("titulo", "pregunta", "sucursal", "periodo", "tarjetas",
                  "puntos", "conclusion", "grafico", "columnas", "filas",
                  "vencidas", "nota"):
        valor = ta.get("ra_" + clave)
        if valor is not None:
            datos[clave] = _json_leer(valor)
    if not datos.get("filas") and not datos.get("puntos"):
        return None
    columnas = list(datos.get("columnas") or [])
    filas = list(datos.get("filas") or [])
    nombre = (str(datos.get("titulo") or "").strip()
              or str(entrada.get("titulo") or "").strip()
              or ("Resumen de ventas" if clase == "resumen" else "Alertas"))
    cfg = {
        "clave": clase, "tipo_pdf": clase,
        "inicio": str(entrada.get("fecha_inicio") or ""),
        "fin": str(entrada.get("fecha_fin") or ""),
        "etiqueta": str(datos.get("periodo") or ""),
        "titulo": nombre, "nombre": nombre,
        "sucursal": str(datos.get("sucursal")
                        or context.get("sucursal_nombre") or ""),
        "periodo": str(datos.get("periodo") or ""),
        "tarjetas": list(datos.get("tarjetas") or []),
        "columnas": columnas, "filas": filas, "total": None,
        "conclusion": str(datos.get("conclusion") or ""),
        "incluir_grafico": bool(datos.get("grafico")),
        "tipo_grafico": str((datos.get("grafico") or {}).get("tipo")
                            or "barras"),
        "descripcion_grafico": (
            "evolución diaria" if datos.get("grafico")
            else "sin gráfico"),
        "datos_pdf": datos,
    }
    return cfg


def _nombre_por_tipo(tipo: str, entrada: dict) -> str:
    base = {
        "ventas": "Reporte de ventas", "compras": "Reporte de compras",
        "clientes": "Listado de clientes", "productos": "Listado de productos",
        "stock": "Alertas de stock", "ranking": "Ranking",
        "resumen": "Resumen de ventas", "cobranzas": "Reporte de cobranzas",
        "creditos": "Reporte de créditos", "comparacion": "Comparación",
        "listado": "Reporte",
    }.get(tipo, "Reporte")
    periodo = str(entrada.get("periodo") or entrada.get("periodo_etiqueta") or "")
    if periodo and periodo.lower() not in base.lower():
        return f"{base} — {periodo}"
    return base


def _cfg_desde_entrada(user, context: dict, ta: dict, entrada: dict):
    tipo = str(entrada.get("tipo_resultado") or "listado")
    # La comparación guarda solo las fechas y etiquetas; las series y tarjetas
    # se calculan aquí con las mismas SELECT reales del PDF comparativo.
    if tipo == "comparacion":
        datos = _json_leer(ta.get("pdf_datos"))
        if not isinstance(datos, dict):
            datos = {}
        fechas = {
            "inicio_a": str(datos.get("inicio_a")
                            or entrada.get("fecha_inicio") or ""),
            "fin_a": str(datos.get("fin_a")
                         or entrada.get("fecha_fin") or ""),
            "inicio_b": str(datos.get("inicio_b") or ""),
            "fin_b": str(datos.get("fin_b") or ""),
            "fin_b_comparado": str(datos.get("fin_b_comparado") or ""),
            "granularidad": str(datos.get("granularidad") or "mes"),
            "label_a": str(datos.get("label_a") or "Periodo A"),
            "label_b": str(datos.get("label_b") or "Periodo B"),
        }
        if fechas["inicio_a"] and fechas["fin_a"] and fechas["inicio_b"]:
            try:
                from ..services import _payload_comparativo
                payload = _payload_comparativo(
                    user, fechas,
                    str(datos.get("sucursal")
                        or context.get("sucursal_nombre") or ""),
                    str(datos.get("pregunta")
                        or entrada.get("pregunta") or ""))
            except Exception:
                logger.exception("comparación a documento: falló el payload")
                payload = None
            if (isinstance(payload, dict) and payload.get("columnas")
                    and payload.get("filas")):
                ta_full = dict(ta)
                ta_full["pdf_tipo"] = "comparativo"
                ta_full["pdf_datos"] = payload
                cfg = _cfg_desde_pdf_tipado(ta_full, context, entrada)
                if cfg:
                    return cfg
        return None
    if tipo in ("ventas", "compras"):
        periodo = _periodo_de_entrada(entrada)
        if periodo:
            cfg = _cfg_reporte(
                tipo, context, periodo[0], periodo[1], periodo[2], 500,
                pregunta=str(entrada.get("pregunta") or ""))
            if cfg:
                return cfg
    if tipo in ("stock", "resumen"):
        ra = _cfg_desde_resumen_alertas(ta, context, entrada)
        if ra:
            return ra
    if tipo == "ranking":
        pdf = _cfg_desde_pdf_tipado(ta, context, entrada)
        if pdf and pdf.get("tipo_pdf") == "ranking":
            return pdf

    columnas = [str(c) for c in (entrada.get("columnas_reporte") or
                                 entrada.get("columnas") or [])]
    filas = list(entrada.get("filas_reporte") or entrada.get("filas") or [])
    tabla = entrada.get("tabla_opciones") or {}
    if isinstance(tabla, dict) and (not filas or not columnas):
        columnas = columnas or [str(c) for c in (tabla.get("columnas") or [])]
        filas = filas or list(tabla.get("filas") or [])
    # La lista de nombres se muestra como opciones de una sola columna.
    if (columnas and str(columnas[0]).upper().startswith("OPCI")
            and filas):
        etiqueta = ("Cliente" if tipo == "clientes"
                    else "Producto" if tipo == "productos"
                    else "Proveedor" if tipo == "compras"
                    else "Nombre")
        columnas = [etiqueta]
        filas = [[f[0] if f else ""] for f in filas]
    if not filas:
        return None
    columnas = [_etiqueta_columna(c) for c in columnas]
    # Quita columnas finales vacías (la tabla de opciones trae una de relleno).
    while columnas and all(
            (len(f) < len(columnas)) or str(f[len(columnas) - 1] or "").strip() == ""
            for f in filas):
        if len(columnas) == 1:
            break
        columnas = columnas[:-1]
        filas = [f[:len(columnas)] for f in filas]

    filas_excel = []
    filas_pdf = []
    for fila in filas:
        fila = list(fila or [])[:len(columnas)]
        fila += [""] * (len(columnas) - len(fila))
        filas_excel.append([serialize_cell_value(v) for v in fila])
        filas_pdf.append([_formatear_celda(v, columnas[i] if i < len(columnas) else "")
                          for i, v in enumerate(fila)])
    tarjetas = list(entrada.get("tarjetas") or [])
    if not tarjetas:
        tarjetas = [{"etiqueta": "Registros", "valor": f"{len(filas):,}",
                     "principal": True, "tono": "azul"}]
    grafico = entrada.get("grafico") or {}
    if not isinstance(grafico, dict):
        grafico = {}
    if not (grafico.get("etiquetas") and grafico.get("valores")):
        valores, etiquetas = [], []
        idx_num = None
        for i, col in enumerate(columnas):
            if any(k in col.lower() for k in (
                    "total", "monto", "importe", "cantidad", "venta",
                    "compra", "igv")):
                idx_num = i
                break
        if idx_num is not None and len(filas_excel) > 1:
            for fila in filas_excel:
                valor = fila[idx_num] if idx_num < len(fila) else 0
                try:
                    valores.append(float(valor or 0))
                except (TypeError, ValueError):
                    valores.append(0.0)
                etiquetas.append(str(fila[0])[:24] if fila else "")
            grafico = {"titulo": "Evolución", "tipo": "barras",
                       "etiquetas": etiquetas, "valores": valores}
    if tipo == "ranking" and grafico:
        grafico.setdefault("tipo", "barras")

    nombre = (str(entrada.get("titulo") or "").strip()
              or _nombre_por_tipo(tipo, entrada))
    if str(entrada.get("titulo") or "").strip() and entrada.get("periodo"):
        nombre = f"{nombre} — {entrada['periodo']}"
    nombre = nombre[:120]
    periodo_txt = str(entrada.get("periodo") or entrada.get("periodo_etiqueta") or "")
    tipo_pdf = "ranking" if tipo == "ranking" else "listado"
    conclusion = (str(entrada.get("conclusion") or "").strip()
                  or f"El reporte contiene {len(filas):,} registros reales.")
    datos_pdf = {
        "titulo": nombre, "pregunta": str(entrada.get("pregunta") or ""),
        "sucursal": str(context.get("sucursal_nombre") or ""),
        "periodo": periodo_txt, "tarjetas": tarjetas,
        "columnas": columnas, "filas": filas_pdf,
        "filas_excel": filas_excel,
        "total": None, "conclusion": conclusion,
        "grafico": grafico, "sin_grafico": not bool(grafico),
        "tipo_grafico": str(grafico.get("tipo") or "barras"),
        "columnas_todas": list(columnas),
        "filas_pdf_todas": list(filas_pdf),
        "filas_excel_todas": list(filas_excel),
    }
    if tipo_pdf == "ranking" and grafico:
        datos_pdf["etiquetas"] = list(grafico.get("etiquetas") or [])
        datos_pdf["valores"] = list(grafico.get("valores") or [])
        datos_pdf["grafico_titulo"] = str(grafico.get("titulo") or "Ranking")
    return {
        "clave": tipo, "tipo_pdf": tipo_pdf,
        "inicio": str(entrada.get("fecha_inicio") or ""),
        "fin": str(entrada.get("fecha_fin") or ""),
        "etiqueta": periodo_txt, "titulo": nombre, "nombre": nombre,
        "sucursal": str(context.get("sucursal_nombre") or ""),
        "periodo": periodo_txt, "tarjetas": tarjetas,
        "columnas": columnas, "filas": filas_excel, "total": None,
        "conclusion": conclusion, "incluir_grafico": bool(grafico),
        "tipo_grafico": str(grafico.get("tipo") or "barras"),
        "descripcion_grafico": str(grafico.get("titulo") or "evolución de los datos"),
        "datos_pdf": datos_pdf,
    }


def _respuesta_documento_sin_resultado(user, ta: dict) -> dict:
    cuerpo = (
        "Todavía no tengo un resultado en pantalla para convertir en documento.\n"
        "¿De qué quieres el documento?\n\n"
        "1. Reporte de ventas\n"
        "2. Reporte de compras\n"
        "3. Listado de clientes\n"
        "4. Productos / stock\n"
        "5. Resumen de ventas"
    )
    resp = _resp_vaga(cuerpo)
    resp.update({
        "success": True, "tipo_respuesta": "menu_documentos",
        "respuesta": cuerpo, "titulo": "¿De qué quieres el documento?",
        "pregunta": "Escribe el número o dime el tema y el periodo.",
        "mostrar": "texto", "_texto_literal": True,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
        "puede_generar_reporte": False,
    })
    upsert_contexto(
        user.id,
        nuevo_turno={"pregunta": "documento sin resultado",
                     "resumen": "menú de documentos",
                     "ts": datetime.now().isoformat()},
        tema_activo={**ta, "doc_menu": True},
        pregunta_pendiente="doc_elegir_tipo",
    )
    return resp


def _ultimo_turno_cancelar_o_saludo(contexto: dict | None) -> bool:
    """True si el turno previo fue cancelar/olvidar o un saludo."""
    tema = (contexto or {}).get("tema_activo") or {}
    _candidatos = []
    _recientes = tema.get("temas_recientes") or []
    if _recientes and isinstance(_recientes[-1], dict):
        _ult_tema = _recientes[-1]
        if str(_ult_tema.get("tipo_respuesta") or "") == "cancelado":
            return True
        _candidatos.append(str(_ult_tema.get("pregunta") or ""))
    turnos = (contexto or {}).get("turnos") or []
    if turnos:
        _candidatos.append(str((turnos[-1] or {}).get("pregunta") or ""))
    for _crudo in _candidatos:
        t = _normalizar(_crudo)
        if not t:
            continue
        if t in ("cancelar", "cancela", "cancelalo", "cancelalo", "olvidalo",
                 "olvidalo", "olvida", "nada", "no", "no gracias", "dejalo",
                 "dejalo", "deja", "mejor no"):
            return True
        if _re.match(
                r"^(?:hola|holi|buenas|buenos\s+dias|buen\s+dia|buenas\s+tardes|"
                r"buenas\s+noches|hey|saludos)\b", t):
            return True
    return False


def _respuesta_elegir_tema_documento(user, ta: dict, entradas: list) -> dict:
    """Pregunta de qué resultado se quiere el documento (último tema u otro)."""
    ultima = (entradas or [{}])[0]
    label = (str(ultima.get("titulo") or "").strip()
             or str(ultima.get("sujeto") or "").strip()
             or str(ultima.get("pregunta") or "").strip()
             or "el último resultado")
    cuerpo = f"¿Quieres el documento de **{label}** o de otro tema?"
    opciones = [f"El documento de {label}", "De otro tema"]
    resp = _resp_vaga(cuerpo)
    resp.update({
        "success": True, "tipo_respuesta": "menu_documentos",
        "respuesta": cuerpo, "titulo": "¿De qué resultado quieres el documento?",
        "pregunta": cuerpo, "mostrar": "texto", "_texto_literal": True,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
        "puede_generar_reporte": False,
        "lista": opciones, "opciones": opciones,
    })
    upsert_contexto(
        user.id,
        nuevo_turno={"pregunta": "documento: elegir tema",
                     "resumen": "elegir tema del documento",
                     "ts": datetime.now().isoformat()},
        tema_activo={**ta, "doc_menu": True},
        pregunta_pendiente="doc_elegir_tema",
    )
    return resp


_RE_RENOMBRAR_DOC_LOCAL = _re.compile(
    r"^\s*(?:cambi[ae]|cambiar|modifica|modificar|pon(?:le|er)?|actualiza|actualizar|"
    r"renombra|renombrar|edita|editar|corregi(?:r)?|quita|quitar)\s+"
    r"(?:el\s+)?(?:t[ií]tulo|titulo|nombre)\s+"
    r"(?:(?:de|del)\s+(?:ese\s+|este\s+|el\s+|la\s+)?(?:documento|reporte|pdf|archivo|informe)\s+)?"
    r"(?:(?:a|por)\s+)?(?P<titulo>.+?)\s*$",
    _re.IGNORECASE,
)


def procesar_documento_generico(user, pregunta: str, contexto: dict | None):
    """Convierte cualquier resultado reciente en documento, con confirmación.

    Se ejecuta antes de los flujos que generaban PDF directo (comparaciones,
    resumen/alertas) para que todos pasen por el mismo menú 1/2/3.
    """
    try:
        ta = dict((contexto or {}).get("tema_activo") or {})
        pendiente = str((contexto or {}).get("pregunta_pendiente") or "")
        texto = str(pregunta or "")
        # Un renombrado explícito del documento ya generado tiene prioridad:
        # lo maneja edicion_documento (step 3) y no debe abrir el menú.
        if _RE_RENOMBRAR_DOC_LOCAL.match(texto):
            _ta_pdf = ta.get("pdf_edit")
            if not _ta_pdf:
                try:
                    from .edicion_documento import _pdf_edit_backup_load
                    _ta_pdf = _pdf_edit_backup_load(getattr(user, "id", 0))
                except Exception:
                    _ta_pdf = None
            if _ta_pdf:
                return None
        entradas = _entradas_recientes(ta)
        pedido = _es_pedido_documento_generico(texto)
        es_referencia = bool(_RE_REFERENCIA_DOC.search(_normalizar(texto)))
        _eligiendo_tema = pendiente == "doc_elegir_tema"
        if _eligiendo_tema:
            _t_el = _normalizar(texto)
            if any(k in _t_el for k in ("otro tema", "otra cosa", "otro",
                                        "ninguno", "ninguna", "cambiar")):
                return _respuesta_documento_sin_resultado(user, ta)
        elif pendiente == "pdf_editar":
            # La edición del documento ya generado tiene prioridad: solo una
            # referencia fuerte a otro resultado la interrumpe.
            if not _RE_REFERENCIA_FUERTE_DOC.search(_normalizar(texto)):
                return None
        elif pendiente in ("doc_confirmar", "doc_nombre", "doc_elegir_tipo",
                           "doc_datos"):
            if pendiente == "doc_nombre":
                # El texto esperado es el NOMBRE del documento; solo cambiaría
                # de flujo si pide un documento o señala otro resultado.
                _t = _normalizar(texto)
                if not (_RE_REFERENCIA_FUERTE_DOC.search(_t)
                        or _RE_PEDIDO_DOC_EXPLICITO.search(_t)
                        or _RE_VERBO_DOC_GENERICO.match(_t)):
                    return None
            # «1», «2»…, periodos y nombres («Comparativo semana 48»)
            # pertenecen al flujo de documentos en curso; solo una referencia
            # inequívoca a otro resultado lo interrumpe.
            elif not (_RE_REFERENCIA_FUERTE_DOC.search(_normalizar(texto))
                      and not _re.match(r"^\s*[1-5]\b", texto)):
                return None
        elif not pedido and not _eligiendo_tema:
            # Sin un pedido explícito de documento, una simple mención del
            # tema («productos», «ventas») no debe abrir el menú.
            return None

        if not entradas:
            return _respuesta_documento_sin_resultado(user, ta)

        if (not _eligiendo_tema and pedido
                and _ultimo_turno_cancelar_o_saludo(contexto)):
            return _respuesta_elegir_tema_documento(user, ta, entradas)

        entrada = _elegir_entrada(entradas, texto)
        if not entrada:
            return _respuesta_documento_sin_resultado(user, ta)
        from ..services import get_user_context
        context = get_user_context(user)
        cfg = _cfg_desde_entrada(user, context, ta, entrada)
        if not cfg:
            if pedido:
                return _respuesta_documento_sin_resultado(user, ta)
            return None
        formato = detectar_formato(texto)
        if (formato in ("pdf", "excel", "ambos") and pedido
                and detectar_periodo(texto)):
            # Pedido completo en una frase («dame un pdf de ventas de
            # octubre»): se genera directo. «en pdf», «pasalo a pdf» y demás
            # seguimientos conservan la vista previa.
            archivos = _generar_archivos_confirmados(user, context, cfg, formato)
            if archivos is not None:
                return _respuesta_generado(user, cfg, formato, archivos, ta)
        _guardar_confirmacion(user, cfg, formato, texto, ta)
        return _respuesta_confirmacion(cfg, formato)
    except Exception:
        logger.exception("documento genérico: no se pudo preparar la confirmación")
        return None


def _responder_solo_tipo_doc(context, pregunta, conv, max_rows, start_time):
    """F11: 'solo facturas' / 'solo boletas' — reemplaza filtro documen en SQL anterior."""
    _m_solo_doc = _RE_SOLO_TIPO_DOC.match(pregunta)
    if not (_m_solo_doc and conv and conv.get("sql_generado")):
        return None
    _sd_tipo = _m_solo_doc.group(1).lower().rstrip("s")  # "factura" o "boleta"
    _sd_documen = "FAC" if "factura" in _sd_tipo else "BOL"
    _sd_sql_orig = conv["sql_generado"]
    _sd_sql_new = re.sub(
        r"\b(?:f\.)?documen\s+IN\s*\(\s*'FAC'\s*,\s*'BOL'\s*\)",
        f"f.documen = '{_sd_documen}'",
        _sd_sql_orig,
        flags=re.IGNORECASE,
    )
    if _sd_sql_new == _sd_sql_orig:
        return None
    try:
        from .. import services as _svc
        _sd_cols, _sd_rows = _svc._revalidar_y_ejecutar(_sd_sql_new, context, max_rows)
        _sd_rc = len(_sd_rows)
        _sd_elapsed = round((time.time() - start_time) * 1000, 2)
        _sd_tipo_txt = "facturas" if _sd_documen == "FAC" else "boletas"
        _sd_respuesta = (
            f"Aquí tienes los datos filtrando solo {_sd_tipo_txt} ({_sd_rc} registros)."
            " ¿Lo quieres en gráfico o te lo preparo como reporte?"
        )
        _sd_log_id = log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            sql_generado=_sd_sql_new,
            estado="OK",
            filas_devueltas=_sd_rc,
            tiempo_ejecucion_ms=_sd_elapsed,
            categoria=conv.get("categoria") or "",
            explicacion=conv.get("explicacion") or "",
            resumen=_sd_respuesta,
        )
        if _sd_rc > 0 and _sd_log_id and _sd_log_id > 0:
            crear_conversacion(context["user_id"], _sd_log_id)
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _sd_respuesta[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=None,
            pregunta_pendiente=None,
        )
        return {
            "success": True,
            "tipo_respuesta": "consulta",
            "pregunta": pregunta,
            "explicacion": conv.get("explicacion") or "",
            "respuesta": _sd_respuesta,
            "mostrar": "tabla",
            "mostrar_tabla": True,
            "ofrecer_reporte": False,
            "sugerencia": None,
            "puede_generar_reporte": _sd_rc > 0,
            "plantilla_disponible": None,
            "sql": _sd_sql_new if context["is_admin"] else None,
            "columnas": _sd_cols,
            "filas": _sd_rows,
            "total_filas": _sd_rc,
            "tiene_grafico": False,
            "log_id": _sd_log_id,
            "tiempo_ms": _sd_elapsed,
            "sucursal": context["sucursal_nombre"],
            "max_rows_alcanzado": _sd_rc >= max_rows,
            "totales": {},
            "columnas_opcionales": [],
            "preguntas_relacionadas": [],
        }
    except Exception as _e_sd:
        logger.warning("Python-first solo_tipo_doc falló, siguiendo flujo normal: %s", _e_sd)
        return None


_PDF_TIPOS_TIPADOS = ("listado", "comparativo", "ranking", "resumen",
                      "alertas", "ventas")


_PDF_NOMBRES_TIPO = {
    "listado": "listado", "comparativo": "comparativo", "ranking": "ranking",
    "resumen": "resumen", "alertas": "alertas", "ventas": "ventas",
}


def _clasificar_tipo_pdf(pregunta: str, respuesta: dict) -> str:
    texto = _qt(str(pregunta or "")).lower()
    respuesta = respuesta or {}
    if not respuesta.get("success", True):
        return ""
    if str(respuesta.get("tipo_respuesta") or "") == "comparacion_libre" and (
            respuesta.get("inicio_a") or respuesta.get("fecha_inicio")):
        return "comparativo"
    if (str(respuesta.get("explicacion") or "").startswith("Resumen mensual")
            or "Venta neta (sin IGV)" in (respuesta.get("totales") or {})):
        return "resumen"
    if not respuesta.get("filas"):
        return ""
    ranking_palabras = ("mas vendid", "más vendid", "top ", "los 10",
                        "mejores", "que mas compran", "que más compran",
                        "marca mas vendida")
    if (respuesta.get("lista_ranking")
            or any(p in texto for p in ranking_palabras)):
        return "ranking"
    listado_palabras = ("factura", "boleta", "comprobante", "compra", "cliente",
                        "registro")
    disparadores = ("muestrame", "muéstrame", "lista de", "listado de",
                    "todas las", "todos los", "detalle de", "dame la lista",
                    "compras del mes")
    if (any(p in texto for p in listado_palabras)
            and any(p in texto for p in disparadores)):
        return "listado"
    return ""


def _sucursal_para_pdf(user: User, respuesta: dict) -> str:
    return (str(respuesta.get("sucursal") or "")
            or str((get_user_context(user) or {}).get("sucursal_nombre") or ""))


def _preparar_pdf_tipado(user: User, pregunta: str, respuesta: dict) -> dict:
    """Guarda los datos ya mostrados para un posterior «en pdf»."""
    if not isinstance(respuesta, dict) or respuesta.get("success") is False:
        return respuesta
    tipo = _clasificar_tipo_pdf(pregunta, respuesta)
    contexto = get_contexto_activo(user.id) or {}
    tema = dict(contexto.get("tema_activo") or {})
    if not tipo:
        if "pdf_tipo" in tema:
            tema.pop("pdf_tipo", None)
            tema.pop("pdf_datos", None)
            upsert_contexto(user.id, None, tema, contexto.get("pregunta_pendiente"))
        return respuesta

    sucursal = _sucursal_para_pdf(user, respuesta)
    if tipo == "listado":
        datos = _payload_listado(pregunta, respuesta, sucursal)
        if not respuesta.get("tarjetas"):
            respuesta["tarjetas"] = datos["tarjetas"]
    elif tipo == "ranking":
        datos = _payload_ranking(pregunta, respuesta, sucursal)
    elif tipo == "resumen":
        datos = _payload_resumen_anual(pregunta, respuesta, sucursal)
    else:
        datos = _pdf_fechas_comparativo(respuesta, contexto)
        datos["sucursal"] = sucursal
    datos["pregunta"] = str(pregunta or "")
    tema["pdf_tipo"] = tipo
    tema["pdf_datos"] = _json_global.dumps(datos, ensure_ascii=False, default=str)
    upsert_contexto(user.id, None, tema, contexto.get("pregunta_pendiente"))
    return respuesta


def _generar_pdf_tipado_desde_contexto(user: User, pregunta: str, contexto: dict) -> dict | None:
    """Genera listado/comparativo/ranking reutilizando lo ya conversado."""
    tema = dict((contexto or {}).get("tema_activo") or {})
    tipo = str(tema.get("pdf_tipo") or "").lower()
    if tipo not in _PDF_TIPOS_TIPADOS:
        return None
    if not _RE_PDF_RESUMEN.search(str(pregunta or "")):
        return None

    try:
        datos = tema.get("pdf_datos")
        if isinstance(datos, str):
            datos = _json_global.loads(datos)
        datos = dict(datos or {})
        if tipo == "comparativo":
            datos = _payload_comparativo(
                user, datos, datos.get("sucursal", ""), datos.get("pregunta", ""))
        datos["nombre_archivo"] = (
            f"reporte_{tipo}_{datetime.now():%Y%m%d_%H%M%S}.pdf")
        from ..reportes_pdf import generar_pdf
        archivo = generar_pdf(tipo, datos)
    except Exception as exc:
        logger.exception("PDF tipado: falló la generación: %s", exc)
        return _resp_vaga(
            "No pude generar el PDF en este momento. ¿Lo intentamos de nuevo?")

    texto_ok = (f"Listo. Generé el PDF de {_PDF_NOMBRES_TIPO[tipo]} "
                "con datos reales de tu sucursal.")
    tema.pop("pdf_tipo", None)
    tema.pop("pdf_datos", None)
    from .edicion_documento import _pdf_edit_iniciar_estado
    tema = _pdf_edit_iniciar_estado(tema, tipo, datos, user_id=user.id)
    upsert_contexto(
        user.id,
        nuevo_turno={"pregunta": str(pregunta)[:300], "resumen": texto_ok,
                     "ts": datetime.now().isoformat()},
        tema_activo=tema,
        pregunta_pendiente=_PDF_EDIT_PENDIENTE,
    )
    return {
        "success": True,
        "tipo_respuesta": "reporte_generado",
        "respuesta": texto_ok,
        "mostrar": "texto",
        "mostrar_tabla": False,
        "puede_generar_reporte": False,
        "columnas": [], "filas": [], "total_filas": 0,
        "totales": {}, "tiene_grafico": False,
        "pregunta": _PDF_PREGUNTA_EDITAR,
        "pdf_url": archivo["url"],
        "pdf_nombre": archivo["filename"],
    }


def _generar_pdf_desde_pendiente(user: User, pregunta: str, contexto: dict) -> dict | None:
    """Fallback de «en pdf» sobre un resultado ya conversado sin pdf_tipo.

    Cubre el resumen anual y el ranking de clientes que se resolvieron por
    handlers Python (no pasan por el guardado genérico de PDF tipado).
    """
    if not _RE_PDF_RESUMEN.search(str(pregunta or "")):
        return None
    tema = dict((contexto or {}).get("tema_activo") or {})
    pendiente = None
    raw = (contexto or {}).get("pregunta_pendiente")
    if raw:
        try:
            candidato = _json_global.loads(raw)
            if (isinstance(candidato, dict)
                    and candidato.get("handler") == _PENDIENTE_RESULTADO_HANDLER):
                pendiente = candidato
        except (TypeError, ValueError):
            pass

    es_anual = (str(tema.get("granularidad") or "") == "anio"
                and str(tema.get("categoria") or "") == "financiero")
    es_clientes = bool(
        pendiente and str(pendiente.get("categoria") or "") == "clientes"
        and pendiente.get("columnas") and pendiente.get("filas"))

    if es_anual:
        tipo = "resumen"
        respuesta = _respuesta_resumen_anual(
            get_user_context(user), pregunta, 50, time.time())
        if not respuesta.get("success"):
            return None
        datos = _payload_resumen_anual(
            pregunta, respuesta, _sucursal_para_pdf(user, respuesta))
    elif es_clientes:
        tipo = "ranking"
        por_cantidad = (str((pendiente.get("filtros") or {}).get("orden") or "")
                        == "comprobantes")
        base_pregunta = ("top clientes que hacen más compras" if por_cantidad
                         else "top clientes que más compraron")
        respuesta = {
            "columnas": pendiente.get("columnas") or [],
            "filas": pendiente.get("filas") or [],
            "fecha_inicio": pendiente.get("fecha_inicio") or "",
            "fecha_fin": pendiente.get("fecha_fin") or "",
            "totales": pendiente.get("totales") or {},
            "sucursal": str(tema.get("sucursal") or ""),
        }
        datos = _payload_ranking(
            base_pregunta, respuesta, _sucursal_para_pdf(user, respuesta))
    else:
        return None

    try:
        datos["nombre_archivo"] = (
            f"reporte_{tipo}_{datetime.now():%Y%m%d_%H%M%S}.pdf")
        from ..reportes_pdf import generar_pdf
        archivo = generar_pdf(tipo, datos)
    except Exception as exc:
        logger.exception("PDF desde pendiente: falló la generación: %s", exc)
        return _resp_vaga(
            "No pude generar el PDF en este momento. ¿Lo intentamos de nuevo?")

    texto_ok = (f"Listo. Generé el PDF de {_PDF_NOMBRES_TIPO[tipo]} "
                "con datos reales de tu sucursal.")
    tema.pop("pdf_tipo", None)
    tema.pop("pdf_datos", None)
    from .edicion_documento import _pdf_edit_iniciar_estado
    tema = _pdf_edit_iniciar_estado(tema, tipo, datos, user_id=user.id)
    upsert_contexto(
        user.id,
        nuevo_turno={"pregunta": str(pregunta)[:300], "resumen": texto_ok,
                     "ts": datetime.now().isoformat()},
        tema_activo=tema,
        pregunta_pendiente=_PDF_EDIT_PENDIENTE,
    )
    return {
        "success": True,
        "tipo_respuesta": "reporte_generado",
        "respuesta": texto_ok,
        "mostrar": "texto",
        "mostrar_tabla": False,
        "puede_generar_reporte": False,
        "columnas": [], "filas": [], "total_filas": 0,
        "totales": {}, "tiene_grafico": False,
        "pregunta": _PDF_PREGUNTA_EDITAR,
        "pdf_url": archivo["url"],
        "pdf_nombre": archivo["filename"],
    }
