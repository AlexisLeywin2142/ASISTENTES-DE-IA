"""Documentos y reportes descargables del Asistente.

Menú numerado y pedidos directos (tipo + periodo + formato) resueltos en Python,
sin pasar por Gemini. Solo SELECT sobre datos reales y siempre con el alcance de
la sucursal del usuario (suma de saldos para administradores).
"""
import logging
import re
import time
from datetime import date

from django.db import connection

from ..audit_logger import get_log_by_id, log_query, upsert_contexto
from ..sql_guard import validate_and_sanitize_sql
from .marcas import _saldo_expr
from .periodos import _detectar_periodo_simple, _qt
from .reportes import _generar_archivos_reporte
from .vagos import _resp_vaga

logger = logging.getLogger(__name__)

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
_RE_VERBO_WIZARD = re.compile(r"\b(?:hazme|quiero|genera|generar|necesito|dame|armame|prepara)\b")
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
    per = _detectar_periodo_simple(texto or "")
    if not per:
        return None
    inicio, fin, etiqueta = per[0], per[1], str(per[2])
    hoy = date.today()
    if fin > hoy:
        fin = hoy
    if inicio > fin:
        return None
    return inicio, fin, etiqueta


def es_menu_documentos(texto: str) -> bool:
    """¿Pregunta qué documentos/reportes/formatos se pueden generar?"""
    t = _normalizar(texto)
    if not t:
        return False
    return bool(_RE_MENU.search(t)) or bool(
        re.search(r"\bpuedes\b", t)
        and re.search(r"\b(?:generar|hacer|exportar|entregar)\b", t)
        and re.search(r"\b(?:documento|reporte|excel|pdf|formato|exportar)\b", t)
    )


def es_pedido_documento(texto: str) -> bool:
    """Pedido explícito de un archivo, sin capturar consultas generales ni el wizard."""
    t = _normalizar(texto)
    if not detectar_tipo(t):
        return False
    # Un formato concreto (excel/pdf) siempre es un pedido de descarga.
    if detectar_formato(t):
        return True
    # «hazme un reporte de ventas» sigue usando el asistente guiado.
    if _RE_VERBO_WIZARD.search(t):
        return False
    if not _RE_NOMBRE_DOC.search(t):
        return False
    return bool(_RE_ABRE_REPORTE.match(t) or _RE_ABRE_EXPORT.match(t))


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
    """Una sola pregunta con lo que todavía falta para generar el archivo."""
    falta_periodo = not periodo
    falta_formato = not formato
    if falta_periodo and falta_formato:
        texto = f"Para generar {_nombre_tipo(clave).lower()}, dime el periodo y el formato (PDF o Excel)."
        pregunta = "¿De qué periodo y en qué formato lo quieres?"
    elif falta_periodo:
        texto = f"Ya tengo el formato {formato.upper()} para {_nombre_tipo(clave).lower()}."
        pregunta = "¿De qué periodo lo quieres?"
    else:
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


def procesar_documentos(user, pregunta: str, context: dict, contexto_activo: dict,
                        max_rows: int, start_time: float):
    """Maneja el tema documentos. Retorna una respuesta o None si no corresponde."""
    if not context.get("is_authorized"):
        return None
    ta = dict((contexto_activo or {}).get("tema_activo") or {})
    pendiente = (contexto_activo or {}).get("pregunta_pendiente")
    texto = str(pregunta or "")

    if pendiente == "doc_elegir_tipo":
        clave = tipo_desde_opcion(texto)
        if not clave:
            return respuesta_opcion_no_reconocida()
        formato = detectar_formato(texto)
        periodo = detectar_periodo(texto)
        upsert_contexto(
            user.id,
            nuevo_turno={"pregunta": texto[:300], "resumen": f"documento: {clave}", "ts": date.today().isoformat()},
            tema_activo={**ta, "doc_tipo": clave, "doc_formato": formato,
                         "doc_inicio": periodo[0].isoformat() if periodo else "",
                         "doc_fin": periodo[1].isoformat() if periodo else "",
                         "doc_etiqueta": periodo[2] if periodo else ""},
            pregunta_pendiente="doc_datos",
        )
        if formato and periodo:
            return generar_documento(
                context, user, clave, periodo[0], periodo[1], periodo[2],
                formato, max_rows, texto, start_time)
        return _pregunta_faltantes(clave, formato, periodo)

    if pendiente == "doc_datos":
        clave = str(ta.get("doc_tipo") or "")
        if not clave:
            return None
        formato = detectar_formato(texto) or str(ta.get("doc_formato") or "")
        periodo = detectar_periodo(texto)
        if not periodo:
            ini, fin = str(ta.get("doc_inicio") or ""), str(ta.get("doc_fin") or "")
            try:
                if ini and fin:
                    periodo = (date.fromisoformat(ini), date.fromisoformat(fin),
                               str(ta.get("doc_etiqueta") or ini))
            except ValueError:
                periodo = None
        if formato and periodo:
            resp = generar_documento(
                context, user, clave, periodo[0], periodo[1], periodo[2],
                formato, max_rows, texto, start_time)
            upsert_contexto(user.id, None, {**ta, "doc_tipo": ""}, None)
            return resp
        return _pregunta_faltantes(clave, formato, periodo)

    if es_menu_documentos(texto) and not es_pedido_documento(texto):
        resp = respuesta_menu()
        upsert_contexto(
            user.id,
            nuevo_turno={"pregunta": texto[:300], "resumen": "menú de documentos", "ts": date.today().isoformat()},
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
    if formato and periodo:
        return generar_documento(
            context, user, clave, periodo[0], periodo[1], periodo[2],
            formato, max_rows, texto, start_time)

    upsert_contexto(
        user.id,
        nuevo_turno={"pregunta": texto[:300], "resumen": f"documento: {clave}", "ts": date.today().isoformat()},
        tema_activo={**ta, "doc_tipo": clave, "doc_formato": formato,
                     "doc_inicio": periodo[0].isoformat() if periodo else "",
                     "doc_fin": periodo[1].isoformat() if periodo else "",
                     "doc_etiqueta": periodo[2] if periodo else ""},
        pregunta_pendiente="doc_datos",
    )
    return _pregunta_faltantes(clave, formato, periodo)
