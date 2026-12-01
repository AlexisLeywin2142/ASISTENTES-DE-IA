import re as _re
import random as _random
import time
import unicodedata as _unicodedata
import logging
import json as _json_global
from datetime import date, datetime
from decimal import Decimal
from django.db import connection
from django.contrib.auth.models import User
from app_venin_web_new1.models import Personal

from .config_loader import load_assistant_config
from .schema_context import build_system_prompt, INTENT_PROMPT, DISENO_PROMPT, RESPUESTA_PROMPT
from .gemini_client import call_gemini, GeminiClientError
from .sql_guard import validate_and_sanitize_sql, SQLValidationError
from .audit_logger import (log_query, crear_conversacion, get_conversacion_activa,
                            actualizar_conversacion, get_log_by_id, update_log_files,
                            guardar_o_actualizar_plantilla, buscar_plantilla,
                            get_plantilla_by_id, listar_plantillas, get_ultimas_consultas,
                            get_ultima_conv_cancelada, get_contexto_activo, upsert_contexto)
from .comun.deteccion import _TIME_KEYS
from .comun.diseno import (diseno_por_defecto, construir_vista_previa,
                           aplicar_operaciones, resumen_diseno,
                           parsear_operaciones_python)
from .comun.formatos import formatear_encabezado, formatear_celda
from .comun.calculos import calcular_totales_y_kpis
from .tipos.financiero import ReporteFinanciero
from .tipos.inventario import ReporteInventario
from .tipos.compras import ReporteCompras
from .tipos.conteo import ReporteConteo
from .tipos.clientes import ReporteClientes
from .tipos.comparacion import ReporteComparacion
from .temas.periodos import (
    _MESES_NOMBRE, _MESES_ESP, _SEMANA_NUM, _HISTORIAL_DESDE, _PERIODO_OPCIONES,
    _qt, _numero_opcion, _periodo_desde_opcion, _es_anio, _anio_solicitado,
    _rango_desde_etiqueta, _parsear_periodo_libre, _parsear_con_contexto_a,
    _cap_periodo_fin, _detectar_periodo_en_curso, _sql_toca_periodo_actual,
    _limitar_sql_a_hoy, _anotar_periodo_en_curso, _d_from_iso,
    _detectar_periodo_simple, _texto_comparando_cronologico,
    _respuesta_mes_futuro, _sql_periodo_simple,
    _detectar_comparacion_libre,
)
from .temas.vagos import (
    _TEMAS_VAGOS, _GRUPO_VAGO, _VAGO_OPCIONES, _VAGO_SIN_PERIODO,
    _GRAFICO_TEMAS, _GRAFICO_TEMA_POR_NUM, _GRAFICO_OPCION_DEFAULT,
    _GRAFICO_PALABRAS, _GRAFICO_SUBOPCIONES, _GRAFICO_NOMBRES,
    _GRAFICO_SIN_PERIODO, _GRAFICO_ORDINALES, _GRAFICO_SUB_TITULOS,
    _GRAFICO_PERIODO_TITULOS,
    _detectar_tema_vago, _detectar_opcion_vago, _detectar_tipo_grafico,
    _es_mejores_clientes, _periodo_en_respuesta_vago,
    _opcion_submenu_grafico, _es_pedir_opciones, _tema_grafico_desde_texto,
    _pregunta_concreta_vaga, _resp_vaga,
)
from .temas.local import (
    _CAPACIDADES_ITEMS, _AYUDA_AREAS, _AYUDA_DETALLE, _AYUDA_PREGUNTAS,
    _RE_SALUDO_INICIAL,
    _quitar_saludo, _es_capacidades, _es_ayuda, _area_de_ayuda,
    _area_solo_ayuda,
    _es_pedido_nombres, _es_ranking_clientes, _es_seguimiento_reporte_datos,
)
from .temas.intent import (
    _AFIRMATIVAS_RESPONDIDO, _AFIRMATIVAS_VISTAPREVIA, _CANCELAR,
    _USAR_PLANTILLA, _NUEVO_DISENO,
    _REPORTE_KEYWORDS, _REPORTE_CATEGORIAS_SING, _RE_REPORTE_CATEGORIA,
    _REPORTE_SINONIMOS_SUELTOS, _RE_ULTIMAS_N, _RE_CATEGORIA_SUELTA,
    _STOCK_BAJO_KEYS, _RE_SALDO_COL,
    _fallback_tipo, _normalizar_pregunta,
)
from .temas.sugerencias import (_generar_preguntas_relacionadas,)
from .temas.grafico import (
    _CAMBIO_GRAFICO_RE, _TIPO_GRAFICO_MAP, _PIDE_GRAFICO_RE,
    _PRONOMBRE_RESULTADO_RE, _VERBO_CREAR_GRAFICO_RE,
    _es_pedido_nuevo_grafico, _tipo_cambio_grafico, _pide_agregar_grafico,
    _SIN_GRAFICO_RE, _CON_COMPARACION_RE, _QUITAR_COMPARACION_RE,
    _MOSTRAR_ESOS_RE, _RE_SOLO_TIPO_DOC, _TEMPORAL_KEYS, _RE_COMPARAR_CON,
    _GRAFICO_FECHA_RE, _GRAFICO_ETIQUETA_CLAVES,
    _GRAFICO_MONEY_CLAVES, _GRAFICO_CANT_CLAVES,
    _numero_para_grafico, _preparar_serie_grafico,
)
from .temas.clientes import (
    _es_clientes_tengo, _es_clientes_nuevos,
    _tema_activo_clientes_nuevos, _resumen_detallado_clientes,
)
from .temas.productos import (
    _build_stock_bajo_sql, _texto_stock_bajo_natural, _respuesta_top_productos_vago,
)
from .temas import marcas as _temas_marcas
from .temas.documentos import (
    PREGUNTA_FINAL_DOCUMENTO, procesar_documentos,
)
from .temas.resumen import calcular as _calcular_resumen, es_resumen as _es_resumen
from .temas.alertas import calcular as _calcular_alertas
from .temas.notas_credito import (
    _es_credito_pendente, _respuesta_credito_pendiente_vago,
)
from .temas.notas_credito_nc import (
    _es_nc_emitida, _respuesta_nc_emitida_vago,
)
from .temas.comparaciones import (
    _es_diseno_comparacion, _filas_comparacion_desde_diseno,
    _construir_serie_grafico, _armar_comparacion_reporte,
)
from .temas.reportes import (
    _aplicar_diseno_a_datos, _generar_archivos_reporte,
    _diseno_desde_conversacion, _modelo_reporte_desde_texto,
    _aplicar_modelo_a_diseno, _intencion_descarga, _aplicar_diseno_config,
)
from .temas.cobranzas import (
    _es_cobranza, _respuesta_cobranza_vago,
)
from .temas.ventas import (
    _texto_ventas_por_vendedor, _texto_conteo_ventas,
    _respuesta_ventas_por_mes, _respuesta_conteo_comprobantes,
    _es_vendedor, _respuesta_vendedor_vago,
)
from .temas import documentos as _temas_documentos
from .temas.helpers import (
    serialize_cell_value, _ids_y_rucs_desde_pendiente, _periodo_del_pendiente,
    _detectar_limite_pedido, _construir_lista_ranking, _construir_tarjetas,
    _fecha_ddmmaaaa, alinear_tabla,
)
from .temas.formato import (
    _resumen_claro_o_total, _limpiar_texto_respuesta,
    _limpiar_titulo_plantilla, _fallback_texto_natural, _desglose_tipo_doc_semana,
)

_TIPOS_REPORTE = {
    "financiero": ReporteFinanciero,
    "inventario": ReporteInventario,
    "compras":    ReporteCompras,
    "conteo":     ReporteConteo,
    "clientes":   ReporteClientes,
    "comparacion": ReporteComparacion,
}

logger = logging.getLogger(__name__)


def _call_gemini_con_reintento(*args, **kwargs):
    """Llama a Gemini y reintenta una vez (≈2 s) si el servicio devolvió 503.

    No modifica gemini_client.py: solo envuelve la llamada desde el orquestador.
    Si el segundo intento también falla, propaga la excepción para que cada
    etapa use su respaldo Python correspondiente.
    """
    try:
        return call_gemini(*args, **kwargs)
    except GeminiClientError as _e:
        _msg = str(_e)
        if "no está disponible" not in _msg and "503" not in _msg:
            raise
        logger.warning("Gemini 503: reintentando una vez en 2 s...")
        time.sleep(2)
        return call_gemini(*args, **kwargs)



# Descripción de las columnas opcionales que se ofrecen al crear un reporte
# conversado. Se usa tanto en el estado B2 como en el atajo "cuadro/listado de X".
_OPCIONALES_TABLA = {
    "ventas": {
        "Vendedor":      "Quién realizó la venta",
        "RUC cliente":   "Control tributario del comprador",
        "Forma de pago": "Contado o Crédito",
        "IGV":           "Impuesto de cada comprobante",
    },
    "compras": {
        "IGV":            "Impuesto de cada compra",
        "Serie y número": "Identificador del comprobante",
    },
    "clientes": {
        "RUC":        "identificación tributaria",
        "Dirección":  "ubicación para entregas",
        "Teléfono":   "contacto",
    },
    "inventario": {
        "Stock mínimo":      "Cantidad mínima requerida",
        "Último costo":      "Último precio de compra",
        "Fecha vencimiento": "Fecha de caducidad",
    },
}


# ── Opciones numeradas estilo chat ────────────────────────────────────────────
# El frontend pinta un <ol> con el número en negrita; el backend entrega siempre
# la estructura `opciones` para que la respuesta sea la misma en número o texto.
# (_PERIODO_OPCIONES importado desde .temas.periodos)
_PREGUNTA_PERIODO = "¿De qué periodo quieres consultar las ventas?"
_INTRO_OPCIONES = "Elige una opción escribiendo su número o el texto."


def _opciones_struct(items, intro=_INTRO_OPCIONES, pregunta_final=None):
    """Estructura enviada al frontend para dibujar la lista numerada."""
    return {
        "items": list(items),
        "intro": intro,
        "pregunta_final": pregunta_final or "",
    }


def _tabla_desde_opciones(items, pregunta_final=None, intro=_INTRO_OPCIONES):
    """Compatibilidad con la tarjeta de opciones que ya usaba el frontend."""
    filas = []
    for item in items:
        if isinstance(item, (list, tuple)):
            filas.append([str(item[0]), str(item[1]) if len(item) > 1 else ""])
        else:
            filas.append([str(item), ""])
    tabla = {"columnas": ["OPCIÓN", "QUÉ TE MUESTRO"], "filas": filas}
    if pregunta_final:
        tabla["pregunta_final"] = pregunta_final
    if intro:
        tabla["intro"] = intro
    return tabla



def _sanitizar_sql_stock(sql, sucursal_id, is_admin, context, pregunta, system_prompt, modelo_usado):
    """
    Para usuarios no-admin: detecta columnas saldoNNNNN incorrectas en el SQL generado
    por Gemini. Si encuentra una de otra sucursal, rechaza y reintenta Gemini una vez.
    Retorna (sql_correcto, None) si OK, o (None, mensaje_error) si no se pudo corregir.
    """
    if is_admin or not sucursal_id:
        return sql, None

    suc_int = int(sucursal_id)
    col_correcta = f"{suc_int:05d}"
    col_correcta_full = f"saldo{col_correcta}"

    matches = _RE_SALDO_COL.findall(sql)
    wrong_cols = [m for m in matches if m != col_correcta]
    if not wrong_cols:
        return sql, None

    logger.warning(
        "[AUDIT_STOCK] SQL rechazado — usuario=%s sucursal_id=%s columnas incorrectas=%s | sql=%.300s",
        context["username"], sucursal_id, wrong_cols, sql,
    )
    log_query(
        user_id=context["user_id"],
        username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta,
        sql_generado=sql[:500],
        estado="ERROR_SECURITY",
        mensaje_error=f"SQL stock con columna incorrecta: saldo{wrong_cols[0]}",
        modelo_usado=modelo_usado,
    )

    _retry_pregunta = (
        pregunta
        + f"\n[CORRECCIÓN OBLIGATORIA]: Debes usar a.{col_correcta_full} como columna de stock."
        f" El usuario pertenece a la sucursal {sucursal_id}."
        f" NO uses ninguna otra columna saldoNNNNN."
    )
    try:
        _retry_resp = _call_gemini_con_reintento(system_prompt, _retry_pregunta, temperature=0.0)
        _retry_resp.pop("_modelo_usado", None)
        _retry_sql = (_retry_resp.get("sql") or "").strip()
        if _retry_sql:
            _retry_matches = _RE_SALDO_COL.findall(_retry_sql)
            _retry_wrong = [m for m in _retry_matches if m != col_correcta]
            if not _retry_wrong:
                logger.info(
                    "[AUDIT_STOCK] Reintento OK — usuario=%s columna: %s",
                    context["username"], col_correcta_full,
                )
                return _retry_sql, None
            logger.error(
                "[AUDIT_STOCK] Reintento falló de nuevo — usuario=%s columna incorrecta: %s",
                context["username"], _retry_wrong,
            )
    except Exception as _e_retry:
        logger.error("[AUDIT_STOCK] Reintento Gemini falló: %s", _e_retry)

    return None, "No puedo consultar stock de otra sucursal."


def _fallback_tipo(pregunta: str, conv: dict = None) -> str:
    """
    Fallback Python para clasificar intención cuando Gemini falla en ENTENDER.
    Usa las reglas fijas originales. Retorna tipo del nuevo esquema:
    'consulta' | 'generar_reporte' | 'cancelar' | 'usar_plantilla_fallback'
    """
    norm = pregunta.strip().lower().rstrip(".")
    # Issue 10: "quiero hacer un reporte, me equivoqué" must NOT be treated as cancel
    _norm_no_acc = _unicodedata.normalize("NFD", norm)
    _norm_no_acc = "".join(c for c in _norm_no_acc if _unicodedata.category(c) != "Mn")
    if "reporte" in _norm_no_acc and any(w in _norm_no_acc for w in ("equivoque", "me confundi", "queria")):
        return "generar_reporte"
    if norm in _CANCELAR:
        return "cancelar"
    if conv:
        estado_conv = conv.get("estado", "")
        plantilla_id = conv.get("plantilla_id")
        if estado_conv == "respondido":
            if plantilla_id and norm in _USAR_PLANTILLA:
                return "usar_plantilla_fallback"
            if plantilla_id and norm in _NUEVO_DISENO:
                return "generar_reporte"
            if norm in _AFIRMATIVAS_RESPONDIDO:
                return "generar_reporte"
        if estado_conv == "vista_previa":
            if norm in _AFIRMATIVAS_VISTAPREVIA:
                return "generar_reporte"
    return "consulta"



def _llamar_responder(pregunta: str, columns: list, rows: list, totales: dict) -> tuple:
    """
    PASO 3 – RESPONDER: llama a Gemini con RESPUESTA_PROMPT para generar una respuesta
    natural junto con los flags mostrar_tabla y ofrecer_reporte.
    PRIVACIDAD: Se envía a Gemini una muestra de máximo 20 filas para redactar la respuesta.
    Los textos están cortados a 60 caracteres.
    Retorna (respuesta, mostrar_tabla, ofrecer_reporte, titulo, conclusion, pregunta).
    Si Gemini falla, retorna None en todos los campos (la plantilla Python es el respaldo).
    """
    from .comun.formatos import formatear_encabezado
    row_count = len(rows)
    cols_info = ", ".join(f'{c} ({formatear_encabezado(c)})' for c in columns)
    totales_str = ", ".join(
        f'{k}: {v}' for k, v in (totales or {}).items() if isinstance(v, (int, float))
    )
    # PRIVACIDAD: muestra de máximo 20 filas, textos cortados a 60 chars
    sample = rows[:20]
    header_line = " | ".join(columns)
    row_lines = []
    for fila in sample:
        cells = []
        for val in fila:
            s = str(val) if val is not None else ""
            if len(s) > 60:
                s = s[:57] + "..."
            cells.append(s)
        row_lines.append(" | ".join(cells))
    muestra_str = header_line + "\n" + "\n".join(row_lines) if row_lines else header_line
    # Conteos exactos de columnas categóricas calculados en Python (evita que Gemini cuente del muestra)
    from collections import Counter as _Counter
    _CATEG_KEYS_R = ("documen", "tipo", "estado", "nivel_stock", "clasepago")
    _conteos_parts = []
    for _ci_r, _cn_r in enumerate(columns):
        _cl_r = _cn_r.lower()
        if any(k in _cl_r for k in _CATEG_KEYS_R):
            _vals_cat = [r[_ci_r] for r in rows if r[_ci_r] not in (None, "")]
            if _vals_cat:
                _cnt = _Counter(_vals_cat)
                _cnt_str = ", ".join(f"{k}: {v}" for k, v in sorted(_cnt.items()))
                _conteos_parts.append(f"{_cn_r}: {{{_cnt_str}}}")

    mensaje = (
        f'Pregunta del usuario: "{pregunta}"\n'
        f'Total de filas: {row_count}\n'
        f'Columnas: {cols_info}\n'
    )
    if totales_str:
        mensaje += f'Totales numéricos: {totales_str}\n'
    if _conteos_parts:
        mensaje += (
            f'Recuentos exactos por categoría'
            f' (usa ESTOS números, no cuentes del muestra): {"; ".join(_conteos_parts)}\n'
        )
    mensaje += f'Muestra (hasta 20 filas, textos cortados a 60 chars):\n{muestra_str}'
    try:
        resp = _call_gemini_con_reintento(RESPUESTA_PROMPT, mensaje)
        resp.pop("_modelo_usado", None)
        texto = (resp.get("respuesta") or "").strip()
        if not texto:
            return None, None, None, None, None, None
        # Issue 8b: clean "55.0 unidades" → "55 unidades" in response text
        texto = _re.sub(r'(\d+)\.0(\s)', r'\1\2', texto)
        return (
            texto,
            bool(resp.get("mostrar_tabla", False)),
            bool(resp.get("ofrecer_reporte", False)),
            (resp.get("titulo") or "").strip() or None,
            (resp.get("conclusion") or "").strip() or None,
            (resp.get("pregunta") or "").strip() or None,
        )
    except Exception as _e:
        logger.warning("RESPONDER: Gemini falló (%s), usando plantilla Python.", _e)
        return None, None, None, None, None, None



def _revalidar_y_ejecutar(sql: str, context: dict, max_rows: int, pregunta: str = ""):
    """
    Re-valida y re-ejecuta SQL de un log anterior.
    Retorna (columns: list, rows: list) o lanza Exception.
    """
    validated = validate_and_sanitize_sql(
        sql,
        sucursal_id=context["sucursal_id"],
        is_admin=context["is_admin"],
        max_rows_limit=max_rows,
    )
    validated = _limitar_sql_a_hoy(validated, pregunta)
    columns, rows = [], []
    with connection.cursor() as cur:
        cur.execute(validated)
        if cur.description:
            columns = [col[0] for col in cur.description]
            for r in cur.fetchall():
                rows.append([serialize_cell_value(v) for v in r])
    return columns, rows






# ── Catálogo de columnas opcionales por categoría ──────────────────────────
# Cada entrada: "key" = clave de salida, "clave_fila" = FK posibles en el resultado
# principal (en orden de preferencia), "sql" = SELECT (fk, valor) con {ph} para IDs.
_OPTIONAL_COLS: dict = {
    "inventario": [
        {
            "key": "linea",
            "clave_fila": ["idproduct", "codigo"],
            "sql": (
                "SELECT a.idproduct, l.nombre "
                "FROM articulos a LEFT JOIN lineas l ON l.idlinea = a.idclase "
                "WHERE a.idproduct IN ({ph})"
            ),
        },
        {
            "key": "subclase",
            "clave_fila": ["idproduct", "codigo"],
            "sql": (
                "SELECT a.idproduct, s.nombre "
                "FROM articulos a LEFT JOIN subclase s ON s.idsubcla = a.idsubcla "
                "WHERE a.idproduct IN ({ph})"
            ),
        },
        {
            "key": "marca",
            "clave_fila": ["idproduct", "codigo"],
            "sql": "SELECT idproduct, marca FROM articulos WHERE idproduct IN ({ph})",
        },
        {
            "key": "precio_venta",
            "clave_fila": ["idproduct", "codigo"],
            "sql": "SELECT idproduct, valvta FROM articulos WHERE idproduct IN ({ph})",
        },
    ],
    "financiero": [
        {
            "key": "igv",
            "clave_fila": ["idfactura"],
            "sql": "SELECT idfactura, igvt FROM factura WHERE idfactura IN ({ph})",
        },
        {
            "key": "vendedor",
            "clave_fila": ["idfactura"],
            "sql": (
                "SELECT f.idfactura, p.nombre "
                "FROM factura f LEFT JOIN personal p ON p.idpersonal = f.idvende "
                "WHERE f.idfactura IN ({ph})"
            ),
        },
        {
            "key": "tipo_doc",
            "clave_fila": ["idfactura"],
            "sql": "SELECT idfactura, documen FROM factura WHERE idfactura IN ({ph})",
        },
    ],
    "compras": [
        {
            "key": "ruc_proveedor",
            "clave_fila": ["idprovee", "idproveedor"],
            "sql": "SELECT idprovee, ruc FROM proveedor WHERE idprovee IN ({ph})",
        },
        {
            "key": "telefono_proveedor",
            "clave_fila": ["idprovee", "idproveedor"],
            "sql": "SELECT idprovee, telefono FROM proveedor WHERE idprovee IN ({ph})",
        },
        {
            "key": "num_productos",
            "clave_fila": ["idcompra"],
            "sql": (
                "SELECT idcompra, COUNT(*) "
                "FROM detcompra WHERE idcompra IN ({ph}) GROUP BY idcompra"
            ),
        },
        {
            "key": "igv_compra",
            "clave_fila": ["idcompra"],
            "sql": "SELECT idcompra, igv FROM compras WHERE idcompra IN ({ph})",
        },
    ],
    "clientes": [
        {
            "key": "telefono_cliente",
            "clave_fila": ["idcliente"],
            "sql": "SELECT idcliente, telefono FROM clientes WHERE idcliente IN ({ph})",
        },
        {
            "key": "direccion_cliente",
            "clave_fila": ["idcliente"],
            "sql": "SELECT idcliente, direccion FROM clientes WHERE idcliente IN ({ph})",
        },
        {
            "key": "email_cliente",
            "clave_fila": ["idcliente"],
            "sql": "SELECT idcliente, email FROM clientes WHERE idcliente IN ({ph})",
        },
        {
            "key": "ultima_compra",
            "clave_fila": ["idcliente"],
            "sql": (
                "SELECT idcliente, MAX(fecha) "
                "FROM factura WHERE idcliente IN ({ph}) GROUP BY idcliente"
            ),
        },
        {
            "key": "num_comprobantes",
            "clave_fila": ["idcliente"],
            "sql": (
                "SELECT idcliente, COUNT(*) "
                "FROM factura WHERE idcliente IN ({ph}) GROUP BY idcliente"
            ),
        },
        {
            "key": "total_comprado",
            "clave_fila": ["idcliente"],
            "sql": (
                "SELECT idcliente, SUM(total) "
                "FROM factura WHERE idcliente IN ({ph}) GROUP BY idcliente"
            ),
        },
    ],
}


def _enriquecer_filas(categoria: str, columnas: list, filas: list,
                      sucursal_id=None, is_admin: bool = False):
    """
    Enriquece las filas con columnas opcionales obtenidas de la BD y columnas derivadas.
    Devuelve (columnas_ampliadas, filas_ampliadas, opcionales_keys).
    Nunca lanza excepción: si falla cualquier enriquecimiento, omite esa columna y continúa.
    Los IDs se pasan como parámetros al cursor para evitar inyección SQL.
    """
    new_cols = list(columnas)
    new_filas = [list(fila) for fila in filas]
    opcionales_keys = []

    # ── A. Columnas derivadas (sin consulta BD) ───────────────────────────────
    if categoria == "financiero":
        if "total_vendido" in new_cols and "num_comprobantes" in new_cols:
            i_tv = new_cols.index("total_vendido")
            i_nc = new_cols.index("num_comprobantes")
            datos = []
            for fila in new_filas:
                tv, nc = fila[i_tv], fila[i_nc]
                if isinstance(tv, (int, float)) and isinstance(nc, (int, float)) and nc > 0:
                    datos.append(round(tv / nc, 2))
                else:
                    datos.append(None)
            for i, fila in enumerate(new_filas):
                fila.append(datos[i])
            new_cols.append("promedio_comprobante")
            opcionales_keys.append("promedio_comprobante")

        if "total_boletas" in new_cols and "total_vendido" in new_cols:
            i_tb = new_cols.index("total_boletas")
            i_tv = new_cols.index("total_vendido")
            datos = []
            for fila in new_filas:
                tb, tv = fila[i_tb], fila[i_tv]
                if isinstance(tb, (int, float)) and isinstance(tv, (int, float)) and tv > 0:
                    datos.append(round(tb / tv * 100, 1))
                else:
                    datos.append(None)
            for i, fila in enumerate(new_filas):
                fila.append(datos[i])
            new_cols.append("porcentaje_boletas")
            opcionales_keys.append("porcentaje_boletas")

    elif categoria == "compras":
        _total_keys = [c for c in new_cols if any(k in c.lower() for k in ("total", "monto", "importe"))]
        _count_keys = [c for c in new_cols if any(k in c.lower() for k in ("num_", "cantidad", "count", "compras"))]
        if _total_keys and _count_keys:
            i_tot = new_cols.index(_total_keys[0])
            i_cnt = new_cols.index(_count_keys[0])
            datos = []
            for fila in new_filas:
                tot, cnt = fila[i_tot], fila[i_cnt]
                if isinstance(tot, (int, float)) and isinstance(cnt, (int, float)) and cnt > 0:
                    datos.append(round(tot / cnt, 2))
                else:
                    datos.append(None)
            for i, fila in enumerate(new_filas):
                fila.append(datos[i])
            new_cols.append("promedio_compra")
            opcionales_keys.append("promedio_compra")

    # ── B. Columnas de BD (enriquecimiento por FK) ────────────────────────────
    catalog = _OPTIONAL_COLS.get(categoria, [])
    if not catalog or not new_filas:
        return new_cols, new_filas, opcionales_keys

    logger.info("[ENRICH] categoria=%s cols_base=%s", categoria, new_cols)
    for col_def in catalog:
        col_key = col_def["key"]
        if col_key in new_cols:
            logger.info("[ENRICH] skip '%s': ya presente en resultado", col_key)
            continue  # ya presente, no duplicar

        # Buscar columna FK en el resultado actual
        fk_col = next((c for c in col_def["clave_fila"] if c in new_cols), None)
        if fk_col is None:
            logger.info("[ENRICH] skip '%s': ninguna clave FK %s en resultado", col_key, col_def["clave_fila"])
            continue

        fk_idx = new_cols.index(fk_col)
        ids = list({fila[fk_idx] for fila in new_filas
                    if fila[fk_idx] is not None and fila[fk_idx] != ""})
        if not ids:
            logger.info("[ENRICH] skip '%s': FK '%s' sin valores no-nulos", col_key, fk_col)
            continue

        ph = ", ".join(["%s"] * len(ids))
        sql = col_def["sql"].format(ph=ph)
        try:
            with connection.cursor() as cur:
                cur.execute(sql, ids)
                lookup = {row[0]: row[1] for row in cur.fetchall()}
        except Exception as _e:
            logger.warning("_enriquecer_filas/%s falló: %s", col_key, _e)
            continue

        for fila in new_filas:
            fila.append(lookup.get(fila[fk_idx]))
        new_cols.append(col_key)
        opcionales_keys.append(col_key)

    return new_cols, new_filas, opcionales_keys


def get_user_context(user: User) -> dict:
    """
    Determina los permisos, pertenencia a grupos y sucursal asignada del usuario.
    """
    is_admin = user.is_superuser or user.groups.filter(name="Admin").exists()
    sucursal_id = None
    sucursal_nombre = ""

    try:
        personal = Personal.objects.select_related("idsucursal").filter(idusuario=user).first()
        if personal and personal.idsucursal:
            try:
                _raw_suc_id = int(personal.idsucursal.idsucursal)
                with connection.cursor() as _cv:
                    _cv.execute("SELECT COUNT(*) FROM sucursal WHERE idsucursal = %s", [_raw_suc_id])
                    if _cv.fetchone()[0] > 0:
                        sucursal_id = _raw_suc_id
                        sucursal_nombre = personal.idsucursal.nombre or f"Sucursal {sucursal_id}"
                    else:
                        logger.warning(
                            "get_user_context: sucursal_id=%s no existe en tabla sucursal (usuario=%s)",
                            _raw_suc_id, user.username,
                        )
            except (ValueError, TypeError) as _e_id:
                logger.warning(
                    "get_user_context: sucursal_id inválido para usuario %s: %s", user.username, _e_id,
                )
    except Exception as e:
        logger.error("Error al obtener datos de personal para usuario %s: %s", user.username, e)

    is_asistente_authorized = (
        is_admin or
        user.groups.filter(name="Asistente").exists() or
        user.is_staff
    )

    return {
        "user_id": user.id,
        "username": user.username,
        "is_admin": is_admin,
        "sucursal_id": sucursal_id,
        "sucursal_nombre": sucursal_nombre,
        "is_authorized": is_asistente_authorized,
    }



# ── Python-first: periodos simples resueltos sin Gemini ──────────────────────
_RE_PERIODO_SIMPLE = _re.compile(
    r"^(?:c[oó]mo\s+(?:nos\s+)?fue|ventas?\s+(?:de|del)|cu[aá]nto\s+(?:vendimos|se\s+vendi[oó]))"
    r"\s+(?:la\s+)?(.*)$",
    _re.IGNORECASE,
)
# «cuantas venta hicimos esta semana», «cuantos comprobantes tuvimo este mes».
_RE_CONTEO_VENTAS = _re.compile(
    r"^(?:ahora\s+)?(?:dime\s+|pasame\s+|muestreme\s+)?"
    r"(?:cu[aá]ntas?\s+(?:ventas?|comprobantes?|facturas?|boletas?)|"
    r"cu[aá]nto\s+(?:vendimos|se\s+vendi[oó]))\b",
    _re.IGNORECASE,
)
# «cuánto vendimos los últimos 7 días», «últimos 3 días», etc.
_RE_PERIODO_SIMPLE_ULTIMOS = _re.compile(
    r"\b[uú]ltimos?\s+\d+\s+d[ií]as?\b", _re.IGNORECASE,
)




# ── Python-first: resumen y alertas (sin Gemini, sin pedir periodo de stock) ──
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
                from .reportes_pdf import generar_pdf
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
            tema_pdf = _pdf_edit_iniciar_estado(tema_pdf, clase, datos)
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
            from .reportes_pdf import generar_pdf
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
                        tema_activo=_pdf_edit_iniciar_estado({}, clase, payload),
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
    tema_guardar = {k: v for k, v in ta.items() if not k.startswith("ra_")}
    tema_guardar["ra_tipo"] = clase
    claves_pdf = ("titulo", "pregunta", "sucursal", "periodo", "tarjetas",
                  "puntos", "conclusion", "grafico", "columnas", "filas",
                  "vencidas", "nota")
    for k in claves_pdf:
        if k in datos:
            tema_guardar["ra_" + k] = _json_global.dumps(datos[k], ensure_ascii=False,
                                                          default=str)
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


# ── Python-first: resumen anual y conteo directo de clientes ─────────────────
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
        return f"{v:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")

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


def _respuesta_clientes_tengo(context: dict, pregunta: str,
                              start_time: float) -> dict:
    """Conteo directo de clientes/empresas, sin pedir periodo ni ofrecer tabla."""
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
    _elapsed = round((time.time() - start_time) * 1000, 2)
    # Clientes nuevos se miden por primera compra (tabla factura): usar rango de ventas.
    from .temas.periodos import msg_periodo_sin_datos as _msg_psd_cn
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


def _es_solo_intencion_grafico(texto: str) -> bool:
    """Detecta 'quiero/generame un gráfico' sin tema ni periodo todavía.

    Tolera faltas: 'quierp', 'generamente', 'grafico' sin tilde, etc.
    """
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s]+|[¿?¡!.\s]+$", "", t)
    if not t:
        return False
    if not any(k in t for k in ("grafic", "barras", "lineas", "lineal")):
        return False
    # Si ya llegó un tema o un periodo, ya no es una intención suelta.
    if _detectar_tema_vago(texto) or _detectar_periodo_simple(texto):
        return False
    if any(k in t for k in ("reporte", "informe", "documento", "cuadro", "resena", "resumen")):
        return False
    if any(k in t for k in ("tabla", "listado", "detalle", "registro")):
        return False
    # Solo abre el menú un pedido NUEVO: «hazme un gráfico», «otro gráfico».
    # «agrégale un gráfico» / «lo quiero en gráfico» actúan sobre el resultado
    # actual y se resuelven antes, en _responder_pendiente_resultado().
    return _es_pedido_nuevo_grafico(texto) or t in ("grafic", "graficos", "grafico")


def _respuesta_opciones_vago(grupo: str, periodo: str = ""):
    """Pregunta + estructura `opciones` para la lista numerada del frontend."""
    _titulos = {
        "ventas": "¿Qué quieres saber de las ventas?",
        "compras": "¿Qué quieres saber de las compras?",
        "productos": "¿Qué quieres saber de los productos?",
        "clientes": "¿Qué quieres saber de los clientes?",
        "proveedores": "¿Qué quieres saber de los proveedores?",
        "vendedores": "¿Qué quieres saber de los vendedores?",
        "cobranzas": "¿Qué quieres saber de las cobranzas?",
        "notas_credito": "¿Qué quieres saber de las notas de crédito?",
    }
    _titulo = _titulos.get(grupo, "¿Qué quieres consultar?")
    if periodo:
        _titulo = _titulo[:-1] + f" de {periodo}?"
    _ops = _VAGO_OPCIONES[grupo]
    _items = [[label, desc] for _, label, desc in _ops]
    _sin_periodo = _VAGO_SIN_PERIODO.get(grupo, ())
    if periodo or grupo in ("productos", "clientes", "proveedores") or all(
            op in _sin_periodo for op, _, _ in _ops):
        _preg = "¿Qué opción te interesa?"
    else:
        _preg = "¿De qué fecha a qué fecha?"
    tabla = _tabla_desde_opciones(_items, _preg)
    opciones = _opciones_struct(_items, pregunta_final=_preg)
    return _titulo, tabla, opciones




def _respuesta_opciones_grafico(mensaje: str | None = None):
    """Pregunta + estructura `opciones` con los temas del gráfico.

    Una sola instrucción: va en `intro` y no se repite en `pregunta_final`.
    """
    texto = mensaje or "¿De qué tema quieres el gráfico?"
    items = [label for _, label in _GRAFICO_TEMAS]
    tabla = _tabla_desde_opciones(items)
    opciones = _opciones_struct(items)
    return texto, tabla, opciones


def _respuesta_subopciones_grafico(tema: str):
    """Lista numerada de qué quiere ver del tema elegido."""
    items = [label for _, label in _GRAFICO_SUBOPCIONES.get(tema, ())]
    tabla = _tabla_desde_opciones(items)
    opciones = _opciones_struct(items)
    titulo = _GRAFICO_SUB_TITULOS.get(tema, f"¿Qué quieres ver de {tema}?")
    return titulo, tabla, opciones


def _respuesta_periodo_grafico(tema: str):
    """Lista numerada de periodo, con el texto del tema elegido."""
    items = [etiqueta for etiqueta, _ in _PERIODO_OPCIONES]
    tabla = _tabla_desde_opciones(items)
    opciones = _opciones_struct(items)
    titulo = _GRAFICO_PERIODO_TITULOS.get(tema, _PREGUNTA_PERIODO)
    return titulo, tabla, opciones




def _pregunta_periodo_vago(grupo: str, opcion: str):
    """Menú de periodo que siempre nombra el tema elegido."""
    return _respuesta_periodo_grafico(grupo)




# ── Memoria del último resultado ofrecido ────────────────────────────────────
# El usuario puede responder «sí», «en tabla», «en gráfico» o «en barras» sobre
# LOS DATOS del mensaje anterior. Esos datos se guardan en pregunta_pendiente
# para que nunca se vuelvan a ejecutar consultas stale de una conversación vieja.
_PENDIENTE_RESULTADO_HANDLER = "resultado_ofrecido"
# El usuario pidió "un gráfico" antes de decir de qué tema/periodo.
_PENDIENTE_INTENCION_GRAFICO_HANDLER = "intencion_grafico"
# Preguntamos el periodo para contar clientes nuevos.
_PENDIENTE_CLIENTES_NUEVOS_HANDLER = "clientes_nuevos"
_AFIRMATIVAS_RESULTADO = frozenset({
    "sí", "si", "sip", "dale", "ok", "okay", "claro", "va", "vale",
    "por favor", "porfavor", "sí dale", "si dale", "dale ok",
})
_VER_RESULTADO_TABLA_RE = _re.compile(
    r"^\s*(?:en|sen|pon|muestra?me?|dame|quiero\s+ver|ver)\s+"
    r"(?:la\s+)?(?:tabla|listado|detalle|registro|filas?|datos?)\b.*$",
    _re.IGNORECASE,
)
_VER_RESULTADO_GRAFICO_RE = _re.compile(
    r"^\s*(?:en|sen|pon|muestra?me?|dame|quiero\s+ver|ver|agrega|agregar|a[ñn]ade)\s+"
    r"(?:la\s+)?(?:grafic[oa]|gr[aá]fic[oa]|barras?|lineas?|l[ií]neas?|lineal|puntos)\b.*$",
    _re.IGNORECASE,
)
_VER_RESULTADO_COMP_RE = _re.compile(
    r"^\s*(?:en\s+)?(?:comparad[oa]|comparar|compara|comparaci[oó]n|comparacion)\b.*$",
    _re.IGNORECASE,
)
# "el gráfico y la tabla", "gráfico con tabla", "las dos cosas",
# "primero el gráfico y luego la tabla"… Se resuelve sobre el resultado que ya
# está en pantalla; nunca abre un reporte ni una plantilla.
_MOSTRAR_AMBOS_RE = _re.compile(
    r"\b(?:las\s+dos\s+cosas|los\s+dos(?:\s+(?:juntos?|juntas?))?|"
    r"ambos(?:\s+(?:juntos?|juntas?))?|todo\s+junto|juntos?|juntas?)\b",
    _re.IGNORECASE)
_GRAFICO_PALABRA_RE = _re.compile(r"\bgrafic[oa]s?\b|\bgr[aá]fic[oa]s?\b", _re.IGNORECASE)
_TABLA_PALABRA_RE = _re.compile(r"\btabla(?:s)?\b|\btabal\b", _re.IGNORECASE)
_ORDEN_AMBOS_RE = _re.compile(
    r"\b(?:primero|primeor|primer|antes|luego|despues|despu[eé]s)\b", _re.IGNORECASE)


def _detectar_mostrar_ambos(texto: str, tema_activo: dict | None = None) -> "dict | None":
    """Devuelve {'orden': 'grafico_tabla'|'tabla_grafico'} si pide gráfico + tabla.

    Solo se aplica a un resultado ya mostrado. Si pide «la tabla» cuando hay un
    gráfico en pantalla, también devuelve ambos (el gráfico se conserva).
    """
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if not t:
        return None
    t = _re.sub(r"\b(?:primeor|primeroo|primerito)\b", "primero", t)
    t = _re.sub(r"\b(?:tabal|tabl|tablaa)\b", "tabla", t)
    t = _re.sub(r"\b(?:lel|veo|vel)\b", "ver", t)
    # El usuario escribe «glafico» (con l) y se lo entiende como «gráfico».
    t = _re.sub(r"\bglafic\w*\b", "grafico", t)
    tiene_grafico = bool(_GRAFICO_PALABRA_RE.search(t))
    tiene_tabla = bool(_TABLA_PALABRA_RE.search(t))
    if "grafico" in t and "barras" in t and not tiene_tabla:
        tiene_grafico = True

    if (_MOSTRAR_AMBOS_RE.search(t)
            or (tiene_grafico and tiene_tabla and (
                " y " in t or " con " in t or " mas " in t or "ambos" in t))):
        orden = "grafico_tabla"
        if _ORDEN_AMBOS_RE.search(t):
            _pg = _GRAFICO_PALABRA_RE.search(t)
            _pt = _TABLA_PALABRA_RE.search(t)
            if _pg and _pt:
                orden = ("grafico_tabla" if _pg.start() < _pt.start()
                         else "tabla_grafico")
        return {"orden": orden}

    # «muéstrame la tabla» sobre un gráfico ya visible → gráfico + tabla.
    if tiene_tabla and not tiene_grafico and (tema_activo or {}).get("grafico_activo"):
        if (_VER_RESULTADO_TABLA_RE.match(texto or "")
                or _SEGUIMIENTO_TABLA_RE.match(t)
                or t.startswith(("muestrame", "ver ", "quiero ver", "dame", "pon"))):
            return {"orden": "grafico_tabla"}
    return None
# Seguimientos sobre el último resultado: «me puedes mostrar en tabla»,
# «esos/eso/esos 5», «los nuevos», «sus datos», etc. Nunca cambian el periodo.
_SEGUIMIENTO_TABLA_RE = _re.compile(
    r"^\s*(?:me\s+)?(?:puedes?\s+)?(?:"
    r"(?:mu[eé]strame|muestrame)(?:lo|la|los|las)?"
    r"|mostrar|pasar|p[áa]same|pasame|dame|dar|pon|ver|quiero\s+ver)"
    r"\b.*\b(?:tabla|listado|detalle|registro|filas?|datos?)\b.*$",
    _re.IGNORECASE,
)
_SEGUIMIENTO_ESOS_RE = _re.compile(
    r"^\s*(?:esos?|eso|estos?|esta|los\s+nuevos?|las\s+nuevas?|"
    r"los\s+de\s+esos?|las\s+de\s+esas?)\b.*$",
    _re.IGNORECASE,
)
_SEGUIMIENTO_DATOS_RE = _re.compile(
    r"\b(?:datos?|informaci[oó]n|ficha|contacto|direcci[oó]n|tel[eé]fono)\b",
    _re.IGNORECASE,
)


def _armar_pendiente_resultado(respuesta: dict, ofrecido, sujeto: str = "",
                               categoria: str = "") -> dict | None:
    """Construye el pendiente con los datos ya calculados (nunca re-ejecuta SQL)."""
    if not isinstance(respuesta, dict):
        return None
    columnas_vis = [str(c) for c in (respuesta.get("columnas") or [])]
    filas_crudas_vis = respuesta.get("filas") or []
    columnas = [str(c) for c in (respuesta.get("columnas_completas")
                                 or columnas_vis)]
    filas_crudas = respuesta.get("filas_completas") or filas_crudas_vis
    filas = []
    for fila in filas_crudas:
        if isinstance(fila, (list, tuple)):
            filas.append([serialize_cell_value(v) for v in fila])
    filas_vis = []
    for fila in filas_crudas_vis:
        if isinstance(fila, (list, tuple)):
            filas_vis.append([serialize_cell_value(v) for v in fila])
    if not columnas or not filas:
        return None
    ofrecido_lista = [str(x) for x in (ofrecido or ["tabla"])]
    pendiente = {
        "handler": _PENDIENTE_RESULTADO_HANDLER,
        "ofrecido": ofrecido_lista,
        "sujeto": str(sujeto or "los datos"),
        "columnas": columnas,
        "filas": filas,
        "columnas_visibles": columnas_vis or columnas,
        "filas_visibles": filas_vis or filas,
        "total_filas": int(respuesta.get("total_filas") or len(filas)),
        "totales": {str(k): serialize_cell_value(v)
                    for k, v in (respuesta.get("totales") or {}).items()},
        "respuesta": str(respuesta.get("respuesta") or "")[:300],
        "categoria": str(categoria or respuesta.get("categoria") or ""),
        "log_id": respuesta.get("log_id") or None,
        "mostrar": respuesta.get("mostrar") or "texto",
        "sql": respuesta.get("sql") or "",
        "periodo": respuesta.get("periodo") or "",
        "periodo_etiqueta": respuesta.get("periodo_etiqueta") or "",
        "fecha_inicio": respuesta.get("fecha_inicio") or "",
        "fecha_fin": respuesta.get("fecha_fin") or "",
        "filtros": respuesta.get("filtros") or {},
        "idclientes": [serialize_cell_value(v)
                       for v in (respuesta.get("idclientes") or [])],
    }
    respuesta["pendiente_resultado"] = pendiente
    return pendiente


def _guardar_pendiente_resultado(context: dict, respuesta: dict, ofrecido,
                                 sujeto: str = "", categoria: str = "",
                                 nuevo_turno: dict | None = None,
                                 tema_activo: dict | None = None) -> dict | None:
    """Guarda el pendiente del resultado y deja constancia en la respuesta."""
    pendiente = _armar_pendiente_resultado(
        respuesta, ofrecido, sujeto=sujeto, categoria=categoria,
    )
    upsert_contexto(
        context["user_id"],
        nuevo_turno=nuevo_turno,
        tema_activo=tema_activo or {},
        pregunta_pendiente=(_json_global.dumps(pendiente, ensure_ascii=False)
                            if pendiente else None),
    )
    return pendiente




def _responder_pendiente_resultado(pendiente: dict, pregunta: str,
                                   context: dict, start_time: float,
                                   tema_activo: dict | None = None) -> dict | None:
    """Atiende afirmativas y seguimientos sobre el ÚLTIMO resultado.

    «en tabla», «esos», «sus datos» y similares reutilizan las mismas filas sin
    volver a preguntar el periodo. Solo un periodo explícito («en octubre»)
    ejecuta una consulta nueva sobre los mismos clientes.
    """
    if (not isinstance(pendiente, dict)
            or pendiente.get("handler") != _PENDIENTE_RESULTADO_HANDLER):
        return None
    columnas_full = pendiente.get("columnas") or []
    filas_full = pendiente.get("filas") or []
    if not columnas_full or not filas_full:
        return None
    columnas_vis = pendiente.get("columnas_visibles") or columnas_full
    filas_vis = pendiente.get("filas_visibles") or filas_full
    t = _qt(pregunta or "").lower().strip().rstrip(".!?")
    t = _re.sub(r"\bdaots\b", "datos", t)
    if not t:
        return None

    # Un periodo suelto («este año», «del mes pasado») sobre el último ranking
    # de clientes cambia el periodo de ESE tema; no abre ventas ni el asistente
    # de columnas. Conserva el mismo tipo de ranking (monto o compras).
    if str(pendiente.get("categoria") or "") == "clientes":
        _per_cl = _periodo_en_respuesta_vago(t)
        _rango_cl = _rango_desde_etiqueta(_per_cl) if _per_cl else None
        if (not _rango_cl and _es_anio(t)
                and not any(p in t for p in ("anterior", "pasado", "compar"))):
            _anio_cl = _anio_solicitado(t)
            if _anio_cl:
                _fin_cl = date.today() if _anio_cl == date.today().year \
                    else date(_anio_cl, 12, 31)
                _rango_cl = (date(_anio_cl, 1, 1), _fin_cl, f"año {_anio_cl}")
        _palabras_cl = t.split()
        _excluidas_cl = (
            "tabla", "grafic", "barras", "linea", "compar", "esos", "estos",
            "cuanto", "cliente", "venta", "factura", "boleta", "producto",
            "reporte", "pdf", "excel", "detalle", "muestra", "muesta",
        )
        _solo_periodo_cl = (
            bool(_rango_cl)
            and len(_palabras_cl) <= 6
            and not any(p in t for p in _excluidas_cl)
        )
        if _solo_periodo_cl:
            _filtros_cl = pendiente.get("filtros") or {}
            _resp_cl = _respuesta_top_clientes_vago(
                context,
                max(int(pendiente.get("total_filas") or 10), len(filas_full)),
                start_time,
                _rango_cl[2],
                por_cantidad=str(_filtros_cl.get("orden") or "") == "comprobantes",
                limite=int(pendiente.get("total_filas") or 10),
            )
            if _resp_cl.get("success"):
                _pend_cl = (_resp_cl.get("pendiente_resultado")
                            or _armar_pendiente_resultado(
                                _resp_cl, ["tabla", "grafico", "comparacion"],
                                sujeto="los clientes que más compraron",
                                categoria="clientes"))
                _ta_cl = {k: v for k, v in (tema_activo or {}).items()
                          if k not in ("reporte_conv", "pdf_tipo", "pdf_datos")}
                _ta_cl.update({
                    "categoria": "clientes", "sql": _resp_cl.get("sql") or "",
                    "periodo": _resp_cl.get("periodo") or "",
                    "periodo_etiqueta": _resp_cl.get("periodo_etiqueta") or "",
                    "fecha_inicio": _resp_cl.get("fecha_inicio") or "",
                    "fecha_fin": _resp_cl.get("fecha_fin") or "",
                    "idclientes": _resp_cl.get("idclientes") or [],
                })
                upsert_contexto(
                    context["user_id"],
                    nuevo_turno={"pregunta": pregunta[:300],
                                 "resumen": _resp_cl.get("respuesta", "")[:300],
                                 "ts": datetime.now().isoformat()},
                    tema_activo=_ta_cl,
                    pregunta_pendiente=(_json_global.dumps(_pend_cl, ensure_ascii=False)
                                        if _pend_cl else None),
                )
                return _resp_cl

    # «muéstrame en reporte sus datos» sobre clientes: vista previa SOLO lectura
    # de LOS MISMOS clientes y periodo, sin volver a preguntar nada.
    if (str(pendiente.get("categoria") or "") in ("clientes", "clientes_nuevos")
            and _SEGUIMIENTO_DATOS_RE.search(t)
            and any(k in t for k in ("reporte", "report", "informe", "documento"))):
        return _reporte_desde_pendiente_clientes(
            pendiente, pregunta, context, start_time, tema_activo)

    # Gráfico + tabla sobre el resultado que ya está en pantalla. No ejecuta
    # SQL nueva y, sobre todo, no abre la tarjeta de reporte.
    _ambos = _detectar_mostrar_ambos(pregunta, tema_activo)
    if _ambos and any(k in t for k in ("cuanto", "compraron", "monto", "gastaron")):
        _ambos = None  # «esos cuánto compraron…» pide datos nuevos, no solo ver

    # "esos cuánto compraron en octubre" SÍ cambia el periodo, pero conserva
    # a los clientes del último resultado.
    _pide_cuanto = any(k in t for k in (
        "cuanto", "compraron", "compro", "monto", "total", "gastaron",
    ))
    _per_nuevo = _periodo_en_respuesta_vago(pregunta) if _pide_cuanto else None
    if _per_nuevo:
        _rango_per = _rango_desde_etiqueta(_per_nuevo)
        _ids = []
        for _v in (pendiente.get("idclientes") or []):
            try:
                _ids.append(int(_v))
            except (TypeError, ValueError):
                continue
        if not _ids:
            _idx_id = [str(c).lower() for c in columnas_full].index("idcliente") \
                if "idcliente" in [str(c).lower() for c in columnas_full] else -1
            if _idx_id >= 0:
                for _f in filas_full:
                    try:
                        _ids.append(int(_f[_idx_id]))
                    except (TypeError, ValueError, IndexError):
                        continue
        if _rango_per and _ids:
            _ini_per, _fin_per, _etq_per = _rango_per
            from .temas.periodos import msg_periodo_sin_datos as _msg_psd_per
            _sin_per = _msg_psd_per(context, "ventas", _ini_per, _fin_per)
            if _sin_per:
                return {
                    "success": True, "tipo_respuesta": "conversacion",
                    "respuesta": _sin_per, "mostrar": "texto",
                    "mostrar_tabla": False, "puede_generar_reporte": False,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "pregunta": "", "tarjetas": [], "tiene_grafico": False,
                }
            _ids_csv = ",".join(str(int(v)) for v in dict.fromkeys(_ids))
            _join_suc = (
                " AND f.idsucursal = " + str(int(context["sucursal_id"]))
                if not context.get("is_admin") and context.get("sucursal_id") else ""
            )
            # LEFT JOIN para incluir a los clientes del resultado anterior que
            # no compraron en el nuevo periodo (total 0, sin inventar datos).
            _sql_per = "\n".join([
                "SELECT COALESCE(c.nombre,'') AS nombre,",
                "  COALESCE(c.apellidos,'') AS apellidos,",
                "  COUNT(f.idfactura) AS comprobantes,",
                "  ROUND(COALESCE(SUM(f.total),0),2) AS total_comprado,",
                "  c.idcliente AS idcliente",
                "FROM clientes c",
                "LEFT JOIN factura f ON f.idcliente = c.idcliente",
                "  AND f.estado != 'ANU' AND f.documen IN ('FAC','BOL')",
                f"  AND f.fecha BETWEEN '{_ini_per.isoformat()}' "
                f"AND '{_fin_per.isoformat()}'" + _join_suc,
                f"WHERE c.idcliente IN ({_ids_csv})",
                ("  AND (f.idsucursal = " + str(int(context["sucursal_id"]))
                 + " OR f.idfactura IS NULL)"
                 if not context.get("is_admin") and context.get("sucursal_id") else ""),
                "GROUP BY c.idcliente, c.nombre, c.apellidos",
                "ORDER BY total_comprado DESC, c.idcliente LIMIT 500",
            ])
            try:
                _cols_per, _filas_per = _revalidar_y_ejecutar(
                    _sql_per, context, 500, pregunta)
            except Exception as _e_per:
                logger.warning("seguimiento con otro periodo falló: %s", _e_per)
                return None
            _total_per = sum(float(f[3] or 0) for f in _filas_per)
            _compr_per = sum(int(f[2] or 0) for f in _filas_per)
            _rango_txt = (f"del {_ini_per.day:02d}/{_ini_per.month:02d} "
                          f"al {_fin_per.day:02d}/{_fin_per.month:02d} ({_etq_per})")
            if _filas_per:
                _txt_per = (
                    f"De esos {len(_ids)} clientes, {_rango_txt} compraron "
                    f"S/ {_total_per:,.2f} en {_compr_per} comprobantes. "
                    "¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?"
                )
            else:
                _txt_per = (
                    f"En {_rango_txt} esos clientes no tienen compras registradas "
                    "en tu sucursal. ¿Quieres probar con otro periodo?"
                )
            _resp_per = {
                "success": True, "tipo_respuesta": "consulta",
                "respuesta": _txt_per, "mostrar": "texto",
                "mostrar_tabla": False, "ofrecer_reporte": False,
                "sugerencia": None, "puede_generar_reporte": False,
                "plantilla_disponible": None,
                "columnas": _cols_per[:4],
                "filas": [list(f[:4]) for f in _filas_per],
                "columnas_completas": _cols_per,
                "filas_completas": [list(f) for f in _filas_per],
                "total_filas": len(_filas_per), "totales": {},
                "tiene_grafico": False, "grafico_tipo": "ninguno",
                "grafico_solicitado": False, "opciones": None,
                "log_id": None,
                "tiempo_ms": round((time.time() - start_time) * 1000, 2),
                "sucursal": context.get("sucursal_nombre") or "",
                "max_rows_alcanzado": False, "columnas_opcionales": [],
                "preguntas_relacionadas": [],
                "sql": _sql_per, "categoria": "clientes",
                "periodo": _etq_per, "periodo_etiqueta": _etq_per,
                "fecha_inicio": _ini_per.isoformat(),
                "fecha_fin": _fin_per.isoformat(),
                "filtros": pendiente.get("filtros") or {},
                "idclientes": _ids,
            }
            _pend_per = _armar_pendiente_resultado(
                _resp_per, ["tabla", "grafico", "comparacion"],
                sujeto="los clientes seleccionados", categoria="clientes")
            _ta_per = {k: v for k, v in (tema_activo or {}).items()
                       if k != "reporte_conv"}
            _ta_per.update({
                "categoria": "clientes", "sql": _sql_per,
                "periodo": _etq_per, "periodo_etiqueta": _etq_per,
                "fecha_inicio": _ini_per.isoformat(),
                "fecha_fin": _fin_per.isoformat(),
            })
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300],
                             "resumen": _txt_per[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_per,
                pregunta_pendiente=(_json_global.dumps(_pend_per, ensure_ascii=False)
                                    if _pend_per else None),
            )
            return _resp_per

    es_datos = bool(
        _SEGUIMIENTO_DATOS_RE.search(t)
        and (
            any(k in t for k in (
                "esos", "eso", "sus", "su ", "nuevos", "clientes", "datos",
                "informacion", "empresa", "detallada", "completos",
            ))
            or t.startswith(("me pasas", "me puede pasar", "puedes pasar",
                             "pasame", "pasa ", "dame", "muestrame", "muéstrame"))
        )
    )
    objetivo = None
    grafico_tipo = "ninguno"
    _g_etiqueta = None
    _g_valor = None
    _grafico_listo = False
    _orden_ambos = (_ambos or {}).get("orden") or "grafico_tabla"
    _cols_serie = None
    _filas_serie = None
    if _ambos:
        objetivo = "ambos"
    elif t in _AFIRMATIVAS_RESULTADO:
        ofrecido = pendiente.get("ofrecido") or ["tabla"]
        objetivo = str(ofrecido[0]) if ofrecido else "tabla"
    elif es_datos and str(pendiente.get("categoria") or "") in (
            "clientes", "clientes_nuevos"):
        objetivo = "datos"
    elif es_datos and str(pendiente.get("categoria") or "") in (
            "inventario", "productos"):
        # «detallado los datos de los productos»: tabla completa del inventario,
        # nunca la plantilla de datos de clientes.
        objetivo = "tabla"
    elif (_VER_RESULTADO_TABLA_RE.match(t)
          or _MOSTRAR_ESOS_RE.match(pregunta or "")
          or _SEGUIMIENTO_TABLA_RE.match(t)
          or _SEGUIMIENTO_ESOS_RE.match(t)):
        objetivo = "tabla"
    elif _tipo_cambio_grafico(pregunta):
        objetivo = "grafico"
        # Si son nombres, _preparar_serie_grafico lo convierte en barras_h.
        grafico_tipo = ("lineas" if _tipo_cambio_grafico(pregunta) == "lineas"
                        else "barras_h")
    elif _VER_RESULTADO_GRAFICO_RE.match(t) or _pide_agregar_grafico(pregunta):
        objetivo = "grafico"
        _tipo_texto = _detectar_tipo_grafico(pregunta)
        if _tipo_texto == "lineas":
            grafico_tipo = "lineas"
        elif _tipo_texto == "barras" or any(
                k in str(c).lower() for c in columnas_vis
                for k in ("cliente", "proveedor", "producto", "articulo")):
            grafico_tipo = "barras_h"
        else:
            grafico_tipo = "barras"
    elif _VER_RESULTADO_COMP_RE.match(t):
        objetivo = "comparacion"

    # «sus datos» sobre un resultado de marcas es la tabla completa, no un
    # reporte: se resuelve aquí con las filas que ya estaban en el pendiente.
    if objetivo is None and str(pendiente.get("categoria") or "") in _CATEGORIAS_MARCA:
        if any(k in t for k in ("sus datos", "datos completos", "tabla completa",
                                "los datos", "ver todo", "ver todos")):
            objetivo = "tabla"

    if objetivo is None:
        return None

    sujeto = pendiente.get("sujeto") or "los datos"
    n = int(pendiente.get("total_filas") or len(filas_full))
    cols_out = list(columnas_vis)
    filas_out = [list(f) for f in filas_vis]
    if objetivo == "datos":
        if str(pendiente.get("categoria") or "") == "clientes":
            # Mismos clientes y mismo periodo, con la tabla detallada completa.
            _ids_det, _rucs_det = _ids_y_rucs_desde_pendiente(pendiente)
            if _re.search(r"\b(?:dos|2)\s+(?:empresas?|clientes?)\b", t):
                # «los datos de las dos empresas»: los dos primeros del ranking
                # que ya estaba en pantalla, no una consulta nueva.
                _ids_det, _rucs_det = _ids_det[:2], _rucs_det[:2]
            _ini_det, _fin_det, _etq_det = _periodo_del_pendiente(
                pendiente, tema_activo, pregunta)
            cols_out, filas_out, _sql_det = _tabla_detallada_clientes(
                context, _ids_det, _rucs_det, _ini_det, _fin_det)
            if not filas_out:
                return None
            texto = (_resumen_detallado_clientes(filas_out, _etq_det)
                     + "\n¿Los quieres en gráfico o comparados con el periodo anterior?")
        else:
            _full_low = [str(c).lower() for c in columnas_full]
            _buscadas = ("ruc_dni", "cliente", "direccion", "telefono",
                         "fecha_primera_compra", "monto_primera_compra")
            _idxs = [_full_low.index(c) if c in _full_low else -1 for c in _buscadas]
            cols_out = list(_buscadas)
            filas_out = [[fila[i] if 0 <= i < len(fila) else ""
                          for i in _idxs] for fila in filas_full]
            texto = (
                f"Estos son los datos de los {n} cliente"
                f"{'s' if n != 1 else ''} nuevos. "
                "¿Los quieres también en gráfico o comparados con el periodo anterior?"
            )
        mostrar = "tabla"
    elif objetivo == "ambos":
        _tipo_ambos = ("lineas" if _detectar_tipo_grafico(pregunta) == "lineas"
                       else "barras_h" if _detectar_tipo_grafico(pregunta) == "barras"
                       else "")
        _serie = _preparar_serie_grafico(
            columnas_vis, filas_vis, _tipo_ambos, pendiente.get("categoria"))
        if _serie is None:
            texto = ("Puedo mostrarte la tabla, pero estas filas no tienen "
                     "una serie numérica para dibujar el gráfico. "
                     "¿Quieres la tabla sola?")
            objetivo = "tabla"
            mostrar = "tabla"
        else:
            _cols_serie, _filas_serie, grafico_tipo, _g_etiqueta, _g_valor, _aviso = _serie
            _grafico_listo = True
            mostrar = "tabla_grafico"
            texto = (f"Aquí tienes el gráfico y la tabla de {sujeto}. {_aviso}"
                     "¿Los quieres comparados con el mes anterior?")
    elif objetivo == "grafico":
        _serie = _preparar_serie_grafico(
            columnas_vis, filas_vis, grafico_tipo, pendiente.get("categoria"))
        if _serie is None:
            texto = ("Esta lista no tiene montos ni cantidades para graficar. "
                     "Dime qué columna quieres comparar o pide el total por "
                     "cliente. ¿Lo dejamos en tabla?")
            mostrar = "texto"
            grafico_tipo = "ninguno"
        else:
            cols_out, filas_out, grafico_tipo, _g_etiqueta, _g_valor, _aviso = _serie
            _grafico_listo = True
            texto = (f"Aquí tienes el gráfico de {sujeto}. {_aviso}"
                     "¿Lo quieres en tabla o comparado con el mes anterior?")
            mostrar = "grafico"
    elif objetivo == "comparacion":
        texto = (f"Aquí tienes la comparación de {sujeto}. "
                 "¿Lo quieres en tabla o en gráfico?")
        mostrar = "tabla_grafico"
    else:
        texto = (f"Aquí tienes la tabla de {sujeto} "
                 f"({n} fila{'s' if n != 1 else ''}). "
                 "¿Lo quieres en gráfico o comparado con el mes anterior?")
        mostrar = "tabla"

    respuesta = {
        "success": True,
        "tipo_respuesta": "consulta",
        "respuesta": texto,
        "mostrar": mostrar,
        "mostrar_tabla": objetivo in ("tabla", "datos", "ambos", "comparacion"),
        "orden_mostrar": _orden_ambos if objetivo == "ambos" else None,
        "grafico_columnas": _cols_serie or [],
        "grafico_filas": _filas_serie or [],
        "ofrecer_reporte": False,
        "sugerencia": None,
        "puede_generar_reporte": False,
        "plantilla_disponible": None,
        "columnas": cols_out,
        "filas": filas_out,
        "total_filas": n,
        "totales": pendiente.get("totales") or {},
        "tiene_grafico": _grafico_listo,
        "grafico_tipo": grafico_tipo,
        "grafico_etiqueta": _g_etiqueta,
        "grafico_valor": _g_valor,
        "grafico_solicitado": objetivo in ("grafico", "comparacion", "ambos"),
        "opciones": None,
        "log_id": pendiente.get("log_id"),
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False,
        "columnas_opcionales": [],
        "preguntas_relacionadas": [],
    }
    if str(pendiente.get("categoria") or "") in _CATEGORIAS_MARCA:
        respuesta["titulo"] = pendiente.get("sujeto") or "Marcas de productos"
    # Conserva el pendiente original (con las columnas ocultas y el periodo).
    _pend_para_guardar = dict(respuesta)
    _pend_para_guardar["columnas"] = columnas_full
    _pend_para_guardar["filas"] = filas_full
    _pend_para_guardar["columnas_completas"] = columnas_full
    _pend_para_guardar["filas_completas"] = filas_full
    _pend_para_guardar["sql"] = pendiente.get("sql") or ""
    _pend_para_guardar["periodo"] = pendiente.get("periodo") or ""
    _pend_para_guardar["periodo_etiqueta"] = pendiente.get("periodo_etiqueta") or ""
    _pend_para_guardar["fecha_inicio"] = pendiente.get("fecha_inicio") or ""
    _pend_para_guardar["fecha_fin"] = pendiente.get("fecha_fin") or ""
    _pend_para_guardar["filtros"] = pendiente.get("filtros") or {}
    _pend_para_guardar["idclientes"] = pendiente.get("idclientes") or []
    if (objetivo == "datos"
            and str(pendiente.get("categoria") or "") == "clientes"):
        # Tras «los datos de las dos empresas», el siguiente seguimiento debe
        # seguir sobre esas dos filas, no volver al ranking completo.
        _pend_para_guardar["columnas"] = cols_out
        _pend_para_guardar["filas"] = filas_out
        _pend_para_guardar["columnas_completas"] = cols_out
        _pend_para_guardar["filas_completas"] = filas_out
        _pend_para_guardar["idclientes"] = []
    _pend_actualizado = _armar_pendiente_resultado(
        _pend_para_guardar, pendiente.get("ofrecido") or ["tabla"],
        sujeto=sujeto, categoria=pendiente.get("categoria") or "",
    )
    if _grafico_listo or (objetivo == "datos"
                          and str(pendiente.get("categoria") or "") == "clientes"):
        _ta_mostrar = {k: v for k, v in (tema_activo or {}).items()
                       if k != "reporte_conv"}
        _ta_mostrar.update({
            "grafico_activo": True,
            "grafico_tipo": grafico_tipo,
            "orden_mostrar": _orden_ambos if mostrar == "tabla_grafico" else None,
        })
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": texto[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_mostrar,
            pregunta_pendiente=(_json_global.dumps(_pend_actualizado, ensure_ascii=False)
                                if _pend_actualizado else None),
        )
    return respuesta


# ── Seguimiento «compáralo / los puedes comparar / pero por día» ──────────────
# Se resuelve en Python sobre el último resultado. Nunca abre la tarjeta de
# vista previa: devuelve la comparación directa en el chat.
_RE_COMPARAR_SEGUIMIENTO = _re.compile(
    r"\bcompar\w*\b|\bconpara\w*\b", _re.IGNORECASE)
_RE_POR_DIA_SEGUIMIENTO = _re.compile(
    r"\b(?:por\s+d[ií]as?|d[ií]a\s+a\s+d[ií]a|diario)\b", _re.IGNORECASE)
_RE_INICIO_SEGUIMIENTO = _re.compile(
    r"^\s*(?:pero|mas|ahora|entonces|sino|y|ademas)\b", _re.IGNORECASE)
# Continuaciones conversacionales: «y comparado con el mes pasado», «y vs octubre».
_RE_COMPARACION_CONTINUACION = _re.compile(
    r"^\s*(?:y\s+|ahora\s+)?(?:comparad[oa]\s+(?:con|vs|contra)\b|"
    r"compar[ae]\s+(?:con|vs|contra)\b|vs\b|versus\b|contra\b)",
    _re.IGNORECASE,
)
_RE_CONSULTA_VENTAS_MES = _re.compile(
    r"\b(?:vend\w*|ventas?)\b.*\bpor\s+mes\b|\bpor\s+mes\b.*\b(?:vend\w*|ventas?)\b",
    _re.IGNORECASE,
)
_RE_CONTEO_COMPROBANTES = _re.compile(
    r"\b(?:cuantas?|cu[Aa]ntos?)\b.*\b(?:facturas?|boletas?)\b|"
    r"\b(?:facturas?|boletas?)\b.*\bemitimos\b",
    _re.IGNORECASE,
)


def _label_mes_anio(fecha) -> str:
    from .temas.periodos import _MESES_NOMBRE
    try:
        return f"{_MESES_NOMBRE[fecha.month - 1].capitalize()} {fecha.year}"
    except Exception:
        return str(fecha)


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
        fin_cmp = min(fin_a, hoy)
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

    texto = (
        f"Aquí tienes la comparación de {_en_frase_chat(label_a)} con "
        f"{_en_frase_chat(label_b)}, "
        f"{'día por día' if granularidad in ('dia', 'mes') else 'por semana'}. "
        "¿Quieres la tabla de variación o preparar el reporte?"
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


def _es_pregunta_completa_vaga(texto: str, grupo: str = "") -> bool:
    """Distinguir una pregunta nueva de una respuesta corta al menú vago."""
    t = _qt(texto or "").lower().strip()
    if not t:
        return False
    if any(k in t for k in ("hazme un reporte", "quiero un reporte",
                            "genera un reporte", "crear un reporte")):
        return True
    if any(k in t for k in ("muéstrame", "muestrame", "dame", "quiero ver",
                            "detalle de", "listado de", "lista de", "cuanto",
                            "cómo", "como nos fue", "comparame")):
        return True
    if "credito" in t and any(k in t for k in (
            "pendiente", "por cobrar", "deuda", "deudas")):
        return True
    return False


# Un mensaje que empieza una tarea nueva debe descartar la pregunta pendiente.
# Las respuestas cortas (número, periodo, opción del menú, sí/no, «en tabla»)
# pertenecen a lo que el asistente acaba de preguntar y NO reinician nada.
_REINICIO_CONVERSACION_RE = _re.compile(
    r"\b(?:nueva|nuevo)\s+(?:consulta|pregunta|tarea)\b"
    r"|\b(?:empecemos|empezamos|comencemos)\s+(?:de\s+nuevo|otra\s+vez)\b"
    r"|\botra\s+cosa\b"
    r"|\b(?:olvida|ignora)\s+(?:eso|lo\s+anterior|lo\s+que\s+dije)\b",
    _re.IGNORECASE,
)
_ACCION_PEDIDO_NUEVO = (
    "quiero", "hazme", "hacer", "genera", "generar", "crea", "crear",
    "necesito", "dame", "muestrame", "muestra", "ver", "cuanto", "cual",
    "cuales", "quien", "quienes", "listado", "lista", "detalle", "compara",
    "comparar", "resumen", "total",
)
# «y esos cuánto compraron en octubre» sigue siendo un seguimiento, aunque
# traiga un periodo nuevo: conserva a los clientes del último resultado.
_SEGUIMIENTO_ESOS_CON_Y_RE = _re.compile(
    r"^\s*(?:y\s+|ahora\s+)?(?:esos?|estos?|los\s+nuevos?|las\s+nuevas?)\b.*$",
    _re.IGNORECASE,
)


def _es_respuesta_corta_pendiente(texto: str) -> bool:
    """Reconoce respuestas que encajan con una pregunta del asistente."""
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ").lstrip("¿¡ ")
    if not t:
        return True
    if t in _AFIRMATIVAS_RESULTADO or t in _AFIRMATIVAS_VISTAPREVIA:
        return True
    if t in ("no", "nop", "nope", "no gracias"):
        return True
    if _numero_opcion(texto, 7) is not None or _periodo_desde_opcion(texto):
        return True
    if any(p.match(texto) for p in (
            _VER_RESULTADO_TABLA_RE, _VER_RESULTADO_GRAFICO_RE,
            _VER_RESULTADO_COMP_RE, _SEGUIMIENTO_TABLA_RE,
            _SEGUIMIENTO_ESOS_RE, _SEGUIMIENTO_ESOS_CON_Y_RE,
            _SEGUIMIENTO_DATOS_RE)):
        return True
    if _pide_agregar_grafico(texto):
        return True
    if _detectar_tipo_grafico(texto):
        return True
    # «3», «de clientes», «los nuevos», «en barras», etc.
    if len(t.split()) <= 5 and _detectar_tema_vago(texto):
        return True
    _tema = any(p in t for palabras in _GRAFICO_PALABRAS.values()
                for p in palabras)
    # Un periodo suelto («este mes», «octubre») responde al menú; un periodo
    # acompañado de un tema («ventas de octubre») es una pregunta nueva.
    if _periodo_en_respuesta_vago(texto) and not _tema:
        return True
    return False


def _es_pedido_nuevo_para_pendiente(texto: str) -> bool:
    """True si el mensaje inicia una tarea nueva y debe limpiar lo pendiente.

    No confundir con una respuesta al menú: solo se cuenta como pedido nuevo
    una frase de inicio explícita, un pedido de gráfico/reporte sin tema previo
    o una pregunta completa con tema y acción («ventas de octubre»,
    «cuántos clientes tengo»).
    """
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s]+|[¿?¡!.\s]+$", "", t)
    if not t:
        return False
    if _REINICIO_CONVERSACION_RE.search(t):
        return True
    if _es_solo_intencion_grafico(texto):
        return True
    if any(k in t for k in ("gener", "haz", "hacer", "crea", "quiero",
                            "necesit", "dame")) and any(
            k in t for k in _REPORTE_KEYWORDS):
        return True
    if _es_respuesta_corta_pendiente(texto):
        return False
    if len(t.split()) < 3:
        return False
    if not any(p in t for palabras in _GRAFICO_PALABRAS.values()
               for p in palabras):
        return False
    return bool(_detectar_periodo_simple(texto)
                or any(k in t for k in _ACCION_PEDIDO_NUEVO))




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
            f"No hay clientes con compras en {_etq}{_hasta} en tu sucursal. "
            "¿Quieres probar con otro periodo?"
        )
    _encabezado = ("clientes que hicieron más compras" if por_cantidad
                   else "clientes que más compraron")
    _prefijo = (
        f"Desde el 01/07/2026 hasta hoy, los {_encabezado} son:"
        if _es_historial else f"Los {_encabezado} en {_etq}{_hasta} son:"
    )
    _pag = ("¿Lo quieres en tabla o comparado con el mes anterior?" if con_grafico
            else "¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?")
    _total_monto = sum(float(f[3] or 0) for f in _filas)
    _total_compras = sum(int(f[2] or 0) for f in _filas)
    _txt = (
        _prefijo
        + f"\n• **{len(_filas)} cliente{'s' if len(_filas) != 1 else ''}** con compras"
        + f"\n• **S/ {_total_monto:,.2f}** en total"
        + f"\n• **{_total_compras} compras** realizadas\n" + _pag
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
    _lista_ranking_tc = _construir_lista_ranking(
        _encabezado.capitalize(),
        ["Cliente", "Compras", "Total"] if por_cantidad else ["Cliente", "Total", "Compras"],
        [[(" ".join(str(x or "").strip() for x in (f[0], f[1])).strip() or "Cliente"),
          str(int(f[2] or 0)),
          f"S/ {float(f[3] or 0):,.2f}"] for f in _filas],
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



def _respuesta_ayuda(area: str | None = None, nombre: str = "") -> dict:
    """Ayuda general o ayuda de un área, siempre con ejemplos reales y sin datos."""
    _saludo = f"Hola, {nombre}. " if nombre else ""
    _nombres = {clave: etiqueta for clave, etiqueta, _ in _AYUDA_AREAS}
    if area:
        _etiqueta = _nombres.get(area) or str(area).replace("_", " ").capitalize()
        _etiqueta_baja = _etiqueta.lower()
        _detalle = _AYUDA_DETALLE.get(area)
        if _detalle:
            _secciones, _ejemplos = _detalle
        else:
            _secciones, _ejemplos = (), _AYUDA_PREGUNTAS.get(area, ())
        _resp = _resp_vaga(
            _saludo + f"Puedo ayudarte con {_etiqueta_baja}. Estas son las opciones:")
        _resp["titulo"] = f"¿En qué puedo ayudarte con {_etiqueta_baja}?"
        _resp["lista"] = [
            f"**{rotulo}** {detalle}." for rotulo, detalle in _secciones
        ]
        _resp["ejemplos"] = list(_ejemplos)
        _resp["conclusion"] = "**Ejemplos de lo que puedes preguntarme:**"
        _resp["pregunta"] = "¿Por cuál empezamos?"
        return _resp
    _items = [
        f"**{etiqueta}:** " + ", ".join(f"«{e}»" for e in ejemplos[:2])
        + ("…" if len(ejemplos) > 2 else ".")
        for _, etiqueta, ejemplos in _AYUDA_AREAS
    ]
    _resp = _resp_vaga(
        _saludo + "Puedo ayudarte con estas áreas. Elige una y te muestro ejemplos.")
    _resp["titulo"] = "¿En qué puedo ayudarte?"
    _resp["lista"] = _items
    _resp["ejemplos"] = []
    _resp["pregunta"] = "¿Por cuál empezamos?"
    return _resp


def _respuesta_capacidades(nombre: str = "") -> dict:
    """Compatibilidad: la ayuda general usa el mismo formato estándar."""
    return _respuesta_ayuda(None, nombre)


def _respuesta_lista_nombres(context: dict, categoria: str, pregunta: str,
                             start_time: float) -> dict:
    """Lista numerada de TODOS los nombres (máx. 50), sin tabla de datos."""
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
    log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=_sql, estado="OK", categoria="conversacion",
        filas_devueltas=len(_filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
    )
    return _resp






_CATEGORIAS_MARCA = (
    "marcas", "productos_marca", "stock_marca", "ventas_marca", "top_marca",
)


def _log_y_guardar_marcas(context: dict, pregunta: str, sql: str, filas: list,
                          resumen: str, start_time: float, categoria: str,
                          respuesta: dict, sujeto: str, tema_extra: dict | None = None,
                          pend_columnas=None, pend_filas=None):
    """Auditoría y memoria de una respuesta de marcas (sin datos confidenciales)."""
    _base_pend = dict(respuesta)
    if pend_columnas is not None:
        _base_pend["columnas"] = pend_columnas
        _base_pend["filas"] = pend_filas or []
    _pend = _armar_pendiente_resultado(
        _base_pend, ["tabla", "grafico"], sujeto=sujeto, categoria=categoria)
    _tema = {"categoria": categoria, "sujeto": sujeto, "es_marca": True}
    _tema.update(tema_extra or {})
    log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado=sql, estado="OK", categoria=categoria,
        filas_devueltas=len(filas),
        tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        resumen=str(resumen)[:300],
    )
    upsert_contexto(
        context["user_id"],
        nuevo_turno={"pregunta": pregunta[:300], "resumen": str(resumen)[:300],
                     "ts": datetime.now().isoformat()},
        tema_activo=_tema,
        pregunta_pendiente=(_json_global.dumps(_pend, ensure_ascii=False)
                            if _pend else None),
    )
    respuesta["pendiente_resultado"] = _pend
    return respuesta


def _respuesta_marcas(context: dict, pregunta: str, start_time: float,
                      max_rows: int) -> dict | None:
    """Handler Python de marcas: sin Gemini, con datos reales de articulos.marca."""
    _reales = _temas_marcas._marcas_reales()
    _int = _temas_marcas._intencion_marca(pregunta, _reales)
    if not _int:
        return None
    _accion = _int["accion"]
    _marca = _int["marca"]

    if _accion == "lista":
        if not _reales:
            _r = _resp_vaga(
                "No hay marcas registradas en la base de datos. ¿Quieres ver el catálogo de productos?")
            _r["titulo"] = "Marcas de productos"
            return _r
        _items = [
            f"{_temas_marcas._nombre_display(_m)} — {_n} producto"
            f"{'s' if _n != 1 else ''}" for _m, _n in _reales
        ]
        _txt = f"Tenemos **{len(_reales)} marcas**."
        _r = _resp_vaga(
            _txt,
            _tabla_desde_opciones(_items, intro=""),
            _opciones_struct(_items, intro="",
                             pregunta_final="¿Quieres ver los productos de alguna marca?"),
        )
        _r["titulo"] = "Marcas de productos"
        _r["pregunta"] = "¿Quieres ver los productos de alguna marca?"
        _sin = _temas_marcas._productos_sin_marca()
        if _sin:
            _r["conclusion"] = f"{_sin} productos sin marca registrada en la base."
        return _log_y_guardar_marcas(
            context, pregunta,
            "SELECT TRIM(marca), COUNT(*) FROM articulos GROUP BY TRIM(marca)",
            _reales, _txt, start_time, "marcas", _r, "Marcas de productos",
            pend_columnas=["Marca", "Cantidad"],
            pend_filas=[[_m, _n] for _m, _n in _reales])

    # «Marca más vendida» no necesita una marca previa: se calcula de los datos.
    # El resto necesita una marca concreta; nunca se deduce del nombre del producto.
    if not _marca and _accion != "top":
        _escrita = _temas_marcas._token_solicitado(pregunta)
        if not _escrita:
            return None
        _nombres = [_m for _m, _ in _reales]
        _disp = (", ".join(_nombres) if len(_nombres) <= 20
                 else ", ".join(_nombres[:20]) + f"… y {len(_nombres) - 20} más") \
            or "ninguna registrada"
        _txt = (f"No encontré la marca {_escrita}. "
                f"Las marcas disponibles son: {_disp}.")
        _r = _resp_vaga(_txt)
        _r["titulo"] = "Marcas de productos"
        _r["pregunta"] = "¿Quieres ver los productos de alguna marca?"
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="marcas",
            filas_devueltas=0,
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            resumen=_txt[:300],
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _txt[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"categoria": "marcas", "sujeto": "Marcas de productos",
                         "es_marca": True},
            pregunta_pendiente=None,
        )
        return _r

    _display = _temas_marcas._nombre_display(_marca)
    _suc_txt = context.get("sucursal_nombre") or "tu sucursal"

    if _accion == "productos":
        _sql = _temas_marcas._sql_productos(_marca, context)
        try:
            with connection.cursor() as _cur_m:
                _cur_m.execute(_sql, [_marca])
                _filas = [[str(r[0] or ""), serialize_cell_value(r[1]),
                           serialize_cell_value(r[2])] for r in _cur_m.fetchall()]
        except Exception as _e_m:
            logger.warning("productos por marca: %s", _e_m)
            return None
        if not _filas:
            return None
        def _fmt_producto(f):
            try:
                _precio = f"{float(f[2] or 0):,.2f}"
            except (TypeError, ValueError):
                _precio = str(f[2] or "")
            try:
                _st = f"{float(f[1] or 0):g}"
            except (TypeError, ValueError):
                _st = str(f[1] or "")
            return f"{f[0]} — Stock {_st} — S/ {_precio}"
        _items = [_fmt_producto(f) for f in _filas]
        _txt = f"Estos son los {len(_filas)} productos de {_display} en {_suc_txt}."
        _r = _resp_vaga(
            _txt,
            _tabla_desde_opciones(_items, intro=""),
            _opciones_struct(_items, intro="",
                             pregunta_final="¿Los quieres en tabla o ver cuánto se vendió este mes?"),
        )
        _r["titulo"] = f"Productos de {_display}"
        _r["pregunta"] = "¿Los quieres en tabla o ver cuánto se vendió este mes?"
        return _log_y_guardar_marcas(
            context, pregunta, _sql, _filas, _txt, start_time,
            "productos_marca", _r, f"Productos de {_display}",
            {"marca": _marca},
            pend_columnas=["Producto", "Stock", "Precio"], pend_filas=_filas)

    if _accion == "stock":
        _sql = _temas_marcas._sql_stock(_marca, context)
        try:
            with connection.cursor() as _cur_m:
                _cur_m.execute(_sql, [_marca])
                _filas = [[str(r[0] or ""), serialize_cell_value(r[1])]
                          for r in _cur_m.fetchall()]
        except Exception as _e_m:
            logger.warning("stock por marca: %s", _e_m)
            return None
        if not _filas:
            _txt = f"No hay stock registrado de {_display} en {_suc_txt}."
            _r = _resp_vaga(_txt)
            _r["titulo"] = f"Stock de {_display}"
            return _r
        _total_st = sum(float(f[1] or 0) for f in _filas)
        _txt = (f"{_display} tiene {len(_filas)} productos con stock en {_suc_txt}, "
                f"con {_total_st:,.0f} unidades en total. "
                "¿Lo quieres en gráfico o comparado con otra marca?")
        _r = _respuesta_seguimiento_D(
            context, pregunta, f"Stock de {_display}", _txt,
            ["Producto", "Stock"], _filas, "stock_marca", start_time, None)
        return _log_y_guardar_marcas(
            context, pregunta, _sql, _filas, _txt, start_time,
            "stock_marca", _r, f"Stock de {_display}", {"marca": _marca})

    _ini, _fin, _etq = _temas_marcas._periodo_de(pregunta)
    _rango = (f"del {_ini.day:02d}/{_ini.month:02d} al "
              f"{_fin.day:02d}/{_fin.month:02d} ({_etq})")
    _sql = _temas_marcas._sql_ventas(
        None if _accion == "top" else _marca, context, _ini, _fin,
        top=(_accion == "top"))
    _params = _temas_marcas._parametros_ventas(
        _marca, _ini, _fin, top=(_accion == "top"))
    try:
        with connection.cursor() as _cur_m:
            _cur_m.execute(_sql, _params)
            _filas = [[str(r[0] or ""), serialize_cell_value(r[1]),
                       serialize_cell_value(r[2])] for r in _cur_m.fetchall()]
    except Exception as _e_m:
        logger.warning("ventas por marca: %s", _e_m)
        return None
    if not _filas:
        _txt = f"No hay ventas registradas de {_display} {_rango} en {_suc_txt}."
        _r = _resp_vaga(_txt)
        _r["titulo"] = (f"Ventas de {_display}" if _accion == "ventas"
                        else "Marca más vendida")
        return _r
    # Respuesta inicial: texto + tarjetas (+ lista numerada si es ranking).
    # La tabla y el gráfico se dejan al pendiente, solo si el usuario los pide.
    if _accion == "top":
        _mejor = _filas[0]
        _txt = (f"La marca más vendida {_rango} es "
                f"{_temas_marcas._nombre_display(_mejor[0])}, con "
                f"**S/ {float(_mejor[1] or 0):,.2f}** vendidos "
                f"({float(_mejor[2] or 0):,.0f} unidades) en {_suc_txt}. "
                "¿Quieres ver sus productos o compararla con el mes anterior?")
        _titulo, _cols, _cat = ("Marca más vendida",
                                ["Marca", "Total vendido", "Unidades"], "top_marca")
        _filas_mostrar = _filas[:5]
        # «Productos» es un dato real de la marca ganadora, no el número de filas
        # del ranking (que son marcas, no productos).
        _n_productos = 0
        try:
            _sql_det = _temas_marcas._sql_ventas(
                _mejor[0], context, _ini, _fin, top=False)
            _params_det = _temas_marcas._parametros_ventas(
                _mejor[0], _ini, _fin, top=False)
            with connection.cursor() as _cur_det:
                _cur_det.execute(_sql_det, _params_det)
                _n_productos = len(_cur_det.fetchall())
        except Exception as _e_det:
            logger.warning("detalle de marca ganadora: %s", _e_det)
        _tarjetas = [
            {"etiqueta": "Total vendido",
             "valor": f"S/ {float(_mejor[1] or 0):,.2f}", "tono": "azul"},
            {"etiqueta": "Unidades",
             "valor": f"{float(_mejor[2] or 0):,.0f}", "tono": "verde"},
            {"etiqueta": "Productos",
             "valor": f"{_n_productos:,}", "tono": "naranja"},
        ]
        _lista_ranking = _construir_lista_ranking(
            f"Marcas más vendidas — {_etq}",
            ["Marca", "Total vendido", "Unidades"],
            [[_temas_marcas._nombre_display(f[0]),
              f"S/ {float(f[1] or 0):,.2f}", f"{float(f[2] or 0):,.0f}"]
             for f in _filas_mostrar],
        )
    else:
        _total_v = sum(float(f[2] or 0) for f in _filas)
        _unidades_v = sum(float(f[1] or 0) for f in _filas)
        _txt = (f"Vendimos **S/ {_total_v:,.2f}** de {_display} {_rango} "
                f"en {_suc_txt}, en {len(_filas)} productos. "
                "¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?")
        _titulo, _cols, _cat = (f"Ventas de {_display}",
                                ["Producto", "Cantidad", "Total"], "ventas_marca")
        _filas_mostrar = _filas
        _tarjetas = [
            {"etiqueta": "Total vendido",
             "valor": f"S/ {_total_v:,.2f}", "tono": "azul"},
            {"etiqueta": "Unidades",
             "valor": f"{_unidades_v:,.0f}", "tono": "verde"},
            {"etiqueta": "Productos",
             "valor": f"{len(_filas):,}", "tono": "naranja"},
        ]
        _lista_ranking = None
    _r = {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "categoria": _cat, "titulo": _titulo, "respuesta": _txt,
        "explicacion": _titulo, "mostrar": "texto", "mostrar_tabla": False,
        "ofrecer_reporte": False, "sugerencia": None,
        "puede_generar_reporte": False, "plantilla_disponible": None,
        "columnas": _cols, "filas": _filas_mostrar,
        "total_filas": len(_filas_mostrar), "totales": {},
        "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "opciones": None, "log_id": None,
        "tiempo_ms": round((time.time() - start_time) * 1000, 2),
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [], "tarjetas": _tarjetas,
        "lista_ranking": _lista_ranking,
    }
    return _log_y_guardar_marcas(
        context, pregunta, _sql, _filas_mostrar, _txt, start_time,
        _cat, _r, _titulo)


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


# ── Memoria de los últimos temas y seguimientos de comprobantes (sección D) ──
_RE_D_ONDE = _re.compile(
    r"(?:informacion|info|datos|detalle).{0,30}(?:de\s*)?onde\s+se\s+vend"
    r"|de\s*onde\s+se\s+vend", _re.IGNORECASE)
_RE_D_COMPROB = _re.compile(
    r"comprobantes?\s+(?:de\s+)?(?:esas?|estas?|los|esos)\s+ventas"
    r"|comprobantes?\s+de\s+(?:esas?|estas?)\b"
    r"|\b(?:los|las|esos|esas|estos|estas|mis|sus)\s+comprobantes?\b"
    r"|\b(?:pasame|muestrame|dame|ver|lista)\s+(?:los|esos|estos|mis)\s+comprobantes?\b",
    _re.IGNORECASE)
_RE_D_TIPO_DOC = _re.compile(
    r"(?:son|son\s+eso|eso\s+son|son\s+estos)\b.{0,40}\b(?:facturas?|boletas?)\b"
    r"|(?:facturas?|boletas?)\b.{0,30}\b(?:facturas?|boletas?)\b", _re.IGNORECASE)
_RE_D_CLIENTE_NUEVO = _re.compile(
    r"(?:informacion|info|datos|detalle).{0,30}\bcliente\s+nuevo"
    r"|\bcliente\s+nuevo\b.{0,30}(?:informacion|datos|detalle)", _re.IGNORECASE)


def _es_seguimiento_D(texto: str) -> bool:
    t = _qt(texto or "").lower()
    return bool(_RE_D_ONDE.search(t) or _RE_D_COMPROB.search(t)
                or _RE_D_TIPO_DOC.search(t) or _RE_D_CLIENTE_NUEVO.search(t))


def _tema_reciente(historial: list, categorias, palabras=()) -> dict | None:
    """Busca de más reciente a más antiguo entre los últimos 5 temas.

    Primero exige la categoría; si ningún tema la trae (los handlers Python
    antiguos no la guardaban), busca solo por las palabras de la pregunta o
    del asunto. Así «esos comprobantes» encuentra el resultado anterior.
    """
    temas = [t for t in reversed(list(historial or [])) if isinstance(t, dict)]
    for tema in temas:
        if categorias and tema.get("categoria") not in categorias:
            continue
        texto = f"{tema.get('pregunta') or ''} {tema.get('sujeto') or ''}".lower()
        if palabras and not any(p in texto for p in palabras):
            continue
        return tema
    if palabras:
        for tema in temas:
            texto = f"{tema.get('pregunta') or ''} {tema.get('sujeto') or ''}".lower()
            if any(p in texto for p in palabras):
                return tema
    return None


def _inferir_categoria_tema(pregunta: str, columnas=None) -> str:
    """Categoría aproximada para temas que no la trajeron en la respuesta."""
    t = _qt(pregunta or "").lower()
    cols = " ".join(str(c) for c in (columnas or [])).lower()
    texto = f"{t} {cols}"
    if any(k in texto for k in ("cliente", "ruc", "dni")):
        return "clientes_nuevos" if "nuevo" in t else "clientes"
    if any(k in texto for k in ("producto", "articulo", "stock", "inventario")):
        return "productos"
    if any(k in texto for k in ("comprobante", "factura", "boleta", "venta")):
        return "ventas"
    if any(k in texto for k in ("compra", "proveedor", "pedido")):
        return "compras"
    if any(k in texto for k in ("cobranza", "credito", "pago")):
        return "cobranzas"
    return ""


def _respuesta_seguimiento_D(context: dict, pregunta: str, titulo: str, texto: str,
                             columnas: list, filas: list, categoria: str,
                             start_time: float, tema_actual: dict | None,
                             columnas_completas=None, filas_completas=None,
                             tarjetas=None) -> dict:
    """Respuesta de seguimiento: siempre válida, con tabla, pendiente y pregunta."""
    total = sum(float(f[-1] or 0) for f in filas
                if f and isinstance(f[-1], (int, float, Decimal))) if filas else 0
    _elapsed = round((time.time() - start_time) * 1000, 2)
    _log = log_query(
        user_id=context["user_id"], username=context["username"],
        sucursal_id=context["sucursal_id"], pregunta=pregunta,
        sql_generado="", estado="OK", filas_devueltas=len(filas),
        tiempo_ejecucion_ms=_elapsed, categoria=categoria, resumen=texto,
    )
    base = {
        "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
        "categoria": categoria,
        "titulo": titulo, "respuesta": texto, "explicacion": titulo,
        "mostrar": "tabla" if filas else "texto", "mostrar_tabla": bool(filas),
        "ofrecer_reporte": False, "sugerencia": None,
        "puede_generar_reporte": bool(filas), "plantilla_disponible": None,
        "columnas": columnas, "filas": filas, "total_filas": len(filas),
        "totales": {"total": round(total, 2)} if total else {},
        "tiene_grafico": False, "grafico_tipo": "ninguno",
        "grafico_solicitado": False, "opciones": None,
        "log_id": _log, "tiempo_ms": _elapsed,
        "sucursal": context.get("sucursal_nombre") or "",
        "max_rows_alcanzado": False, "columnas_opcionales": [],
        "preguntas_relacionadas": [],
        "tarjetas": tarjetas or [],
    }
    if columnas_completas is not None:
        base["columnas_completas"] = columnas_completas
        base["filas_completas"] = filas_completas or []
    _pend = _armar_pendiente_resultado(
        base, ["tabla", "grafico"], sujeto=titulo, categoria=categoria)
    base["pendiente_resultado"] = _pend
    _ta = {k: v for k, v in (tema_actual or {}).items() if k != "reporte_conv"}
    _ta.update({"categoria": categoria, "sujeto": titulo,
                "columnas": columnas, "filas_devueltas": len(filas)})
    upsert_contexto(context["user_id"],
                    nuevo_turno={"pregunta": pregunta[:300], "resumen": texto[:300],
                                 "ts": datetime.now().isoformat()},
                    tema_activo=_ta,
                    pregunta_pendiente=(_json_global.dumps(_pend, ensure_ascii=False)
                                        if _pend else None))
    return base


def _responder_D(context: dict, pregunta: str, contexto_activo: dict | None,
                 start_time: float, max_rows: int) -> dict | None:
    """Seguimientos sobre resultados anteriores usando memoria de 5 temas."""
    t = _qt(pregunta or "").lower()
    _ta = (contexto_activo or {}).get("tema_activo") or {}
    hist = _ta.get("temas_recientes") or []
    if not hist:
        return None

    # 1) «información de donde se vendió» sobre los productos más vendidos.
    if _RE_D_ONDE.search(t):
        _tema = _tema_reciente(hist, ("productos", "inventario"),
                               ("vendid", "mas vendidos", "top"))
        if not _tema:
            return None
        _nombres = [str(f[0]) for f in (_tema.get("filas") or [])
                    if f and str(f[0]).strip()][:10]
        if not _nombres:
            return None
        _per = (_detectar_periodo_simple(_tema.get("pregunta") or "")
                or _detectar_periodo_simple(pregunta))
        if _per:
            _ini, _fin = _per[0], _per[1]
            _etq = _per[2]
        else:
            _ini, _fin, _etq = date(2026, 7, 1), date.today(), "el historial disponible"
        _ph = ",".join(["%s"] * len(_nombres))
        _sql_parts = [
            "SELECT a.nombre AS producto,",
            "  DATE_FORMAT(f.fecha,'%%d/%%m/%%Y') AS fecha,",
            "  CONCAT(f.documen,' ',f.serie,'-',LPAD(f.numero,8,'0')) AS comprobante,",
            "  TRIM(CONCAT_WS(' ',NULLIF(c.nombre,''),NULLIF(c.apellidos,''))) AS cliente,",
            "  SUM(df.cantidad) AS unidades,",
            "  ROUND(SUM(df.cantidad*df.preuni),2) AS total,",
            "  f.documen AS tipo",
            "FROM detfactu df",
            "JOIN factura f ON f.idfactura = df.idfactura",
            "JOIN articulos a ON a.idproduct = df.idproduct",
            "LEFT JOIN clientes c ON c.idcliente = f.idcliente",
            "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL')",
            "  AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()",
            f"  AND a.nombre IN ({_ph})",
        ]
        _params = [str(_ini), str(_fin)] + _nombres
        if not context.get("is_admin") and context.get("sucursal_id"):
            _sql_parts.append("  AND f.idsucursal = %s")
            _params.append(int(context["sucursal_id"]))
        _sql_parts += ["GROUP BY a.nombre, f.idfactura, c.idcliente",
                       "ORDER BY f.fecha DESC, a.nombre LIMIT 50"]
        _sql = "\n".join(_sql_parts)
        try:
            with connection.cursor() as _cur:
                _cur.execute(_sql, _params)
                _filas_full = [[serialize_cell_value(v) for v in r]
                               for r in _cur.fetchall()]
        except Exception as _e_d1:
            logger.warning("donde se vendió: %s", _e_d1)
            _filas_full = []
        _cols_full = ["producto", "fecha", "comprobante", "cliente",
                      "unidades", "total", "tipo"]
        _filas = [list(f[:6]) for f in _filas_full]
        _monto = sum(float(f[5] or 0) for f in _filas_full)
        _txt = (f"Estos son los {len(_filas)} movimientos donde se vendieron esos "
                f"productos en {_etq}, por **S/ {_monto:,.2f}**. "
                "¿Quieres ver solo los comprobantes o saber si son facturas o boletas?")
        return _respuesta_seguimiento_D(
            context, pregunta, "Dónde se vendieron esos productos", _txt,
            ["Producto", "Fecha", "Comprobante", "Cliente", "Unidades", "Total"],
            _filas, "ventas_detalle", start_time, _ta, _cols_full, _filas_full)

    # 2) «los comprobantes de esas ventas» / «esos comprobantes».
    if _RE_D_COMPROB.search(t):
        _tema = _tema_reciente(
            hist, ("ventas_detalle", "ventas", "financiero"),
            ("ventas", "comprobantes", "movimientos", "vend", "donde"))
        _cf = ((_tema.get("columnas_completas") or _tema.get("columnas") or [])
               if _tema else [])
        _ff = ((_tema.get("filas_completas") or _tema.get("filas") or [])
               if _tema else [])
        _bajo = [str(c).lower() for c in _cf]
        i_comp = next((i for i, c in enumerate(_bajo)
                       if "comprobante" in c or "numero" in c), -1)
        i_fec = next((i for i, c in enumerate(_bajo) if "fecha" in c or c == "dia"), -1)
        i_cli = next((i for i, c in enumerate(_bajo) if "cliente" in c), -1)
        i_tot = next((i for i, c in enumerate(_bajo)
                      if "total" in c or "monto" in c), -1)
        i_tip = next((i for i, c in enumerate(_bajo)
                      if "tipo" in c or c == "documen"), -1)

        if i_comp >= 0 or i_fec >= 0:
            def _cel(f, i):
                return f[i] if 0 <= i < len(f) else ""
            # Un mismo comprobante puede tener varios productos: se muestra una
            # sola fila por comprobante con el total acumulado.
            _agrupados = {}
            for f in _ff:
                _clave = str(_cel(f, i_comp) or _cel(f, i_fec))
                if _clave not in _agrupados:
                    _agrupados[_clave] = [_cel(f, i_comp) or _cel(f, i_fec),
                                          _cel(f, i_fec), _cel(f, i_cli),
                                          0.0, _cel(f, i_tip)]
                try:
                    _agrupados[_clave][3] += float(_cel(f, i_tot) or 0)
                except (TypeError, ValueError):
                    pass
            _filas = list(_agrupados.values())[:50]
            _monto = sum(fila[3] for fila in _agrupados.values())
            _txt = (f"Aquí tienes los {len(_filas)} comprobantes de esas ventas, "
                    f"por **S/ {_monto:,.2f}**. "
                    "¿Quieres que te diga cuáles son facturas y cuáles boletas?")
            _cols_full = ["comprobante", "fecha", "cliente", "total", "tipo"]
            return _respuesta_seguimiento_D(
                context, pregunta, "Comprobantes de esas ventas", _txt,
                ["Comprobante", "Fecha", "Cliente", "Total", "Tipo"],
                _filas, "ventas_comprobantes", start_time, _ta, _cols_full,
                [list(f) for f in _filas])

        # El tema anterior no trae comprobantes (p. ej. «productos más vendidos»):
        # se consultan directamente los del periodo, SIN pasar por Gemini.
        _per_comp = (
            _detectar_periodo_simple(str(_ta.get("periodo_etiqueta") or ""))
            or _detectar_periodo_simple((_tema or {}).get("pregunta") or "")
            or _detectar_periodo_simple(pregunta)
        )
        if _per_comp:
            _ini_comp, _fin_comp, _etq_comp = _per_comp[0], _per_comp[1], _per_comp[2]
        else:
            _ini_comp, _fin_comp, _etq_comp = date(2026, 7, 1), date.today(), "el historial disponible"
        _sql_comp = [
            "SELECT CONCAT(f.documen,' ',f.serie,'-',LPAD(f.numero,8,'0')) AS comprobante,",
            "  DATE_FORMAT(f.fecha,'%%d/%%m/%%Y') AS fecha,",
            "  TRIM(CONCAT_WS(' ',NULLIF(c.nombre,''),NULLIF(c.apellidos,''))) AS cliente,",
            "  f.total AS total,",
            "  CASE f.documen WHEN 'FAC' THEN 'Factura' WHEN 'BOL' THEN 'Boleta' ELSE f.documen END AS tipo",
            "FROM factura f",
            "JOIN clientes c ON f.idcliente = c.idcliente",
            "JOIN sucursal s ON f.idsucursal = s.idsucursal",
            "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL')",
            "  AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()",
        ]
        _p_comp = [str(_ini_comp), str(_fin_comp)]
        if not context.get("is_admin") and context.get("sucursal_id"):
            _sql_comp.append("  AND f.idsucursal = %s")
            _p_comp.append(int(context["sucursal_id"]))
        _sql_comp.append("ORDER BY f.fecha DESC, f.idfactura DESC LIMIT 50")
        try:
            with connection.cursor() as _cur_comp:
                _cur_comp.execute("\n".join(_sql_comp), _p_comp)
                _filas_comp = [[serialize_cell_value(v) for v in r]
                               for r in _cur_comp.fetchall()]
        except Exception as _e_comp:
            logger.warning("comprobantes de esas ventas: %s", _e_comp)
            return None
        if not _filas_comp:
            return None
        _monto_comp = sum(float(f[3] or 0) for f in _filas_comp)
        _txt_comp = (f"Aquí tienes los {len(_filas_comp)} comprobantes de esas "
                     f"ventas en {_etq_comp}, por **S/ {_monto_comp:,.2f}**. "
                     "¿Quieres que te diga cuáles son facturas y cuáles boletas?")
        return _respuesta_seguimiento_D(
            context, pregunta, "Comprobantes de esas ventas", _txt_comp,
            ["Comprobante", "Fecha", "Cliente", "Total", "Tipo"],
            _filas_comp, "ventas_comprobantes", start_time, _ta,
            ["comprobante", "fecha", "cliente", "total", "tipo"],
            [list(f) for f in _filas_comp])

    # 3) «son facturas o boletas».
    if _RE_D_TIPO_DOC.search(t) and "factura" in t and "boleta" in t:
        # Gemini suele guardar el tema anterior como «clientes» o «financiero»
        # aunque la pregunta fuera de comprobantes. Buscar por columna, no por
        # categoría: el tema útil es el que trae tipo_comprobante/documen.
        def _tiene_tipo(_th):
            _cc = [str(c).lower() for c in (
                _th.get("columnas_completas") or _th.get("columnas") or [])]
            return any("tipo" in c or c == "documen" for c in _cc)

        _tema = next((_th for _th in reversed(list(hist or []))
                      if isinstance(_th, dict) and _tiene_tipo(_th)), None)
        if not _tema:
            _tema = _tema_reciente(hist, ("ventas_comprobantes", "ventas_detalle",
                                          "ventas", "financiero"))
        if not _tema:
            return None
        _cf = _tema.get("columnas_completas") or _tema.get("columnas") or []
        _ff = _tema.get("filas_completas") or _tema.get("filas") or []
        _bajo = [str(c).lower() for c in _cf]
        i_tip = next((i for i, c in enumerate(_bajo)
                      if "tipo" in c or c in ("documen", "tipo_documento")), -1)
        i_tot = next((i for i, c in enumerate(_bajo)
                      if "total" in c or "monto" in c), -1)
        if i_tip < 0:
            return None
        def _tipo(v):
            s = str(v or "").strip().upper()
            if s.startswith("FAC"):
                return "Factura"
            if s.startswith("BOL"):
                return "Boleta"
            return s or "Sin dato"
        _agr = {}
        for f in _ff:
            _k = _tipo(f[i_tip] if i_tip < len(f) else "")
            _v = float(f[i_tot] or 0) if 0 <= i_tot < len(f) else 0.0
            _c, _m = _agr.get(_k, (0, 0.0))
            _agr[_k] = (_c + 1, _m + _v)
        if not _agr:
            return None
        _filas = [[k, c, f"S/ {m:,.2f}"] for k, (c, m) in sorted(_agr.items())]
        _fact, _fact_m = _agr.get("Factura", (0, 0.0))
        _bol, _bol_m = _agr.get("Boleta", (0, 0.0))
        _fact_txt = f"{_fact} {'es factura' if _fact == 1 else 'son facturas'}"
        _bol_txt = f"{_bol} {'es boleta' if _bol == 1 else 'son boletas'}"
        _txt = (f"De esos {len(_ff)} comprobantes, **{_fact_txt}** y "
                f"**{_bol_txt}**. "
                "¿Quieres el listado separado por tipo?")
        _tarjetas_tipo = [
            {"etiqueta": "Facturas",
             "valor": f"{_fact} · S/ {_fact_m:,.2f}", "tono": "azul"},
            {"etiqueta": "Boletas",
             "valor": f"{_bol} · S/ {_bol_m:,.2f}", "tono": "naranja"},
        ]
        return _respuesta_seguimiento_D(
            context, pregunta, "Facturas y boletas de esas ventas", _txt,
            ["Tipo", "Cantidad", "Total"], _filas,
            "ventas_tipo_comprobante", start_time, _ta,
            tarjetas=_tarjetas_tipo)

    # 4) «información del cliente nuevo» (datos completos del tema anterior).
    if _RE_D_CLIENTE_NUEVO.search(t):
        _tema = _tema_reciente(hist, ("clientes_nuevos",),
                               ("cliente", "clientes"))
        if not _tema:
            return None
        _cf = _tema.get("columnas_completas") or []
        _ff = _tema.get("filas_completas") or []
        if not _cf or not _ff:
            # El tema puede venir del pendiente de clientes nuevos.
            _pend_raw = (contexto_activo or {}).get("pregunta_pendiente")
            try:
                _pend = _json_global.loads(_pend_raw) if _pend_raw else {}
            except (TypeError, ValueError):
                _pend = {}
            _cf = _pend.get("columnas_completas") or []
            _ff = _pend.get("filas_completas") or []
        _bajo = [str(c).lower() for c in _cf]
        def _idx(nombre):
            return next((i for i, c in enumerate(_bajo) if nombre in c), -1)
        _idxs = [_idx("ruc"), _idx("cliente"), _idx("direccion"), _idx("telefono"),
                 _idx("fecha_primera"), _idx("monto_primera")]
        if any(i < 0 for i in _idxs) or not _ff:
            return None
        _filas = [[f[i] if 0 <= i < len(f) else "" for i in _idxs]
                  for f in _ff[:10]]
        _txt = (f"Estos son los datos del cliente nuevo: RUC/DNI, dirección, "
                f"teléfono y fecha y monto de su primera compra. "
                "¿Quieres comparar esa primera compra con el periodo anterior?")
        return _respuesta_seguimiento_D(
            context, pregunta, "Datos del cliente nuevo", _txt,
            ["RUC/DNI", "Cliente", "Dirección", "Teléfono",
             "Fecha primera compra", "Monto primera compra"],
            _filas, "clientes_nuevos", start_time, _ta)
    return None


def _procesar_consulta_asistente_raw(user: User, pregunta: str, columnas_config=None, diseno_config=None, guardar_plantilla=True, accion=None) -> dict:
    """
    Orquesta el flujo completo de consulta del Asistente:
    1. Determina contexto de usuario y seguridad.
    2. Construye el prompt con reglas y esquema real.
    3. Llama a Gemini para traducir lenguaje natural a SQL.
    4. Valida y sanea con sql_guard (con reintento seguro si falta sucursal).
    5. Ejecuta la consulta de solo lectura en MySQL.
    6. Registra la auditoría en SQLite (sin datos de clientes en logs).
    7. Retorna la respuesta lista para el frontend.
    """
    start_time = time.time()
    context = get_user_context(user)
    pregunta_original = pregunta
    # Se usa más abajo para decidir si los clientes nuevos se entregan ya con
    # gráfico; se inicializa aquí porque algunas ramas no pasan por el menú
    # de gráficos.
    _grafico_vago_resuelto = ""

    if not context["is_authorized"]:
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="ERROR_SECURITY",
            mensaje_error="Usuario no autorizado para usar el Asistente"
        )
        return {
            "success": False,
            "error": "No tienes permisos asignados para utilizar el Asistente. Contacta al administrador.",
            "status_code": 403
        }

    # ── Acción directa del wizard: generar reporte sin pasar por NLU ──────────
    if accion == "wizard_generar":
        _cfg_wiz = load_assistant_config()
        _max_rows_wiz = _cfg_wiz["max_rows_limit"]
        _conv_wiz = get_conversacion_activa(context["user_id"])
        if not _conv_wiz:
            return {"success": False, "error": "No hay una consulta activa para generar el reporte.", "status_code": 400}
        _log_wiz = get_log_by_id(_conv_wiz["log_id"])
        if not _log_wiz:
            return {"success": False, "error": "No se encontró el registro de la consulta.", "status_code": 404}
        try:
            _cols_wiz, _rows_wiz = _revalidar_y_ejecutar(_log_wiz["sql_generado"], context, _max_rows_wiz)
        except Exception as _e_wiz:
            logger.error("wizard_generar: re-ejecución falló: %s", _e_wiz)
            return {"success": False, "error": "No se pudo recuperar los datos.", "status_code": 500}
        _diseno_wiz = _aplicar_diseno_config(
            diseno_config, _cols_wiz,
            _conv_wiz.get("categoria") or "",
            _conv_wiz.get("explicacion") or ""
        )
        archivos_wiz = _generar_archivos_reporte(
            _log_wiz, context, _cols_wiz, _rows_wiz, _max_rows_wiz, diseno=_diseno_wiz
        )
        actualizar_conversacion(_conv_wiz["id"], estado="generado")
        _firma_wiz = "|".join(sorted(_cols_wiz))
        _nombre_wiz = _limpiar_titulo_plantilla(
            _diseno_wiz.get("titulo") or _log_wiz.get("explicacion") or "Reporte"
        )
        if guardar_plantilla:
            try:
                guardar_o_actualizar_plantilla(
                    user_id=context["user_id"],
                    categoria=_log_wiz.get("categoria") or "",
                    firma=_firma_wiz,
                    nombre=_nombre_wiz,
                    diseno=_diseno_wiz,
                    pregunta=_log_wiz.get("pregunta") or "",
                )
            except Exception as _e_pt:
                logger.warning("wizard_generar: no se pudo guardar plantilla: %s", _e_pt)
        return {
            "success": True,
            "tipo_respuesta": "reporte_generado",
            "respuesta": "Listo. Tu reporte ha sido generado. Puedes descargarlo abajo.",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": bool(archivos_wiz.get("excel_grafico_nombre")),
            "log_id": _conv_wiz["log_id"],
            **archivos_wiz,
        }

    # ── Acción directa: usar diseño estándar (sin plantilla) ─────────────────────
    if accion == "estandar":
        _cfg_est = load_assistant_config()
        _max_rows_est = _cfg_est["max_rows_limit"]
        _conv_est = get_conversacion_activa(context["user_id"])
        if not _conv_est:
            return {"success": False, "error": "No hay una consulta activa.", "status_code": 400}
        try:
            _cols_est, _rows_est = _revalidar_y_ejecutar(
                _conv_est["sql_generado"], context, _max_rows_est
            )
        except Exception as _e_est:
            logger.error("estandar: re-ejecución falló: %s", _e_est)
            return {"success": False, "error": "No se pudo recuperar los datos.", "status_code": 500}
        _diseno_est = {"columnas": list(_cols_est)}
        actualizar_conversacion(_conv_est["id"], estado="vista_previa", diseno=_diseno_est)
        _totales_est = calcular_totales_y_kpis(_cols_est, _rows_est)
        _cls_est = _TIPOS_REPORTE.get(_conv_est.get("categoria") or "", ReporteFinanciero)
        _hallazgos_est = _cls_est().hallazgos(_cols_est, _rows_est) if _rows_est else ""
        _cols_est, _rows_est, _opcionales_est = _enriquecer_filas(
            _conv_est.get("categoria") or "", _cols_est, _rows_est,
            sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False)
        )
        _vista_est = construir_vista_previa(_diseno_est, _cols_est, _rows_est, _totales_est, _hallazgos_est)
        return {
            "success": True,
            "tipo_respuesta": "vista_previa",
            "respuesta": "Listo. ¿Quieres cambiar algo o genero el reporte?",
            "vista_previa": _vista_est,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [],
            "total_filas": len(_rows_est),
            "totales": {}, "tiene_grafico": False,
            "log_id": _conv_est["log_id"],
            "columnas_opcionales": _opcionales_est,
        }

    # ── Acción: comparar_libre (dos períodos arbitrarios) ────────────────────
    if accion == "comparar_libre":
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
        # Ningún periodo puede consultar días posteriores a hoy.
        _hoy_cl = _dt_cl.now().date()
        for _clave_fin in ("fin_a", "fin_b"):
            _valor_fin = _params_cl[_clave_fin]
            if _dt_cl.strptime(_valor_fin, "%Y-%m-%d").date() > _hoy_cl:
                _params_cl[_clave_fin] = str(_hoy_cl)
        _fa_str = _params_cl["fin_a"]
        _fb_str = _params_cl["fin_b"]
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

        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "periodo_a": {"columnas": _cols_a, "filas": _rows_a},
            "periodo_b": {"columnas": _cols_b, "filas": _rows_b},
            "inicio_a": _ia_str, "fin_a": _fa_str,
            "inicio_b": _ib_str, "fin_b": _fb_str,
            "granularidad": _gran_cl,
            "respuesta_texto": _resp_txt_cl,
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

    # ── Acción: comparar período anterior ───────────────────────────────────
    if accion == "comparar_periodo":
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
            _ff_ant  = _domingo - _td_cmp(days=7)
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

    # ── Etapa 4: consulta de plantillas guardadas ─────────────────────────────
    _pregunta_lower_pt = pregunta.lower()
    if any(k in _pregunta_lower_pt for k in ("mis reportes guardados", "mis plantillas", "reportes guardados")):
        _lista_pt = listar_plantillas(context["user_id"])
        if not _lista_pt:
            _resp_pt = "No tienes reportes guardados todavía. Genera uno para que lo recuerde."
            _items_pt = []
        else:
            _items_pt = []
            for _pt in _lista_pt:
                _cols_pt = _pt["firma_columnas"].split("|")
                _rsm_pt = resumen_diseno(_pt["diseno"], _cols_pt)
                _fecha_pt = _pt["ultima_vez"][:10]
                try:
                    _fecha_pt = datetime.fromisoformat(_fecha_pt).strftime("%d/%m/%Y")
                except Exception:
                    pass
                _items_pt.append({
                    "id": _pt["id"],
                    "nombre": _pt["diseno"].get("titulo") or _pt["nombre"],
                    "categoria": _pt["categoria"],
                    "resumen": _rsm_pt,
                    "ultima_vez": _fecha_pt,
                    "veces_usada": _pt["veces_usada"],
                })
            _resp_pt = "Aquí están tus reportes guardados:"
        return {
            "success": True,
            "tipo_respuesta": "lista_plantillas",
            "respuesta": _resp_pt,
            "lista_plantillas": _items_pt,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    # ── Respuestas rápidas locales (sin llamar a Gemini) ─────────────────────
    _n_raw = (user.first_name or "").strip() or user.username
    _nombre_rapido = (_n_raw[0].upper() + _n_raw[1:]) if _n_raw else _n_raw
    _norm_rapido = pregunta.strip().lower().rstrip(".!¡¿?").strip()
    # Versión sin tildes para comparaciones insensibles a acentos
    _norm_sin_tilde = "".join(
        c for c in _unicodedata.normalize("NFD", _norm_rapido)
        if _unicodedata.category(c) != "Mn"
    ).lstrip("¿¡")
    _SALUDOS_EXACTOS = {
        "hola", "buenas", "buenos dias", "buenos días",
        "buenas tardes", "buenas noches", "hey", "holis",
    }
    _GRACIAS_EXACTOS = {
        "gracias", "muchas gracias", "ok", "perfecto",
        "de nada", "listo", "entendido",
    }
    _DESPEDIDAS_EXACTAS = {
        "chau", "adios", "adiós", "nos vemos",
        "hasta luego", "bye", "hasta pronto",
    }
    _COMO_ESTAS = {"como estas", "como te encuentras", "como te va", "como andas"}
    _RESP_SALUDO = [
        f"Hola, {_nombre_rapido}. ¿Qué información necesitas hoy?",
        f"Hola, {_nombre_rapido}. ¿En qué puedo ayudarte?",
        f"Hola, {_nombre_rapido}. Puedo consultar ventas, inventario, compras o clientes.",
    ]
    _RESP_GRACIAS = [
        f"Con gusto, {_nombre_rapido}. ¿Necesitas algo más?",
        f"De nada, {_nombre_rapido}. ¿Hay algo más en lo que pueda ayudarte?",
    ]
    _RESP_DESPEDIDA = [
        f"Hasta luego, {_nombre_rapido}. Vuelve cuando necesites consultar algo.",
        f"Nos vemos, {_nombre_rapido}. Cualquier consulta de ventas o inventario, aquí estoy.",
    ]
    _respuesta_rapida = None
    # Nunca revelar credenciales ni datos de acceso (aunque Gemini lo intente).
    if ("contrase" in _norm_sin_tilde or "contrasena" in _norm_sin_tilde
            or "password" in _norm_sin_tilde or "clave" in _norm_sin_tilde) and any(
                k in _norm_sin_tilde for k in (
                    "usuario", "usuarios", "muest", "muestr", "ver", "dame",
                    "mostrar", "muestra", "dar", "acceso", "datos", "clave",
                )):
        _respuesta_rapida = "No puedo mostrar contraseñas ni datos de acceso de los usuarios."
    elif _norm_rapido in _SALUDOS_EXACTOS:
        _respuesta_rapida = _random.choice(_RESP_SALUDO)
    elif _norm_sin_tilde in _COMO_ESTAS:
        _respuesta_rapida = f"Muy bien, gracias, {_nombre_rapido}. ¿Qué información necesitas hoy?"
    elif (_norm_rapido in _GRACIAS_EXACTOS
          and _norm_rapido not in _AFIRMATIVAS_RESPONDIDO
          and _norm_rapido not in _AFIRMATIVAS_VISTAPREVIA):
        _respuesta_rapida = _random.choice(_RESP_GRACIAS)
    elif _norm_rapido in _DESPEDIDAS_EXACTAS:
        _respuesta_rapida = _random.choice(_RESP_DESPEDIDA)
    if _respuesta_rapida:
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="OK",
            categoria="conversacion",
            sql_generado="",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _respuesta_rapida,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }
    # ── fin respuestas rápidas locales ────────────────────────────────────────

    # Mes futuro: nunca responder con un periodo que aún no existe.
    _txt_futuro = _respuesta_mes_futuro(pregunta)
    if _txt_futuro:
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _resp_vaga(_txt_futuro)

    # ── Pre-check: comparación libre de dos períodos ─────────────────────────
    _comp_libre = _detectar_comparacion_libre(pregunta)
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

        _txt_cmp_cl = _txt_comparando_frase_cl()
        # Si el período A es el mes en curso, la comparación usa solo los mismos
        # días del mes anterior (el resto queda como fechas futuras / null).
        try:
            from datetime import date as _d_fc2, timedelta as _td_fc2
            _hoy_cmp = _d_fc2.today()
            _gran_cmp = _comp_libre.get("granularidad") or "mes"
            _fin_b_cmp = None
            if _gran_cmp == "semana":
                # Lun–Dom: el gráfico muestra la semana anterior completa, pero
                # la tabla compara solo hasta el mismo día de la semana en curso.
                _fin_b_cmp = min(
                    _d_fc2.fromisoformat(_comp_libre["fin_b"][:10]),
                    _hoy_cmp - _td_fc2(days=7)).isoformat()
            else:
                _ia_cmp = _d_fc2.fromisoformat(_comp_libre["inicio_a"][:10])
                if (_ia_cmp.year, _ia_cmp.month) == (_hoy_cmp.year, _hoy_cmp.month):
                    _fin_b_cmp = min(
                        _d_fc2.fromisoformat(_comp_libre["fin_a"][:10]),
                        _hoy_cmp).isoformat()
        except (TypeError, ValueError):
            _fin_b_cmp = None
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

    # ── PASO 1: ENTENDER ──────────────────────────────────────────────────────
    import json as _json

    config = load_assistant_config()
    max_rows = config["max_rows_limit"]

    sucursales = []
    if context["is_admin"]:
        try:
            with connection.cursor() as _cur:
                _cur.execute("SELECT idsucursal, nombre FROM sucursal ORDER BY idsucursal")
                sucursales = [{"id": r[0], "nombre": r[1]} for r in _cur.fetchall()]
        except Exception as _e_suc:
            logger.warning("No se pudo obtener lista de sucursales: %s", _e_suc)

    _nd_raw = (user.first_name or "").strip() or user.username
    _nombre_usuario_display = (_nd_raw[0].upper() + _nd_raw[1:]) if _nd_raw else _nd_raw

    conv = get_conversacion_activa(context["user_id"])
    contexto_activo = get_contexto_activo(context["user_id"])
    # El saludo solo corresponde al primer turno (o a un saludo explícito).
    _turnos_previos = len((contexto_activo or {}).get("turnos") or [])

    # ── Ventas del principiante: resueltas en Python, sin Gemini ──────────────
    if not accion:
        _pv = _qt(str(pregunta or "")).lower()
        _es_por_mes = bool(_RE_CONSULTA_VENTAS_MES.search(_pv)) and bool(
            _re.search(r"\b(?:este|a[oó]s?|ano|20\d{2})\b", _pv))
        if _es_por_mes and not any(k in _pv for k in ("reporte", "pdf", "excel")):
            return _respuesta_ventas_por_mes(
                context, context["user_id"], pregunta, max_rows, start_time)
        if (_RE_CONTEO_COMPROBANTES.search(_pv)
                and not any(k in _pv for k in ("reporte", "pdf", "excel"))):
            _per_comp = _detectar_periodo_simple(_pv)
            if _per_comp:
                return _respuesta_conteo_comprobantes(
                    context, context["user_id"], pregunta,
                    _per_comp[0], _per_comp[1], _per_comp[2],
                    max_rows, start_time)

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
            if _fi_s and _ff_s and _es_ventas_comp and not _ta_comp.get("pdf_edit"):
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
                    if (_per_b and "pasado" not in _pv
                            and "anterior" not in _pv and not _es_anio_comp):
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
                        _ib_comp = _fi_comp.replace(
                            year=_anio_b, month=_mes_b, day=1)
                        _bf_comp = _ff_comp.replace(
                            year=_anio_b, month=_mes_b,
                            day=min(_ff_comp.day, _ult_b))
                    _gran_comp = ("semana" if "semana" in (
                        _ta_comp.get("periodo_etiqueta") or "").lower() else "mes")
                    if _es_anio_comp:
                        _lbl_a = f"Año {_fi_comp.year}"
                        _lbl_b = f"Año {_ib_comp.year}"
                    elif _gran_comp == "mes":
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

    # ── Un pedido nuevo cancela lo pendiente y empieza de cero ────────────────
    # Solo una respuesta corta acorde con lo preguntado (número, periodo,
    # opción del menú, sí/no) conserva el pendiente. «Quiero hacer un gráfico»
    # o «ventas de octubre» son tareas nuevas: deben limpiar el flujo anterior.
    _pedido_nuevo_detectado = (
        _es_pedido_nuevo_para_pendiente(pregunta)
        and not _es_seguimiento_reporte_datos(pregunta))
    # «generar reporte en pdf» tras un resumen/alertas NO es un pedido nuevo:
    # es la continuación del PDF que ya ofrecimos con esos mismos datos.
    if (contexto_activo or {}).get("pregunta_pendiente") in (
            "resumen_alertas_pdf", "doc_elegir_tipo", "doc_datos",
            "doc_confirmar", "doc_nombre"):
        _pedido_nuevo_detectado = False
    _tiene_reporte_conv = isinstance(
        ((contexto_activo or {}).get("tema_activo") or {}).get("reporte_conv"),
        dict)
    if _pedido_nuevo_detectado and (
            (contexto_activo or {}).get("pregunta_pendiente")
            or _tiene_reporte_conv):
        _ta_reinicio = {
            k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
            if k not in ("reporte_conv", "es_comparacion",
                         "guardar_plantilla_pendiente")
        }
        upsert_contexto(context["user_id"], nuevo_turno=None,
                        tema_activo=_ta_reinicio, pregunta_pendiente=None)
        contexto_activo = dict(contexto_activo or {})
        contexto_activo["pregunta_pendiente"] = None
        contexto_activo["tema_activo"] = _ta_reinicio

    # ── Documentos: menú y generación directa (handler Python, sin Gemini) ─────
    # Excluir preguntas de capacidades/ayuda para que no caigan en es_menu_documentos
    # (el regex _RE_MENU incluye «que puedes hacer», que es capacidades, no menú de docs).
    if (not accion and not _es_capacidades(pregunta) and not _es_ayuda(pregunta)
            and not _es_clientes_nuevos(pregunta)):
        _resp_documentos = procesar_documentos(
            user, pregunta, context, contexto_activo, max_rows, start_time)
        if _resp_documentos is not None:
            return _resp_documentos

    # ── Resumen / alertas: Python con datos reales, sin Gemini ni periodo ─────
    if not accion:
        _resp_ra = _procesar_resumen_alertas(
            user, pregunta, context, contexto_activo, max_rows, start_time)
        if _resp_ra is not None:
            return _resp_ra

    # ── Capacidades / áreas: menú numerado, con saludo solo en el primer turno ─
    if _es_capacidades(pregunta) and not accion:
        _saluda_cap = _turnos_previos == 0 or any(
            k in _qt(pregunta).lower() for k in ("hola", "buenas", "buenos dias"))
        _resp_cap = _respuesta_capacidades(
            _nombre_usuario_display if _saluda_cap else "")
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_cap["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"ayuda_activa": True}, pregunta_pendiente=None,
        )
        return _resp_cap

    # ── Eligió un área del menú de ayuda: «en inventario», «el 4», «ventas» ───
    _area_elegida = _area_solo_ayuda(pregunta)
    if _area_elegida and not accion:
        _saluda_area = _turnos_previos == 0 or any(
            k in _qt(pregunta).lower() for k in ("hola", "buenas", "buenos dias"))
        _resp_area = _respuesta_ayuda(
            _area_elegida, _nombre_usuario_display if _saluda_area else "")
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_area["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"ayuda_activa": True}, pregunta_pendiente=None,
        )
        return _resp_area

    # ── Ayuda general / por área: ejemplos concretos, sin tabla ni datos ───────
    if _es_ayuda(pregunta) and not accion:
        _saluda_ayuda = _turnos_previos == 0 or any(
            k in _qt(pregunta).lower() for k in ("hola", "buenas", "buenos dias"))
        _resp_ayu = _respuesta_ayuda(
            _area_de_ayuda(pregunta),
            _nombre_usuario_display if _saluda_ayuda else "")
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_ayu["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={"ayuda_activa": True}, pregunta_pendiente=None,
        )
        return _resp_ayu

    # ── "de otro año" → preguntar año real disponible ─────────────────────────
    _t_otro_anio = _qt(pregunta or "").lower().strip().rstrip("?.!")
    if _t_otro_anio in {"de otro año", "de otro ano", "otro año", "otro ano",
                        "en otro año", "en otro ano", "a otro año", "a otro ano",
                        "de que año", "de que ano", "que año", "que ano"}:
        from .temas.periodos import msg_de_que_anio as _msg_de_que_anio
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

    # ── Seguimiento corto de periodo (ej. "y del año pasado", "en 2025") ─────
    _per_seg = _detectar_periodo_simple(pregunta)
    _q_norm_seg = _qt(pregunta or "").lower().strip()
    _es_solo_periodo = bool(_per_seg) and (
        len(_q_norm_seg.split()) <= 6
        or bool(_re.match(r"^(?:y\s+)?(?:del?|en|de\s+el|del\s+año|del\s+ano)\b", _q_norm_seg))
    )
    if _es_solo_periodo and not accion and not _es_clientes_nuevos(pregunta):
        from .temas.periodos import msg_periodo_sin_datos as _msg_psd2
        _ta_seg = (contexto_activo or {}).get("tema_activo") or {}
        _dom_seg = str(_ta_seg.get("categoria") or "ventas").lower()
        _dom_map = {"financiero": "ventas", "ventas": "ventas", "compras": "compras",
                    "cobranzas": "cobranzas", "clientes": "clientes",
                    "creditos": "nc", "credito": "nc", "notas_credito": "nc", "nc": "nc"}
        _dom_seg2 = _dom_map.get(_dom_seg, "ventas")
        # Inferir dominio por palabras en la pregunta
        if any(k in _q_norm_seg for k in ("compra", "proveedor")):
            _dom_seg2 = "compras"
        elif any(k in _q_norm_seg for k in ("cobranza", "cobro", "cobramos")):
            _dom_seg2 = "cobranzas"
        elif any(k in _q_norm_seg for k in ("nota de credito", "credito pendiente", "por cobrar", "nos debe")):
            _dom_seg2 = "nc"
        elif "cliente" in _q_norm_seg:
            _dom_seg2 = "clientes"
        elif any(k in _q_norm_seg for k in ("venta", "vendimos", "factura", "boleta")):
            _dom_seg2 = "ventas"
        _ps_ini2, _ps_fin2, _ps_etq2, _ps_gran2 = _per_seg
        _sin_seg = _msg_psd2(context, _dom_seg2, _ps_ini2, _ps_fin2)
        if _sin_seg:
            return {
                "success": True, "tipo_respuesta": "conversacion",
                "respuesta": _sin_seg, "mostrar": "texto",
                "mostrar_tabla": False, "puede_generar_reporte": False,
                "columnas": [], "filas": [], "total_filas": 0,
                "pregunta": "", "tarjetas": [], "tiene_grafico": False,
            }
        # Si hay datos y el contexto es ventas/resumen, responder con resumen.
        if _dom_seg2 == "ventas":
            _datos_seg = _calcular_resumen(context, pregunta)
            if _datos_seg and not _datos_seg.get("error") and not _datos_seg.get("sin_datos"):
                # Reutilizar el flujo de respuesta de resumen ya existente es complejo;
                # devolver una respuesta simple de conversación con los datos clave.
                return {
                    "success": True, "tipo_respuesta": "conversacion",
                    "respuesta": _datos_seg.get("respuesta", ""),
                    "mostrar": "texto", "mostrar_tabla": False,
                    "puede_generar_reporte": False,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "pregunta": _datos_seg.get("pregunta_final", ""),
                    "tarjetas": _datos_seg.get("tarjetas", []),
                    "tiene_grafico": False,
                }

    # ── Marcas reales (articulos.marca): handler Python, sin Gemini ────────────
    # Va ANTES de la lista genérica de nombres de productos: «nombre de las
    # marcas de producto» debe devolver marcas, no el catálogo de artículos.
    if not accion:
        _resp_marcas = _respuesta_marcas(context, pregunta, start_time, max_rows)
        if _resp_marcas is not None:
            return _resp_marcas

    # ── Seguimientos sobre los últimos temas (comprobantes, facturas/boletas,
    #    datos del cliente nuevo). Se resuelven antes de Gemini y nunca fallan. ─
    if not accion:
        _resp_d = _responder_D(context, pregunta, contexto_activo,
                               start_time, max_rows)
        if _resp_d is not None:
            return _resp_d

    # ── Nombres de empresas/clientes/productos/proveedores: lista numerada ───
    _cat_nombres = _es_pedido_nombres(pregunta)
    if _cat_nombres and not accion:
        _resp_nom = _respuesta_lista_nombres(
            context, _cat_nombres, pregunta, start_time)
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_nom["respuesta"][:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={}, pregunta_pendiente=None,
        )
        return _resp_nom

    # ── "sí" tras una comparación → vista previa SOLO de la comparación ───────
    _ta_cmp_early = (contexto_activo or {}).get("tema_activo") or {}
    if (_ta_cmp_early.get("es_comparacion")
            and not _ta_cmp_early.get("reporte_conv")
            and not _ta_cmp_early.get("guardar_plantilla_pendiente")):
        _tn_cmp = _qt(pregunta or "").strip().lower().rstrip(".!¡¿? ").lstrip("¿¡ ")
        _es_si_cmp = (_tn_cmp in (_AFIRMATIVAS_RESULTADO | _AFIRMATIVAS_VISTAPREVIA)
                      or ("reporte" in _tn_cmp and any(
                          k in _tn_cmp for k in ("ese", "esta", "con", "así", "asi")))
                      or (_tn_cmp.startswith("quiero") and "reporte" in _tn_cmp))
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

    # ── Comparación ya en vista previa: descarga directa, sin repetir la VP ────
    # El diseño guardado tiene la tabla y las dos series; no se reejecuta el SQL
    # de una conversación anterior ni se vuelve a abrir la tarjeta de vista previa.
    _conv_cmp_vp = conv if conv and conv.get("estado") in ("vista_previa", "generado") else None
    _diseno_cmp_vp = _diseno_desde_conversacion(_conv_cmp_vp)
    if _conv_cmp_vp and _es_diseno_comparacion(_diseno_cmp_vp):
        _desc_cmp_vp = _intencion_descarga(pregunta)
        _tn_cmp_vp = _qt(pregunta or "").strip().lower().rstrip(".!¡¿? ").lstrip("¿¡ ")
        _afirma_gen_cmp_vp = (
            _tn_cmp_vp in (_AFIRMATIVAS_VISTAPREVIA | _AFIRMATIVAS_RESPONDIDO)
            or _tn_cmp_vp in ("genéralo", "generalo", "hazlo", "adelante")
            or ("genera" in _tn_cmp_vp and "reporte" in _tn_cmp_vp)
        )
        _resp_cmp_vp_base = {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": "",
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False,
            "log_id": _conv_cmp_vp["log_id"],
        }
        if _desc_cmp_vp and not _desc_cmp_vp["formato"]:
            return {**_resp_cmp_vp_base, "respuesta": "¿En PDF o Excel?"}
        if (_desc_cmp_vp and _desc_cmp_vp["formato"]) or _afirma_gen_cmp_vp:
            _fmt_cmp_vp = (_desc_cmp_vp or {}).get("formato")
            _graf_cmp_vp = (_desc_cmp_vp or {}).get("grafico")
            if _graf_cmp_vp is None:
                _graf_cmp_vp = True
            _cols_cmp_vp, _filas_cmp_vp = _filas_comparacion_desde_diseno(_diseno_cmp_vp)
            if not _cols_cmp_vp or not _filas_cmp_vp:
                return {**_resp_cmp_vp_base,
                        "respuesta": "No encontré los datos de esa comparación. Hazla de nuevo."}
            _log_cmp_vp = get_log_by_id(_conv_cmp_vp["log_id"]) or {
                "id": _conv_cmp_vp["log_id"],
                "pregunta": _conv_cmp_vp.get("pregunta") or pregunta,
                "categoria": "comparacion",
                "explicacion": _diseno_cmp_vp.get("titulo") or "",
                "resumen": _diseno_cmp_vp.get("resumen") or "",
            }
            _log_cmp_vp = dict(_log_cmp_vp)
            _log_cmp_vp["categoria"] = "comparacion"
            _log_cmp_vp["explicacion"] = (
                _diseno_cmp_vp.get("titulo") or _log_cmp_vp.get("explicacion") or ""
            )
            _log_cmp_vp["resumen"] = (
                _diseno_cmp_vp.get("resumen") or _log_cmp_vp.get("resumen") or ""
            )
            try:
                _arch_cmp_vp = _generar_archivos_reporte(
                    _log_cmp_vp, context, _cols_cmp_vp, _filas_cmp_vp, max_rows,
                    diseno=_diseno_cmp_vp, incluir_grafico=_graf_cmp_vp,
                )
            except Exception as _e_cmp_gen:
                logger.error("descarga comparación: %s", _e_cmp_gen)
                return {**_resp_cmp_vp_base,
                        "respuesta": "No pude generar el archivo. Inténtalo de nuevo."}
            actualizar_conversacion(_conv_cmp_vp["id"], estado="generado",
                                    diseno=_diseno_cmp_vp)
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in
                             (((contexto_activo or {}).get("tema_activo") or {}).items())
                             if k != "es_comparacion"},
                pregunta_pendiente=None,
            )
            if _fmt_cmp_vp:
                _pref_cmp_vp = f"{_fmt_cmp_vp}_grafico" if _graf_cmp_vp else _fmt_cmp_vp
                _archivos_cmp_vp = {
                    f"{_pref_cmp_vp}_url": _arch_cmp_vp.get(f"{_pref_cmp_vp}_url"),
                    f"{_pref_cmp_vp}_nombre": _arch_cmp_vp.get(f"{_pref_cmp_vp}_nombre"),
                }
                _txt_cmp_vp = (
                    f"Listo. Tu reporte comparativo en {_fmt_cmp_vp.upper()} "
                    "está listo para descargar."
                )
            else:
                _archivos_cmp_vp = {
                    k: _arch_cmp_vp.get(k)
                    for k in ("excel_url", "excel_nombre", "pdf_url", "pdf_nombre",
                              "excel_grafico_url", "excel_grafico_nombre",
                              "pdf_grafico_url", "pdf_grafico_nombre")
                }
                _txt_cmp_vp = (
                    "Listo. Tu reporte comparativo está generado. Puedes descargarlo en PDF o Excel."
                )
            return {
                "success": True, "tipo_respuesta": "reporte_generado",
                "respuesta": _txt_cmp_vp,
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None, "columnas": [], "filas": [],
                "total_filas": 0, "totales": {},
                "tiene_grafico": bool(_arch_cmp_vp.get("excel_grafico_url")
                                      or _arch_cmp_vp.get("pdf_grafico_url")),
                "log_id": _conv_cmp_vp["log_id"],
                **_archivos_cmp_vp,
            }

    # ── Affirmativas / comandos de vista sobre el ÚLTIMO resultado ────────────
    # Debe ir ANTES del pre-check antiguo de "generar_reporte": un "sí" después
    # de "¿Las quieres ver en tabla?" nunca debe abrir la tarjeta de reporte con
    # datos de una consulta anterior.
    _ta_int = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
               if k != "reporte_conv"}
    _pend_raw_pend = (contexto_activo or {}).get("pregunta_pendiente")
    _pend_resultado = None
    _pend_intencion = None
    _pend_vago = None
    if _pend_raw_pend:
        try:
            _cand_pend = _json_global.loads(_pend_raw_pend)
            if isinstance(_cand_pend, dict):
                if _cand_pend.get("handler") == _PENDIENTE_RESULTADO_HANDLER:
                    _pend_resultado = _cand_pend
                elif _cand_pend.get("handler") == _PENDIENTE_INTENCION_GRAFICO_HANDLER:
                    _pend_intencion = _cand_pend
        except (TypeError, ValueError):
            pass
    if _pend_resultado:
        _resp_pend_resultado = _responder_pendiente_resultado(
            _pend_resultado, pregunta, context, start_time,
            tema_activo=_ta_int)
        if _resp_pend_resultado is not None:
            return _resp_pend_resultado

    # «los puedes comparar», «compáralo con el anterior», «pero por día»:
    # comparación directa en el chat, nunca vista previa de un reporte.
    _resp_cmp_seg = _respuesta_comparar_sobre_resultado(
        context, pregunta, _ta_int, _pend_resultado, start_time)
    if _resp_cmp_seg is not None:
        return _resp_cmp_seg

    # «el gráfico y la tabla» después de una comparación por chat: se vuelve a
    # dibujar esa comparación con su tabla de variación, sin abrir reportes.
    _ambos_cmp = _detectar_mostrar_ambos(pregunta, _ta_int)
    if _ambos_cmp and _ta_int.get("es_comparacion"):
        _lbl_cmp_a = _ta_int.get("label_a") or "Período A"
        _lbl_cmp_b = _ta_int.get("label_b") or "Período B"

        def _en_frase_ambos_cmp(valor):
            _txt = str(valor or "").strip()
            if not _txt:
                return _txt
            _bajo = _txt.lower()
            if _bajo.startswith("semana "):
                return "la " + _bajo
            if _bajo.startswith("mes "):
                return "el " + _bajo
            return _txt[:1].lower() + _txt[1:]

        _resp_ambos_cmp = (
            f"Aquí tienes el gráfico y la tabla de la comparación "
            f"entre {_en_frase_ambos_cmp(_lbl_cmp_a)} y "
            f"{_en_frase_ambos_cmp(_lbl_cmp_b)}. "
            "¿Quieres comparar con otro periodo?"
        )
        return {
            "success": True,
            "tipo_respuesta": "comparacion_libre",
            "respuesta": _resp_ambos_cmp,
            # El frontend vuelve a pedir los datos (periodo_a/periodo_b) y
            # reemplaza el texto con respuesta_texto; sin este campo se perdía
            # el mensaje «Aquí tienes el gráfico y la tabla…».
            "respuesta_texto": _resp_ambos_cmp,
            # Marcador para que el frontend NO reemplace este texto al volver a
            # pedir los datos de periodo_a/periodo_b en `compararLibre()`.
            "texto_definitivo": True,
            "orden_mostrar": _ambos_cmp["orden"],
            "mostrar": "tabla_grafico",
            "mostrar_tabla": True,
            "tabla_libre": True,
            "inicio_a": _ta_int.get("fecha_inicio") or "",
            "fin_a": _ta_int.get("fecha_fin") or "",
            "inicio_b": _ta_int.get("inicio_b") or "",
            "fin_b": _ta_int.get("fin_b") or "",
            "fin_b_comparado": _ta_int.get("fin_b_comparado"),
            "label_a": _lbl_cmp_a,
            "label_b": _lbl_cmp_b,
            "granularidad": _ta_int.get("granularidad") or "mes",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": True,
            "log_id": None,
        }

    # ── Clientes nuevos: el usuario todavía no eligió el periodo ──────────────
    _pend_clientes_nuevos = None
    if _pend_raw_pend:
        try:
            _cand_cn = _json_global.loads(_pend_raw_pend)
            if (isinstance(_cand_cn, dict)
                    and _cand_cn.get("handler") == _PENDIENTE_CLIENTES_NUEVOS_HANDLER):
                _pend_clientes_nuevos = _cand_cn
        except (TypeError, ValueError):
            pass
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

    # ── Cambio de tipo del gráfico ya mostrado (sin volver al menú de temas) ───
    _tipo_cambio = _tipo_cambio_grafico(pregunta)
    _agregar_grafico_sin_tipo = bool(
        not _tipo_cambio and _pide_agregar_grafico(pregunta))
    if _agregar_grafico_sin_tipo:
        _tipo_cambio = "lineas"
    if (_tipo_cambio and not accion and not _pend_intencion
            and not _es_anio(pregunta) and not _es_clientes_nuevos(pregunta)):
        _conv_cg = get_conversacion_activa(context["user_id"])
        if _conv_cg and _conv_cg.get("sql_generado"):
            try:
                _cg_cols, _cg_rows = _revalidar_y_ejecutar(
                    _conv_cg["sql_generado"], context, max_rows, pregunta)
                if _cg_rows:
                    _cg_elapsed = round((time.time() - start_time) * 1000, 2)
                    _cg_tot = calcular_totales_y_kpis(_cg_cols, _cg_rows)
                    _cg_log = log_query(
                        user_id=context["user_id"], username=context["username"],
                        sucursal_id=context["sucursal_id"], pregunta=pregunta,
                        sql_generado=_conv_cg["sql_generado"], estado="OK",
                        filas_devueltas=len(_cg_rows),
                        tiempo_ejecucion_ms=_cg_elapsed,
                        categoria=_conv_cg.get("categoria") or "",
                        explicacion=_conv_cg.get("explicacion") or "",
                        resumen=_conv_cg.get("resumen") or "",
                    )
                    if _cg_log and _cg_log > 0:
                        crear_conversacion(context["user_id"], _cg_log)
                    _serie_cg = _preparar_serie_grafico(
                        _cg_cols, _cg_rows, _tipo_cambio,
                        _conv_cg.get("categoria") or "")
                    if _serie_cg is None:
                        # Sin serie dibujable no se dice «agregué el gráfico».
                        _cg_cols_out, _cg_rows_out = _cg_cols, _cg_rows
                        _cg_tipo_out, _cg_etq, _cg_val = "ninguno", None, None
                        _cg_aviso = ""
                        _cg_tiene = False
                        _cg_mostrar = "texto"
                        _cg_resp = (
                            "Esta lista no tiene montos ni cantidades para "
                            "graficar. Dime qué columna quieres comparar o "
                            "pide el total por cliente. ¿Lo dejamos en tabla?"
                        )
                    else:
                        (_cg_cols_out, _cg_rows_out, _cg_tipo_out,
                         _cg_etq, _cg_val, _cg_aviso) = _serie_cg
                        _cg_tiene = True
                        _cg_mostrar = "grafico"
                        _cg_txt_tipo = ("barras horizontales"
                                        if _cg_tipo_out == "barras_h" else "líneas")
                        if _agregar_grafico_sin_tipo:
                            _cg_resp = (
                                f"Listo, agregué el gráfico de {_cg_txt_tipo}. "
                                f"{_cg_aviso}¿Lo comparo con el periodo anterior "
                                "o lo dejo en tabla?"
                            )
                        else:
                            _cg_resp = (
                                f"Listo, el gráfico ahora está en {_cg_txt_tipo}. "
                                f"{_cg_aviso}¿Lo comparo con el periodo anterior "
                                "o lo dejo en tabla?"
                            )
                    _ta_cg = {k: v for k, v in (
                        (contexto_activo or {}).get("tema_activo") or {}).items()
                        if k != "reporte_conv"}
                    upsert_contexto(
                        context["user_id"],
                        nuevo_turno={"pregunta": pregunta[:300],
                                     "resumen": _cg_resp[:300],
                                     "ts": datetime.now().isoformat()},
                        tema_activo=_ta_cg, pregunta_pendiente=None,
                    )
                    return {
                        "success": True, "tipo_respuesta": "consulta",
                        "pregunta": pregunta,
                        "respuesta": _cg_resp,
                        "explicacion": _conv_cg.get("explicacion") or "",
                        "mostrar": _cg_mostrar, "mostrar_tabla": not _cg_tiene,
                        "ofrecer_reporte": False, "sugerencia": None,
                        "puede_generar_reporte": False,
                        "plantilla_disponible": None,
                        "columnas": _cg_cols_out, "filas": _cg_rows_out,
                        "total_filas": len(_cg_rows_out), "totales": _cg_tot,
                        "tiene_grafico": _cg_tiene, "grafico_tipo": _cg_tipo_out,
                        "grafico_etiqueta": _cg_etq, "grafico_valor": _cg_val,
                        "grafico_solicitado": _cg_tiene, "log_id": _cg_log,
                        "tiempo_ms": _cg_elapsed,
                        "sucursal": context.get("sucursal_nombre") or "",
                        "max_rows_alcanzado": len(_cg_rows) >= max_rows,
                        "columnas_opcionales": [],
                        "preguntas_relacionadas": [], "opciones": None,
                    }
            except Exception as _e_cg:
                logger.warning("Cambio de gráfico early falló: %s", _e_cg)

    # ── Flujo completo de la intención de gráfico ──────────────────────────────
    # Va antes de las ramas de clientes/periodo sueltos: mientras el menú del
    # gráfico está abierto, cualquier respuesta pertenece a ese menú.
    if _pend_intencion:
        _fi = _pend_intencion.get("fase") or "tema"
        _tema_i = _pend_intencion.get("tema")
        _opcion_i = _pend_intencion.get("opcion")
        _tipo_i = str(_pend_intencion.get("tipo_grafico") or "").strip()

        def _grabar_i(fase, texto_resp, tema=None, opcion=None, tipo=None):
            _pend_i = {
                "handler": _PENDIENTE_INTENCION_GRAFICO_HANDLER,
                "fase": fase, "tema": tema, "opcion": opcion,
                "tipo_grafico": tipo or _tipo_i or "",
            }
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300],
                             "respuesta": (texto_resp or "")[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_int,
                pregunta_pendiente=_json_global.dumps(_pend_i, ensure_ascii=False),
            )
            log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado="", estado="OK", categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )
            return _pend_i

        def _tipo_default_i(tema):
            return "barras_h" if tema in _GRAFICO_NOMBRES else "lineas"

        def _iniciar_tema_i(tema, tipo, aviso=None):
            _tipo_final = tipo or _tipo_default_i(tema)
            _sub = _GRAFICO_SUBOPCIONES.get(tema) or ()
            if _sub:
                _txt, _tbl, _ops = _respuesta_subopciones_grafico(tema)
                if aviso:
                    _txt = f"{aviso} {_txt}"
                _grabar_i("subopcion", _txt, tema=tema, tipo=_tipo_final)
                return _resp_vaga(_txt, _tbl, _ops)
            _opcion = _GRAFICO_OPCION_DEFAULT.get(tema) or "resumen"
            _txt, _tbl, _ops = _respuesta_periodo_grafico(tema)
            if aviso:
                _txt = f"{aviso} {_txt}"
            _grabar_i("periodo", _txt, tema=tema, opcion=_opcion, tipo=_tipo_final)
            return _resp_vaga(_txt, _tbl, _ops)

        def _resolver_i(tema, opcion, periodo, tipo):
            _tipo_final = tipo or _tipo_default_i(tema)
            _pregunta_concreta = _pregunta_concreta_vaga(tema, opcion, periodo or "")
            _pend_resolver = {
                "handler": "tema_vago", "tema": tema, "opcion": opcion,
                "grafico": True, "tipo_grafico": _tipo_final,
            }
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "respuesta": "",
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_int,
                pregunta_pendiente=_json_global.dumps(_pend_resolver, ensure_ascii=False),
            )
            return _pregunta_concreta, _pend_resolver

        # El usuario pidió ver el menú otra vez.
        if _es_pedir_opciones(pregunta):
            _txt, _tbl, _ops = _respuesta_opciones_grafico()
            _grabar_i("tema", _txt)
            return _resp_vaga(_txt, _tbl, _ops)

        # Todavía espera elegir el tema (1..7).
        if _fi == "tema":
            _tema_elegido = (_tema_grafico_desde_texto(pregunta)
                             or _detectar_tema_vago(pregunta))
            if not _tema_elegido:
                _txt, _tbl, _ops = _respuesta_opciones_grafico(
                    "No entendí, elige un número del 1 al 7")
                _grabar_i("tema", _txt)
                return _resp_vaga(_txt, _tbl, _ops)
            _tipo_elegido = (_detectar_tipo_grafico(pregunta) or _tipo_i
                             or _tipo_default_i(_tema_elegido))
            return _iniciar_tema_i(_tema_elegido, _tipo_elegido)

        # Ya hay tema: puede elegir subopción, dar el periodo o cambiar de tema.
        _tipo_actual = (_detectar_tipo_grafico(pregunta) or _tipo_i
                        or _tipo_default_i(_tema_i))
        _periodo_i = _periodo_en_respuesta_vago(pregunta)
        _opcion_sub = _opcion_submenu_grafico(_tema_i, pregunta)
        _tema_nombrado = (_tema_grafico_desde_texto(pregunta)
                          or _detectar_tema_vago(pregunta))
        _num_periodo = _periodo_desde_opcion(pregunta)
        if (_tema_nombrado and _tema_nombrado != _tema_i
                and not _opcion_sub and not _num_periodo):
            _nombre = _tema_nombrado.replace("_", " ")
            return _iniciar_tema_i(
                _tema_nombrado, _tipo_actual,
                aviso=f"Listo, cambiamos a {_nombre}.")

        if _fi == "subopcion":
            if not _opcion_sub:
                # Nombrar el mismo tema toma su opción principal; no se repite
                # la pregunta anterior ni se vuelve a ventas.
                if _tema_nombrado == _tema_i:
                    _opcion_sub = _GRAFICO_OPCION_DEFAULT.get(_tema_i)
                else:
                    _txt, _tbl, _ops = _respuesta_subopciones_grafico(_tema_i)
                    _aviso = ("No entendí, elige un número del 1 al "
                              + str(len(_GRAFICO_SUBOPCIONES[_tema_i])) + ".")
                    _grabar_i("subopcion", _aviso, tema=_tema_i, tipo=_tipo_actual)
                    return _resp_vaga(_aviso + " " + _txt, _tbl, _ops)
            if _opcion_sub in _GRAFICO_SIN_PERIODO:
                pregunta, _pend_vago = _resolver_i(
                    _tema_i, _opcion_sub, "", _tipo_actual)
            else:
                _txt, _tbl, _ops = _respuesta_periodo_grafico(_tema_i)
                _grabar_i("periodo", _txt, tema=_tema_i,
                          opcion=_opcion_sub, tipo=_tipo_actual)
                return _resp_vaga(_txt, _tbl, _ops)
        else:
            if not _periodo_i and not _num_periodo:
                _txt, _tbl, _ops = _respuesta_periodo_grafico(_tema_i)
                if _detectar_tipo_grafico(pregunta):
                    _aviso = ("Listo, el gráfico será en "
                              + ("barras horizontales" if _tipo_actual == "barras_h"
                                 else "líneas") + ".")
                else:
                    _aviso = "No entendí, elige una opción."
                _grabar_i("periodo", _aviso, tema=_tema_i,
                          opcion=_opcion_i, tipo=_tipo_actual)
                return _resp_vaga(_aviso + " " + _txt, _tbl, _ops)
            pregunta, _pend_vago = _resolver_i(
                _tema_i, _opcion_i or _GRAFICO_OPCION_DEFAULT.get(_tema_i),
                _periodo_i, _tipo_actual)

        _pend_intencion = None

    # ── Intención suelta de gráfico: se memoriza antes de preguntar el tema ────
    _conv_activa_ig = get_conversacion_activa(context["user_id"])
    if (not _pend_intencion and _es_solo_intencion_grafico(pregunta)
            and (_pedido_nuevo_detectado
                 or not (_conv_activa_ig and _conv_activa_ig.get("sql_generado")))):
        _txt_int, _tbl_int, _ops_int = _respuesta_opciones_grafico()
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "respuesta": _txt_int[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_int,
            pregunta_pendiente=_json_global.dumps({
                "handler": _PENDIENTE_INTENCION_GRAFICO_HANDLER,
                "tipo_grafico": _detectar_tipo_grafico(pregunta),
            }, ensure_ascii=False),
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _resp_vaga(_txt_int, _tbl_int, _ops_int)

    # ── Python-first: temas vagos ("ventas", "clientes", ...) antes de Gemini ─
    # El usuario solo nombró un tema: se pregunta qué quiere ver, sin filas ni
    # datos. La elección se guarda en pregunta_pendiente para el siguiente turno.
    import json as _json_vago
    _pend_raw_vago = (contexto_activo or {}).get("pregunta_pendiente")
    _pend_vago_leido = None
    if _pend_raw_vago:
        try:
            _cand_vago = _json_vago.loads(_pend_raw_vago)
            if (isinstance(_cand_vago, dict)
                    and _cand_vago.get("handler") == "tema_vago"):
                _pend_vago_leido = _cand_vago
        except (TypeError, ValueError):
            _pend_vago_leido = None
    # El flujo del gráfico ya puede haber dejado un pendiente resuelto arriba.
    if _pend_vago is None:
        _pend_vago = _pend_vago_leido

    _norm_vago = _re.sub(r"\s+", " ", _qt(pregunta).strip().lower())
    _es_reporte_vago = any(kw in _norm_vago for kw in _REPORTE_KEYWORDS)
    _ta_vago = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                if k != "reporte_conv"}

    def _guardar_turno_vago(texto_resp: str, pendiente: dict | None,
                            tema_resp: dict | None = None) -> None:
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "respuesta": (texto_resp or "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=tema_resp if tema_resp is not None else _ta_vago,
            pregunta_pendiente=(_json_vago.dumps(pendiente, ensure_ascii=False)
                                if pendiente else None),
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )

    # La intención de gráfico ya se resolvió arriba, en su propio flujo.

    _vago_resuelto = False
    _grafico_vago_resuelto = ""
    # Reporte/acción, pregunta completa o cambio de tema: el pendiente se descarta.
    # Si el pendiente ya trae un gráfico pedido, una frase como "dame los mejores
    # clientes" no debe descartarlo: solo añade el tema.
    # Un número suelto elige una opción del menú, NO cambia de tema: «ventas»
    # → «3» es «resumen de ventas de este mes», no «clientes».
    _tema_nuevo_vago = (None if _numero_opcion(pregunta, 7) is not None
                        else _detectar_tema_vago(pregunta))
    if _pend_vago and (
            _es_reporte_vago or accion
            or (_es_pregunta_completa_vaga(pregunta) and not _pend_vago.get("grafico"))
            or (_tema_nuevo_vago and _tema_nuevo_vago != _pend_vago.get("tema"))):
        upsert_contexto(context["user_id"], nuevo_turno=None,
                        tema_activo=_ta_vago, pregunta_pendiente=None)
        _pend_vago = None

    if _pend_vago:
        _grupo_pend = _pend_vago.get("tema")
        if _grupo_pend not in _VAGO_OPCIONES:
            _pend_vago = None
        elif _es_pedir_opciones(pregunta):
            _txt_ops, _tbl_ops, _ops_ops = _respuesta_opciones_vago(
                _grupo_pend, _periodo_en_respuesta_vago(pregunta) or "")
            _guardar_turno_vago(_txt_ops, _pend_vago)
            return _resp_vaga(_txt_ops, _tbl_ops, _ops_ops)
        else:
            _n_opcion = _numero_opcion(
                pregunta, len(_VAGO_OPCIONES.get(_grupo_pend, ())))
            _opcion_num = None
            # Un número del menú de periodo («3» = este mes) NO es la opción
            # temática con el mismo número («comparación»).
            if _n_opcion is not None and not _periodo_desde_opcion(pregunta):
                _opcion_num = _VAGO_OPCIONES[_grupo_pend][_n_opcion - 1][0]
            _opcion_vago = (_opcion_num or _pend_vago.get("opcion")
                            or _detectar_opcion_vago(pregunta, _grupo_pend))
            _periodo_vago = _periodo_en_respuesta_vago(pregunta)
            if _periodo_vago in ("mes_especifico", "rango"):
                _txt_extra = (
                    "¿Qué mes? (ej.: octubre)"
                    if _periodo_vago == "mes_especifico"
                    else "¿Del qué día al qué día? (ej.: del 1 al 15 de noviembre)"
                )
                _guardar_turno_vago(_txt_extra, {
                    "handler": "tema_vago", "tema": _grupo_pend,
                    "opcion": _opcion_vago,
                    "grafico": bool(_pend_vago.get("grafico")),
                    "tipo_grafico": _pend_vago.get("tipo_grafico") or "",
                })
                return _resp_vaga(_txt_extra)

            # Si en este turno pide "grafico de barras", actualiza el tipo sin
            # perder la intención de gráfico guardada en el turno anterior.
            _tipo_grafico_vago = (_detectar_tipo_grafico(pregunta)
                                  or _pend_vago.get("tipo_grafico") or "")
            _con_grafico_vago = bool(_pend_vago.get("grafico"))
            _validas_pend = {op for op, _, _ in _VAGO_OPCIONES[_grupo_pend]}

            # "de noviembre" (solo periodo) se entiende como resumen de ese periodo.
            if (not _opcion_vago and _periodo_vago
                    and "resumen" in _validas_pend):
                _opcion_vago = "resumen"

            if not _opcion_vago:
                _txt_ops, _tbl_ops, _ops_ops = _respuesta_opciones_vago(_grupo_pend)
                _txt_vago = "No entendí esa opción. " + _txt_ops
                _guardar_turno_vago(_txt_vago, {
                    "handler": "tema_vago", "tema": _grupo_pend,
                    "opcion": None, "confundido": True,
                })
                return _resp_vaga(_txt_vago, _tbl_ops, _ops_ops)

            if _grupo_pend == "ventas" and _opcion_vago == "credito":
                _resp_cr_vago = _respuesta_credito_pendiente_vago(
                    context, max_rows, start_time)
                _pend_cr_vago = _armar_pendiente_resultado(
                    _resp_cr_vago, ["tabla"],
                    sujeto="las ventas al crédito por cobrar", categoria="ventas")
                _guardar_turno_vago(_resp_cr_vago.get("respuesta", ""), _pend_cr_vago)
                return _resp_cr_vago

            _sin_periodo_vago = _opcion_vago in _VAGO_SIN_PERIODO.get(_grupo_pend, ())
            if not _periodo_vago and not _sin_periodo_vago:
                _txt_vago, _tbl_vago, _ops_vago = _pregunta_periodo_vago(
                    _grupo_pend, _opcion_vago)
                _guardar_turno_vago(_txt_vago, {
                    "handler": "tema_vago", "tema": _grupo_pend,
                    "opcion": _opcion_vago,
                    "grafico": _con_grafico_vago,
                    "tipo_grafico": _tipo_grafico_vago,
                })
                return _resp_vaga(_txt_vago, _tbl_vago, _ops_vago)

            if _grupo_pend == "clientes" and _opcion_vago == "mas_compran":
                _resp_top_vago = _respuesta_top_clientes_vago(
                    context, max_rows, start_time, _periodo_vago or "",
                    con_grafico=_con_grafico_vago,
                    tipo_grafico=_tipo_grafico_vago or "lineas",
                    limite=_detectar_limite_pedido(pregunta) or 10)
                _pend_top_vago = _resp_top_vago.get("pendiente_resultado") or _armar_pendiente_resultado(
                    _resp_top_vago, ["tabla", "comparacion"] if _con_grafico_vago
                    else ["tabla", "grafico", "comparacion"],
                    sujeto="los clientes que más compraron", categoria="clientes")
                _ta_top = {k: v for k, v in _ta_vago.items() if k != "reporte_conv"}
                _ta_top.update({
                    "categoria": "clientes", "sql": _resp_top_vago.get("sql") or "",
                    "periodo": _resp_top_vago.get("periodo") or "",
                    "periodo_etiqueta": _resp_top_vago.get("periodo_etiqueta") or "",
                    "fecha_inicio": _resp_top_vago.get("fecha_inicio") or "",
                    "fecha_fin": _resp_top_vago.get("fecha_fin") or "",
                    "idclientes": _resp_top_vago.get("idclientes") or [],
                })
                _guardar_turno_vago(_resp_top_vago.get("respuesta", ""),
                                    _pend_top_vago, tema_resp=_ta_top)
                return _resp_top_vago

            if _grupo_pend == "clientes" and _opcion_vago in ("nuevos", "total"):
                if _opcion_vago == "nuevos":
                    _rango_cn4 = _rango_desde_etiqueta(_periodo_vago)
                    if not _rango_cn4:
                        _txt_cn4, _tbl_cn4, _ops_cn4 = _respuesta_periodo_grafico("clientes")
                        _guardar_turno_vago(_txt_cn4, _pend_vago)
                        return _resp_vaga(_txt_cn4, _tbl_cn4, _ops_cn4)
                    _resp_cn4 = _respuesta_clientes_nuevos(
                        context, pregunta, _rango_cn4[0], _rango_cn4[1],
                        _rango_cn4[2], start_time, max_rows, _con_grafico_vago)
                else:
                    _resp_cn4 = _respuesta_clientes_tengo(
                        context, "cuantos clientes tengo", start_time)
                if (_con_grafico_vago and _resp_cn4.get("columnas")
                        and _resp_cn4.get("filas")):
                    _resp_cn4["mostrar"] = "grafico"
                    _resp_cn4["tiene_grafico"] = True
                    _resp_cn4["grafico_tipo"] = (
                        "lineas" if str(_tipo_grafico_vago).lower() in ("lineas", "lineal")
                        else "barras_h")
                    _resp_cn4["grafico_solicitado"] = True
                _ta_cn4 = _tema_activo_clientes_nuevos(_ta_vago, _resp_cn4)
                _pend_cn4 = _resp_cn4.get("pendiente_resultado") or _armar_pendiente_resultado(
                    _resp_cn4, ["tabla", "comparacion"] if _con_grafico_vago
                    else ["tabla", "grafico", "comparacion"],
                    sujeto="los clientes nuevos", categoria="clientes_nuevos")
                if _pend_cn4:
                    _guardar_turno_vago(_resp_cn4.get("respuesta", ""), _pend_cn4,
                                        tema_resp=_ta_cn4)
                return _resp_cn4

            if _grupo_pend == "ventas" and _opcion_vago == "productos":
                _resp_tp_vago = _respuesta_top_productos_vago(
                    context, max_rows, start_time, _periodo_vago or "",
                    limite=_detectar_limite_pedido(pregunta) or 10)
                _pend_tp_vago = _armar_pendiente_resultado(
                    _resp_tp_vago, ["tabla", "grafico", "comparacion"],
                    sujeto="los productos más vendidos", categoria="productos")
                _guardar_turno_vago(_resp_tp_vago.get("respuesta", ""), _pend_tp_vago)
                return _resp_tp_vago

            pregunta = _pregunta_concreta_vaga(
                _grupo_pend, _opcion_vago, _periodo_vago or "")
            _guardar_turno_vago("", None)
            _pend_vago = None
            _vago_resuelto = True
            # La petición de gráfico se hizo antes de concretar la pregunta;
            # conservarla aquí evita que se pierda al reescribir el texto.
            _grafico_vago_resuelto = _tipo_grafico_vago or "lineas"

    # ── Año completo (hasta hoy), con tabla mensual y gráfico si se pidió ─────
    # Se coloca después del flujo vagos para que "gráfico → ventas → todo el año"
    # llegue aquí con la intención de gráfico ya resuelta.
    if (_es_anio(pregunta) and not accion
            and (not _es_reporte_vago or _es_resumen(pregunta))
            and not _es_clientes_nuevos(pregunta_original)):
        _con_grafico_anual = bool(
            _grafico_vago_resuelto
            or any(k in _qt(pregunta_original).lower() for k in (
                "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
        )
        return _respuesta_resumen_anual(
            context, pregunta, max_rows, start_time, _con_grafico_anual)

    # Ranking de clientes: «compró más» va por MONTO; «hizo más compras»
    # va por NÚMERO de compras. Sin periodo en la frase se reutiliza el
    # periodo activo (el usuario sigue hablando de los mismos datos).
    _rank_mc = (_es_ranking_clientes(pregunta_original)
                or ("monto" if _es_mejores_clientes(pregunta_original) else None))
    if (not _pend_vago and not _vago_resuelto and not accion
            and not _es_reporte_vago and _rank_mc):
        _per_mc = _periodo_en_respuesta_vago(pregunta)
        if not _per_mc:
            _ta_rank = ((contexto_activo or {}).get("tema_activo") or {})
            _per_mc = (_ta_rank.get("periodo_etiqueta")
                       or _ta_rank.get("periodo") or None)
        if not _per_mc:
            _txt_mc, _tbl_mc, _ops_mc = _pregunta_periodo_vago(
                "clientes", "mas_compran")
            _guardar_turno_vago(_txt_mc, {
                "handler": "tema_vago", "tema": "clientes", "opcion": "mas_compran",
            })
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
        _ta_mc = {k: v for k, v in _ta_vago.items() if k != "reporte_conv"}
        _ta_mc.update({
            "categoria": "clientes", "sql": _resp_mc.get("sql") or "",
            "periodo": _resp_mc.get("periodo") or "",
            "periodo_etiqueta": _resp_mc.get("periodo_etiqueta") or "",
            "fecha_inicio": _resp_mc.get("fecha_inicio") or "",
            "fecha_fin": _resp_mc.get("fecha_fin") or "",
            "idclientes": _resp_mc.get("idclientes") or [],
        })
        _guardar_turno_vago(_resp_mc.get("respuesta", ""), _pend_mc,
                            tema_resp=_ta_mc)
        return _resp_mc

    # ── Python-first: top de productos (antes del menú de temas vagos) ────────
    # «dime los productos mas vendidos» sin periodo debe resolverse siempre aquí
    # con SQL fijo: este mes hasta hoy, top 10 numerado y sin tabla completa.
    _TOP_PRODUCTOS_RE = _re.compile(
        r"\b(?:productos?d?\s+(?:mas|m[aá]s)\s+vendid\w*"
        r"|(?:mas|m[aá]s)\s+vendid\w*\s+(?:productos?d?|art[ií]culos?)"
        r"|top\s+(?:de\s+)?productos?d?"
        r"|productos?d?\s+top)\b",
        _re.IGNORECASE,
    )
    if (not accion and not _es_reporte_vago
            and _TOP_PRODUCTOS_RE.search(_norm_vago)):
        _resp_tp_directa = _respuesta_top_productos_vago(
            context, max_rows, start_time, _periodo_en_respuesta_vago(pregunta) or "",
            limite=_detectar_limite_pedido(pregunta_original) or 10)
        _pend_tp_directa = _armar_pendiente_resultado(
            _resp_tp_directa, ["tabla", "grafico", "comparacion"],
            sujeto="los productos más vendidos", categoria="productos")
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_tp_directa.get("respuesta", "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_vago,
            pregunta_pendiente=(_json_global.dumps(_pend_tp_directa, ensure_ascii=False)
                                if _pend_tp_directa else None),
        )
        return _resp_tp_directa

    # ── Python-first: ventas por vendedor (no implementado aún) ────────────
    if (not accion and not _es_reporte_vago
            and _es_vendedor(pregunta_original)):
        return {
            "success": True, "tipo_respuesta": "consulta",
            "respuesta": (
                "Por ahora no tengo el reporte de ventas por vendedor. "
                "Puedo mostrarte las ventas por cliente, por producto o por marca. "
                "¿Cuál prefieres?\n\n"
                "1. Por cliente\n2. Por producto\n3. Por marca"
            ),
            "mostrar": "texto", "mostrar_tabla": False,
            "ofrecer_reporte": False, "sugerencia": None,
            "puede_generar_reporte": False, "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0, "totales": {},
            "tiene_grafico": False, "tarjetas": [], "log_id": None,
        }

    if (not _pend_vago and not _vago_resuelto and not accion
            and not _es_reporte_vago):
        _tema_vago = _detectar_tema_vago(pregunta)
        if _tema_vago:
            _txt_vago, _tbl_vago, _ops_vago = _respuesta_opciones_vago(_tema_vago)
            _guardar_turno_vago(_txt_vago, {
                "handler": "tema_vago", "tema": _tema_vago, "opcion": None,
            })
            return _resp_vaga(_txt_vago, _tbl_vago, _ops_vago)

    # ── Python-first: crédito pendiente y top productos (sin Gemini) ────────
    if (not accion and not _es_reporte_vago and not _pend_vago
            and _es_credito_pendente(pregunta)):
        _resp_cr_directa = _respuesta_credito_pendiente_vago(
            context, max_rows, start_time)
        _pend_cr_directa = _armar_pendiente_resultado(
            _resp_cr_directa, ["tabla"],
            sujeto="las ventas al crédito por cobrar", categoria="ventas")
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_cr_directa.get("respuesta", "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_vago,
            pregunta_pendiente=(_json_global.dumps(_pend_cr_directa, ensure_ascii=False)
                                if _pend_cr_directa else None),
        )
        return _resp_cr_directa

    # ── Python-first: notas de crédito emitidas (documen='NCR') ─────────────
    if (not accion and not _es_reporte_vago and not _pend_vago
            and _es_nc_emitida(pregunta)):
        _resp_nc = _respuesta_nc_emitida_vago(
            context, max_rows, start_time,
            _periodo_en_respuesta_vago(pregunta) or "", pregunta)
        _pend_nc = _armar_pendiente_resultado(
            _resp_nc, ["tabla"],
            sujeto="las notas de crédito emitidas", categoria="ventas")
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "resumen": _resp_nc.get("respuesta", "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_vago,
            pregunta_pendiente=(_json_global.dumps(_pend_nc, ensure_ascii=False)
                                if _pend_nc else None),
        )
        return _resp_nc

    # ── Python-first: cobranzas (ingreso + detcajaing) ───────────────────────
    if (not accion and not _es_reporte_vago and not _pend_vago
            and _es_cobranza(pregunta)):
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
            pregunta_pendiente=(_json_global.dumps(_pend_cob, ensure_ascii=False)
                                if _pend_cob else None),
        )
        return _resp_cob

    # ── Python-first: periodos simples (sin llamar a Gemini) ────────────────
    # Preguntas fijas reconocidas: hoy, esta semana, este mes, mes pasado y
    # meses concretos. SQL determinista, filtro de sucursal y tope de hoy.
    _per_simple = _detectar_periodo_simple(pregunta)
    _ps_conteo = bool(_RE_CONTEO_VENTAS.match(_qt(pregunta.strip())))
    if (_per_simple and not accion
            and (_RE_PERIODO_SIMPLE.match(_qt(pregunta.strip())) or _ps_conteo
                 or _RE_PERIODO_SIMPLE_ULTIMOS.search(pregunta))):
        _ps_ini, _ps_fin, _ps_etq, _ps_gran = _per_simple
        from .temas.periodos import msg_periodo_sin_datos as _msg_psd
        _ps_sin = _msg_psd(context, "ventas", _ps_ini, _ps_fin)
        if _ps_sin:
            return {
                "success": True, "tipo_respuesta": "conversacion",
                "respuesta": _ps_sin, "mostrar": "texto",
                "mostrar_tabla": False, "puede_generar_reporte": False,
                "columnas": [], "filas": [], "total_filas": 0,
                "pregunta": "", "tarjetas": [], "tiene_grafico": False,
            }
        _ps_sql = _sql_periodo_simple(_ps_ini, _ps_fin, context, max_rows)
        try:
            _ps_cols, _ps_rows = _revalidar_y_ejecutar(_ps_sql, context, max_rows, pregunta)
            # B.7 – Periodo que recién empieza (hoy=lunes o hoy=día 1)
            if not _ps_rows and _ps_gran in ("semana", "mes") and _ps_ini == date.today():
                from datetime import timedelta as _td_b7
                import calendar as _cal_b7
                _hoy_b7 = date.today()
                if _ps_gran == "semana":
                    _prev_ini = _hoy_b7 - _td_b7(days=7)
                    _prev_fin = _hoy_b7 - _td_b7(days=1)
                    _prev_etq = "la semana pasada"
                    _per_nombre = "La semana"
                else:
                    _m_b7 = _hoy_b7.month - 1 or 12
                    _y_b7 = _hoy_b7.year if _hoy_b7.month > 1 else _hoy_b7.year - 1
                    _prev_ini = date(_y_b7, _m_b7, 1)
                    _prev_fin = date(_y_b7, _m_b7, _cal_b7.monthrange(_y_b7, _m_b7)[1])
                    _prev_etq = "el mes pasado"
                    _per_nombre = "El mes"
                try:
                    _sql_prev = _sql_periodo_simple(_prev_ini, _prev_fin, context, 1)
                    with connection.cursor() as _cur_b7:
                        _cur_b7.execute(
                            "SELECT ROUND(COALESCE(SUM(f.total),0),2) FROM factura f "
                            "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL') "
                            f"AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()"
                            + (f" AND f.idsucursal = {int(context['sucursal_id'])}"
                               if not context.get('is_admin') and context.get('sucursal_id') else ""),
                            [_prev_ini.isoformat(), _prev_fin.isoformat()]
                        )
                        _prev_total = float((_cur_b7.fetchone() or (0,))[0] or 0)
                    if _prev_total > 0:
                        _hoy_b7_txt = (f"lunes {_hoy_b7:%d/%m}" if _ps_gran == "semana"
                                       else f"{_hoy_b7:%d/%m}")
                        _prev_dates_b7 = f"{_prev_ini:%d/%m}–{_prev_fin:%d/%m}"
                        _msg_b7 = (
                            f"{_per_nombre} recién empieza ({_hoy_b7_txt}), "
                            f"aún no hay ventas registradas. "
                            f"{_prev_etq.capitalize()} ({_prev_dates_b7}) "
                            f"vendimos **S/ {_prev_total:,.2f}**. "
                            "¿Quieres verlo en tabla o comparar con periodos anteriores?"
                        )
                    else:
                        _hoy_b7_txt = (f"lunes {_hoy_b7:%d/%m}" if _ps_gran == "semana"
                                       else f"{_hoy_b7:%d/%m}")
                        _msg_b7 = (
                            f"{_per_nombre} recién empieza ({_hoy_b7_txt}), "
                            f"aún no hay ventas registradas. "
                            "¿Quieres consultar otro periodo?"
                        )
                except Exception:
                    _msg_b7 = (
                        f"{_per_nombre} recién empieza, aún no hay ventas registradas. "
                        "¿Quieres consultar otro periodo?"
                    )
                return _resp_vaga(_msg_b7)
            _ps_tot = calcular_totales_y_kpis(_ps_cols, _ps_rows)
            _ps_cat = "financiero"
            _ps_resp = _fallback_texto_natural(
                pregunta, _ps_cols, _ps_rows, _ps_tot, _ps_cat, "", context=context
            )
            _ps_resp = _limpiar_texto_respuesta(_ps_resp, pregunta, len(_ps_rows))
            if _ps_conteo:
                _ps_resp = _texto_conteo_ventas(
                    _ps_cols, _ps_rows, _ps_ini, _ps_fin, _ps_etq)
            _ps_tarjetas = _construir_tarjetas("ventas", _ps_cols, _ps_rows, _ps_tot)
            _ps_grafico = bool(
                _grafico_vago_resuelto
                or any(k in _qt(pregunta_original).lower() for k in (
                    "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
            )
            _ps_tipo_grafico = (_grafico_vago_resuelto
                                or ("lineas" if "linea" in _qt(pregunta_original).lower()
                                    else "barras"))
            _ps_elapsed = round((time.time() - start_time) * 1000, 2)
            _ps_log = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_ps_sql, estado="OK", filas_devueltas=len(_ps_rows),
                tiempo_ejecucion_ms=_ps_elapsed, categoria=_ps_cat,
                explicacion=f"ventas de {_ps_etq} por día en la sucursal",
                resumen=_ps_resp,
            )
            if _ps_rows and _ps_log and _ps_log > 0:
                crear_conversacion(context["user_id"], _ps_log)
            _ta_ps = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                      if k != "reporte_conv"}
            _pend_ps = _armar_pendiente_resultado(
                {"respuesta": _ps_resp, "columnas": _ps_cols, "filas": _ps_rows,
                 "total_filas": len(_ps_rows), "totales": _ps_tot, "log_id": _ps_log},
                ["tabla", "grafico", "comparacion"],
                sujeto=f"las ventas de {_ps_etq}", categoria=_ps_cat)
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _ps_resp[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo={**_ta_ps, "categoria": _ps_cat, "sql": _ps_sql,
                             "fecha_inicio": str(_ps_ini), "fecha_fin": str(_ps_fin),
                             "periodo_etiqueta": _ps_etq, "granularidad": _ps_gran,
                             "columnas": _ps_cols, "filas_devueltas": len(_ps_rows),
                             "grafico_tipo": _ps_tipo_grafico if _ps_grafico else "ninguno",
                             "grafico_activo": bool(_ps_grafico and _ps_rows)},
                pregunta_pendiente=(_json_global.dumps(_pend_ps, ensure_ascii=False)
                                    if _pend_ps else None),
            )
            return {
                "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
                "pendiente_resultado": _pend_ps,
                "explicacion": f"Ventas de {_ps_etq} por día", "respuesta": _ps_resp,
                "mostrar": "grafico" if _ps_grafico else "texto",
                "mostrar_tabla": _ps_grafico, "ofrecer_reporte": False,
                "sugerencia": None, "puede_generar_reporte": bool(_ps_rows),
                "plantilla_disponible": None,
                "sql": _ps_sql if context["is_admin"] else None,
                "columnas": _ps_cols, "filas": _ps_rows, "total_filas": len(_ps_rows),
                "tiempo_ms": _ps_elapsed, "sucursal": context["sucursal_nombre"],
                "max_rows_alcanzado": len(_ps_rows) >= max_rows,
                "totales": _ps_tot, "tiene_grafico": _ps_grafico,
                "grafico_tipo": _ps_tipo_grafico if _ps_grafico else "ninguno",
                "grafico_solicitado": _ps_grafico, "opciones": None,
                "log_id": _ps_log,
                "columnas_opcionales": [], "preguntas_relacionadas": [],
                "tarjetas": _ps_tarjetas,
            }
        except Exception as _e_ps:
            logger.warning("Python-first periodo simple falló, siguiendo a Gemini: %s", _e_ps)

    # ── Python-first: "últimas N ventas/compras/clientes" ────────────────────
    # SQL determinista: el filtro de sucursal va como literal porque sql_guard
    # no acepta marcadores %s para verificar el aislamiento de no-admin.
    _m_ultimas = _RE_ULTIMAS_N.match(_qt(pregunta.strip()))
    if _m_ultimas:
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

    # ── Pre-checks Python (cancelar / plantilla) antes de llamar a Gemini ────
    _norm_pre = pregunta.strip().lower().rstrip(".")

    _ta_cancel_check = (contexto_activo or {}).get("tema_activo") or {}
    if _norm_pre in _CANCELAR and (conv or _ta_cancel_check.get("reporte_conv")):
        if conv:
            actualizar_conversacion(conv["id"], estado="cancelado")
        if "reporte_conv" in _ta_cancel_check:
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo={k: v for k, v in _ta_cancel_check.items() if k != "reporte_conv"},
                            pregunta_pendiente=None)
        return {
            "success": True,
            "tipo_respuesta": "cancelado",
            "respuesta": "Entendido, cancelé el reporte. ¿En qué más puedo ayudarte?",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": conv["log_id"] if conv else None,
        }

    # ── Parte 2: descarga y plantillas por texto (después de la vista previa) ──
    def _resp_texto_p2(texto: str, log_id=None) -> dict:
        return {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": texto,
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False,
            "log_id": log_id,
        }

    def _diseno_conv_p2(conversacion: dict) -> dict | None:
        if not conversacion.get("diseno_json"):
            return None
        try:
            return _json.loads(conversacion["diseno_json"])
        except Exception:
            return None

    _ta_p2 = (contexto_activo or {}).get("tema_activo") or {}
    _pendiente_nombre_pt = _ta_p2.get("guardar_plantilla_pendiente")

    # (a) Flujo de guardado de plantilla: confirmación → nombre → guardado
    # El guardado de plantilla tiene prioridad aunque quede estado de wizard activo.
    if isinstance(_pendiente_nombre_pt, dict):
        _log_pt_actual = conv["log_id"] if conv else None
        _nombre_pt = pregunta.strip().strip('"«»').strip()[:60]
        _norm_pt = _qt(_nombre_pt.lower())
        if not _nombre_pt or any(w in _norm_pt for w in ("cancela", "cancelar", "olvidalo")):
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in _ta_p2.items()
                             if k != "guardar_plantilla_pendiente"},
                pregunta_pendiente=None,
            )
            return _resp_texto_p2("No guardé la plantilla. Dime «guárdalo como plantilla» si quieres intentarlo de nuevo.",
                                  _log_pt_actual)
        _afirma_pt = _norm_pt in (_AFIRMATIVAS_RESPONDIDO | _AFIRMATIVAS_VISTAPREVIA)
        if _afirma_pt and not _pendiente_nombre_pt.get("solicitado_nombre"):
            # El usuario confirmó: ahora sí pedimos el nombre (flujo tras "en excel").
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta,
                             "respuesta": "¿Qué nombre le pongo a la plantilla?"},
                tema_activo={**_ta_p2, "guardar_plantilla_pendiente": {
                    **_pendiente_nombre_pt, "solicitado_nombre": True}},
                pregunta_pendiente=None,
            )
            return _resp_texto_p2("¿Qué nombre le pongo a la plantilla?", _log_pt_actual)
        _diseno_guardar = dict(_pendiente_nombre_pt.get("diseno") or {})
        _diseno_guardar["titulo"] = _nombre_pt
        _id_pt = guardar_o_actualizar_plantilla(
            user_id=context["user_id"],
            categoria=_pendiente_nombre_pt.get("categoria") or "",
            firma=_pendiente_nombre_pt.get("firma") or "",
            nombre=_limpiar_titulo_plantilla(_nombre_pt),
            diseno=_diseno_guardar,
            pregunta=_pendiente_nombre_pt.get("pregunta") or "",
        )
        upsert_contexto(
            context["user_id"], nuevo_turno=None,
            tema_activo={k: v for k, v in _ta_p2.items()
                         if k != "guardar_plantilla_pendiente"},
            pregunta_pendiente=None,
        )
        _msg_pt = (f"Guardé la plantilla «{_nombre_pt}». Puedes usarla diciendo «usa mi plantilla {_nombre_pt}»."
                   if _id_pt and _id_pt > 0
                   else "No pude guardar la plantilla. Inténtalo de nuevo.")
        return _resp_texto_p2(_msg_pt, _log_pt_actual)

    # (b) "guárdalo como plantilla" → pedir el nombre
    _pide_guardar_pt = any(k in _qt(pregunta.lower()) for k in (
        "guarda lo como plantilla", "guardalo como plantilla",
        "guardar como plantilla", "guárdalo como plantilla",
        "guarda como plantilla", "salvalo como plantilla",
    ))
    if (_pide_guardar_pt and conv and conv.get("estado") in ("vista_previa", "generado")
            and not isinstance(_ta_p2.get("reporte_conv"), dict)):
        _cols_pt = []
        try:
            _log_pt = get_log_by_id(conv["log_id"])
            if _log_pt:
                _cols_pt, _ = _revalidar_y_ejecutar(_log_pt["sql_generado"], context, max_rows)
        except Exception:
            _cols_pt = []
        if not _cols_pt:
            _cols_pt = list((_diseno_conv_p2(conv) or {}).get("columnas") or [])
        _diseno_pt = _diseno_conv_p2(conv) or diseno_por_defecto(
            "", _cols_pt, conv.get("explicacion") or ""
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta,
                         "respuesta": "¿Qué nombre le pongo a la plantilla?"},
            tema_activo={**_ta_p2, "guardar_plantilla_pendiente": {
                "firma": "|".join(sorted(_cols_pt)),
                "categoria": _log_pt.get("categoria") or "" if _log_pt else "",
                "diseno": _diseno_pt,
                "pregunta": _log_pt.get("pregunta") or "" if _log_pt else "",
                "solicitado_nombre": True,
            }},
            pregunta_pendiente=None,
        )
        return _resp_texto_p2("¿Qué nombre le pongo a la plantilla?", conv["log_id"])

    # (c) "usa mi plantilla X" → aplicar el diseño guardado a la consulta activa
    _pide_usar_pt = any(k in _qt(pregunta.lower()) for k in (
        "usa mi plantilla", "usar mi plantilla", "usa la plantilla",
        "usar la plantilla", "usa mi reporte guardado",
    ))
    if _pide_usar_pt and not isinstance(_ta_p2.get("reporte_conv"), dict):
        _lista_usar = listar_plantillas(context["user_id"])
        _tn_usar = _qt(pregunta.lower())
        _nombre_bus = _tn_usar.split("plantilla", 1)[-1].split("reporte guardado", 1)[-1]
        _nombre_bus = _nombre_bus.strip().strip('"«».,').strip()
        _coinc = [
            p for p in _lista_usar
            if (not _nombre_bus
                or _qt((p.get("nombre") or "").lower()) == _qt(_nombre_bus.lower())
                or _qt(_nombre_bus.lower()) in _qt((p.get("nombre") or "").lower()))
        ]
        if not _coinc:
            _msg = ("No encontré esa plantilla. Di «mis plantillas» para ver las que tienes guardadas."
                    if _lista_usar else
                    "No tienes plantillas guardadas todavía. Di «guárdalo como plantilla» después de generar un reporte.")
            return _resp_texto_p2(_msg, conv["log_id"] if conv else None)
        if len(_coinc) > 1:
            _nombres = ", ".join(f"«{p['nombre']}»" for p in _coinc)
            return _resp_texto_p2(f"Hay varias plantillas que coinciden: {_nombres}. Escribe el nombre exacto.",
                                  conv["log_id"] if conv else None)
        if not conv or conv.get("estado") not in ("vista_previa", "generado"):
            return _resp_texto_p2(
                f"Encontré la plantilla «{_coinc[0]['nombre']}». Haz una consulta de datos y luego dime «usa mi plantilla {_coinc[0]['nombre']}»."
            )
        _pt_elegida = _coinc[0]
        try:
            _log_upt = get_log_by_id(conv["log_id"])
            _cols_upt, _rows_upt = _revalidar_y_ejecutar(
                _log_upt["sql_generado"], context, max_rows
            )
            _cols_upe, _rows_upe, _ = _enriquecer_filas(
                _log_upt.get("categoria") or "", _cols_upt, _rows_upt,
                sucursal_id=context.get("sucursal_id"),
                is_admin=context.get("is_admin", False),
            )
        except Exception as _e_upt:
            logger.error("usa_plantilla: no se pudo re-ejecutar: %s", _e_upt)
            return _resp_texto_p2("No pude aplicar la plantilla. Intenta de nuevo.", conv["log_id"])
        _diseno_upt = dict(_pt_elegida.get("diseno") or {})
        actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_upt)
        _tot_upt = calcular_totales_y_kpis(_cols_upe, _rows_upe)
        _cls_upt = _TIPOS_REPORTE.get(_log_upt.get("categoria") or "", ReporteFinanciero)
        _hall_upt = _cls_upt().hallazgos(_cols_upe, _rows_upe) if _rows_upe else ""
        _vista_upt = construir_vista_previa(_diseno_upt, _cols_upe, _rows_upe, _tot_upt, _hall_upt)
        _vista_upt["tipo_grafico"] = _diseno_upt.get("tipo_grafico", "ninguno")
        return {
            "success": True, "tipo_respuesta": "vista_previa",
            "respuesta": f"Apliqué la plantilla «{_pt_elegida['nombre']}». Puedes descargarla en PDF o Excel desde la vista previa.",
            "vista_previa": _vista_upt, "puede_generar_reporte": False,
            "sugerencia": None, "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": len(_rows_upe),
            "totales": {}, "tiene_grafico": _vista_upt["tipo_grafico"] != "ninguno",
            "log_id": conv["log_id"], "reporte_conv_vp": True,
        }

    # (d) "en pdf", "en excel", "pdf sin gráfico", "excel solo la tabla", "descárgalo"
    _desc_p2 = _intencion_descarga(pregunta)
    if (_desc_p2 and conv and conv.get("estado") in ("vista_previa", "generado")
            and not isinstance(_ta_p2.get("reporte_conv"), dict)):
        if _desc_p2["ambiguo"]:
            _ta_amb = dict(_ta_p2)
            if _desc_p2["grafico"] is not None:
                _ta_amb["preferencia_grafico"] = _desc_p2["grafico"]
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_amb, pregunta_pendiente=None)
            return _resp_texto_p2("¿En PDF o Excel?", conv["log_id"])
        _log_d = get_log_by_id(conv["log_id"])
        if not _log_d:
            return _resp_texto_p2("No encontré los datos de ese reporte. Haz la consulta de nuevo.",
                                  conv["log_id"])
        try:
            _cols_d, _rows_d = _revalidar_y_ejecutar(_log_d["sql_generado"], context, max_rows)
        except Exception as _e_d:
            logger.error("descarga_por_texto: re-ejecución falló: %s", _e_d)
            return _resp_texto_p2("No pude recuperar los datos. Intenta de nuevo.", conv["log_id"])
        _diseno_d = _diseno_conv_p2(conv)
        _modelo_d = (_modelo_reporte_desde_texto(pregunta)
                     or _ta_p2.get("modelo_reporte")
                     or (_diseno_d or {}).get("modelo"))
        _diseno_d = _aplicar_modelo_a_diseno(_diseno_d, _modelo_d, _desc_p2["grafico"])
        _grafico_gen_d = _desc_p2["grafico"]
        if _modelo_d == "listado":
            _grafico_gen_d = False  # el listado es solo tabla: sin totales ni gráfico
        try:
            _archivos_d = _generar_archivos_reporte(
                _log_d, context, _cols_d, _rows_d, max_rows,
                diseno=_diseno_d, incluir_grafico=_grafico_gen_d,
            )
        except Exception as _e_gen:
            logger.error("descarga_por_texto: generación falló: %s", _e_gen)
            return _resp_texto_p2("No pude generar el archivo. Intenta de nuevo.", conv["log_id"])
        actualizar_conversacion(conv["id"], estado="generado", diseno=_diseno_d)
        _con_grafico = _desc_p2["grafico"]
        if _modelo_d == "listado":
            _con_grafico = False
        if _con_grafico is None:
            _con_grafico = _ta_p2.get("preferencia_grafico")
        if _con_grafico is None:
            _con_grafico = bool(
                (_diseno_d.get("secciones") or {}).get("grafico")
                and _diseno_d.get("tipo_grafico") not in (None, "", "ninguno")
            )
        if "preferencia_grafico" in _ta_p2:
            upsert_contexto(
                context["user_id"], nuevo_turno=None,
                tema_activo={k: v for k, v in _ta_p2.items() if k != "preferencia_grafico"},
                pregunta_pendiente=None,
            )
        _fmt = _desc_p2["formato"]
        _pref = "pdf" if _fmt == "pdf" else "excel"
        _pref_salida = f"{_pref}_grafico" if _con_grafico else _pref
        _archivo_d = {
            f"{_pref_salida}_url": _archivos_d.get(f"{_pref_salida}_url"),
            f"{_pref_salida}_nombre": _archivos_d.get(f"{_pref_salida}_nombre"),
        }
        _etiqueta = "PDF" if _fmt == "pdf" else "Excel"
        _detalle = " con gráfico" if _con_grafico else " sin gráfico"
        # Marcar el guardado como pendiente ANTES de responder: el bloque posterior
        # era inalcanzable y hacía que «sí» cayera en el flujo de generar_reporte.
        try:
            _ta_pt_desc = dict(_ta_p2)
            _ta_pt_desc["guardar_plantilla_pendiente"] = {
                "firma": "|".join(sorted(_cols_d)),
                "nombre": _limpiar_titulo_plantilla(
                    _diseno_d.get("titulo") or _log_d.get("explicacion") or "Reporte"
                ),
                "categoria": _log_d.get("categoria") or "",
                "pregunta": _log_d.get("pregunta") or "",
                "diseno": _diseno_d,
                "solicitado_nombre": False,
            }
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_ta_pt_desc, pregunta_pendiente=None)
        except Exception as _e_pt_desc:
            logger.warning("descarga_por_texto: no se pudo marcar plantilla pendiente: %s", _e_pt_desc)
        return {
            "success": True, "tipo_respuesta": "reporte_generado",
            "respuesta": f"Listo, aquí tienes el {_etiqueta}{_detalle}. ¿Quieres guardarlo como plantilla?",
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": _con_grafico,
            "log_id": conv["log_id"],
            "solicitar_guardar_plantilla": True,
            "plantilla_data": {
                "firma": "|".join(sorted(_cols_d)),
                "nombre": _limpiar_titulo_plantilla(
                    _diseno_d.get("titulo") or _log_d.get("explicacion") or "Reporte"
                ),
                "categoria": _log_d.get("categoria") or "",
                "pregunta": _log_d.get("pregunta") or "",
                "diseno": _diseno_d,
            },
            **_archivo_d,
        }

    # ── Máquina de estados: creación conversacional de reporte (B1→B5) ──────────
    _rc_tema_sm = (contexto_activo or {}).get("tema_activo") or {}
    _rc_conv_sm = _rc_tema_sm.get("reporte_conv") if isinstance(_rc_tema_sm, dict) else None
    if isinstance(_rc_conv_sm, dict):
        _rc_paso_sm = _rc_conv_sm.get("paso", "")
        _rc_norm_sm = _qt(pregunta.strip().lower())

        _RC_PRINC = {
            "ventas":    "Fecha, Tipo, Número, Cliente, Total",
            "compras":   "Fecha, Proveedor, Total",
            "clientes":  "Nombre, Apellidos",
            "inventario":"Producto, Unidad, Stock actual",
        }
        _RC_OPC_LABEL = {
            "ventas":    ["Vendedor", "RUC cliente", "Forma de pago", "IGV"],
            "compras":   ["IGV", "Serie y número"],
            "clientes":  ["RUC", "Dirección", "Teléfono"],
            "inventario":["Stock mínimo", "Último costo", "Fecha vencimiento"],
        }
        _RC_OPC_MAP = {
            "ventas": {
                "vendedor":    ["vendedor", "vende"],
                "ruc_cliente": ["ruc"],
                "forma_pago":  ["forma de pago", "forma pago", "pago"],
                "igv":         ["igv"],
            },
            "compras": {
                "igv_compra":   ["igv"],
                "serie_numero": ["serie", "numero"],
            },
            "clientes": {
                "ruc":       ["ruc"],
                "direccion": ["direccion"],
                "telefono":  ["telefono", "celular"],
            },
            "inventario": {
                "stockmin":          ["minimo", "stock minimo"],
                "ultcosto":          ["costo", "ultimo costo"],
                "fecha_vencimiento": ["vencimiento", "fecha vencimiento"],
            },
        }

        def _rc_log_sm():
            log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado="", estado="OK", categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )

        _RC_OPC_DESC = _OPCIONALES_TABLA
        _B1_TABLA_OPC = {
            "columnas": ["Tipo", "Qué incluye"],
            "filas": [
                ["Ventas",    "Facturas y boletas emitidas"],
                ["Compras",   "Compras a proveedores"],
                ["Clientes",  "Directorio de clientes"],
                ["Inventario","Stock de productos"],
            ],
        }

        def _rc_resp_sm(texto, tabla_opciones=None, reporte_conv_vp=False):
            _rc_log_sm()
            r = {
                "success": True, "tipo_respuesta": "conversacion", "respuesta": texto,
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None, "columnas": [], "filas": [],
                "total_filas": 0, "totales": {}, "tiene_grafico": False, "log_id": None,
            }
            if tabla_opciones is not None:
                r["tabla_opciones"] = tabla_opciones
            if reporte_conv_vp:
                r["reporte_conv_vp"] = True
            return r

        # ── Cancelación desde cualquier paso de la máquina de estados ───────
        if any(_rc_norm_sm == w or _rc_norm_sm.startswith(w + " ")
               for w in ("cancela", "cancelar", "olvidalo", "olvídalo", "olvida")):
            _tema_sin_rc_cx = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_tema_sin_rc_cx, pregunta_pendiente=None)
            return _rc_resp_sm("Entendido, cancelé la creación del reporte. ¿En qué más puedo ayudarte?")

        # ── B0: confirmar reuso de tema activo ───────────────────────────────
        if _rc_paso_sm == "B0":
            _si_b0 = any(w in _rc_norm_sm for w in ("si", "sí", "dale", "ese", "eso", "ese mismo", "si quiero"))
            _tipo_b0 = None
            if any(w in _rc_norm_sm for w in ("venta", "ventas", "factura", "boleta")):
                _tipo_b0 = "ventas"
            elif any(w in _rc_norm_sm for w in ("compra", "compras", "proveedor")):
                _tipo_b0 = "compras"
            elif any(w in _rc_norm_sm for w in ("cliente", "clientes")):
                _tipo_b0 = "clientes"
            elif any(w in _rc_norm_sm for w in ("inventario", "stock", "producto", "articulo")):
                _tipo_b0 = "inventario"
            if _si_b0 and conv:
                # Generar vista_previa desde conv existente
                try:
                    _cols_b0, _rows_b0 = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
                except Exception as _e_b0:
                    logger.error("reporte_conv/B0: re-ejecución falló: %s", _e_b0)
                    return _rc_resp_sm("No pude recuperar los datos. Intenta de nuevo.")
                _cols_b0_enr, _rows_b0_enr, _opc_b0 = [], [], []
                if _cols_b0:
                    _cols_b0_enr, _rows_b0_enr, _opc_b0 = _enriquecer_filas(
                        conv.get("categoria") or "", _cols_b0, _rows_b0,
                        sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
                _diseno_b0 = diseno_por_defecto(conv.get("categoria") or "", _cols_b0_enr, conv.get("explicacion") or "")
                _diseno_b0 = _aplicar_modelo_a_diseno(
                    _diseno_b0, _rc_tema_sm.get("modelo_reporte")
                )
                actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_b0)
                _totales_b0  = calcular_totales_y_kpis(_cols_b0_enr, _rows_b0_enr)
                _cls_b0      = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
                _hall_b0     = _cls_b0().hallazgos(_cols_b0_enr, _rows_b0_enr) if _rows_b0_enr else ""
                _vista_b0    = construir_vista_previa(_diseno_b0, _cols_b0_enr, _rows_b0_enr, _totales_b0, _hall_b0)
                _vista_b0["tipo_grafico"] = _diseno_b0.get("tipo_grafico", "ninguno")
                _tema_sin_b0 = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
                upsert_contexto(context["user_id"], nuevo_turno=None,
                                tema_activo=_tema_sin_b0, pregunta_pendiente=None)
                _n_b0 = f"{len(_rows_b0_enr)} registros" if _rows_b0_enr else "sin resultados"
                _rc_log_sm()
                return {
                    "success": True, "tipo_respuesta": "vista_previa",
                    "reporte_conv_vp": True,
                    "respuesta": (f"Aquí tienes la vista previa ({_n_b0})."
                                  " Puedes descargarla en PDF o Excel desde la vista previa."),
                    "vista_previa": _vista_b0, "puede_generar_reporte": False,
                    "sugerencia": None, "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": len(_rows_b0_enr),
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"], "columnas_opcionales": _opc_b0,
                }
            elif _tipo_b0:
                # Usuario especificó tipo directamente → saltar a B2
                _opc_b0_desc = _RC_OPC_DESC.get(_tipo_b0, {})
                _resp_b2_b0 = (
                    f"Reporte de {_tipo_b0}. Columnas fijas: {_RC_PRINC[_tipo_b0]}.\n\n"
                    "Columnas opcionales:\n"
                    + "".join(f"• {k}\n" for k in _opc_b0_desc)
                    + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
                )
                _opc_b0_tbl = {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[k, v] for k, v in _opc_b0_desc.items()]} if _opc_b0_desc else None
                _new_rc_b0t = {**_rc_conv_sm, "paso": "B2", "tipo_reporte": _tipo_b0}
                upsert_contexto(context["user_id"],
                                nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b2_b0},
                                tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b0t},
                                pregunta_pendiente=None)
                return _rc_resp_sm(_resp_b2_b0, tabla_opciones=_opc_b0_tbl)
            else:
                # "no" u otro → mostrar tabla B1
                _b0_b1_resp = (
                    "¿Qué tipo de reporte quieres?\n\n"
                    "• Ventas\n• Compras\n• Clientes\n• Inventario\n\n"
                    "Escribe el tipo que quieres."
                )
                upsert_contexto(context["user_id"],
                                nuevo_turno={"pregunta": pregunta, "respuesta": _b0_b1_resp},
                                tema_activo={**_rc_tema_sm, "reporte_conv": {"paso": "B1"}},
                                pregunta_pendiente=None)
                return _rc_resp_sm(_b0_b1_resp, tabla_opciones=_B1_TABLA_OPC)

        # ── B1: detectar tipo ─────────────────────────────────────────────────
        if _rc_paso_sm == "B1":
            _rc_tipo_det = None
            if any(w in _rc_norm_sm for w in ("venta", "ventas", "factura", "facturas", "boleta", "boletas")):
                _rc_tipo_det = "ventas"
            elif any(w in _rc_norm_sm for w in ("compra", "compras", "proveedor", "proveedores")):
                _rc_tipo_det = "compras"
            elif any(w in _rc_norm_sm for w in ("cliente", "clientes")):
                _rc_tipo_det = "clientes"
            elif any(w in _rc_norm_sm for w in ("inventario", "stock", "producto", "productos", "articulo", "articulos")):
                _rc_tipo_det = "inventario"
            if not _rc_tipo_det:
                return _rc_resp_sm("No reconocí el tipo. Escribe ventas, compras, clientes o inventario.")
            _opc_b1_desc = _RC_OPC_DESC.get(_rc_tipo_det, {})
            _resp_b2 = (
                f"Reporte de {_rc_tipo_det}. Columnas fijas: {_RC_PRINC[_rc_tipo_det]}.\n\n"
                "Columnas opcionales:\n"
                + "".join(f"• {k}\n" for k in _opc_b1_desc)
                + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
            )
            _opc_b1_tbl = {"columnas": ["Columna", "Para qué sirve"],
                           "filas": [[k, v] for k, v in _opc_b1_desc.items()]} if _opc_b1_desc else None
            _new_rc_b1 = {**_rc_conv_sm, "paso": "B2", "tipo_reporte": _rc_tipo_det}
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b2},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b1},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_b2, tabla_opciones=_opc_b1_tbl)

        # ── B2: columnas opcionales ───────────────────────────────────────────
        elif _rc_paso_sm == "B2":
            _rc_tipo_b2 = _rc_conv_sm.get("tipo_reporte", "ventas")
            # Ayuda: re-mostrar opciones si el usuario pregunta cuáles hay
            if any(w in _rc_norm_sm for w in (
                "que columnas", "cuales columnas", "que hay", "que puedo", "cuales son",
                "opciones", "que tengo", "dime las", "cuales", "que columna",
            )):
                _opc_b2_desc = _RC_OPC_DESC.get(_rc_tipo_b2, {})
                _opc_b2_tbl = {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[k, v] for k, v in _opc_b2_desc.items()]} if _opc_b2_desc else None
                return _rc_resp_sm(
                    "Columnas opcionales:\n"
                    + "".join(f"• {k}\n" for k in _opc_b2_desc)
                    + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna».",
                    tabla_opciones=_opc_b2_tbl,
                )
            _ningun_b2 = any(w in _rc_norm_sm for w in (
                "ninguna", "ninguno", "no", "sin", "solo", "las de siempre", "asi esta bien", "asi bien"))
            _cols_add_b2 = []
            if not _ningun_b2:
                for _key_b2, _syns_b2 in (_RC_OPC_MAP.get(_rc_tipo_b2) or {}).items():
                    if any(s in _rc_norm_sm for s in _syns_b2):
                        _cols_add_b2.append(_key_b2)
            _key_label_b2 = {k: list(_RC_OPC_DESC.get(_rc_tipo_b2, {}).keys())[i]
                              for i, k in enumerate((_RC_OPC_MAP.get(_rc_tipo_b2) or {}).keys())}
            if _cols_add_b2:
                _readable_add = [_key_label_b2.get(c, c) for c in _cols_add_b2]
                _add_str = (", ".join(_readable_add[:-1]) + " y " + _readable_add[-1]
                            if len(_readable_add) > 1 else _readable_add[0])
                _cols_conf_b2 = f"Tu reporte tendrá: {_RC_PRINC[_rc_tipo_b2]}, {_add_str}.\n\n"
            else:
                _cols_conf_b2 = ""
            if _rc_tipo_b2 in ("clientes", "inventario"):
                _new_rc_b2 = {**_rc_conv_sm, "paso": "B5", "cols_adicionales": _cols_add_b2,
                               "fecha_inicio": None, "fecha_fin": None, "label_periodo": "sin filtro de fecha"}
                _resp_next = _cols_conf_b2 + "¿Quieres gráfico de barras, línea o sin gráfico?"
            else:
                _new_rc_b2 = {**_rc_conv_sm, "paso": "B4", "cols_adicionales": _cols_add_b2}
                _resp_next = _cols_conf_b2 + "¿De qué período? (ejemplo: noviembre, esta semana, del 1 al 15 de diciembre)"
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_next},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b2},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_next)

        # ── B4: período ───────────────────────────────────────────────────────
        elif _rc_paso_sm == "B4":
            _per_b4 = _parsear_periodo_libre(pregunta)
            if not _per_b4:
                return _rc_resp_sm(
                    "No reconocí el período. Dímelo así: \"noviembre\", \"esta semana\" o \"del 1 al 20 de noviembre\"."
                )
            _new_rc_b4 = {
                **_rc_conv_sm, "paso": "B5",
                "fecha_inicio": _per_b4["inicio"], "fecha_fin": _per_b4["fin"],
                "label_periodo": _per_b4["label"],
            }
            _resp_b5 = f"Período: {_per_b4['label']}.\n¿Quieres gráfico de barras, línea, comparación o sin gráfico?"
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b5},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b4},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_b5)

        # ── B5: gráfico → SQL → vista_previa ──────────────────────────────────
        elif _rc_paso_sm == "B5":
            _grafico_b5 = None
            if any(w in _rc_norm_sm for w in ("barra", "barras")):
                _grafico_b5 = "barras"
            elif any(w in _rc_norm_sm for w in ("linea", "lineas", "lineal")):
                _grafico_b5 = "lineas"
            elif any(w in _rc_norm_sm for w in ("comparacion", "comparar", "compara")):
                _grafico_b5 = "comparacion"
            elif any(w in _rc_norm_sm for w in ("ninguno", "ninguna", "sin", "no")):
                _grafico_b5 = "ninguno"
            if _grafico_b5 is None:
                return _rc_resp_sm("¿Gráfico de barras, línea, comparación o sin gráfico?")

            _rc_tipo_b5 = _rc_conv_sm.get("tipo_reporte", "ventas")
            _rc_fi_b5   = _rc_conv_sm.get("fecha_inicio")
            _rc_ff_b5   = _rc_conv_sm.get("fecha_fin")
            _rc_lbl_b5  = _rc_conv_sm.get("label_periodo", "")
            _rc_add_b5  = _rc_conv_sm.get("cols_adicionales", [])
            _rc_is_adm  = context.get("is_admin", False)
            _rc_suc_id  = context.get("sucursal_id")
            _rc_par     = []
            _rc_opcionales_b5 = []

            if _rc_tipo_b5 == "ventas":
                _rc_sel = [
                    "DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS fecha",
                    "f.documen AS tipo_comprobante",
                    "CONCAT(f.serie, '-', LPAD(f.numero, 8, '0')) AS numero_comprobante",
                    "CONCAT(c.nombre, ' ', COALESCE(c.apellidos,'')) AS cliente",
                    "f.total",
                ]
                _rc_frm = ["FROM factura f", "LEFT JOIN clientes c ON c.idcliente = f.idcliente"]
                _rc_whe = ["WHERE f.estado != 'ANU'", "  AND f.documen IN ('FAC', 'BOL')"]
                if "vendedor" in _rc_add_b5:
                    _rc_sel.append("p.nombre AS vendedor")
                    _rc_frm.append("LEFT JOIN personal p ON p.idpersonal = f.idvende")
                if "ruc_cliente" in _rc_add_b5:
                    _rc_sel.append("c.ruc AS ruc_cliente")
                if "forma_pago" in _rc_add_b5:
                    _rc_sel.append("CASE WHEN f.clasepago='CON' THEN 'Contado' ELSE 'Crédito' END AS forma_pago")
                if "igv" in _rc_add_b5:
                    _rc_sel.append("f.igvt AS igv")
                if _rc_fi_b5 and _rc_ff_b5:
                    _rc_whe.append("  AND f.fecha BETWEEN %s AND %s")
                    _rc_par += [_rc_fi_b5, _rc_ff_b5]
                if not _rc_is_adm and _rc_suc_id:
                    _rc_whe.append("  AND f.idsucursal = %s")
                    _rc_par.append(_rc_suc_id)
                _rc_sql_b5 = ("SELECT " + ",\n       ".join(_rc_sel) + "\n"
                               + "\n".join(_rc_frm) + "\n" + "\n".join(_rc_whe)
                               + "\nORDER BY f.fecha ASC LIMIT 500")
                _rc_cat_b5 = "financiero"

            elif _rc_tipo_b5 == "compras":
                # Se traen también las columnas opcionales para que el editor
                # pueda mostrarlas después sin volver a consultar la BD.
                _rc_sel = [
                    "DATE_FORMAT(cp.fecemi, '%%d/%%m/%%Y') AS fecha",
                    "pr.razonsocial AS proveedor",
                    "cp.total",
                    "cp.igv AS igv",
                    "CONCAT(cp.serie, '-', LPAD(cp.numero, 8, '0')) AS numero_comprobante",
                ]
                _rc_frm = ["FROM compras cp", "LEFT JOIN proveedor pr ON pr.idprovee = cp.idprovee"]
                _rc_whe = ["WHERE cp.estado != 'ANU'"]
                _rc_opcionales_b5 = []
                if "igv_compra" not in _rc_add_b5:
                    _rc_opcionales_b5.append("igv")
                if "serie_numero" not in _rc_add_b5:
                    _rc_opcionales_b5.append("numero_comprobante")
                if _rc_fi_b5 and _rc_ff_b5:
                    _rc_whe.append("  AND cp.fecemi BETWEEN %s AND %s")
                    _rc_par += [_rc_fi_b5, _rc_ff_b5]
                if not _rc_is_adm and _rc_suc_id:
                    _rc_whe.append("  AND cp.idsucursal = %s")
                    _rc_par.append(_rc_suc_id)
                _rc_sql_b5 = ("SELECT " + ",\n       ".join(_rc_sel) + "\n"
                               + "\n".join(_rc_frm) + "\n" + "\n".join(_rc_whe)
                               + "\nORDER BY cp.fecemi ASC LIMIT 500")
                _rc_cat_b5 = "compras"

            elif _rc_tipo_b5 == "clientes":
                _rc_sel = ["c.nombre", "c.apellidos"]
                if "ruc" in _rc_add_b5:
                    _rc_sel.append("c.ruc")
                if "direccion" in _rc_add_b5:
                    _rc_sel.append("c.direccion")
                if "telefono" in _rc_add_b5:
                    _rc_sel.append("c.telefono")
                _rc_sql_b5 = "SELECT " + ", ".join(_rc_sel) + "\nFROM clientes c\nORDER BY c.nombre LIMIT 500"
                _rc_cat_b5 = "clientes"

            else:  # inventario
                _rc_sel = ["a.nombre AS producto", "a.unidad", "a.saldo AS stock_actual"]
                if "stockmin" in _rc_add_b5:
                    _rc_sel.append("a.stockmin AS stock_minimo")
                if "ultcosto" in _rc_add_b5:
                    _rc_sel.append("a.ultcosto AS ultimo_costo")
                if "fecha_vencimiento" in _rc_add_b5:
                    _rc_sel.append("a.fecha_vencimiento")
                _rc_sql_b5 = "SELECT " + ", ".join(_rc_sel) + "\nFROM articulos a\nORDER BY a.nombre LIMIT 500"
                _rc_cat_b5 = "inventario"

            try:
                with connection.cursor() as _cur_b5:
                    _cur_b5.execute(_rc_sql_b5, _rc_par)
                    _cols_b5 = [d[0] for d in _cur_b5.description]
                    _rows_b5 = [list(r) for r in _cur_b5.fetchall()]
            except Exception as _e_b5:
                logger.error("reporte_conv/B5 tipo=%s: %s", _rc_tipo_b5, _e_b5)
                return _rc_resp_sm("Hubo un problema al consultar los datos. Intenta de nuevo.")

            _rc_elapsed_b5 = round((time.time() - start_time) * 1000, 2)
            _rc_rc_b5 = len(_rows_b5)

            # Sustituir %s por valores literales y %% → % para que el SQL guardado
            # pueda ser re-validado y re-ejecutado sin params en editar_tabla.
            _rc_sql_b5_log = _rc_sql_b5
            for _pv_b5 in _rc_par:
                _repl_b5 = f"'{_pv_b5}'" if isinstance(_pv_b5, str) else str(_pv_b5)
                _rc_sql_b5_log = _rc_sql_b5_log.replace('%s', _repl_b5, 1)
            _rc_sql_b5_log = _rc_sql_b5_log.replace('%%', '%')

            _rc_log_id_b5 = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_rc_sql_b5_log, estado="OK", categoria=_rc_cat_b5,
                tiempo_ejecucion_ms=_rc_elapsed_b5,
                explicacion=f"Reporte de {_rc_tipo_b5} - {_rc_lbl_b5}",
                resumen=f"{_rc_rc_b5} registros",
            )
            _rc_conv_id_b5 = -1
            if _rc_rc_b5 > 0 and _rc_log_id_b5 and _rc_log_id_b5 > 0:
                _rc_conv_id_b5 = crear_conversacion(context["user_id"], _rc_log_id_b5)

            _titulo_b5 = (f"{_rc_tipo_b5.capitalize()} – {_rc_lbl_b5} – {context.get('sucursal_nombre', '')}"
                          if _rc_lbl_b5 else f"Reporte de {_rc_tipo_b5}")
            _diseno_b5 = diseno_por_defecto(_rc_cat_b5, _cols_b5, _titulo_b5)
            _diseno_b5["tipo_grafico"] = _grafico_b5 if _grafico_b5 != "ninguno" else "ninguno"
            _secs_b5 = dict(_diseno_b5.get("secciones") or {})
            _secs_b5["grafico"] = (_grafico_b5 != "ninguno")
            _diseno_b5["secciones"] = _secs_b5
            _diseno_b5["periodo"] = {
                "inicio": str(_rc_fi_b5) if _rc_fi_b5 else None,
                "fin": str(_rc_ff_b5) if _rc_ff_b5 else None,
                "label": _rc_lbl_b5,
            }
            _diseno_b5["sucursal"] = context.get("sucursal_nombre", "")
            # Se guarda el tipo real para que un cambio de gráfico por chat
            # sepa si debe reconstruir la comparación del periodo anterior.
            _diseno_b5["tipo_reporte"] = _rc_tipo_b5
            _diseno_b5 = _aplicar_modelo_a_diseno(
                _diseno_b5,
                _rc_tema_sm.get("modelo_reporte") or _rc_conv_sm.get("modelo_reporte"),
            )
            if _rc_conv_id_b5 > 0:
                actualizar_conversacion(_rc_conv_id_b5, estado="vista_previa", diseno=_diseno_b5)
            _totales_b5   = calcular_totales_y_kpis(_cols_b5, _rows_b5)
            _cls_b5       = _TIPOS_REPORTE.get(_rc_cat_b5, ReporteFinanciero)
            _hallazgos_b5 = _cls_b5().hallazgos(_cols_b5, _rows_b5) if _rows_b5 else ""
            _vista_b5     = construir_vista_previa(_diseno_b5, _cols_b5, _rows_b5, _totales_b5, _hallazgos_b5)
            _vista_b5["tipo_grafico"] = _diseno_b5.get("tipo_grafico", _grafico_b5)
            # Periodo para gráfico de comparación en frontend
            try:
                from datetime import date as _date_cls
                _days_b5 = (_date_cls.fromisoformat(str(_rc_ff_b5)) - _date_cls.fromisoformat(str(_rc_fi_b5))).days + 1
            except Exception:
                _days_b5 = 0
            _vista_b5["periodo_inicio"] = str(_rc_fi_b5) if _rc_fi_b5 else None
            _vista_b5["periodo_fin"]    = str(_rc_ff_b5) if _rc_ff_b5 else None
            _lbl_tipo_b5 = str(_rc_lbl_b5 or "").lower()
            _inicio_mes_b5 = bool(_rc_fi_b5 and str(_rc_fi_b5).endswith("-01"))
            if "mes" in _lbl_tipo_b5 or _inicio_mes_b5 or _days_b5 >= 28:
                _vista_b5["periodo_tipo"] = "mes"
            else:
                _vista_b5["periodo_tipo"] = "semana"

            # Serie completa del periodo (no solo las 5 filas de la tarjeta),
            # agrupada por día, para que el gráfico se dibuje en vista previa,
            # editor y después de "listo". El mismo helper se usa cuando el
            # usuario cambia el gráfico por chat ("ahora en barras", etc.).
            if _grafico_b5 != "ninguno":
                _serie_b5 = _construir_serie_grafico(
                    _cols_b5, _rows_b5, context, _rc_tipo_b5,
                    _rc_fi_b5, _rc_ff_b5, _vista_b5["periodo_tipo"],
                )
                if _serie_b5:
                    _vista_b5["serie_grafico"] = _serie_b5
                    _comp_b5 = _serie_b5.get("comparacion")
                    if _comp_b5:
                        # La vista previa consume esta comparación directamente;
                        # el frontend ya no debe inventar la del mes anterior.
                        if _vista_b5["periodo_tipo"] == "mes" and _rc_fi_b5 and _rc_ff_b5:
                            try:
                                from datetime import datetime as _dt_lbl
                                _ini_lbl = _dt_lbl.strptime(str(_rc_fi_b5), "%Y-%m-%d").date()
                                _fin_lbl = _dt_lbl.strptime(str(_rc_ff_b5), "%Y-%m-%d").date()
                                _fechas_ant_lbl = (_comp_b5.get("anterior") or {}).get("fechas") or []
                                _fin_ant_lbl = (
                                    _dt_lbl.strptime(_fechas_ant_lbl[-1], "%d/%m/%Y").date()
                                    if _fechas_ant_lbl else _ini_lbl
                                )
                                _comp_b5["label_actual"] = (
                                    f"{_MESES_NOMBRE[_ini_lbl.month - 1].capitalize()} "
                                    f"(al {_fin_lbl.day:02d}/{_fin_lbl.month:02d})"
                                )
                                _comp_b5["label_anterior"] = (
                                    f"{_MESES_NOMBRE[_fin_ant_lbl.month - 1]} "
                                    f"(al {_fin_ant_lbl.day:02d}/{_fin_ant_lbl.month:02d})"
                                )
                            except Exception:
                                pass
                        _vista_b5["comparacion"] = _comp_b5

            _tema_sin_rc = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_tema_sin_rc, pregunta_pendiente=None)

            _n_b5 = f"{_rc_rc_b5} registros" if _rc_rc_b5 else "sin resultados"
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": (f"Aquí tienes el reporte de {_rc_tipo_b5} ({_n_b5})."
                              " Puedes descargarlo en PDF o Excel desde la vista previa."),
                "vista_previa": _vista_b5,
                "puede_generar_reporte": False,
                "sugerencia": None, "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": _rc_rc_b5,
                "totales": {}, "tiene_grafico": _grafico_b5 != "ninguno",
                "log_id": _rc_log_id_b5, "columnas_opcionales": _rc_opcionales_b5,
            }

    # ── Detección temprana de "crear reporte" (sin llamar a Gemini) ───────────
    _norm_reporte = _re.sub(r"\s+", " ", _qt(pregunta).strip().lower())
    _pide_reporte = any(kw in _norm_reporte for kw in _REPORTE_KEYWORDS)
    _pide_reporte_con_conv = False
    _modelo_detectado = _modelo_reporte_desde_texto(pregunta)
    _m_cat_reporte_check = _RE_REPORTE_CATEGORIA.match(pregunta)

    # (b1) Sinónimos sueltos con categoría: entran a la máquina conversada en B2
    # (tipo ya conocido), en vez de convertirse en una consulta suelta.
    _m_sinonimo_suelto = (
        _m_cat_reporte_check
        and (_m_cat_reporte_check.group("tipo") or "").lower() in _REPORTE_SINONIMOS_SUELTOS
        and not (_m_cat_reporte_check.group("resto") or "").strip(" .!,")
    )
    if _m_sinonimo_suelto:
        _cat_sin = _m_cat_reporte_check.group("categoria").lower().rstrip("s")
        if _cat_sin in ("venta", "factura", "boleta", "comprobante", "producto"):
            _tipo_sin = "ventas" if _cat_sin != "producto" else "inventario"
        elif _cat_sin == "compra":
            _tipo_sin = "compras"
        elif _cat_sin == "cliente":
            _tipo_sin = "clientes"
        else:
            _tipo_sin = "inventario"
        _princ_sin = {
            "ventas": "Fecha, Tipo, Número, Cliente, Total",
            "compras": "Fecha, Proveedor, Total",
            "clientes": "Nombre, Apellidos",
            "inventario": "Producto, Unidad, Stock actual",
        }[_tipo_sin]
        _opc_sin_desc = _OPCIONALES_TABLA[_tipo_sin]
        _opc_sin = list(_opc_sin_desc)
        _resp_sin = (
            f"Reporte de {_tipo_sin}. Columnas fijas: {_princ_sin}.\n\n"
            "Columnas opcionales:\n"
            + "".join(f"• {c}\n" for c in _opc_sin)
            + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
        )
        _ta_sin = (contexto_activo or {}).get("tema_activo") or {}
        _rc_sin = {"paso": "B2", "tipo_reporte": _tipo_sin}
        if _modelo_detectado:
            _rc_sin["modelo_reporte"] = _modelo_detectado
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_sin},
            tema_activo={**_ta_sin, "reporte_conv": _rc_sin},
            pregunta_pendiente=None,
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return {
            "success": True, "tipo_respuesta": "conversacion", "respuesta": _resp_sin,
            "tabla_opciones": {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[c, v] for c, v in _opc_sin_desc.items()]},
            "puede_generar_reporte": False, "sugerencia": None,
            "plantilla_disponible": None, "columnas": [], "filas": [],
            "total_filas": 0, "totales": {}, "tiene_grafico": False, "log_id": None,
        }

    # «hazme un reporte con eso / con lo anterior»: prepara la vista previa del
    # resultado que ya está en pantalla, sin volver a preguntar el tipo.
    _pide_reporte_con_eso = bool(_pide_reporte and conv
        and conv.get("estado") in ("respondido", "vista_previa", "generado")
        and _re.search(r"\b(?:con eso|con esto|con lo anterior|con el resultado|del resultado)\b",
                       _norm_reporte))

    if _pide_reporte_con_eso:
        # (a) Hay conv activa y categoría explícita: reutilizar conv
        _pide_reporte_con_conv = True
    elif (_pide_reporte and conv
            and conv.get("estado") in ("respondido", "vista_previa", "generado")
            and _m_cat_reporte_check):
        # (a) Hay conv activa y categoría explícita: reutilizar conv
        _pide_reporte_con_conv = True
        if _modelo_detectado:
            _ta_actual_a = (contexto_activo or {}).get("tema_activo") or {}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo={**_ta_actual_a, "modelo_reporte": _modelo_detectado},
                            pregunta_pendiente=None)
    elif (_pide_reporte and conv
          and conv.get("estado") in ("respondido", "vista_previa", "generado")
          and not _m_cat_reporte_check):
        # Antes: preguntaba "¿Quieres el reporte de...?" (tarjeta vieja). Ahora va al flujo nuevo.
        from .temas.documentos import respuesta_menu as _respuesta_menu_doc
        _ta_actual_a2 = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                         if k != "reporte_conv"}
        upsert_contexto(context["user_id"], nuevo_turno=None,
                        tema_activo=_ta_actual_a2, pregunta_pendiente=None)
        _rmenu_a2 = _respuesta_menu_doc()
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _rmenu_a2
    elif _pide_reporte and not conv:
        _m_cat_reporte = _m_cat_reporte_check
        if _m_cat_reporte:
            # (b) Sin conversación pero con categoría: quitar el prefijo y
            # ejecutar esa consulta por el cauce normal.
            _cat_reporte = _m_cat_reporte.group("categoria").lower()
            _cat_reporte_sing = _cat_reporte.rstrip("s")
            _resto_reporte = (_m_cat_reporte.group("resto") or "").strip()
            _base_reporte = _REPORTE_CATEGORIAS_SING.get(_cat_reporte_sing, _cat_reporte)
            pregunta = (_base_reporte + (" " + _resto_reporte if _resto_reporte else "")).strip()
            _norm_pre = pregunta.strip().lower().rstrip(".")
            if _modelo_detectado:
                _ta_actual_b = (contexto_activo or {}).get("tema_activo") or {}
                upsert_contexto(
                    context["user_id"], nuevo_turno=None,
                    tema_activo={**_ta_actual_b, "modelo_reporte": _modelo_detectado},
                    pregunta_pendiente=None,
                )
        else:
            # (c) Sin conversación ni categoría: B1 — tabla de tipos disponibles.
            _b1_resp = (
                "¿Qué tipo de reporte quieres?\n\n"
                "• Ventas: Facturas y boletas emitidas\n"
                "• Compras: Compras a proveedores\n"
                "• Clientes: Directorio de clientes\n"
                "• Inventario: Stock de productos\n\n"
                "Escribe el tipo que quieres."
            )
            _ta_actual_b1 = (contexto_activo or {}).get("tema_activo") or {}
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta, "respuesta": _b1_resp},
                tema_activo={**_ta_actual_b1, "reporte_conv": {"paso": "B1"},
                             **({"modelo_reporte": _modelo_detectado} if _modelo_detectado else {})},
                pregunta_pendiente=None,
            )
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado="",
                estado="OK",
                categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": _b1_resp,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": None,
                "tabla_opciones": {
                    "columnas": ["Tipo", "Qué incluye"],
                    "filas": [
                        ["Ventas",     "Facturas y boletas emitidas"],
                        ["Compras",    "Compras a proveedores"],
                        ["Clientes",   "Directorio de clientes"],
                        ["Inventario", "Stock de productos"],
                    ],
                },
            }
    elif not conv:
        # (c, continuación) El usuario responde solo la categoría.
        _m_cat_suelta = _RE_CATEGORIA_SUELTA.match(pregunta)
        if _m_cat_suelta:
            _cat_suelta = _m_cat_suelta.group("categoria").lower()
            pregunta = _REPORTE_CATEGORIAS_SING.get(_cat_suelta.rstrip("s"), _cat_suelta)
            _norm_pre = pregunta.strip().lower().rstrip(".")

    _entender_tipo_pre = "generar_reporte" if _pide_reporte_con_conv else None
    if conv and conv.get("estado") == "respondido":
        _plantilla_id_pre = conv.get("plantilla_id")
        if _plantilla_id_pre and _norm_pre in _USAR_PLANTILLA:
            _plantilla_usp = get_plantilla_by_id(context["user_id"], _plantilla_id_pre)
            if _plantilla_usp:
                try:
                    _cols_usp, _rows_usp = _revalidar_y_ejecutar(
                        conv["sql_generado"], context, max_rows
                    )
                except Exception as _e_usp:
                    logger.error("usar_plantilla: re-ejecución falló conv_id=%s: %s", conv["id"], _e_usp)
                    return {"success": False, "error": "No se pudo recuperar los datos.", "status_code": 500}
                _diseno_usp = dict(_plantilla_usp["diseno"])
                _cols_dis = _diseno_usp.get("columnas") or []
                _cols_validas = [c for c in _cols_dis if c in _cols_usp]
                _cols_quitadas = [c for c in _cols_dis if c not in _cols_usp]
                _diseno_usp["columnas"] = _cols_validas if _cols_validas else list(_cols_usp)
                _orden_usp = _diseno_usp.get("orden")
                if _orden_usp and isinstance(_orden_usp, dict) and _orden_usp.get("columna") not in _cols_usp:
                    _diseno_usp["orden"] = None
                _diseno_usp["encabezados"] = {
                    k: v for k, v in (_diseno_usp.get("encabezados") or {}).items() if k in _cols_usp
                }
                actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_usp)
                _totales_usp = calcular_totales_y_kpis(_cols_usp, _rows_usp)
                _cls_usp = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
                _hallazgos_usp = _cls_usp().hallazgos(_cols_usp, _rows_usp) if _rows_usp else ""
                _cols_usp, _rows_usp, _opcionales_usp = _enriquecer_filas(
                    conv.get("categoria") or "", _cols_usp, _rows_usp,
                    sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
                _vista_usp = construir_vista_previa(_diseno_usp, _cols_usp, _rows_usp, _totales_usp, _hallazgos_usp)
                _vista_usp["tipo_grafico"] = _diseno_usp.get("tipo_grafico", "ninguno")
                _aviso_usp = ""
                if _cols_quitadas:
                    _nombres_q = [
                        (_diseno_usp.get("encabezados") or {}).get(c) or formatear_encabezado(c)
                        for c in _cols_quitadas
                    ]
                    _aviso_usp = f" (columnas no disponibles: {', '.join(_nombres_q)})"
                return {
                    "success": True,
                    "tipo_respuesta": "vista_previa",
                    "respuesta": (
                        f"Usé el diseño de «{_plantilla_usp['nombre']}» con los datos actualizados"
                        f"{_aviso_usp}. ¿Quieres cambiar algo o genero el reporte?"
                    ),
                    "vista_previa": _vista_usp,
                    "puede_generar_reporte": False,
                    "sugerencia": None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [],
                    "total_filas": len(_rows_usp),
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"],
                    "columnas_opcionales": _opcionales_usp,
                }
        if _plantilla_id_pre and _norm_pre in _NUEVO_DISENO:
            _entender_tipo_pre = "generar_reporte"
        # Las afirmativas sueltas ("sí", "dale", "ok") ya NO abren la tarjeta
        # antigua de reporte: ese camino reutilizaba el SQL de la conversación
        # anterior y mostraba datos stale. La tarjeta solo sale del flujo
        # explícito de creación/edición de reporte (reporte_conv / B0..B5).
    elif conv and conv.get("estado") == "vista_previa" and _norm_pre in _AFIRMATIVAS_VISTAPREVIA:
        _entender_tipo_pre = "generar_reporte"

    if _entender_tipo_pre == "generar_reporte":
        if _pide_reporte_con_conv or conv["estado"] == "respondido":
            try:
                cols_vp, rows_vp = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("pre-check/generar_reporte/eleccion_tipo: conv_id=%s: %s", conv["id"], _e)
                cols_vp, rows_vp = [], []
            cols_vp_enr, rows_vp_enr, _opcionales_vp = [], [], []
            if cols_vp:
                cols_vp_enr, rows_vp_enr, _opcionales_vp = _enriquecer_filas(
                    conv.get("categoria") or "", cols_vp, rows_vp,
                    sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
            # Las plantillas solo se aplican cuando el usuario las pide
            # explícitamente; un reporte «con eso» usa siempre el diseño estándar.
            _plantilla_ec = None
            _diseno_vp = diseno_por_defecto(conv.get("categoria") or "", cols_vp_enr, conv.get("explicacion") or "")
            actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_vp)
            _totales_vp = calcular_totales_y_kpis(cols_vp_enr, rows_vp_enr)
            _cls_vp = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_vp = _cls_vp().hallazgos(cols_vp_enr, rows_vp_enr) if rows_vp_enr else ""
            _vista_vp = construir_vista_previa(_diseno_vp, cols_vp_enr, rows_vp_enr, _totales_vp, _hall_vp)
            _vista_vp["tipo_grafico"] = _diseno_vp.get("tipo_grafico", "ninguno")
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "respuesta": "Aquí tienes la vista previa. Puedes descargarla en PDF o Excel desde la vista previa.",
                "vista_previa": _vista_vp,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": {"id": _plantilla_ec["id"], "nombre": _plantilla_ec["nombre"]} if _plantilla_ec else None,
                "columnas": [], "filas": [],
                "total_filas": len(rows_vp_enr),
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
                "columnas_opcionales": _opcionales_vp,
            }
        elif conv["estado"] == "vista_previa":
            log_gen = get_log_by_id(conv["log_id"])
            if not log_gen:
                return {"success": False, "error": "No se encontró el registro original.", "status_code": 404}
            try:
                cols_gen, rows_gen = _revalidar_y_ejecutar(log_gen["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("pre-check/generar_reporte/vista_previa: conv_id=%s: %s", conv["id"], _e)
                return {"success": False, "error": "No se pudo recuperar los datos para el reporte.", "status_code": 500}
            _diseno_cg = None
            if conv.get("diseno_json"):
                try:
                    _diseno_cg = _json.loads(conv["diseno_json"])
                except Exception as _e_dj:
                    logger.warning("pre-check/generar_reporte: diseno_json inválido: %s", _e_dj)
            if columnas_config:
                _diseno_cg = _diseno_cg or diseno_por_defecto(
                    log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
                )
                _diseno_cg["columnas"] = [item["key"] for item in columnas_config]
                _diseno_cg["encabezados"] = {
                    item["key"]: item["etiqueta"]
                    for item in columnas_config
                    if item.get("etiqueta") and item["etiqueta"] != formatear_encabezado(item["key"])
                }
            archivos = _generar_archivos_reporte(log_gen, context, cols_gen, rows_gen, max_rows, diseno=_diseno_cg)
            actualizar_conversacion(conv["id"], estado="generado")
            _firma_cg = "|".join(sorted(cols_gen))
            _diseno_cg_save = _diseno_cg or diseno_por_defecto(
                log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
            )
            _nombre_cg = _limpiar_titulo_plantilla(_diseno_cg_save.get("titulo") or log_gen.get("explicacion") or "Reporte")
            if guardar_plantilla:
                try:
                    guardar_o_actualizar_plantilla(
                        user_id=context["user_id"],
                        categoria=log_gen.get("categoria") or "",
                        firma=_firma_cg,
                        nombre=_nombre_cg,
                        diseno=_diseno_cg_save,
                        pregunta=log_gen.get("pregunta") or "",
                    )
                except Exception as _e_pt:
                    logger.warning("pre-check/generar_reporte: no se pudo guardar plantilla: %s", _e_pt)
            _resp_gen = {
                "success": True,
                "tipo_respuesta": "reporte_generado",
                "respuesta": ("Listo. Tu reporte ha sido generado. Puedes descargarlo abajo."
                              + ("" if guardar_plantilla else " ¿Quieres guardarlo como plantilla?")),
                "puede_generar_reporte": False,
                "sugerencia": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": bool(archivos.get("excel_grafico_nombre")),
                "log_id": conv["log_id"],
                **archivos,
            }
            if not guardar_plantilla:
                _resp_gen["solicitar_guardar_plantilla"] = True
                _resp_gen["plantilla_data"] = {
                    "firma": _firma_cg,
                    "nombre": _nombre_cg,
                    "categoria": log_gen.get("categoria") or "",
                    "pregunta": log_gen.get("pregunta") or "",
                    "diseno": _diseno_cg_save,
                }
                try:
                    _ta_pt_gen = (contexto_activo or {}).get("tema_activo") or {}
                    upsert_contexto(
                        context["user_id"], nuevo_turno=None,
                        tema_activo={**_ta_pt_gen, "guardar_plantilla_pendiente": {
                            "firma": _firma_cg,
                            "nombre": _nombre_cg,
                            "categoria": log_gen.get("categoria") or "",
                            "pregunta": log_gen.get("pregunta") or "",
                            "diseno": _diseno_cg_save,
                            "solicitado_nombre": False,
                        }},
                        pregunta_pendiente=None,
                    )
                except Exception as _e_pt_pending:
                    logger.warning(" No se pudo marcar guardado de plantilla pendiente: %s", _e_pt_pending)
            return _resp_gen

    # ── Pre-check undo: saltar Gemini para "deshaz" (evita clasificar como "cancelar") ──
    _p_undo = pregunta.strip().rstrip('.,!?').strip().lower()
    _es_deshacer_pre = bool(_re.search(
        r'\b(deshaz|deshacer|deshace|undo|como\s+estaba(\s+antes)?|restaura[rn]?)\b',
        pregunta, _re.I,
    )) or bool(_re.fullmatch(r'dev[uú][eé]lvela|dev[uú][eé]lveme|como\s+estaba', _p_undo, _re.I))
    _entender_directo = "editar_tabla" if (_es_deshacer_pre and conv) else None

    # ── Pre-check mensajes ambiguos sin referente → aclaración directa ────────
    if _re.fullmatch(
        r'dame\s+(eso|eso\s+mismo|aquello|lo\s+mismo|lo\s+de\s+antes|lo\s+anterior)'
        r'|(eso|aquello|lo\s+mismo|lo\s+anterior)',
        _norm_pre, _re.I,
    ):
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": "¿A qué te refieres? ¿Ventas, compras, inventario o clientes?",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    # ── Python-first: cambio de gráfico sin nueva consulta SQL ──────────────
    _pf_pregunta_override = None   # usado más abajo en _pregunta_entender
    _pregunta_norm_pf = _qt(pregunta.strip().lower())
    _tiene_temporal = any(k in _pregunta_norm_pf for k in _TEMPORAL_KEYS)

    _m_grafico_a = _CAMBIO_GRAFICO_RE.search(pregunta)
    _m_grafico_b = (None if _pedido_nuevo_detectado
                    else _PIDE_GRAFICO_RE.match(pregunta))

    # ── Reporte activo: cambiar el gráfico en la MISMA tarjeta ───────────────
    # "ahora en barras", "en línea", "sin gráfico", "con comparación"...
    # No se crea otro log ni otra conversación: se devuelve el log_id del
    # reporte y se reconstruye serie_grafico con el mismo agrupamiento por día.
    _diseno_rc = None
    if conv and isinstance(conv.get("diseno_json"), dict):
        _diseno_rc = conv["diseno_json"]
    elif conv and conv.get("diseno_json"):
        try:
            _diseno_rc = _json.loads(conv["diseno_json"])
        except (TypeError, ValueError):
            _diseno_rc = None
    _es_reporte_activo = bool(
        conv
        and conv.get("estado") in ("vista_previa", "generado", "respondido")
        and isinstance(_diseno_rc, dict)
        and (_diseno_rc.get("tipo_grafico") or _diseno_rc.get("periodo"))
        and conv.get("sql_generado")
    )
    _cmd_grafico_rc = bool(
        _m_grafico_a or _m_grafico_b
        or _SIN_GRAFICO_RE.match(pregunta)
        or _CON_COMPARACION_RE.match(pregunta)
        or _QUITAR_COMPARACION_RE.match(pregunta)
    )
    _es_comparacion_activa = bool(
        ((contexto_activo or {}).get("tema_activo") or {}).get("es_comparacion")
    )
    if (_es_reporte_activo and _cmd_grafico_rc and not _tiene_temporal
            and not _es_comparacion_activa):
        _tipo_actual_rc = str(_diseno_rc.get("tipo_grafico") or "ninguno").lower()
        if _m_grafico_a:
            _nuevo_tipo_rc = _TIPO_GRAFICO_MAP.get(
                _m_grafico_a.group(2).lower().strip(), "barras"
            )
        elif _SIN_GRAFICO_RE.match(pregunta):
            _nuevo_tipo_rc = "ninguno"
        elif _CON_COMPARACION_RE.match(pregunta):
            _nuevo_tipo_rc = "comparacion"
        elif _QUITAR_COMPARACION_RE.match(pregunta):
            _nuevo_tipo_rc = ("barras" if _tipo_actual_rc == "comparacion"
                              else (_tipo_actual_rc or "barras"))
        else:  # "hazme el gráfico" sin tipo explícito
            _nuevo_tipo_rc = "lineas" if _tipo_actual_rc in ("", "ninguno") else _tipo_actual_rc
        try:
            _cols_rc, _filas_rc = _revalidar_y_ejecutar(
                conv["sql_generado"], context, max_rows
            )
            _per_rc = _diseno_rc.get("periodo") or {}
            _fi_rc, _ff_rc = _per_rc.get("inicio"), _per_rc.get("fin")
            try:
                from datetime import date as _date_rc
                _dias_rc = (
                    _date_rc.fromisoformat(str(_ff_rc)) - _date_rc.fromisoformat(str(_fi_rc))
                ).days + 1
            except Exception:
                _dias_rc = 0
            _per_tipo_rc = "mes" if _dias_rc >= 28 else "semana"

            _diseno_nuevo_rc = dict(_diseno_rc)
            _diseno_nuevo_rc["tipo_grafico"] = _nuevo_tipo_rc
            _secs_rc = dict(_diseno_nuevo_rc.get("secciones") or {})
            _secs_rc["grafico"] = _nuevo_tipo_rc != "ninguno"
            _diseno_nuevo_rc["secciones"] = _secs_rc

            _totales_rc = calcular_totales_y_kpis(_cols_rc, _filas_rc)
            _cls_rc = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_rc = _cls_rc().hallazgos(_cols_rc, _filas_rc) if _filas_rc else ""
            _vista_rc = construir_vista_previa(
                _diseno_nuevo_rc, _cols_rc, _filas_rc, _totales_rc, _hall_rc
            )
            _vista_rc["tipo_grafico"] = _nuevo_tipo_rc
            _vista_rc["periodo_inicio"] = str(_fi_rc) if _fi_rc else None
            _vista_rc["periodo_fin"] = str(_ff_rc) if _ff_rc else None
            _vista_rc["periodo_tipo"] = _per_tipo_rc
            if _nuevo_tipo_rc != "ninguno":
                _tipo_reporte_rc = str(
                    _diseno_nuevo_rc.get("tipo_reporte") or ""
                ).lower()
                if not _tipo_reporte_rc:
                    _titulo_rc_l = str(_diseno_nuevo_rc.get("titulo") or "").lower()
                    _cat_rc_l = str(conv.get("categoria") or "").lower()
                    _tipo_reporte_rc = (
                        "ventas" if "venta" in _titulo_rc_l or "venta" in _cat_rc_l
                        else _cat_rc_l
                    )
                _serie_rc = _construir_serie_grafico(
                    _cols_rc, _filas_rc, context, _tipo_reporte_rc,
                    _fi_rc, _ff_rc, _per_tipo_rc,
                )
                if _serie_rc:
                    if _QUITAR_COMPARACION_RE.match(pregunta):
                        _serie_rc.pop("comparacion", None)
                    _vista_rc["serie_grafico"] = _serie_rc

            actualizar_conversacion(conv["id"], estado="vista_previa",
                                    diseno=_diseno_nuevo_rc)
            if _nuevo_tipo_rc == "ninguno":
                _resp_rc = ("Listo, quité el gráfico del reporte."
                            " ¿Lo vuelvo a poner en barras o en líneas?")
            elif _nuevo_tipo_rc == "comparacion":
                _resp_rc = ("Listo, el gráfico del reporte ahora compara este periodo"
                            " con el anterior. ¿Lo quieres en barras o en líneas?")
            else:
                _tipo_txt_rc = {
                    "barras": "barras", "barras_h": "barras horizontales",
                    "lineas": "líneas", "apiladas": "barras apiladas",
                }.get(_nuevo_tipo_rc, _nuevo_tipo_rc)
                _resp_rc = (f"Listo, el gráfico del reporte ahora está en {_tipo_txt_rc}."
                            " ¿Lo quieres también comparado con el periodo anterior?")
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_rc[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=(contexto_activo or {}).get("tema_activo"),
                pregunta_pendiente=None,
            )
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": _resp_rc,
                "vista_previa": _vista_rc,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": len(_filas_rc),
                "totales": {},
                "tiene_grafico": _nuevo_tipo_rc != "ninguno",
                "log_id": conv["log_id"],
                "columnas_opcionales": [],
            }
        except Exception as _e_rc:
            logger.warning("Cambio de gráfico del reporte falló, siguiendo flujo normal: %s", _e_rc)

    # ── Python-first: cambio de gráfico en comparación libre activa ──────────
    _pide_grafico_cmp = bool(
        _m_grafico_a or _m_grafico_b
        or _re.search(r"\b(?:en|con|ver(?:lo)?|mu[eé]str(?:ame|alo)?|pon(?:lo)?|haz(?:lo|me)?|quiero)\b.{0,30}\bgr[aá]fic", pregunta, _re.IGNORECASE)
        or _re.search(r"\bgr[aá]fic[oa]\b", pregunta, _re.IGNORECASE)
    )
    if _pide_grafico_cmp and not _tiene_temporal:
        _ta_cg = (contexto_activo or {}).get("tema_activo") or {}
        if _ta_cg.get("es_comparacion"):
            if _m_grafico_a:
                _tipo_raw_cg = _m_grafico_a.group(2).lower().strip()
                _new_tipo_cg = _TIPO_GRAFICO_MAP.get(_tipo_raw_cg, "barras")
            else:
                _new_tipo_cg = "lineas"
            _lbl_a_cg = _ta_cg.get("label_a") or "Período A"
            _lbl_b_cg = _ta_cg.get("label_b") or "Período B"
            _tipo_txt_cg = {
                "barras": "barras", "barras_h": "barras horizontales",
                "lineas": "líneas", "apiladas": "barras apiladas",
            }.get(_new_tipo_cg, _new_tipo_cg)
            _resp_cg = (
                "Aquí tienes la comparación en gráfico."
                "\n¿Lo preparo como reporte o lo quieres en barras?"
            )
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
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_cg[:300], "ts": datetime.now().isoformat()},
                tema_activo=None,
                pregunta_pendiente=None,
            )
            return {
                "success": True,
                "tipo_respuesta": "comparacion_libre",
                "respuesta": _resp_cg,
                "grafico_tipo":   _new_tipo_cg,
                "inicio_a":      _ta_cg.get("fecha_inicio"),
                "fin_a":         _ta_cg.get("fecha_fin"),
                "label_a":       _lbl_a_cg,
                "label_largo_a": _ta_cg.get("label_largo_a") or _lbl_a_cg,
                "inicio_b":      _ta_cg.get("inicio_b"),
                "fin_b":         _ta_cg.get("fin_b"),
                "fin_b_comparado": _ta_cg.get("fin_b_comparado"),
                "label_b":       _lbl_b_cg,
                "label_largo_b": _ta_cg.get("label_largo_b") or _lbl_b_cg,
                "granularidad":  _ta_cg.get("granularidad") or "mes",
                "puede_generar_reporte": False,
                "sugerencia":    None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": True,
                "log_id": None,
            }

    if (_m_grafico_a or _m_grafico_b) and not _tiene_temporal and conv and conv.get("sql_generado"):
        # Resolver tipo de gráfico
        if _m_grafico_a:
            _tipo_raw = _m_grafico_a.group(2).lower().strip()
            _new_grafico = _TIPO_GRAFICO_MAP.get(_tipo_raw, "barras")
        else:
            # Sin tipo explícito: inferir desde columnas del tema activo
            _ta_cols = ((contexto_activo or {}).get("tema_activo") or {}).get("columnas") or []
            _ta_cols_l = [c.lower() for c in _ta_cols]
            if any(k in c for c in _ta_cols_l for k in _TIME_KEYS):
                _new_grafico = "lineas"
            elif 2 <= len(_ta_cols) <= 5:
                _new_grafico = "barras"
            else:
                _new_grafico = "barras_h"
        try:
            _pf_cols, _pf_rows = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
            _pf_rc = len(_pf_rows)
            _pf_elapsed = round((time.time() - start_time) * 1000, 2)
            _pf_log_id = log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado=conv["sql_generado"],
                estado="OK",
                filas_devueltas=_pf_rc,
                tiempo_ejecucion_ms=_pf_elapsed,
                categoria=conv.get("categoria") or "",
                explicacion=conv.get("explicacion") or "",
                resumen=conv.get("resumen") or "",
            )
            if _pf_rc > 0 and _pf_log_id and _pf_log_id > 0:
                crear_conversacion(context["user_id"], _pf_log_id)
            _pf_totales = calcular_totales_y_kpis(_pf_cols, _pf_rows)
            _pf_tipo_txt = {"barras": "barras", "barras_h": "barras horizontales",
                            "lineas": "líneas", "apiladas": "barras apiladas"}.get(_new_grafico, _new_grafico)
            _pf_respuesta = f"Aquí tienes los datos en gráfico de {_pf_tipo_txt}."
            if _new_grafico in ("barras", "barras_h", "apiladas"):
                _pf_respuesta += " ¿Lo quieres en línea, en tabla o comparado con el mes anterior?"
            else:
                _pf_respuesta += " ¿Lo quieres en barras, en tabla o comparado con el periodo anterior?"
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _pf_respuesta[:300], "ts": datetime.now().isoformat()},
                tema_activo=None,
                pregunta_pendiente=None,
            )
            return {
                "success": True,
                "tipo_respuesta": "consulta",
                "pregunta": pregunta,
                "explicacion": conv.get("explicacion") or "",
                "respuesta": _pf_respuesta,
                "mostrar": "grafico" if _new_grafico not in ("", "ninguno") else "texto",
                "mostrar_tabla": False,
                "ofrecer_reporte": False,
                "sugerencia": None,
                "puede_generar_reporte": _pf_rc > 0,
                "plantilla_disponible": None,
                "sql": conv["sql_generado"] if context["is_admin"] else None,
                "columnas": _pf_cols,
                "filas": _pf_rows,
                "total_filas": _pf_rc,
                "tiene_grafico": _new_grafico not in ("", "ninguno"),
                "grafico_tipo": _new_grafico,
                "log_id": _pf_log_id,
                "tiempo_ms": _pf_elapsed,
                "sucursal": context["sucursal_nombre"],
                "max_rows_alcanzado": _pf_rc >= max_rows,
                "totales": _pf_totales,
                "columnas_opcionales": [],
                "preguntas_relacionadas": [],
            }
        except Exception as _e_pf:
            logger.warning("Python-first cambio_grafico falló, siguiendo flujo normal: %s", _e_pf)

    # ── Python-first: "solo facturas" / "solo boletas" ──────────────────────
    # Reemplaza el filtro documen en el SQL anterior SIN tocar GROUP BY ni ORDER BY.
    _m_solo_doc = _RE_SOLO_TIPO_DOC.match(pregunta)
    if _m_solo_doc and conv and conv.get("sql_generado"):
        _sd_tipo = _m_solo_doc.group(1).lower().rstrip("s")  # "factura" o "boleta"
        _sd_documen = "FAC" if "factura" in _sd_tipo else "BOL"
        _sd_sql_orig = conv["sql_generado"]
        _sd_sql_new = _re.sub(
            r"\b(?:f\.)?documen\s+IN\s*\(\s*'FAC'\s*,\s*'BOL'\s*\)",
            f"f.documen = '{_sd_documen}'",
            _sd_sql_orig,
            flags=_re.IGNORECASE,
        )
        if _sd_sql_new != _sd_sql_orig:
            try:
                _sd_cols, _sd_rows = _revalidar_y_ejecutar(_sd_sql_new, context, max_rows)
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
                    nuevo_turno={"pregunta": pregunta[:300], "resumen": _sd_respuesta[:300], "ts": datetime.now().isoformat()},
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

    # ── Python-first: categoría suelta ("las ventas") con conv activa ─────────
    # Si el usuario escribe solo una categoría y hay conv con filtro de fecha,
    # pedir aclaración en lugar de listar TODO sin período.
    _m_cat_pf = _RE_CATEGORIA_SUELTA.match(pregunta)
    if _m_cat_pf and conv and conv.get("sql_generado"):
        _prev_sql_pf = (conv.get("sql_generado") or "").lower()
        _tiene_fecha_pf = any(k in _prev_sql_pf for k in ("between", "yearweek", "fecha", "fecemi"))
        if _tiene_fecha_pf:
            _cat_pf = _m_cat_pf.group("categoria").lower()
            _per_pf = ((contexto_activo or {}).get("tema_activo") or {}).get("periodo_etiqueta") or ""
            if _per_pf:
                _acl_pf = (
                    f"¿Te refieres a {_cat_pf} de {_per_pf}? "
                    f"Dime si quieres el listado de ese período o de otro."
                )
            else:
                _acl_pf = (
                    f"¿Te refieres a {_cat_pf} del período de la consulta anterior? "
                    f"Puedes confirmar o indicarme otro período."
                )
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _acl_pf[:300], "ts": datetime.now().isoformat()},
                tema_activo=None,
                pregunta_pendiente=pregunta,
            )
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": _acl_pf,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": None,
            }

    # ── Python-first: "en tabla" después de comparación libre activa ─────────
    if _MOSTRAR_ESOS_RE.match(pregunta):
        _ta_et = (contexto_activo or {}).get("tema_activo") or {}
        if _ta_et.get("es_comparacion"):
            _ia_et  = _ta_et.get("fecha_inicio") or ""
            _fa_et  = _ta_et.get("fecha_fin") or ""
            _ib_et  = _ta_et.get("inicio_b") or ""
            _fb_et  = _ta_et.get("fin_b") or ""
            # Misma regla que el texto: la tabla compara solo los días que van
            # en el período actual (en curso), no la semana/mes completa de B.
            _fb_comp_et = _ta_et.get("fin_b_comparado") or _fb_et
            _lbl_a_et = _ta_et.get("label_a") or "Período A"
            _lbl_b_et = _ta_et.get("label_b") or "Período B"
            _gran_et  = _ta_et.get("granularidad") or "mes"
            if _ia_et and _fa_et and _ib_et and _fb_et:
                try:
                    # Clave numérica para alinear ambos períodos
                    if _gran_et == "año":
                        _clave_sel_et = "MONTH(f.fecha)"
                    elif _gran_et == "semana":
                        _clave_sel_et = "WEEKDAY(f.fecha)"  # 0=Lun..6=Dom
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

                    # Rango de claves y etiquetas según granularidad
                    _DIAS_SEM_ET  = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
                    _MESES_ABR_ET = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
                    if _gran_et == "semana":
                        _claves_et  = list(range(7))
                        _lbl_clave_et = lambda k: _DIAS_SEM_ET[k]
                    elif _gran_et == "año":
                        _claves_et  = list(range(1, 13))
                        _lbl_clave_et = lambda k: _MESES_ABR_ET[k - 1]
                    else:
                        import calendar as _cal_et
                        _ia_p = [int(x) for x in _ia_et.split("-")]
                        _ib_p = [int(x) for x in _ib_et.split("-")]
                        _last_a_et = _cal_et.monthrange(_ia_p[0], _ia_p[1])[1]
                        _last_b_et = _cal_et.monthrange(_ib_p[0], _ib_p[1])[1]
                        _claves_et  = list(range(1, max(_last_a_et, _last_b_et) + 1))
                        _lbl_clave_et = lambda k: str(k)

                    def _fmt_et(n):
                        return f"S/ {n:,.2f}"

                    def _vars_et(va, vb):
                        """Devuelve (Variación S/, Variación %) con ▲/▼; 'nuevo' si antes era 0."""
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
                        """La clave existe en el periodo; los días futuros/inexistentes no."""
                        try:
                            if _gran_et == "semana":
                                _dia = inicio + _td_et(days=int(clave))
                            elif _gran_et == "año":
                                _dia = _date_et(inicio.year, int(clave), 1)
                            else:
                                _dia = _date_et(inicio.year, inicio.month, int(clave))
                        except ValueError:
                            return False  # p. ej. día 31 de un mes de 30 días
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
                    # Fila TOTAL con su variación
                    _tot_a_et = sum(_map_a_et.values())
                    _tot_b_et = sum(_map_b_et.values())
                    _d_tot_et, _p_tot_et = _vars_et(_tot_a_et, _tot_b_et)
                    _filas_et.append(["TOTAL", _fmt_et(_tot_a_et), _fmt_et(_tot_b_et), _d_tot_et, _p_tot_et])
                    _cols_et  = ["Día", _lbl_a_et, _lbl_b_et, "Variación S/", "Variación %"]
                    _rc_et    = len(_filas_et)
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
                        nuevo_turno={"pregunta": pregunta[:300], "resumen": f"Tabla {_lbl_a_et} vs {_lbl_b_et}", "ts": datetime.now().isoformat()},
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

    # ── Python-first: "muéstrame esos" / "esos" ──────────────────────────────
    if _MOSTRAR_ESOS_RE.match(pregunta) and conv and conv.get("sql_generado"):
        _filas_prev = conv.get("filas_devueltas", 0) or 0
        if _filas_prev > 1:
            # Re-ejecutar misma SQL sin Gemini
            try:
                _me_cols, _me_rows = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
                _me_rc = len(_me_rows)
                _me_elapsed = round((time.time() - start_time) * 1000, 2)
                _me_log_id = log_query(
                    user_id=context["user_id"],
                    username=context["username"],
                    sucursal_id=context["sucursal_id"],
                    pregunta=pregunta,
                    sql_generado=conv["sql_generado"],
                    estado="OK",
                    filas_devueltas=_me_rc,
                    tiempo_ejecucion_ms=_me_elapsed,
                    categoria=conv.get("categoria") or "",
                    explicacion=conv.get("explicacion") or "",
                    resumen=conv.get("resumen") or "",
                )
                if _me_rc > 0 and _me_log_id and _me_log_id > 0:
                    crear_conversacion(context["user_id"], _me_log_id)
                _me_totales = calcular_totales_y_kpis(_me_cols, _me_rows)
                _me_respuesta = (
                    f"Aquí tienes los {_me_rc} registros de "
                    f"{conv.get('explicacion') or 'la consulta anterior'}."
                    " ¿Lo quieres en gráfico o te lo preparo como reporte?"
                )
                _me_aditivo = bool(_re.search(
                    r"agreg|pon(?:le|er)?|a[ñn]ad|con\s+(?:la\s+)?tabla|tambien\s+(?:la\s+)?tabla|quiero\s+ver\s+(?:la\s+)?tabla",
                    _qt(pregunta.lower()),
                ))
                _ta_me = (contexto_activo or {}).get("tema_activo") or {}
                _me_grafico_tipo = _ta_me.get("grafico_tipo") or ""
                _me_tiene_grafico = bool(_me_aditivo and _me_grafico_tipo and _me_grafico_tipo != "ninguno")
                upsert_contexto(
                    context["user_id"],
                    nuevo_turno={"pregunta": pregunta[:300], "resumen": _me_respuesta[:300], "ts": datetime.now().isoformat()},
                    tema_activo=None,
                    pregunta_pendiente=None,
                )
                return {
                    "success": True,
                    "tipo_respuesta": "consulta",
                    "pregunta": pregunta,
                    "explicacion": conv.get("explicacion") or "",
                    "respuesta": _me_respuesta,
                    "mostrar": "tabla_grafico" if _me_tiene_grafico else "tabla",
                    "mostrar_tabla": True,
                    "ofrecer_reporte": False,
                    "sugerencia": None,
                    "puede_generar_reporte": _me_rc > 0,
                    "plantilla_disponible": None,
                    "sql": conv["sql_generado"] if context["is_admin"] else None,
                    "columnas": _me_cols,
                    "filas": _me_rows,
                    "total_filas": _me_rc,
                    "tiene_grafico": _me_tiene_grafico,
                    "grafico_tipo": _me_grafico_tipo if _me_tiene_grafico else "ninguno",
                    "log_id": _me_log_id,
                    "tiempo_ms": _me_elapsed,
                    "sucursal": context["sucursal_nombre"],
                    "max_rows_alcanzado": _me_rc >= max_rows,
                    "totales": _me_totales,
                    "columnas_opcionales": [],
                    "preguntas_relacionadas": [],
                }
            except Exception as _e_me:
                logger.warning("Python-first mostrar_esos falló, siguiendo flujo normal: %s", _e_me)
        elif _filas_prev <= 1:
            # Conteo → construir pregunta de listado para Gemini
            _ta_cat = ((contexto_activo or {}).get("tema_activo") or {}).get("categoria") or conv.get("categoria") or ""
            _ta_periodo = ((contexto_activo or {}).get("tema_activo") or {}).get("periodo_etiqueta") or ""
            # Inferir qué se contó mirando el SQL del turno anterior
            _prev_sql = (conv.get("sql_generado") or "").lower()
            _CAT_LISTADO_MAP = {
                "financiero": "ventas", "inventario": "productos en inventario",
                "compras": "compras", "clientes": "clientes",
            }
            if _ta_cat == "conteo":
                if "cliente" in _prev_sql:
                    if "factura" in _prev_sql:
                        # Conteo de clientes que compraron: listar con GROUP BY cliente
                        _listado_desc = (
                            "clientes distintos que compraron "
                            "(una fila por cliente con GROUP BY c.idcliente: "
                            "ruc, nombre, dirección, teléfono, num_compras, ultima_compra)"
                        )
                    else:
                        # Conteo del directorio de clientes: listar tabla clientes directo
                        _listado_desc = (
                            "clientes registrados "
                            "(una fila por cliente de la tabla clientes, sin JOIN a factura: "
                            "ruc, nombre, dirección, teléfono)"
                        )
                elif "producto" in _prev_sql or "articulo" in _prev_sql:
                    _listado_desc = "productos"
                elif "compra" in _prev_sql:
                    _listado_desc = "compras"
                else:
                    _listado_desc = "ventas"
            else:
                _listado_desc = _CAT_LISTADO_MAP.get(_ta_cat, _ta_cat or "ventas")
            if _ta_periodo:
                _pf_pregunta_override = (
                    f"muéstrame la lista de {_listado_desc} de {_ta_periodo}"
                    f" (listado con filas individuales, sin COUNT, sin GROUP BY)"
                )
            else:
                _pf_pregunta_override = (
                    f"muéstrame la lista de {_listado_desc}"
                    f" (listado con filas individuales, sin COUNT, sin GROUP BY)"
                )

    # ── Python-first: "compáralo con X" / "vs X" usando contexto activo ─────
    _m_compara_con = _RE_COMPARAR_CON.match(pregunta)
    if _m_compara_con and contexto_activo:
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

        if _ta_fi_cc and _ta_ff_cc:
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
            if _per_b_cc:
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

    # ── Construir contexto enriquecido para ENTENDER ──────────────────────────
    _historial_ctx = []
    try:
        _ultimas = get_ultimas_consultas(context["user_id"], n=5)
        for _h in reversed(_ultimas):
            _p_h = (_h.get("pregunta") or "")[:120]
            _r_h = (_h.get("resumen") or _h.get("explicacion") or "")[:100]
            _s_h = (_h.get("sql_generado") or "")[:400]
            if _p_h:
                _historial_ctx.append({"pregunta": _p_h, "respuesta": _r_h, "sql": _s_h})
    except Exception as _e_hist:
        logger.warning("No se pudo obtener historial para ENTENDER: %s", _e_hist)

    _tabla_activa_ctx = None
    if conv:
        _estado_conv = conv.get("estado", "")
        if _estado_conv == "vista_previa" and conv.get("diseno_json"):
            try:
                _d_ta = _json.loads(conv["diseno_json"])
                _cols_ta = _d_ta.get("columnas") or []
                _enc_ta = _d_ta.get("encabezados") or {}
                _tabla_activa_ctx = {
                    "titulo": _d_ta.get("titulo", ""),
                    "estado": "vista_previa",
                    "columnas": [
                        {"interno": c, "visible": _enc_ta.get(c, formatear_encabezado(c))}
                        for c in _cols_ta
                    ],
                }
            except Exception as _e_ta:
                logger.warning("No se pudo construir tabla_activa_ctx: %s", _e_ta)
        elif _estado_conv == "respondido":
            _d_resp = None
            if conv.get("diseno_json"):
                try:
                    _d_resp = _json.loads(conv["diseno_json"])
                except Exception:
                    pass
            if _d_resp:
                _cols_r = _d_resp.get("columnas") or []
                _enc_r  = _d_resp.get("encabezados") or {}
                _tabla_activa_ctx = {
                    "titulo": _d_resp.get("titulo") or conv.get("explicacion", ""),
                    "estado": "respondido",
                    "columnas": [
                        {"interno": c, "visible": _enc_r.get(c, formatear_encabezado(c))}
                        for c in _cols_r
                    ],
                    "sql": (conv.get("sql_generado") or "")[:400],
                }
            elif conv.get("explicacion"):
                _tabla_activa_ctx = {
                    "titulo": conv.get("explicacion", ""),
                    "estado": "respondido",
                    "columnas": [],
                    "sql": (conv.get("sql_generado") or "")[:400],
                }

    system_prompt = build_system_prompt(
        sucursal_id=context["sucursal_id"],
        is_admin=context["is_admin"],
        username=context["username"],
        sucursal_nombre=context["sucursal_nombre"],
        sucursales=sucursales,
        nombre_usuario=_nombre_usuario_display,
        historial=_historial_ctx,
        tabla_activa=_tabla_activa_ctx,
        contexto_activo=contexto_activo,
    )

    # [F7] Detección de sucursal pedida (solo admin)
    sucursal_pedida_id = None
    sucursal_pedida_nombre = None
    if context["is_admin"] and sucursales:
        _m_suc = _re.search(r'sucursal\s+(\w+(?:\s+\w+)?)', pregunta, _re.IGNORECASE)
        if _m_suc:
            _token = _m_suc.group(1).strip().lower()
            for _s in sucursales:
                if str(_s["id"]) == _token or _token in _s["nombre"].lower():
                    sucursal_pedida_id = _s["id"]
                    sucursal_pedida_nombre = _s["nombre"]
                    break
            if sucursal_pedida_id is None:
                _lista = ", ".join(f"'{s['nombre']}'" for s in sucursales)
                return {
                    "success": False,
                    "error": f"No existe la sucursal solicitada. Sucursales disponibles: {_lista}.",
                    "status_code": 400,
                }

    _pregunta_entender = _pf_pregunta_override or pregunta
    if context["is_admin"] and sucursal_pedida_id:
        _pregunta_entender = (
            pregunta
            + f"\n[FILTRO OBLIGATORIO]: El WHERE debe contener: idsucursal = {sucursal_pedida_id}."
        )
    elif not context["is_admin"] and context["sucursal_id"]:
        # Si el no-admin menciona otra sucursal, dar la instrucción a Gemini desde el inicio
        # para evitar el reintento costoso (fix del tiempo de 57s)
        _mh = _re.findall(r'sucursal\s+(\w+)', pregunta.lower())
        _suc_id_h = str(context["sucursal_id"])
        _suc_l_h  = context["sucursal_nombre"].lower()
        if any(_m != _suc_id_h and _m not in _suc_l_h for _m in _mh):
            _pregunta_entender = (
                pregunta
                + f"\n[NOTA]: Solo tienes acceso a tu sucursal."
                f" Genera la consulta filtrando por idsucursal = {context['sucursal_id']}."
            )

    # B.10 – Inyectar fechas pre-calculadas para que Gemini no las adivine ─────
    _per_pre = _detectar_periodo_simple(_pregunta_entender)
    if _per_pre:
        _ini_pre, _fin_pre = _per_pre[0].isoformat(), _per_pre[1].isoformat()
        _pregunta_entender += (
            f"\n[FECHAS PRE-CALCULADAS]: fecha_inicio={_ini_pre}, fecha_fin={_fin_pre}."
            " Usa EXACTAMENTE estas fechas en la cláusula WHERE del SQL."
        )

    # ── ENTENDER: llamada única a Gemini ──────────────────────────────────────
    modelo_usado = None
    _reintentos = 0
    _t_entender = 0.0
    _t_sql = 0.0
    _t_responder = 0.0
    t0_entender = time.time()
    entender_resp = {}
    entender_tipo = None
    pregunta_completa = pregunta   # puede sobreescribirse por ENTENDER
    if _entender_directo:
        # Undo detectado Python-first: omitir llamada a Gemini
        entender_tipo = _entender_directo
    else:
        try:
            entender_resp = _call_gemini_con_reintento(system_prompt, _pregunta_entender)
            modelo_usado = entender_resp.pop("_modelo_usado", None)
            _t_entender = time.time() - t0_entender
            logger.info("[ENTENDER] Gemini: %.0f ms | modelo: %s | tipo: %s",
                        _t_entender * 1000, modelo_usado, entender_resp.get("tipo"))
            entender_tipo = entender_resp.get("tipo", "")
            pregunta_completa = entender_resp.get("pregunta_completa") or pregunta
        except GeminiClientError as gce:
            elapsed = (time.time() - start_time) * 1000
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                estado="ERROR_LLM",
                tiempo_ejecucion_ms=elapsed,
                mensaje_error=str(gce),
            )
            _err_msg = str(gce)
            if "429" in _err_msg or "agotados" in _err_msg.lower():
                _err_msg = "Se alcanzó el límite de uso de la IA. Intenta en unos minutos."
            return {"success": False, "error": _err_msg, "status_code": 500}
        except Exception as _e_ent:
            _t_entender = time.time() - t0_entender
            logger.warning("ENTENDER: Gemini falló (%.1fs, %s), usando fallback Python.", _t_entender, _e_ent)
            entender_tipo = _fallback_tipo(pregunta, conv)

        if not entender_tipo:
            entender_tipo = _fallback_tipo(pregunta, conv)

    # El periodo en curso se guarda en el contexto hasta hoy, no hasta el final
    # del mes/año que pudo proponer el modelo. Así "compáralo con octubre"
    # hereda un fin de noviembre correcto.
    _per_cur_ent = _detectar_periodo_en_curso(pregunta)
    if _per_cur_ent:
        entender_resp["fecha_inicio"] = _per_cur_ent["inicio"]
        entender_resp["fecha_fin"] = _per_cur_ent["fin"]
        entender_resp["periodo_etiqueta"] = _per_cur_ent.get("label") or entender_resp.get("periodo_etiqueta", "")

    # ── Dispatch por tipo ─────────────────────────────────────────────────────
    if entender_tipo == "conversacion":
        _resp_conv = (entender_resp.get("respuesta") or "").strip()
        if not _resp_conv:
            _resp_conv = "¿En qué puedo ayudarte con ventas, inventario, compras o clientes?"
        # El saludo aparece solo en el primer turno o si el usuario saluda.
        if _turnos_previos > 0 and not any(
                k in _qt(pregunta or "").lower()
                for k in ("hola", "buenas", "buenos dias", "hey", "holis")):
            _resp_conv = _quitar_saludo(_resp_conv)
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            sql_generado="",
            estado="OK",
            categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            modelo_usado=modelo_usado,
        )
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_conv[:300], "ts": datetime.now().isoformat()},
            tema_activo=None,
            pregunta_pendiente=None,
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _resp_conv,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    if entender_tipo == "cancelar":
        if conv:
            actualizar_conversacion(conv["id"], estado="cancelado")
        return {
            "success": True,
            "tipo_respuesta": "cancelado",
            "respuesta": "Entendido, no se generará el reporte. ¿En qué más puedo ayudarte?",
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": conv["log_id"] if conv else None,
        }

    if entender_tipo == "aclarar":
        _resp_acl = (entender_resp.get("respuesta") or "").strip()
        if not _resp_acl:
            _resp_acl = "No entendí bien tu consulta. ¿Puedes ser más específico?"
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_acl[:300], "ts": datetime.now().isoformat()},
            tema_activo=None,
            pregunta_pendiente=pregunta,
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _resp_acl,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    if entender_tipo == "accion_bloqueada":
        _resp_blq = (entender_resp.get("respuesta") or "").strip()
        elapsed = (time.time() - start_time) * 1000
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="ERROR_SECURITY",
            tiempo_ejecucion_ms=elapsed,
            mensaje_error="Acción bloqueada por ENTENDER.",
            modelo_usado=modelo_usado,
        )
        _txt_blq = _resp_blq or "Solo puedo consultar información, no modificarla ni eliminarla."
        _r_blq = _resp_vaga(_txt_blq)
        _r_blq["titulo"] = "Consulta no permitida"
        _r_blq["solo_lectura"] = True
        _r_blq["pregunta"] = "¿Qué datos quieres consultar?"
        return _r_blq

    if entender_tipo == "generar_reporte":
        if not conv:
            # Intentar recuperar la última conversación cancelada reciente
            _conv_canc = get_ultima_conv_cancelada(context["user_id"])
            if _conv_canc:
                actualizar_conversacion(_conv_canc["id"], estado="respondido")
                conv = {**_conv_canc, "estado": "respondido"}
            else:
                return {
                    "success": True,
                    "tipo_respuesta": "conversacion",
                    "respuesta": "¿De qué datos quieres el reporte?",
                    "puede_generar_reporte": False,
                    "sugerencia": None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "totales": {}, "tiene_grafico": False,
                    "log_id": None,
                }
        if conv["estado"] == "respondido":
            try:
                cols_vp, rows_vp = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("ENTENDER/generar_reporte/eleccion_tipo: conv_id=%s: %s", conv["id"], _e)
                cols_vp, rows_vp = [], []
            cols_vp_enr, rows_vp_enr, _opcionales_vp = [], [], []
            if cols_vp:
                cols_vp_enr, rows_vp_enr, _opcionales_vp = _enriquecer_filas(
                    conv.get("categoria") or "", cols_vp, rows_vp,
                    sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
            # Las plantillas nunca se aplican solas: hace falta pedirlas.
            _plantilla_ec = None
            _diseno_vp2 = diseno_por_defecto(conv.get("categoria") or "", cols_vp_enr, conv.get("explicacion") or "")
            actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_vp2)
            _totales_vp2 = calcular_totales_y_kpis(cols_vp_enr, rows_vp_enr)
            _cls_vp2 = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_vp2 = _cls_vp2().hallazgos(cols_vp_enr, rows_vp_enr) if rows_vp_enr else ""
            _vista_vp2 = construir_vista_previa(_diseno_vp2, cols_vp_enr, rows_vp_enr, _totales_vp2, _hall_vp2)
            _vista_vp2["tipo_grafico"] = _diseno_vp2.get("tipo_grafico", "ninguno")
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "respuesta": "Aquí tienes la vista previa. Puedes descargarla en PDF o Excel desde la vista previa.",
                "vista_previa": _vista_vp2,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": {"id": _plantilla_ec["id"], "nombre": _plantilla_ec["nombre"]} if _plantilla_ec else None,
                "columnas": [], "filas": [],
                "total_filas": len(rows_vp_enr),
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
                "columnas_opcionales": _opcionales_vp,
            }
        elif conv["estado"] == "vista_previa":
            log_gen = get_log_by_id(conv["log_id"])
            if not log_gen:
                return {"success": False, "error": "No se encontró el registro original.", "status_code": 404}
            try:
                cols_gen, rows_gen = _revalidar_y_ejecutar(log_gen["sql_generado"], context, max_rows)
            except Exception as _e:
                logger.error("ENTENDER/generar_reporte/vista_previa: conv_id=%s: %s", conv["id"], _e)
                return {"success": False, "error": "No se pudo recuperar los datos para el reporte.", "status_code": 500}
            _diseno_cg = None
            if conv.get("diseno_json"):
                try:
                    _diseno_cg = _json.loads(conv["diseno_json"])
                except Exception as _e_dj:
                    logger.warning("ENTENDER/generar_reporte: diseno_json inválido: %s", _e_dj)
            if columnas_config:
                _diseno_cg = _diseno_cg or diseno_por_defecto(
                    log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
                )
                _diseno_cg["columnas"] = [item["key"] for item in columnas_config]
                _diseno_cg["encabezados"] = {
                    item["key"]: item["etiqueta"]
                    for item in columnas_config
                    if item.get("etiqueta") and item["etiqueta"] != formatear_encabezado(item["key"])
                }
            archivos = _generar_archivos_reporte(log_gen, context, cols_gen, rows_gen, max_rows, diseno=_diseno_cg)
            actualizar_conversacion(conv["id"], estado="generado")
            _firma_cg = "|".join(sorted(cols_gen))
            _diseno_cg_save = _diseno_cg or diseno_por_defecto(
                log_gen.get("categoria") or "", cols_gen, log_gen.get("explicacion") or ""
            )
            _nombre_cg = _limpiar_titulo_plantilla(_diseno_cg_save.get("titulo") or log_gen.get("explicacion") or "Reporte")
            if guardar_plantilla:
                try:
                    guardar_o_actualizar_plantilla(
                        user_id=context["user_id"],
                        categoria=log_gen.get("categoria") or "",
                        firma=_firma_cg,
                        nombre=_nombre_cg,
                        diseno=_diseno_cg_save,
                        pregunta=log_gen.get("pregunta") or "",
                    )
                except Exception as _e_pt:
                    logger.warning("ENTENDER/generar_reporte: no se pudo guardar plantilla: %s", _e_pt)
            _resp_gen = {
                "success": True,
                "tipo_respuesta": "reporte_generado",
                "respuesta": ("Listo. Tu reporte ha sido generado. Puedes descargarlo abajo."
                              + ("" if guardar_plantilla else " ¿Quieres guardarlo como plantilla?")),
                "puede_generar_reporte": False,
                "sugerencia": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": bool(archivos.get("excel_grafico_nombre")),
                "log_id": conv["log_id"],
                **archivos,
            }
            if not guardar_plantilla:
                _resp_gen["solicitar_guardar_plantilla"] = True
                _resp_gen["plantilla_data"] = {
                    "firma": _firma_cg,
                    "nombre": _nombre_cg,
                    "categoria": log_gen.get("categoria") or "",
                    "pregunta": log_gen.get("pregunta") or "",
                    "diseno": _diseno_cg_save,
                }
                try:
                    _ta_pt_gen = (contexto_activo or {}).get("tema_activo") or {}
                    upsert_contexto(
                        context["user_id"], nuevo_turno=None,
                        tema_activo={**_ta_pt_gen, "guardar_plantilla_pendiente": {
                            "firma": _firma_cg,
                            "nombre": _nombre_cg,
                            "categoria": log_gen.get("categoria") or "",
                            "pregunta": log_gen.get("pregunta") or "",
                            "diseno": _diseno_cg_save,
                            "solicitado_nombre": False,
                        }},
                        pregunta_pendiente=None,
                    )
                except Exception as _e_pt_pending:
                    logger.warning(" ENTENDER/generar_reporte: no se pudo marcar plantilla pendiente: %s", _e_pt_pending)
            return _resp_gen
        else:
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": "No hay una vista previa activa para confirmar. Primero haz una consulta.",
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"] if conv else None,
            }

    if entender_tipo == "editar_tabla":
        if not conv:
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": "No hay una tabla activa para editar. Primero realiza una consulta.",
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": None,
            }

        # ── Re-ejecutar SQL para obtener columnas/filas actuales ──────────────
        try:
            _cols_et, _rows_et = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
        except Exception as _e_et:
            logger.error("ENTENDER/editar_tabla: re-ejecución SQL falló: %s", _e_et)
            return {"success": False, "error": "No se pudo recuperar los datos para editar la vista.", "status_code": 500}
        _cols_et, _rows_et, _opcionales_et = _enriquecer_filas(
            conv.get("categoria") or "", _cols_et, _rows_et,
            sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))

        # ── Diseño actual (persiste entre respondido → vista_previa) ──────────
        _diseno_et = (
            _json.loads(conv["diseno_json"])
            if conv.get("diseno_json")
            else diseno_por_defecto(conv.get("categoria") or "", _cols_et, conv.get("explicacion") or "")
        )
        _encabezados_et = _diseno_et.get("encabezados") or {}
        _cols_vis_et    = _diseno_et.get("columnas") or _cols_et

        # ── Historial de diseños para undo (hasta 5 estados) ─────────────────
        _hist_disenos: list = []
        try:
            if conv.get("historial_disenos_json"):
                _hist_disenos = _json.loads(conv["historial_disenos_json"]) or []
        except Exception:
            _hist_disenos = []

        # ── Python-first: intentar parsear sin llamar a Gemini ───────────────
        _py_ops, _necesita_gemini, _es_deshacer = parsear_operaciones_python(
            pregunta, _cols_vis_et, _encabezados_et
        )

        # ── Deshacer ─────────────────────────────────────────────────────────
        if _es_deshacer:
            if not _hist_disenos:
                return {
                    "success": True,
                    "tipo_respuesta": "conversacion",
                    "respuesta": "No hay cambios anteriores que deshacer.",
                    "puede_generar_reporte": False,
                    "sugerencia": None,
                    "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": 0,
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"],
                }
            _diseno_restaurado = _hist_disenos.pop()
            actualizar_conversacion(
                conv["id"],
                estado="vista_previa",
                diseno=_diseno_restaurado,
                historial_disenos=_hist_disenos if _hist_disenos else None,
            )
            _tot_r  = calcular_totales_y_kpis(_cols_et, _rows_et)
            _cls_r  = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
            _hall_r = _cls_r().hallazgos(_cols_et, _rows_et) if _rows_et else ""
            _vista_r = construir_vista_previa(_diseno_restaurado, _cols_et, _rows_et, _tot_r, _hall_r)
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "respuesta": "Restauré el diseño anterior. ¿Quieres otro cambio o genero el reporte?",
                "vista_previa": _vista_r,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": conv.get("filas_devueltas") or 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
                "columnas_opcionales": _opcionales_et,
            }

        # ── Obtener ops: Python primero; si falla → DISENO_PROMPT ─────────────
        _origen_ops = "python"
        if _py_ops:
            _ops_et = _py_ops
        elif _necesita_gemini:
            _origen_ops = "gemini_diseno"
            _muestra_et = _rows_et[:2] if _rows_et else []
            _ctx_diseno = {
                "titulo": _diseno_et.get("titulo", ""),
                "columnas_disponibles": [
                    {"interno": c, "visible": _encabezados_et.get(c, formatear_encabezado(c))}
                    for c in _cols_vis_et
                ],
                "filas_ejemplo": [
                    {c: (row[i] if isinstance(row, list) else row.get(c, ""))
                     for i, c in enumerate(_cols_vis_et[:8])}
                    for row in _muestra_et
                ],
            }
            try:
                _diseno_raw = _call_gemini_con_reintento(
                    DISENO_PROMPT,
                    _json.dumps({"pedido": pregunta, "contexto": _ctx_diseno}, ensure_ascii=False),
                    temperature=0.1,
                )
                _diseno_parsed = _json.loads(_diseno_raw)
                if _diseno_parsed.get("mensaje") == "nueva_consulta":
                    return {
                        "success": True,
                        "tipo_respuesta": "conversacion",
                        "respuesta": "Eso parece una consulta nueva. ¿Quieres que busque esa información?",
                        "puede_generar_reporte": False,
                        "sugerencia": None,
                        "plantilla_disponible": None,
                        "columnas": [], "filas": [], "total_filas": 0,
                        "totales": {}, "tiene_grafico": False,
                        "log_id": conv["log_id"],
                    }
                _ops_et = _diseno_parsed.get("operaciones") or []
            except Exception as _e_dp:
                logger.warning("DISENO_PROMPT falló, usando ops de ENTENDER: %s", _e_dp)
                _ops_et = entender_resp.get("operaciones") or []
                _origen_ops = "entender_fallback"
        else:
            _ops_et = entender_resp.get("operaciones") or []
            _origen_ops = "entender"

        # Fallback determinista para columnas opcionales que el LLM no mapeó
        # (p. ej. «agrega la serie y numero» → numero_comprobante).
        if not _ops_et and _opcionales_et:
            _q_norm_opc = _qt(pregunta.lower())
            for _col_opc in _opcionales_et:
                _etq_opc = _qt(formatear_encabezado(_col_opc).lower())
                _palabras_opc = [
                    p for p in _re.findall(r"[a-z]{4,}", _etq_opc)
                    if p not in ("columna", "campo", "mostrar", "agregar")
                ]
                if any(p in _q_norm_opc for p in _palabras_opc):
                    _ops_et = [{"tipo": "mostrar_columna", "columna": _col_opc}]
                    _origen_ops = "python_opcional"
                    break

        if not _ops_et:
            _encab_list = [_encabezados_et.get(c, formatear_encabezado(c)) for c in _cols_vis_et]
            return {
                "success": True,
                "tipo_respuesta": "conversacion",
                "respuesta": "No encontré esa columna. Las columnas son: " + ", ".join(_encab_list) + ".",
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": False,
                "log_id": conv["log_id"],
            }

        # ── Guardar diseño actual en historial antes de aplicar ───────────────
        _hist_disenos.append(_diseno_et)
        if len(_hist_disenos) > 5:
            _hist_disenos = _hist_disenos[-5:]

        # ── Aplicar operaciones ───────────────────────────────────────────────
        t0_editar = time.time()
        _diseno_nuevo_et, _aplicados_et, _rechazados_et = aplicar_operaciones(_diseno_et, _ops_et, _cols_et)
        logger.info(
            "[ASISTENTE] editar_tabla origen=%s ops=%d aplicados=%d rechazados=%d %.1fs",
            _origen_ops, len(_ops_et), len(_aplicados_et), len(_rechazados_et),
            time.time() - t0_editar,
        )

        actualizar_conversacion(
            conv["id"],
            estado="vista_previa",
            diseno=_diseno_nuevo_et,
            historial_disenos=_hist_disenos,
        )

        # ── Vista previa ──────────────────────────────────────────────────────
        _totales_et = calcular_totales_y_kpis(_cols_et, _rows_et)
        _cls_et = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
        _hallazgos_et = _cls_et().hallazgos(_cols_et, _rows_et) if _rows_et else ""
        _vista_et = construir_vista_previa(_diseno_nuevo_et, _cols_et, _rows_et, _totales_et, _hallazgos_et)

        # ── Confirmación con encabezados visibles ─────────────────────────────
        def _vis_enc(col_int):
            return _encabezados_et.get(col_int) or formatear_encabezado(col_int)

        _quitadas_conf, _renombradas_conf, _otros_conf = [], [], []
        for _op in _ops_et:
            _t = _op.get("tipo", "")
            if _t == "quitar_columna":
                _quitadas_conf.append(_vis_enc(_op.get("columna", "")))
            elif _t == "mostrar_columna":
                _otros_conf.append(f"devolví {_vis_enc(_op.get('columna', ''))}")
            elif _t == "renombrar_columna":
                _nuevo_cap = ' '.join(
                    w[0].upper() + w[1:] if w else w
                    for w in _op.get('nuevo_nombre', '').split()
                )[:60]
                _renombradas_conf.append(
                    f"'{_vis_enc(_op.get('columna', ''))}' por '{_nuevo_cap}'"
                )
            elif _t == "cambiar_titulo":
                _otros_conf.append(f"puse de título '{_op.get('texto', '')}'")
            elif _t == "ordenar":
                _dir_s = "descendente" if _op.get("direccion") == "desc" else "ascendente"
                _otros_conf.append(f"ordené por {_vis_enc(_op.get('columna', ''))} {_dir_s}")
            elif _t in ("quitar_seccion", "mostrar_seccion"):
                _sec_s = str(_op.get("seccion", ""))
                _accion_s = "quité" if _t == "quitar_seccion" else "activé"
                _otros_conf.append(f"{_accion_s} la sección {_sec_s}")
            elif _t == "limitar_filas":
                _otros_conf.append(f"limité la tabla a {_op.get('n', '')} filas")
            elif _t == "cambiar_tipo_grafico":
                _otros_conf.append("cambié el tipo de gráfico")

        def _join_y(items):
            if not items: return ""
            if len(items) == 1: return items[0]
            return ", ".join(items[:-1]) + " y " + items[-1]

        _partes_conf = []
        if _quitadas_conf:
            _partes_conf.append("quité " + _join_y(_quitadas_conf))
        if _renombradas_conf:
            _partes_conf.append("cambié " + _join_y(_renombradas_conf))
        for _o in _otros_conf:
            _partes_conf.append(_o[0].lower() + _o[1:])

        if _aplicados_et:
            if not _partes_conf:
                _partes_conf.append("apliqué los cambios que pediste")
            if len(_partes_conf) == 1:
                _cuerpo = _partes_conf[0]
            else:
                _cuerpo = ", ".join(_partes_conf[:-1]) + ", y " + _partes_conf[-1]
            _resp_et = "Listo. " + _cuerpo[0].upper() + _cuerpo[1:] + "."
            if _quitadas_conf:
                _resp_et += " Si querías conservar alguna, dime 'devuélvela'."
            else:
                _resp_et += " ¿Quieres otro cambio o genero el reporte?"
        elif _rechazados_et:
            _encab_list = [_encabezados_et.get(c, formatear_encabezado(c)) for c in _cols_vis_et]
            _resp_et = "No encontré esa columna. Las columnas son: " + ", ".join(_encab_list) + "."
        else:
            _resp_et = "No entendí qué cambio querías. Puedes pedir: quitar columna, ordenar por, cambiar el título, renombrar."

        return {
            "success": True,
            "tipo_respuesta": "vista_previa",
            "respuesta": _resp_et,
            "vista_previa": _vista_et,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [],
            "total_filas": conv.get("filas_devueltas") or 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": conv["log_id"],
            "cambios_aplicados": _aplicados_et,
            "cols_renombradas": [
                op.get("columna") for op in _ops_et
                if op.get("tipo") == "renombrar_columna"
            ],
            "columnas_opcionales": _opcionales_et,
        }

    # entender_tipo == "consulta" (o fallback): extraer SQL y continuar
    raw_sql = entender_resp.get("sql", "") or ""
    explicacion = entender_resp.get("explicacion", "")
    resumen_ejecutivo = entender_resp.get("resumen_ejecutivo", "")
    _graf = entender_resp.get("grafico", {})
    grafico_tipo = _graf.get("tipo", "") if isinstance(_graf, dict) else ""
    categoria = entender_resp.get("categoria", "")
    accion_bloqueada = bool(entender_resp.get("accion_bloqueada", False))

    # [PARTE 3] Regla fija Python para "stock bajo": siempre usar SQL fijo (resultados consistentes)
    _pregunta_lower = pregunta.lower()
    _es_stock_bajo = any(k in _pregunta_lower for k in _STOCK_BAJO_KEYS)
    if _es_stock_bajo:
        raw_sql = _build_stock_bajo_sql(context["sucursal_id"], context["is_admin"], sucursales)
        if not categoria:
            categoria = "inventario"
        if not explicacion:
            explicacion = "Artículos con stock por debajo del mínimo"
        logger.info("[PARTE3] Stock bajo: SQL dinámico aplicado (sucursal_id=%s, is_admin=%s).",
                    context["sucursal_id"], context["is_admin"])

    # Sanitizar columna saldo en SQL de Gemini para usuarios no-admin
    if not _es_stock_bajo and not context["is_admin"] and context["sucursal_id"] and raw_sql.strip():
        _sql_sanitizado, _sql_err = _sanitizar_sql_stock(
            raw_sql, context["sucursal_id"], context["is_admin"],
            context, pregunta, system_prompt, modelo_usado,
        )
        if _sql_err:
            return {"success": False, "error": _sql_err, "status_code": 403}
        if _sql_sanitizado:
            raw_sql = _sql_sanitizado

    # Red de seguridad: SQL sin FROM (texto fijo o SELECT 1)
    if raw_sql.strip() and not _re.search(r'\bFROM\b', raw_sql, _re.IGNORECASE):
        _fallback_conv = (explicacion or "").strip()
        if not _fallback_conv:
            _fallback_conv = "¿En qué puedo ayudarte con ventas, inventario, compras o clientes?"
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            sql_generado="",
            estado="OK",
            categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            modelo_usado=modelo_usado,
        )
        return {
            "success": True,
            "tipo_respuesta": "conversacion",
            "respuesta": _fallback_conv,
            "puede_generar_reporte": False,
            "sugerencia": None,
            "plantilla_disponible": None,
            "columnas": [], "filas": [], "total_filas": 0,
            "totales": {}, "tiene_grafico": False,
            "log_id": None,
        }

    # [F6] Bloqueo de acciones de escritura o SQL vacío
    if accion_bloqueada or not raw_sql.strip() or "WHERE 1 = 0" in raw_sql.upper():
        elapsed = (time.time() - start_time) * 1000
        log_query(
            user_id=context["user_id"],
            username=context["username"],
            sucursal_id=context["sucursal_id"],
            pregunta=pregunta,
            estado="ERROR_SECURITY",
            tiempo_ejecucion_ms=elapsed,
            mensaje_error="Acción bloqueada: consulta de escritura o SQL vacío rechazado.",
            modelo_usado=modelo_usado,
        )
        _r_blq = _resp_vaga(
            "Solo puedo consultar información, no modificarla ni eliminarla.")
        _r_blq["titulo"] = "Consulta no permitida"
        _r_blq["solo_lectura"] = True
        _r_blq["pregunta"] = "¿Qué datos quieres consultar?"
        return _r_blq

    # [F5] Aviso si el usuario menciona una sucursal diferente a la suya
    _suc_aviso_display = None
    if not context["is_admin"] and context["sucursal_nombre"]:
        _matches = _re.findall(r'sucursal\s+(\w+)', pregunta.lower())
        _suc_id = str(context["sucursal_id"])
        _suc_l  = context["sucursal_nombre"].lower()
        for _m in _matches:
            if _m != _suc_id and _m not in _suc_l:
                _suc_display = context["sucursal_nombre"]
                if _suc_display.lower().startswith("sucursal "):
                    _suc_display = _suc_display[9:]
                _suc_aviso_display = _suc_display
                explicacion = (
                    f"Solo tienes acceso a la Sucursal {_suc_display}. "
                    f"Se muestran los datos de tu sucursal. " + explicacion
                )
                break

    # 2. Validación de SQL con sql_guard (con reintento de Gemini si falta el filtro de sucursal)
    validated_sql = None
    try:
        validated_sql = validate_and_sanitize_sql(
            raw_sql,
            sucursal_id=context["sucursal_id"],
            is_admin=context["is_admin"],
            max_rows_limit=max_rows
        )
    except SQLValidationError as sve:
        if sve.is_sucursal_violation:
            _reintentos += 1
            # Reintento A: Pedir a Gemini que regenere incluyendo el filtro obligatorio
            logger.warning("Intento 1 falló por filtro de sucursal. Pidiendo regeneración a Gemini...")
            retry_prompt = (
                f"Pregunta original: {pregunta}\n"
                f"Tu consulta anterior fue: {raw_sql}\n"
                f"REGLA DE SEGURIDAD VIOLADA: Omitiste el filtro obligatorio 'idsucursal = {context['sucursal_id']}'. "
                f"Regenera la consulta SQL e incluye OBLIGATORIAMENTE 'idsucursal = {context['sucursal_id']}' en el WHERE."
            )
            try:
                retry_response = _call_gemini_con_reintento(system_prompt, retry_prompt)
                modelo_usado = retry_response.pop("_modelo_usado", modelo_usado)
                raw_sql = retry_response.get("sql", "")
                explicacion = retry_response.get("explicacion", explicacion)
                resumen_ejecutivo = retry_response.get("resumen_ejecutivo", resumen_ejecutivo)
                _graf_r = retry_response.get("grafico", {})
                grafico_tipo = _graf_r.get("tipo", grafico_tipo) if isinstance(_graf_r, dict) else grafico_tipo
                categoria = retry_response.get("categoria", categoria)
                validated_sql = validate_and_sanitize_sql(
                    raw_sql,
                    sucursal_id=context["sucursal_id"],
                    is_admin=context["is_admin"],
                    max_rows_limit=max_rows
                )
            except Exception as e_retry:
                elapsed = (time.time() - start_time) * 1000
                log_query(
                    user_id=context["user_id"],
                    username=context["username"],
                    sucursal_id=context["sucursal_id"],
                    pregunta=pregunta,
                    sql_generado=raw_sql,
                    estado="ERROR_SECURITY",
                    tiempo_ejecucion_ms=elapsed,
                    mensaje_error=f"Rechazado tras reintento: {e_retry}"
                )
                return {
                    "success": False,
                    "error": "Por políticas de seguridad y aislamiento de sucursal, no fue posible procesar la consulta.",
                    "status_code": 400
                }
        else:
            elapsed = (time.time() - start_time) * 1000
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado=raw_sql,
                estado="ERROR_VALIDATION",
                tiempo_ejecucion_ms=elapsed,
                mensaje_error=str(sve)
            )
            return {
                "success": False,
                "error": f"Consulta no permitida: {str(sve)}",
                "status_code": 400
            }

    # [F7b] Verificar que el SQL incluya el filtro de sucursal pedida por el admin
    if context["is_admin"] and sucursal_pedida_id and validated_sql:
        if not _re.search(rf'\bidsucursal\s*=\s*{sucursal_pedida_id}\b', validated_sql, _re.IGNORECASE):
            _r2_prompt = (
                f"Pregunta: {pregunta}\nSQL anterior (incorrecto): {validated_sql}\n"
                f"OBLIGATORIO: incluye en el WHERE 'idsucursal = {sucursal_pedida_id}'."
            )
            try:
                _r2 = _call_gemini_con_reintento(system_prompt, _r2_prompt)
                _r2.pop("_modelo_usado", None)
                _sql2 = validate_and_sanitize_sql(
                    _r2.get("sql", ""),
                    sucursal_id=context["sucursal_id"],
                    is_admin=context["is_admin"],
                    max_rows_limit=max_rows,
                )
                validated_sql = _sql2
                explicacion = _r2.get("explicacion", explicacion)
                categoria = _r2.get("categoria", categoria)
                grafico_tipo = (_r2.get("grafico") or {}).get("tipo", grafico_tipo)
            except Exception:
                pass  # Si el reintento falla, usar el SQL anterior

    logger.info("[ASISTENTE] admin=%s sucursal_pedida=%s sucursal_usada=%s",
                context["is_admin"], sucursal_pedida_nombre, context["sucursal_nombre"])

    # 3. Ejecución segura en MySQL (con un reintento de autocorrección si falla)
    columns = []
    rows = []
    t0_sql = time.time()
    _sql_fix_tried = False
    while True:
        try:
            # Los periodos en curso nunca deben traer fechas posteriores a hoy,
            # incluso si la base contiene datos cargados por error.
            validated_sql = _limitar_sql_a_hoy(validated_sql, pregunta)
            with connection.cursor() as cursor:
                cursor.execute(validated_sql)
                if cursor.description:
                    columns = [col[0] for col in cursor.description]
                    raw_rows = cursor.fetchall()
                    for r in raw_rows:
                        rows.append([serialize_cell_value(val) for val in r])
            break  # éxito
        except Exception as db_err:
            elapsed = (time.time() - start_time) * 1000
            logger.error("Error al ejecutar SQL en MySQL: %s. SQL: %s", db_err, validated_sql)
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado=validated_sql,
                estado="ERROR_SQL",
                tiempo_ejecucion_ms=elapsed,
                mensaje_error=str(db_err)
            )
            if _sql_fix_tried:
                return {
                    "success": False,
                    "error": "No pude completar la consulta con los datos solicitados. Intenta reformular tu pregunta.",
                    "status_code": 500
                }
            # Primer fallo: pedir corrección a Gemini
            _reintentos += 1
            logger.warning("SQL falló, pidiendo corrección a Gemini: %s", db_err)
            _fix_prompt = (
                f"Pregunta: {pregunta}\n"
                f"SQL que falló: {validated_sql}\n"
                f"Error MySQL: {db_err}\n"
                f"Corrige el SQL para que funcione. Responde SOLO con JSON con campos 'sql', 'explicacion', 'categoria'."
            )
            try:
                _r_fix = _call_gemini_con_reintento(system_prompt, _fix_prompt)
                _r_fix.pop("_modelo_usado", None)
                _sql_corregido = (_r_fix.get("sql") or "").strip()
                if not _sql_corregido:
                    raise ValueError("Gemini no devolvió SQL corregido")
                validated_sql = validate_and_sanitize_sql(
                    _sql_corregido,
                    sucursal_id=context["sucursal_id"],
                    is_admin=context["is_admin"],
                    max_rows_limit=max_rows,
                )
                if _r_fix.get("explicacion"):
                    explicacion = _r_fix["explicacion"]
                if _r_fix.get("categoria"):
                    categoria = _r_fix["categoria"]
                _sql_fix_tried = True
                logger.info("SQL corregido por Gemini, reintentando ejecución.")
            except Exception as _e_fix:
                logger.error("Autocorrección SQL falló: %s", _e_fix)
                return {
                    "success": False,
                    "error": "No pude completar la consulta con los datos solicitados. Intenta reformular tu pregunta.",
                    "status_code": 500
                }

    _t_sql = time.time() - t0_sql
    elapsed_ms = (time.time() - start_time) * 1000
    row_count = len(rows)
    logger.info("[ASISTENTE] SQL: %.0f ms | filas: %d", _t_sql * 1000, row_count)

    # [F3] Resumen ejecutivo para resultados vacíos
    if row_count == 0:
        _vacios = {
            "financiero": "No se registraron ventas en el período consultado.",
            "inventario": "No hay productos que cumplan esa condición.",
            "compras":    "No se registraron compras en el período consultado.",
            "clientes":   "No se encontraron clientes con ese criterio.",
        }
        if categoria in _vacios:
            resumen_ejecutivo = _vacios[categoria]

    # Regla de máxima prioridad: 1 sola fila → nunca gráfico, sin excepciones
    _pregunta_lower = pregunta.lower()
    if len(rows) <= 1:
        grafico_tipo = "ninguno"
    else:
        # Override: si el usuario pidió explícitamente un gráfico, ignorar "ninguno" de la IA
        _pide_grafico = any(k in _pregunta_lower for k in
                            ("diagrama", "gráfico", "grafico", "gráficame", "graficame"))
        if _pide_grafico and grafico_tipo in ("", "ninguno") and columns:
            _LABEL_KEYS = ("cliente", "proveedor", "producto", "vendedor", "sucursal", "categoria")
            cols_lower = [c.lower() for c in columns]
            has_time  = any(k in c for c in cols_lower for k in _TIME_KEYS)
            has_label = any(k in c for c in cols_lower for k in _LABEL_KEYS)
            if has_time:
                grafico_tipo = "barras_tiempo"
            elif has_label:
                grafico_tipo = "barras_h"
            else:
                grafico_tipo = "barras"

        # Override específico: "menos vendidos" → siempre barras_h
        _MENOS_KEYS = ("menos vendidos", "menos vendido", "menor venta", "menor movimiento")
        if any(k in _pregunta_lower for k in _MENOS_KEYS) and grafico_tipo in ("", "ninguno"):
            grafico_tipo = "barras_h"

    # 4. PASO 3 – RESPONDER: llamar a Gemini para redactar respuesta natural
    # Totales solo de importe/cantidad (nunca RUC, DNI, códigos ni comprobantes).
    _totales_resp = calcular_totales_y_kpis(columns, rows)

    t0_responder = time.time()
    _pregunta_responder = pregunta
    if _suc_aviso_display:
        _pregunta_responder = (
            pregunta
            + f"\n[NOTA]: La consulta se ejecutó para la Sucursal {_suc_aviso_display}."
            f" En tu respuesta nombra solo esta sucursal ({_suc_aviso_display}),"
            f" no la que el usuario mencionó."
        )
    (_gem_resp, _mostrar_tabla, _ofrecer_reporte,
     _gem_titulo, _gem_conclusion, _gem_pregunta) = _llamar_responder(
        _pregunta_responder, columns, rows, _totales_resp
    )
    _t_responder = time.time() - t0_responder

    if _gem_resp:
        respuesta_texto = _gem_resp
        mostrar_tabla = _mostrar_tabla
        ofrecer_reporte = _ofrecer_reporte
    else:
        # Fallback Python cuando RESPONDER falla
        _vacios_conv = {
            "financiero": "No se registraron ventas en el período consultado.",
            "inventario": "No hay productos que cumplan esa condición.",
            "compras":    "No se registraron compras en el período consultado.",
            "clientes":   "No se encontraron clientes con ese criterio.",
        }
        if row_count == 0:
            respuesta_texto = _vacios_conv.get(
                categoria,
                resumen_ejecutivo or "No se encontraron resultados para tu consulta."
            )
            mostrar_tabla = False
            ofrecer_reporte = False
        elif row_count == 1:
            _exp1 = (explicacion or "Consulta procesada").rstrip(".")
            _partes_val = [
                formatear_celda(_col, _val)
                for _col, _val in zip(columns, rows[0])
                if _val not in (None, "")
            ]
            _partes_lbl = [
                f"{formatear_encabezado(_col)}: {formatear_celda(_col, _val)}"
                for _col, _val in zip(columns, rows[0])
                if _val not in (None, "")
            ]
            if len(_partes_val) == 1:
                respuesta_texto = f"{_exp1}: {_partes_val[0]}."
            elif _partes_lbl:
                respuesta_texto = _exp1 + ". " + " · ".join(_partes_lbl[:4]) + "."
            else:
                respuesta_texto = _exp1 + "."
            mostrar_tabla = False
            ofrecer_reporte = False
        else:
            # Tras un 503 con filas ya obtenidas, usar texto natural (total,
            # periodo y pregunta) en vez del listado de hallazgos técnico.
            respuesta_texto = _fallback_texto_natural(
                pregunta, columns, rows, _totales_resp, categoria, resumen_ejecutivo,
                context=context,
            )
            mostrar_tabla = False
            ofrecer_reporte = row_count > 0

    # PASO 3: determinar campo mostrar y forzar ofrecer_reporte=False
    _preg_norm_m = _qt((pregunta or "").strip()).lower()
    _TABLA_KEYS_M = (
        "tabla", "en tabla", "listado", "lista", "detalle", "detallado",
        "a detalle", "registro", "registros", "muestrame", "muéstrame",
        "me muestras", "muestramelo", "muéstramelo", "me muestra",
        "informacion completa", "información completa", "datos completos",
        "sus datos", "muestrame todo", "muéstrame todo", "lista completa",
        "ver todos", "todos los datos", "el listado",
    )
    # Si pidió reporte/informe/descarga, esta frase no debe forzar tabla: el
    # flujo de reporte conversacional es el que decide (vista previa o archivo).
    _pide_reporte_txt_m = any(k in _preg_norm_m for k in (
        "reporte", "informe", "descargar", "descarga", "pdf", "excel", "documento",
    ))
    _pide_tabla_m = (not _pide_reporte_txt_m) and any(
        k in _preg_norm_m for k in _TABLA_KEYS_M
    )
    _pide_grafico_m = any(k in _preg_norm_m for k in (
        "grafico", "gráfico", "barras", "barra", "linea", "línea", "graficalo", "grafícalo"
    ))
    # El gráfico solo aparece cuando el usuario lo pidió (en esta frase o en el
    # flujo de intención guardado). Gemini nunca lo decide por su cuenta.
    _grafico_solicitado_m = bool(_pide_grafico_m or _grafico_vago_resuelto)
    if not _grafico_solicitado_m:
        grafico_tipo = "ninguno"
    # Tabla y gráfico: solo cuando el usuario los pidió explícitamente.
    mostrar_tabla = _pide_tabla_m and row_count > 0
    _mostrar_campo = "tabla" if _pide_tabla_m else ("grafico" if _grafico_solicitado_m else "texto")
    if _grafico_vago_resuelto and row_count > 0:
        _mostrar_campo = "grafico"
        grafico_tipo = _grafico_vago_resuelto or grafico_tipo
    if row_count <= 1:
        mostrar_tabla = False
        if not _grafico_solicitado_m:
            _mostrar_campo = "texto"
            grafico_tipo = "ninguno"
    ofrecer_reporte = False  # nunca auto-ofrecer; el usuario pide reporte explícitamente

    # Descartar resúmenes de Gemini que solo repiten una fila con porcentaje.
    respuesta_texto = _resumen_claro_o_total(respuesta_texto, _totales_resp)

    # [F5] Anteponer aviso de sucursal si el no-admin preguntó por otra sucursal
    if _suc_aviso_display:
        respuesta_texto = (
            f"Solo tienes acceso a la Sucursal {_suc_aviso_display}. "
            f"Te muestro sus datos. {respuesta_texto}"
        )

    # Si el texto menciona el periodo en curso, se corrige el rango hasta hoy
    # y se deja el texto sin dobles puntos ni plurales incoherentes.
    respuesta_texto = _limpiar_texto_respuesta(respuesta_texto, pregunta, row_count)
    # Texto fijo para stock bajo, aunque Gemini haya respondido "Tenemos en N registros".
    if (categoria == "inventario" and row_count > 0
            and any(k in _pregunta_lower for k in _STOCK_BAJO_KEYS)):
        _txt_sb = _texto_stock_bajo_natural(columns, rows)
        if _txt_sb:
            respuesta_texto = _txt_sb

    # Ventas agrupadas por vendedor: texto natural, sin "Consulta de la sucursal".
    if (row_count > 0 and "vendedor" in _pregunta_lower
            and any("vendedor" in str(c).lower() for c in columns)):
        _txt_vend = _texto_ventas_por_vendedor(pregunta, columns, rows)
        if _txt_vend:
            respuesta_texto = _txt_vend

    # 5. Registro de auditoría exitoso en SQLite (NUNCA en MySQL de la empresa)
    log_id = log_query(
        user_id=context["user_id"],
        username=context["username"],
        sucursal_id=context["sucursal_id"],
        pregunta=pregunta,
        sql_generado=validated_sql,
        estado="OK",
        filas_devueltas=row_count,
        tiempo_ejecucion_ms=elapsed_ms,
        modelo_usado=modelo_usado,
        categoria=categoria,
        explicacion=explicacion,
        resumen=resumen_ejecutivo,
    )
    # Etapa 2: crear conversación activa. Las plantillas solo se usan si el
    # usuario pide «usa mi plantilla X», nunca de forma automática.
    if row_count > 0 and log_id and log_id > 0:
        crear_conversacion(context["user_id"], log_id)

    # 6a. Enriquecer filas con columnas opcionales (BD + derivadas); ocultas por defecto
    _opcionales_keys = []
    if row_count > 0 and categoria:
        try:
            columns, rows, _opcionales_keys = _enriquecer_filas(
                categoria, columns, rows,
                sucursal_id=context.get("sucursal_id"),
                is_admin=context.get("is_admin", False),
            )
        except Exception as _e_opt:
            logger.warning("_enriquecer_filas falló: %s", _e_opt)

    # 6. Calcular totales de importe/cantidad (para fila de resumen en frontend)
    totales = calcular_totales_y_kpis(columns, rows)

    # Sin sugerencias automáticas de reporte ni de plantillas: el usuario decide.
    _sugerencia = None
    _plantilla_disponible = None

    logger.info(
        "[ASISTENTE] tiempos: entender=%.1fs sql=%.1fs responder=%.1fs reintentos=%d modelo=%s",
        _t_entender, _t_sql, _t_responder, _reintentos, modelo_usado,
    )

    # ── Actualizar contexto de conversación ──────────────────────────────────
    try:
        _ctx_turno = {
            "pregunta": (pregunta_completa or pregunta)[:300],
            "resumen": (respuesta_texto or explicacion or "")[:300],
            "ts": datetime.now().isoformat(),
        }
        _ctx_tema = {
            "categoria": categoria or "",
            "sql": validated_sql or "",
            "columnas": columns or [],
            "filas_devueltas": row_count,
            "periodo_etiqueta": entender_resp.get("periodo_etiqueta", ""),
            "fecha_inicio": entender_resp.get("fecha_inicio", ""),
            "fecha_fin": entender_resp.get("fecha_fin", ""),
            "filtros_activos": entender_resp.get("filtros_activos", {}),
            "grafico_tipo": grafico_tipo or "ninguno",
            # El gráfico queda en pantalla hasta que el usuario pida otra cosa:
            # «muéstrame la tabla» debe conservarlo y devolver ambos.
            "grafico_activo": bool(row_count > 0
                                   and grafico_tipo not in ("", "ninguno")),
        }
        _sujeto_final = str(explicacion or "").strip()
        if (not _sujeto_final
                or "consulta de la sucursal" in _sujeto_final.lower()):
            _sujeto_final = str(pregunta_completa or pregunta or "los datos").strip()
        _pend_final = _armar_pendiente_resultado(
            {"respuesta": respuesta_texto, "columnas": columns, "filas": rows,
             "total_filas": row_count, "totales": totales, "log_id": log_id},
            ["tabla", "grafico", "comparacion"],
            sujeto=_sujeto_final, categoria=categoria or "")
        upsert_contexto(
            context["user_id"], nuevo_turno=_ctx_turno, tema_activo=_ctx_tema,
            pregunta_pendiente=(_json_global.dumps(_pend_final, ensure_ascii=False)
                                if _pend_final else None),
        )
    except Exception as _e_ctx:
        logger.warning("upsert_contexto final falló (no crítico): %s", _e_ctx)
        _pend_final = None

    # Lista ranking: para respuestas de texto con top-N (productos, clientes, vendedores).
    # Se construye solo cuando el orquestador responde en modo texto (no tabla).
    _lista_ranking = None
    _tarjetas = []
    if row_count > 0 and _mostrar_campo not in ("tabla",):
        _tarjetas = _construir_tarjetas(categoria, columns, rows, totales, context)

    return {
        "success": True,
        "tipo_respuesta": "consulta",
        "pregunta": pregunta,
        "pendiente_resultado": _pend_final if row_count > 0 else None,
        "explicacion": explicacion,
        "respuesta": respuesta_texto,
        "titulo": _gem_titulo,
        "conclusion": _gem_conclusion,
        "pregunta": _gem_pregunta,
        "mostrar": _mostrar_campo,
        "mostrar_tabla": mostrar_tabla,
        "ofrecer_reporte": False,
        "sugerencia": None,
        "puede_generar_reporte": row_count > 0,
        "plantilla_disponible": _plantilla_disponible,
        "sql": validated_sql if context["is_admin"] else None,
        "columnas": columns,
        "filas": rows,
        "total_filas": row_count,
        "tiene_grafico": grafico_tipo not in ("", "ninguno"),
        "grafico_tipo": grafico_tipo or "ninguno",
        "grafico_solicitado": _grafico_solicitado_m,
        "opciones": None,
        "log_id": log_id,
        "tiempo_ms": round(elapsed_ms, 2),
        "sucursal": context["sucursal_nombre"],
        "max_rows_alcanzado": row_count >= max_rows,
        "totales": totales,
        "columnas_opcionales": _opcionales_keys,
        "preguntas_relacionadas": _generar_preguntas_relacionadas(pregunta, columns, categoria, context) if row_count > 0 else [],
        "lista_ranking": _lista_ranking,
        "tarjetas": _tarjetas,
    }


# ── Formato estándar de respuesta (punto 5) ───────────────────────────────────
# Toda respuesta (incluidos errores) expone: titulo, texto, tarjetas, lista,
# conclusion y pregunta. "respuesta" se conserva por compatibilidad con la
# regresión y con los clientes que ya la consumen.
_FMT_TITULO_CAT = {
    "ventas": "Ventas",
    "financiero": "Ventas",
    "compras": "Compras",
    "inventario": "Inventario",
    "clientes": "Clientes",
    "clientes_nuevos": "Clientes nuevos",
    "productos": "Productos",
    "proveedores": "Proveedores",
    "cobranzas": "Cobranzas",
    "conteo": "Conteo",
}


def _fmt_titulo_respuesta(r: dict, pregunta: str) -> str:
    _titulo_dado = str(r.get("titulo") or "").strip()
    if _titulo_dado and _qt(_titulo_dado).lower() != _qt(pregunta or "").lower():
        return _titulo_dado[:70]
    tr = str(r.get("tipo_respuesta") or "")
    if tr == "vista_previa":
        return "Vista previa del reporte"
    if tr == "eleccion_tipo":
        return "Tipo de reporte"
    if tr in ("comparacion", "comparacion_libre"):
        return "Comparación de periodos"
    cat = str(r.get("categoria") or "")
    if cat in _FMT_TITULO_CAT:
        return _FMT_TITULO_CAT[cat]
    _np = _qt(pregunta or "").lower()
    if any(k in _np for k in ("mas vendidos", "top productos", "productos top")):
        return "Productos más vendidos"
    if "semana" in _np:
        return "Ventas de la semana"
    if "mes" in _np:
        return "Ventas del mes"
    if any(k in _np for k in ("debe", "cobranza", "por cobrar")):
        return "Cobranzas"
    if "cliente" in _np:
        return "Clientes"
    if "reporte" in _np or "informe" in _np or "registro" in _np:
        _resto = _np.split(" de ", 1)
        return ("Reporte de " + _resto[1].split()[0]) if len(_resto) > 1 and _resto[1].split() else "Reporte"
    if any(k in _np for k in ("muestras", "muestrame", "muestreme")):
        return "Resultado en tabla"
    # Los títulos se generan por tipo de resultado: nunca se copia la pregunta.
    if r.get("grafico_solicitado") and r.get("tiene_grafico"):
        if (str(r.get("mostrar") or "") == "tabla_grafico"
                or str(r.get("orden_mostrar") or "")):
            return "Gráfico y tabla del resultado"
        return "Gráfico del resultado"
    if str(r.get("mostrar") or "") in ("tabla", "datos"):
        return "Resultado en tabla"
    if str(r.get("tipo_respuesta") or "") == "conversacion":
        return "¿En qué puedo ayudarte?"
    base = str(r.get("explicacion") or "").strip()
    if not base:
        return "Resultado de tu consulta"
    palabras = base.split()[:5]
    return (" ".join(palabras).strip(".,:;!?") or "Resultado de tu consulta")[:60]


_FMT_PREGUNTA_RE = _re.compile(r"¿[^\n?]*\?|[^\n.?!]*\?(?=\s|$)")
_FMT_NUM_RE = _re.compile(
    r"(?<![\w*/])((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?!\d|,\d|\.\d|/)"
)


def _fmt_sin_markdown(texto) -> str:
    """Títulos y preguntas van como texto plano: sin marcas **."""
    return str(texto or "").replace("**", "").strip()


def _fmt_negritas(texto: str) -> str:
    if not texto or "**" in texto:
        return texto or ""
    return _FMT_NUM_RE.sub(r"**\1**", texto).strip()


def _fmt_separar_pregunta(texto: str) -> tuple:
    """Devuelve (cuerpo, última pregunta) sin alterar el texto original."""
    valor = str(texto or "").strip()
    if not valor:
        return "", ""
    encontradas = [m.group(0).strip() for m in _FMT_PREGUNTA_RE.finditer(valor)]
    if not encontradas:
        return valor, ""
    cuerpo = valor
    for p in encontradas:
        cuerpo = cuerpo.replace(p, " ")
    cuerpo = _re.sub(r"\s+", " ", cuerpo).strip(" .;:")
    return cuerpo, encontradas[-1]


def _fmt_pregunta_por_tipo(r: dict) -> str:
    tr = str(r.get("tipo_respuesta") or "")
    if tr == "vista_previa":
        return "Puedes descargarlo en PDF o Excel desde la vista previa."
    if tr == "eleccion_tipo":
        return "¿Qué tipo de reporte quieres?"
    if tr in ("comparacion", "comparacion_libre"):
        return "¿Quieres comparar con otro periodo?"
    return "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?"


def _fmt_lista_respuesta(r: dict) -> list:
    lista = r.get("lista")
    if isinstance(lista, list) and lista:
        return [str(x) for x in lista]
    lr = r.get("lista_ranking")
    if isinstance(lr, dict):
        return [
            " · ".join(str(c) for c in fila)
            for fila in (lr.get("filas") or [])
        ]
    return []


def _formatear_respuesta_estandar(r: dict, pregunta: str = "") -> dict:
    """Añade el formato estándar sin borrar ningún campo existente."""
    if not isinstance(r, dict):
        return r
    if r.get("success") is False:
        base = str(r.get("error") or "No pude completar la consulta.")
        cuerpo, preg = _fmt_separar_pregunta(base)
        r.setdefault("titulo", "No pude completar la consulta")
        r["titulo"] = _fmt_sin_markdown(r["titulo"])
        r.setdefault("texto", _fmt_negritas(cuerpo or base))
        r.setdefault("tarjetas", [])
        r.setdefault("lista", [])
        r.setdefault("conclusion", "")
        _preg_err = str(r.get("pregunta") or "").strip()
        if "?" not in _preg_err and "¿" not in _preg_err:
            _preg_err = ""
        r["pregunta"] = _fmt_sin_markdown(preg or _preg_err or "¿Lo intentamos de nuevo?")
        return r

    r["titulo"] = (_fmt_sin_markdown(r.get("titulo"))[:70]
                   or _fmt_sin_markdown(_fmt_titulo_respuesta(r, pregunta))[:70])
    r["tarjetas"] = r.get("tarjetas") or []
    r["lista"] = r.get("lista") or _fmt_lista_respuesta(r)

    # Confirmaciones guiadas y mensajes de ayuda: el texto ya viene armado en
    # varias líneas y con su propia pregunta final; no debe aplanarse.
    if r.get("_texto_literal"):
        r["texto"] = _fmt_negritas(str(r.get("respuesta") or ""))
        r["conclusion"] = str(r.get("conclusion") or "").strip()
        r["pregunta"] = _fmt_sin_markdown(r.get("pregunta") or "")
        return r

    # La edición del PDF trae su propia pregunta (con texto después del «?»).
    # El separador genérico cortaría en el primer signo, así que se conserva.
    if r.get("_pdf_edit_respuesta"):
        crudo_edit = str(r.get("respuesta") or "").strip()
        cuerpo_edit, _ = _fmt_separar_pregunta(crudo_edit)
        r["texto"] = _fmt_negritas(cuerpo_edit or crudo_edit)
        r["conclusion"] = ""
        r["pregunta"] = _fmt_sin_markdown(r.get("pregunta") or "")
        return r

    # El botón «Comparación» solo aparece si el USUARIO pidió comparar (no cuando
    # el asistente ofrece la comparación al final de una respuesta).
    if r.get("comparacion_solicitada") is None:
        _pn_comp = _normalizar_pregunta(pregunta)
        r["comparacion_solicitada"] = bool(
            str(r.get("tipo_respuesta") or "") in ("comparacion", "comparacion_libre")
            or _re.search(r"\bcompar\w*\b", _pn_comp))
    if r["comparacion_solicitada"] and r.get("tiene_grafico"):
        r["grafico_solicitado"] = True

    crudo = str(r.get("respuesta") or r.get("explicacion") or "").strip()
    cuerpo, preg = _fmt_separar_pregunta(crudo)
    if not cuerpo and crudo:
        cuerpo, preg = crudo, ""
    frases = [f.strip() for f in _re.split(r"(?<=[.!])\s+", cuerpo) if f.strip()]
    r["texto"] = _fmt_negritas(" ".join(frases[:2]) or cuerpo)
    _conclusion_detectada = " ".join(frases[2:])
    # Las listas con viñetas ya las dibuja la interfaz (tablaOpciones/lista);
    # no deben aplanarse dentro de la conclusión.
    if "•" in _conclusion_detectada or "\n" in _conclusion_detectada:
        _conclusion_detectada = ""
    r["conclusion"] = _fmt_negritas(_conclusion_detectada) or str(
        r.get("conclusion") or "").strip()
    _pregunta_gem = str(r.get("pregunta") or "").strip()
    if "?" not in _pregunta_gem and "¿" not in _pregunta_gem:
        _pregunta_gem = ""
    r["pregunta"] = _fmt_sin_markdown(preg or _pregunta_gem or _fmt_pregunta_por_tipo(r))
    return r


def _registrar_tema_reciente(user: User, pregunta: str, respuesta: dict) -> None:
    """Guarda los últimos 5 temas para seguimientos como «esos comprobantes»."""
    try:
        if not isinstance(respuesta, dict) or respuesta.get("success") is False:
            return
        if not respuesta.get("filas") and not respuesta.get("respuesta"):
            return
        _ctx = get_contexto_activo(user.id) or {}
        _ta = dict(_ctx.get("tema_activo") or {})
        _hist = [h for h in (_ta.get("temas_recientes") or [])
                 if isinstance(h, dict) and h.get("pregunta") != pregunta]
        def _limpiar(filas):
            return [[serialize_cell_value(v) for v in f]
                    for f in (filas or [])[:30]]
        _cat = str(respuesta.get("categoria") or "").strip() or _inferir_categoria_tema(
            pregunta, respuesta.get("columnas"))
        _sujeto = (str(respuesta.get("titulo") or "").strip()
                   or str(respuesta.get("explicacion") or "").strip()
                   or str(pregunta)[:80])
        _hist.append({
            "pregunta": str(pregunta)[:200],
            "sujeto": _sujeto[:80],
            "categoria": _cat,
            "columnas": [str(c) for c in (respuesta.get("columnas") or [])],
            "filas": _limpiar(respuesta.get("filas")),
            "columnas_completas": [str(c) for c in (
                respuesta.get("columnas_completas")
                or respuesta.get("columnas") or [])],
            "filas_completas": _limpiar(
                respuesta.get("filas_completas") or respuesta.get("filas")),
            "idclientes": [serialize_cell_value(v) for v in (
                respuesta.get("idclientes") or [])],
            "fecha_inicio": str(respuesta.get("fecha_inicio") or ""),
            "fecha_fin": str(respuesta.get("fecha_fin") or ""),
            "periodo_etiqueta": str(respuesta.get("periodo_etiqueta") or ""),
            "sql": str(respuesta.get("sql") or "")[:2000],
            "log_id": respuesta.get("log_id"),
        })
        _ta["temas_recientes"] = _hist[-5:]
        upsert_contexto(user.id, None, _ta, _ctx.get("pregunta_pendiente"))
    except Exception as _e_hist:
        logger.warning("no se pudo registrar el tema reciente: %s", _e_hist)


# ── PDF tipados: listado, comparativo y ranking ──────────────────────────────
# Estos helpers solo reempaquetan datos ya calculados por el orquestador. El
# comparativo vuelve a ejecutar la acción «comparar_libre» (SELECT, con filtro
# de sucursal y sin días futuros) para recuperar las dos series reales.
_PDF_TIPOS_TIPADOS = ("listado", "comparativo", "ranking", "resumen",
                      "alertas", "ventas")
_PDF_NOMBRES_TIPO = {
    "listado": "listado", "comparativo": "comparativo", "ranking": "ranking",
    "resumen": "resumen", "alertas": "alertas", "ventas": "ventas",
}
# Edición del PDF ya generado (por chat): solo título y color principal.
_PDF_EDIT_PENDIENTE = "pdf_editar"
# Alias para no tocar los llamados existentes: la pregunta final es la misma
# tanto al generar como al editar, y siempre habla de «documento».
_PDF_PREGUNTA_EDITAR = PREGUNTA_FINAL_DOCUMENTO
_PDF_MENU_GENERAL = (
    "¿Qué quieres cambiar del documento? 1. Título 2. Color 3. Columnas 4. Orden")
_PDF_SOLO_TITULO_COLOR = (
    "Por ahora solo puedo cambiar el título y el color principal del PDF.")
_PDF_MENU_EDITAR = (
    "¿Qué quieres cambiar del PDF? 1. Título  2. Color "
    "(acepta número, texto o typo)")
_PDF_OPCIONES_COLOR = (
    ("azul", "Azul"), ("verde", "Verde"), ("rojo", "Rojo"),
    ("naranja", "Naranja"), ("gris", "Gris"))
_PDF_TIPOS_TITULO_COLOR = {
    "azul": "azul", "azult": "azul", "asul": "azul",
    "verde": "verde", "berde": "verde", "verd": "verde",
    "rojo": "rojo", "rrojo": "rojo", "royo": "rojo",
    "naranja": "naranja", "narnaja": "naranja", "naranj": "naranja",
    "gris": "gris", "griss": "gris", "gray": "gris",
}
_PDF_MONEDA_CLAVES = (
    "total", "monto", "importe", "igv", "precio", "subtotal", "comprado",
    "vendido", "pagar",
)
_PDF_CANTIDAD_CLAVES = (
    "cantidad", "unidades", "comprobantes", "compras", "ventas", "productos",
)
# Un pedido nuevo (tipo o periodo) manda más que el modo edición del PDF.
_RE_NUEVO_PEDIDO_TRAS_PDF = _re.compile(
    r"\b(?:ventas?|vend\w*|compras?|clientes?|inventario|productos?|"
    r"cobran\w*|cobra\w*|credito|cr[eé]dito|facturas?|boletas?|"
    r"hoy|ayer|esta\s+semana|semana\s+pasada|este\s+mes|mes\s+pasado|"
    r"este\s+a[nñ]o|anio\s+pasado|ene\w*|feb\w*|mar\w*|abr\w*|may\w*|"
    r"jun\w*|jul\w*|ago\w*|sep\w*|set\w*|oct\w*|nov\w*|dic\w*)\b",
    _re.IGNORECASE,
)
_RE_EDICION_PDF_CHAT = _re.compile(
    r"\b(?:editar|cambia|cambiar|ponle|poner|pon|agrega|agregar|quita|"
    r"quitar|modifica|modificar|titulo|color|ordena|ordenar|orden|"
    r"columna|columnas|comprobante|serie|numero|n[uú]mero|codigo|c[oó]digo|"
    r"cliente|ruc|dni|estado|igv|subtotal|facturas?|boletas?|"
    r"solo\s+muestre|muestre)\b",
    _re.IGNORECASE,
)


def _es_pedido_nuevo_tras_pdf(texto: str) -> bool:
    normal = _qt(str(texto or "")).lower()
    if _RE_EDICION_PDF_CHAT.search(normal):
        return False
    return bool(_RE_NUEVO_PEDIDO_TRAS_PDF.search(normal))


def _pdf_edit_color_explicito(texto: str) -> bool:
    """Solo un color escrito (o «más oscuro») regenera fuera del menú de color."""
    t = _qt(str(texto or "")).lower()
    if "mas oscur" in t:
        return True
    return any(_re.search(r"\b" + _re.escape(k) + r"\w*\b", t)
               for k in _PDF_TIPOS_TITULO_COLOR)


def _pdf_txt(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, Decimal):
        if valor == valor.to_integral_value():
            return f"{int(valor):,}"
        return f"{float(valor):,.2f}"
    if isinstance(valor, float):
        return f"{valor:,.2f}"
    return str(valor)


def _pdf_num(valor) -> float:
    if isinstance(valor, (int, float, Decimal)):
        return float(valor)
    texto = _pdf_txt(valor).replace("S/", "").replace(",", "").strip()
    encontrado = _re.search(r"-?\d+(?:\.\d+)?", texto)
    return float(encontrado.group()) if encontrado else 0.0


def _pdf_money(valor) -> str:
    return f"S/ {_pdf_num(valor):,.2f}"


def _pdf_es_moneda(clave) -> bool:
    texto = _qt(str(clave or "")).lower()
    return any(k in texto for k in _PDF_MONEDA_CLAVES)


def _pdf_es_cantidad(clave) -> bool:
    texto = _qt(str(clave or "")).lower()
    return any(k in texto for k in _PDF_CANTIDAD_CLAVES)


def _pdf_columnas(respuesta: dict) -> list:
    columnas = []
    for col in (respuesta.get("columnas") or respuesta.get("columnas_completas") or []):
        columnas.append(str(col.get("key") or col.get("label") or col)
                        if isinstance(col, dict) else str(col))
    return columnas


def _pdf_etiqueta_columna(columna: str) -> str:
    nombres = {
        "idfactura": "ID factura", "idcompra": "ID compra",
        "idsucursal": "ID sucursal", "serie": "Serie", "numero": "Número",
        "fecha": "Fecha", "total": "Total", "documen": "Tipo",
        "num_productos": "Productos", "igv_compra": "IGV",
        "Cliente": "Cliente", "Apellidos": "Apellidos",
        "comprobantes": "Comprobantes", "total_comprado": "Total",
        "producto": "Producto", "cantidad_vendida": "Unidades",
        "monto_total": "Total", "Marca": "Marca", "Total vendido": "Total",
        "Unidades": "Unidades",
    }
    return nombres.get(columna, str(columna))


def _pdf_periodo(respuesta: dict) -> str:
    texto = str(respuesta.get("respuesta") or "")
    encontrado = _re.match(r"\s*(Periodo del [^.]+)", texto, _re.IGNORECASE)
    if encontrado:
        return encontrado.group(1)
    return str(respuesta.get("periodo_etiqueta")
               or respuesta.get("periodo") or "")


def _pdf_periodo_desde_pregunta(pregunta: str) -> str:
    texto = _qt(str(pregunta or "")).lower()
    for periodo in ("este mes", "esta semana", "mes pasado", "semana pasada",
                    "hoy", "ayer"):
        if periodo in texto:
            return periodo
    encontrado = _re.search(
        r"\b(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|"
        r"setiembre|octubre|noviembre|diciembre)\b", texto)
    return encontrado.group(1) if encontrado else ""


def _pdf_rango_fechas(pregunta: str, respuesta: dict):
    """Fechas exactas del resultado ya mostrado (reales, sin inventar)."""
    hoy = date.today()

    def _parse(valor):
        if isinstance(valor, datetime):
            return valor.date()
        if isinstance(valor, date):
            return valor
        try:
            return date.fromisoformat(str(valor)[:10])
        except (TypeError, ValueError):
            return None

    inicio = _parse((respuesta or {}).get("fecha_inicio"))
    fin = _parse((respuesta or {}).get("fecha_fin"))
    if not (inicio and fin):
        texto = str((respuesta or {}).get("respuesta") or "")
        encontrado = _re.search(
            r"Periodo del (\d{1,2})/(\d{1,2})(?:/(\d{4}))?\s+al\s+"
            r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", texto, _re.IGNORECASE)
        if encontrado:
            anio_ini = int(encontrado.group(3) or hoy.year)
            anio_fin = int(encontrado.group(6) or anio_ini)
            try:
                inicio = date(anio_ini, int(encontrado.group(2)),
                              int(encontrado.group(1)))
                fin = date(anio_fin, int(encontrado.group(5)),
                           int(encontrado.group(4)))
            except ValueError:
                inicio = fin = None
    if not (inicio and fin):
        simple = _detectar_periodo_simple(pregunta)
        if simple:
            inicio, fin = simple[0], simple[1]
    if not (inicio and fin):
        etiqueta = _periodo_en_respuesta_vago(pregunta)
        rango = _rango_desde_etiqueta(etiqueta)
        if rango:
            inicio, fin = rango[0], rango[1]
    if inicio and fin and fin < inicio:
        return None, None
    return inicio, fin


def _pdf_periodo_rango(inicio, fin) -> str:
    """Periodo para la cabecera: 01/11/2026 – 29/11/2026."""
    if not inicio or not fin:
        return ""
    return (f"{inicio.day:02d}/{inicio.month:02d}/{inicio.year} – "
            f"{fin.day:02d}/{fin.month:02d}/{fin.year}")


def _pdf_etiqueta_periodo(inicio, fin, pregunta: str = "") -> str:
    """Etiqueta breve del periodo para títulos: 'noviembre 2026'."""
    if not inicio or not fin:
        return _pdf_periodo_desde_pregunta(pregunta)
    if inicio == fin:
        return f"{inicio.day:02d}/{inicio.month:02d}/{inicio.year}"
    if inicio.year == fin.year and inicio.month == fin.month:
        return f"{_MESES_NOMBRE[inicio.month - 1].lower()} {inicio.year}"
    if inicio.year == fin.year:
        return (f"{_MESES_NOMBRE[inicio.month - 1].lower()} – "
                f"{_MESES_NOMBRE[fin.month - 1].lower()} {fin.year}")
    return f"{inicio.year} – {fin.year}"


def _pdf_tipo_comprobante(pregunta: str):
    """(documentos permitidos, título) según lo que pidió el usuario."""
    texto = _qt(str(pregunta or "")).lower()
    tipos = (
        (("nota de credito", "notas de credito", "nota cred", "notas credito"),
         ("NCR", "NC"), "Notas de crédito emitidas"),
        (("factura",), ("FAC",), "Facturas emitidas"),
        (("boleta",), ("BOL",), "Boletas emitidas"),
        (("comprobante", "venta"), ("FAC", "BOL"), "Comprobantes de venta"),
    )
    for palabras, documentos, titulo in tipos:
        if any(p in texto for p in palabras):
            return set(documentos), titulo
    return {"FAC", "BOL"}, "Comprobantes de venta"


def _pdf_fecha_ddmmyyyy(valor) -> str:
    if isinstance(valor, (date, datetime)):
        return f"{valor.day:02d}/{valor.month:02d}/{valor.year}"
    texto = str(valor or "").strip()
    encontrado = _re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", texto)
    if encontrado:
        return (f"{int(encontrado.group(3)):02d}/"
                f"{int(encontrado.group(2)):02d}/{encontrado.group(1)}")
    return texto or "—"


def _pdf_cortar(texto: str, maximo: int = 32) -> str:
    limpio = " ".join(str(texto or "").split())
    return limpio if len(limpio) <= maximo else limpio[:maximo - 1].rstrip() + "…"


def _pdf_enriquecer_comprobantes(respuesta: dict) -> dict:
    """Cliente/RUC/Estado reales por idfactura (SELECT acotado, nunca inventado)."""
    columnas = [str(c) for c in _pdf_columnas(respuesta)]
    filas = list(respuesta.get("filas") or [])
    idx_id = _pdf_indice(columnas, ("idfactura",))
    if idx_id is None:
        return {}
    ids = []
    for fila in filas:
        try:
            valor = int(fila[idx_id])
        except (TypeError, ValueError, IndexError):
            continue
        if valor not in ids:
            ids.append(valor)
    if not ids:
        return {}
    # Los IDs vienen de las filas ya ejecutadas; la SELECT es solo de lectura.
    cerco = ",".join(str(int(v)) for v in ids[:200])
    sql = (
        "SELECT f.idfactura, "
        "  COALESCE(c.nombre,''), COALESCE(c.apellidos,''), "
        "  COALESCE(c.ruc,''), COALESCE(c.documento,''), "
        "  COALESCE(c.tip_iden,''), COALESCE(f.estado,'') "
        "FROM factura f LEFT JOIN clientes c ON c.idcliente = f.idcliente "
        f"WHERE f.idfactura IN ({cerco})"
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql)
            filas_sql = cursor.fetchall()
    except Exception as exc:
        logger.warning("no se pudo enriquecer el listado con clientes: %s", exc)
        return {}
    resultado = {}
    for fila in filas_sql:
        nombre = " ".join(
            parte.strip() for parte in (fila[1], fila[2]) if str(parte or "").strip()
        ).strip() or "—"
        ruc = str(fila[3] or "").strip() or str(fila[4] or "").strip()
        tipo_doc = str(fila[5] or "").strip()
        if ruc and tipo_doc == "1" and len(ruc) == 8:
            ruc = f"DNI {ruc}"
        elif ruc:
            ruc = f"RUC {ruc}" if not ruc.upper().startswith(("RUC", "DNI")) else ruc
        resultado[int(fila[0])] = {
            "cliente": nombre,
            "ruc": ruc or "—",
            "estado": str(fila[6] or "").strip(),
        }
    return resultado


def _pdf_indice(columnas: list, palabras: tuple):
    for idx, col in enumerate(columnas):
        texto = _qt(str(col)).lower()
        if any(palabra in texto for palabra in palabras):
            return idx
    return None


def _payload_listado(pregunta: str, respuesta: dict, sucursal: str = "") -> dict:
    """Listado de comprobantes: solo el tipo pedido y con los datos reales."""
    columnas = [str(c) for c in _pdf_columnas(respuesta)]
    filas = list(respuesta.get("filas") or [])
    totales = dict(respuesta.get("totales") or {})
    permitidos, titulo_tipo = _pdf_tipo_comprobante(pregunta)
    inicio, fin = _pdf_rango_fechas(pregunta, respuesta)

    idx_id = _pdf_indice(columnas, ("idfactura",))
    idx_serie = _pdf_indice(columnas, ("serie",))
    idx_numero = _pdf_indice(columnas, ("numero", "número"))
    idx_fecha = _pdf_indice(columnas, ("fecha",))
    idx_total = _pdf_indice(columnas, ("total", "monto", "importe"))
    idx_doc = _pdf_indice(columnas, ("documen", "tipo de comprobante", "tipo"))

    # Nunca mezclar FAC/BOL con NCR: si el usuario pidió facturas, solo FAC.
    filas_filtradas = []
    for fila in filas:
        if idx_doc is not None and idx_doc < len(fila):
            doc = str(fila[idx_doc] or "").strip().upper()
            if doc and doc not in permitidos and doc not in ("FACTURA", "BOLETA"):
                continue
            if doc == "FACTURA" and "FAC" not in permitidos:
                continue
            if doc == "BOLETA" and "BOL" not in permitidos:
                continue
        filas_filtradas.append(fila)

    tarjetas = []
    total_calculado = None
    es_comprobantes = idx_id is not None and (
        idx_serie is not None or idx_numero is not None)
    enriquecido = _pdf_enriquecer_comprobantes(respuesta) if es_comprobantes else {}

    if es_comprobantes:
        montos = []
        filas_pdf = []
        con_estado = False
        for numero, fila in enumerate(filas_filtradas, 1):
            serie = _pdf_txt(fila[idx_serie]) if idx_serie is not None else ""
            numero_doc = _pdf_txt(fila[idx_numero]) if idx_numero is not None else ""
            comprobante = "-".join(p for p in (serie.strip(), numero_doc.strip()) if p)
            fecha = (_pdf_fecha_ddmmyyyy(fila[idx_fecha])
                     if idx_fecha is not None else "—")
            completo = None
            if idx_id is not None and idx_id < len(fila):
                try:
                    completo = enriquecido.get(int(fila[idx_id]))
                except (TypeError, ValueError):
                    completo = None
            completo = completo or {}
            monto = (_pdf_num(fila[idx_total])
                     if idx_total is not None and idx_total < len(fila) else 0.0)
            montos.append(monto)
            estado = str(completo.get("estado") or "").strip()
            con_estado = con_estado or bool(estado)
            filas_pdf.append([
                str(numero), comprobante or "—", fecha,
                completo.get("cliente") or "—", completo.get("ruc") or "—",
                _pdf_money(monto),
            ] + ([estado or "—"] if estado else []))
        total_calculado = round(sum(montos), 2)
        columnas_pdf = ["N.º", "Comprobante", "Fecha", "Cliente", "RUC/DNI", "Total"]
        if any(len(f) == 7 for f in filas_pdf):
            columnas_pdf.append("Estado")
        else:
            filas_pdf = [f[:6] for f in filas_pdf]
        total_pdf = ["TOTAL", "", "", "", "", _pdf_money(total_calculado)]
        if len(columnas_pdf) == 7:
            total_pdf.append("")
    else:
        columnas_pdf = ["N.º"] + [_pdf_etiqueta_columna(c) for c in columnas]
        filas_pdf = []
        for numero, fila in enumerate(filas_filtradas, 1):
            nueva = [str(numero)]
            for idx, col in enumerate(columnas):
                valor = _pdf_txt(fila[idx] if idx < len(fila) else "")
                if valor and _pdf_es_moneda(col):
                    valor = _pdf_money(valor)
                nueva.append(valor)
            filas_pdf.append(nueva)
        total_pdf = ["TOTAL"] + [""] * len(columnas)
        for clave, valor in totales.items():
            if not _pdf_es_moneda(clave) or clave not in columnas:
                continue
            total_pdf[columnas.index(clave) + 1] = _pdf_money(valor)
        montos = [v for k, v in totales.items() if _pdf_es_moneda(k)]
        total_calculado = float(montos[0]) if montos else None

    if filas_filtradas:
        if total_calculado is not None:
            tarjetas.append({"etiqueta": "Total",
                             "valor": _pdf_money(total_calculado),
                             "principal": True})
        tarjetas.append({"etiqueta": "Cantidad",
                         "valor": f"{len(filas_filtradas):,}", "tono": "azul"})
        idx_estado = _pdf_indice(columnas, ("estado", "situacion", "condicion"))
        if idx_estado is not None:
            pendientes = sum(
                1 for fila in filas_filtradas
                if idx_estado < len(fila)
                and any(p in _pdf_txt(fila[idx_estado]).upper()
                        for p in ("PEN", "PEND", "POR PAGAR", "DEUD"))
            )
            if pendientes:
                tarjetas.append({"etiqueta": "Pendientes",
                                 "valor": f"{pendientes:,}", "tono": "naranja"})
    fila_total = total_pdf if any(total_pdf[1:]) else None

    if filas_filtradas:
        resumen = f"El listado contiene {len(filas_filtradas):,} registros"
        if tarjetas and tarjetas[0].get("etiqueta") == "Total":
            resumen += f" por {tarjetas[0]['valor']}"
        conclusion = resumen + " en el periodo consultado."
    else:
        conclusion = "No hay registros para el periodo consultado."

    etiqueta = _pdf_etiqueta_periodo(inicio, fin, pregunta)
    titulo = f"{titulo_tipo} — {etiqueta}" if etiqueta else titulo_tipo
    return {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal or str(respuesta.get("sucursal") or ""),
        "periodo": _pdf_periodo_rango(inicio, fin)
                   or _pdf_periodo(respuesta)
                   or _pdf_periodo_desde_pregunta(pregunta),
        "tarjetas": tarjetas,
        "columnas": columnas_pdf,
        "filas": filas_pdf,
        "total": fila_total,
        "conclusion": conclusion,
    }


def _payload_ranking(pregunta: str, respuesta: dict, sucursal: str = "") -> dict:
    """Ranking ordenado por el MISMO criterio en barras y tabla."""
    columnas = _pdf_columnas(respuesta)
    filas = list(respuesta.get("filas") or [])
    idx_nombre = _pdf_indice(columnas, ("cliente", "producto", "marca", "nombre"))
    if idx_nombre is None and columnas:
        idx_nombre = 0
    idx_cantidad = _pdf_indice(columnas, _PDF_CANTIDAD_CLAVES)
    idx_monto = _pdf_indice(columnas, _PDF_MONEDA_CLAVES)
    tiene_clientes = any(k in _qt(str(col)).lower() for col in columnas
                         for k in ("cliente", "apellido"))
    texto = _qt(str(pregunta or "")).lower()
    por_cantidad = bool(_re.search(
        r"m[áa]s unidades|por unidades|m[áa]s cantidad|m[áa]s compras", texto))

    datos = []
    for fila in filas:
        if tiene_clientes:
            partes = [
                _pdf_txt(fila[i]) for i, col in enumerate(columnas)
                if any(k in _qt(str(col)).lower() for k in ("cliente", "apellido"))
                and i < len(fila)
            ]
            nombre = " ".join(p for p in partes if p).strip()
        else:
            nombre = (_pdf_txt(fila[idx_nombre])
                      if idx_nombre is not None and idx_nombre < len(fila) else "")
        cantidad_txt = (_pdf_txt(fila[idx_cantidad])
                        if idx_cantidad is not None and idx_cantidad < len(fila) else "—")
        monto = (_pdf_num(fila[idx_monto])
                 if idx_monto is not None and idx_monto < len(fila) else 0.0)
        datos.append({
            "nombre": nombre or "—",
            "cantidad": cantidad_txt,
            "cantidad_num": _pdf_num(cantidad_txt),
            "monto": monto,
        })
    datos.sort(key=lambda d: d["cantidad_num"] if por_cantidad else d["monto"],
               reverse=True)

    denominador = sum(
        d["cantidad_num"] if por_cantidad else d["monto"] for d in datos)
    acumulado = 0.0
    filas_pdf = []
    for numero, dato in enumerate(datos, 1):
        valor = dato["cantidad_num"] if por_cantidad else dato["monto"]
        parte = (valor / denominador * 100) if denominador > 0 else 0.0
        acumulado += parte
        filas_pdf.append([
            str(numero), dato["nombre"], dato["cantidad"],
            _pdf_money(dato["monto"]),
            f"{parte:,.1f} %", f"{acumulado:,.1f} %",
        ])

    total_monto = round(sum(d["monto"] for d in datos), 2)
    top3 = (round(sum(d["cantidad_num"] if por_cantidad else d["monto"]
                      for d in datos[:3]) / denominador * 100, 1)
            if denominador > 0 else 0.0)
    tarjetas = []
    if datos:
        tarjetas.append({
            # Nombre completo: base.tarjetas(ranking=True) lo ajusta a dos
            # líneas y recorta con «…» solo cuando realmente no cabe.
            "etiqueta": "N.º 1",
            "valor": " ".join(str(datos[0]["nombre"] or "").split()),
            "detalle": (_pdf_money(datos[0]["monto"]) if not por_cantidad
                        else f"{datos[0]['cantidad']} unidades"),
            "principal": True,
        })
        tarjetas.append({"etiqueta": "Top 3", "valor": f"{top3:,.1f} %",
                         "tono": "verde"})
        tarjetas.append({
            "etiqueta": "Unidades" if por_cantidad else "Total",
            "valor": (f"{int(denominador):,}" if por_cantidad
                      else _pdf_money(total_monto)),
            "tono": "azul",
        })

    inicio, fin = _pdf_rango_fechas(pregunta, respuesta)
    etiqueta = _pdf_etiqueta_periodo(inicio, fin, pregunta)
    if tiene_clientes:
        limite = _re.search(r"\b(?:top\s*)?(\d{1,2})\s+(?:clientes|mejores)", texto)
        base = f"Top {limite.group(1)} clientes" if limite else "Clientes que más compraron"
    elif "marca" in texto:
        base = "Marcas más vendidas"
    else:
        base = "Productos más vendidos"
    titulo = f"{base} — {etiqueta}" if etiqueta else base
    conclusion = (
        f"Los tres primeros puestos concentran el {top3:,.1f} % de "
        f"{('las unidades' if por_cantidad else _pdf_money(total_monto))} "
        "en el periodo consultado."
        if datos else "No hay datos para armar el ranking."
    )
    valores_grafico = [
        d["cantidad_num"] if por_cantidad else d["monto"] for d in datos]
    return {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal or str(respuesta.get("sucursal") or ""),
        "periodo": _pdf_periodo_rango(inicio, fin)
                   or _pdf_periodo(respuesta)
                   or _pdf_periodo_desde_pregunta(pregunta),
        "tarjetas": tarjetas,
        "etiquetas": [_pdf_cortar(d["nombre"], 32) for d in datos],
        "valores": valores_grafico,
        "grafico_titulo": base,
        "columnas": ["Puesto", "Nombre", "Cantidad", "Monto",
                      "Particip.", "Acumulado"],
        "filas": filas_pdf,
        "conclusion": conclusion,
    }
def _pdf_fechas_comparativo(respuesta: dict, contexto: dict) -> dict:
    tema = dict((contexto or {}).get("tema_activo") or {})
    return {
        "inicio_a": str(respuesta.get("inicio_a") or tema.get("fecha_inicio") or ""),
        "fin_a": str(respuesta.get("fin_a") or tema.get("fecha_fin") or ""),
        "inicio_b": str(respuesta.get("inicio_b") or tema.get("inicio_b") or ""),
        "fin_b": str(respuesta.get("fin_b") or tema.get("fin_b") or ""),
        "fin_b_comparado": str(
            respuesta.get("fin_b_comparado") or tema.get("fin_b_comparado") or ""),
        "granularidad": str(respuesta.get("granularidad") or tema.get("granularidad") or "mes"),
        "label_a": str(respuesta.get("label_a") or tema.get("label_a") or "Periodo A"),
        "label_b": str(respuesta.get("label_b") or tema.get("label_b") or "Periodo B"),
    }


def _pdf_flechas(diferencia: float, porcentaje) -> tuple:
    flecha = "▲" if diferencia >= 0 else "▼"
    texto_diff = (f"{flecha} {_pdf_money(abs(diferencia))}"
                  if abs(diferencia) > 0 else "—")
    texto_pct = (f"{flecha} {porcentaje:,.1f} %"
                 if porcentaje is not None else "—")
    return texto_diff, texto_pct


def _payload_comparativo(user: User, fechas: dict, sucursal: str = "",
                         pregunta: str = "") -> dict:
    """Recupera las dos series reales y las agrupa según el rango pedido."""
    parametros = {k: v for k, v in (fechas or {}).items()
                  if k in ("inicio_a", "fin_a", "inicio_b", "fin_b",
                           "fin_b_comparado", "granularidad", "label_a", "label_b")}
    comparacion = _procesar_consulta_asistente_raw(
        user, _json_global.dumps(parametros, ensure_ascii=False), accion="comparar_libre"
    )
    label_a = str(parametros.get("label_a") or "Periodo A")
    label_b = str(parametros.get("label_b") or "Periodo B")
    titulo = f"Ventas: {label_a.lower()} vs {label_b.lower()} (mismos días)"
    base_payload = {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal,
        "periodo": f"{label_a} vs {label_b}",
        "tarjetas": [],
        "etiquetas": [], "series": [], "columnas": [], "filas": [],
        "total": None, "conclusion": "",
    }
    if not comparacion.get("success"):
        base_payload["conclusion"] = "No se pudo comparar los periodos con datos reales."
        return base_payload
    if comparacion.get("periodo_vacio"):
        base_payload["conclusion"] = (
            "Uno de los periodos no tiene ventas reales, por eso no se muestra "
            "una comparación con cifras inventadas."
        )
        return base_payload

    filas_a = list((comparacion.get("periodo_a") or {}).get("filas") or [])
    filas_b = list((comparacion.get("periodo_b") or {}).get("filas") or [])

    def _parse(valor):
        try:
            return date.fromisoformat(str(valor)[:10])
        except (TypeError, ValueError):
            return None

    ini_a, fin_a = _parse(parametros.get("inicio_a")), _parse(parametros.get("fin_a"))
    dias = ((fin_a - ini_a).days + 1) if (ini_a and fin_a) else 31
    if dias <= 10:
        modo = "dia"
    elif (str(parametros.get("granularidad") or "").lower().startswith("a")
          or (ini_a and fin_a and (ini_a.month != fin_a.month
                                   or ini_a.year != fin_a.year))):
        modo = "mes"
    else:
        modo = "semana"

    def _bucket(etiqueta):
        partes = str(etiqueta or "").split("/")
        if len(partes) < 3:
            return None, ""
        try:
            dia, mes = int(partes[0]), int(partes[1])
        except ValueError:
            return None, ""
        if modo == "dia":
            return dia, f"{dia:02d}/{mes:02d}"
        if modo == "mes":
            return mes, _MESES_CORTOS[mes - 1]
        semana = min((dia - 1) // 7 + 1, 5)
        return semana, (f"Sem {semana}" if semana < 5 else "Días restantes")

    mapa_a, mapa_b, etiquetas_clave = {}, {}, {}
    for filas, mapa in ((filas_a, mapa_a), (filas_b, mapa_b)):
        for fila in filas:
            if len(fila) < 2:
                continue
            clave, texto = _bucket(fila[0])
            if clave is None:
                continue
            mapa[clave] = mapa.get(clave, 0.0) + _pdf_num(fila[1])
            etiquetas_clave.setdefault(clave, texto)
    claves = sorted(set(mapa_a) | set(mapa_b))
    if not claves:
        base_payload["conclusion"] = (
            "No hay ventas reales en los periodos solicitados para armar la comparación."
        )
        return base_payload

    etiquetas, valores_a, valores_b, filas_pdf = [], [], [], []
    for clave in claves:
        valor_a, valor_b = mapa_a.get(clave, 0.0), mapa_b.get(clave, 0.0)
        etiquetas.append(etiquetas_clave[clave])
        valores_a.append(valor_a)
        valores_b.append(valor_b)
        diferencia, porcentaje = _pdf_flechas(
            valor_a - valor_b,
            abs(valor_a - valor_b) / valor_b * 100 if valor_b > 0 else None,
        )
        filas_pdf.append([etiquetas_clave[clave], _pdf_money(valor_a),
                          _pdf_money(valor_b), diferencia, porcentaje])

    total_a, total_b = round(sum(valores_a), 2), round(sum(valores_b), 2)
    dif_total, pct_total = _pdf_flechas(
        total_a - total_b,
        abs(total_a - total_b) / total_b * 100 if total_b > 0 else None,
    )
    tono_diff = "verde" if total_a >= total_b else "rojo"
    tarjetas = [
        {"etiqueta": label_a, "valor": _pdf_money(total_a), "principal": True},
        {"etiqueta": label_b, "valor": _pdf_money(total_b), "tono": "azul"},
        {"etiqueta": "Diferencia", "valor": dif_total, "tono": tono_diff},
    ]
    texto = str(comparacion.get("respuesta_texto") or "").split("\n")[0]
    texto = _re.sub(r"\*\*", "", texto).strip()
    return {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal,
        "periodo": f"{label_a} vs {label_b}",
        "tarjetas": tarjetas,
        "etiquetas": etiquetas,
        "series": [
            {"nombre": label_a, "valores": valores_a},
            {"nombre": label_b, "valores": valores_b},
        ],
        "columnas": ["Periodo", label_a, label_b, "Diferencia", "Variación"],
        "filas": filas_pdf,
        "total": ["TOTAL", _pdf_money(total_a), _pdf_money(total_b),
                  dif_total, pct_total],
        "conclusion": texto or "Comparación construida con ventas reales de ambos periodos.",
    }
def _payload_resumen_anual(pregunta: str, respuesta: dict, sucursal: str = "") -> dict:
    """Empaqueta el resumen anual ya calculado en Python (sin nuevas SQL)."""
    totales = dict(respuesta.get("totales") or {})
    columnas = [str(c) for c in (respuesta.get("columnas") or [])]
    filas = [list(f) for f in (respuesta.get("filas") or [])]
    fila_total = filas[-1] if filas and str(filas[-1][0]).upper().startswith("TOTAL") else None
    filas_tabla = filas[:-1] if fila_total else filas

    def _num(clave):
        return _pdf_num(totales.get(clave, 0))

    total = _pdf_money(totales.get("Total", 0))
    comprobantes = int(_num("Comprobantes"))
    facturas = int(_num("Facturas"))
    boletas = int(_num("Boletas"))
    tarjetas = [
        {"etiqueta": "Total ventas", "valor": total, "principal": True},
        {"etiqueta": "Comprobantes", "valor": f"{comprobantes:,}", "tono": "azul"},
        {"etiqueta": "Facturas", "valor": f"{facturas:,}", "tono": "verde"},
        {"etiqueta": "Boletas", "valor": f"{boletas:,}", "tono": "azul"},
    ]
    puntos = [
        f"Venta total del periodo: {total}.",
        f"{comprobantes:,} comprobantes ({facturas:,} facturas y {boletas:,} boletas).",
        f"Venta neta {_pdf_money(totales.get('Venta neta (sin IGV)', 0))} "
        f"e IGV {_pdf_money(totales.get('IGV', 0))}.",
    ]
    inicio, fin = _pdf_rango_fechas(pregunta, respuesta)
    etiqueta = _pdf_etiqueta_periodo(inicio, fin, pregunta)
    anio = str(fin.year if fin else date.today().year)
    titulo = f"Resumen anual de ventas — {etiqueta or anio}"
    texto = str(respuesta.get("respuesta") or "").split(". ")[0]
    return {
        "titulo": titulo,
        "pregunta": str(pregunta or ""),
        "sucursal": sucursal or str(respuesta.get("sucursal") or ""),
        "periodo": _pdf_periodo_rango(inicio, fin)
                   or _pdf_periodo(respuesta)
                   or _pdf_periodo_desde_pregunta(pregunta),
        "tarjetas": tarjetas,
        "puntos": puntos,
        "tabla": {
            "titulo": "Detalle mensual",
            "columnas": columnas,
            "filas": filas_tabla,
            "total": fila_total,
        },
        "conclusion": texto + ("." if texto and not texto.endswith(".") else ""),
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
        from .reportes_pdf import generar_pdf
        archivo = generar_pdf(tipo, datos)
    except Exception as exc:
        logger.exception("PDF tipado: falló la generación: %s", exc)
        return _resp_vaga(
            "No pude generar el PDF en este momento. ¿Lo intentamos de nuevo?")

    texto_ok = (f"Listo. Generé el PDF de {_PDF_NOMBRES_TIPO[tipo]} "
                "con datos reales de tu sucursal.")
    tema.pop("pdf_tipo", None)
    tema.pop("pdf_datos", None)
    tema = _pdf_edit_iniciar_estado(tema, tipo, datos)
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
        from .reportes_pdf import generar_pdf
        archivo = generar_pdf(tipo, datos)
    except Exception as exc:
        logger.exception("PDF desde pendiente: falló la generación: %s", exc)
        return _resp_vaga(
            "No pude generar el PDF en este momento. ¿Lo intentamos de nuevo?")

    texto_ok = (f"Listo. Generé el PDF de {_PDF_NOMBRES_TIPO[tipo]} "
                "con datos reales de tu sucursal.")
    tema.pop("pdf_tipo", None)
    tema.pop("pdf_datos", None)
    tema = _pdf_edit_iniciar_estado(tema, tipo, datos)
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


def _pdf_edit_leer_estado(contexto: dict) -> dict | None:
    """Lee el estado de edición del último PDF generado en el chat."""
    raw = (contexto or {}).get("tema_activo") or {}
    estado = raw.get("pdf_edit") if isinstance(raw, dict) else None
    if isinstance(estado, str):
        try:
            estado = _json_global.loads(estado)
        except (TypeError, ValueError):
            return None
    return dict(estado) if isinstance(estado, dict) else None


def _pdf_edit_guardar_estado(user: User, estado: dict) -> None:
    ctx = get_contexto_activo(user.id) or {}
    tema = dict(ctx.get("tema_activo") or {})
    tema["pdf_edit"] = _json_global.dumps(estado, ensure_ascii=False, default=str)
    upsert_contexto(user.id, None, tema, _PDF_EDIT_PENDIENTE)


def _pdf_edit_iniciar_estado(tema: dict, tipo: str, datos: dict,
                             formatos: str = "ambos") -> dict:
    """Prepara el estado para editar el documento recién generado por chat.

    Los flujos históricos que no informan el formato siguen regenerando
    PDF y Excel; el flujo de documentos guarda el formato elegido.
    """
    salida = dict(tema or {})
    _titulo = str((datos or {}).get("titulo") or "")
    _nombre = str((datos or {}).get("nombre") or _titulo or "tu reporte")
    salida["pdf_edit"] = _json_global.dumps({
        "tipo": str(tipo or ""),
        "datos": dict(datos or {}),
        "titulo": _titulo or _nombre,
        "nombre": _nombre,
        "color": "azul",
        "esperando": "",
        "formatos": str(formatos or "ambos"),
    }, ensure_ascii=False, default=str)
    return salida


def _pdf_edit_resolver_color(texto: str, actual: str = "azul") -> tuple:
    """Devuelve (valor_para_base, nombre_para_el_texto) o (None, None)."""
    t = _qt(str(texto or "")).lower()
    if _re.search(r"\bmas\s+oscur", t):
        from reportlab.lib import colors as _rl_colors
        clave = str(actual or "azul").lower().split()[0]
        if clave not in _COLORES_HEX_PDF:
            clave = "azul"
        c = _rl_colors.HexColor(_COLORES_HEX_PDF[clave])
        oscuro = "#%02x%02x%02x" % (
            max(0, int(c.red * 255 * 0.72)),
            max(0, int(c.green * 255 * 0.72)),
            max(0, int(c.blue * 255 * 0.72)),
        )
        return oscuro, f"{clave} oscuro"
    opcion = _re.fullmatch(
        r"\s*(?:el\s+|la\s+|opcion\s+|numero\s+|color\s+)?"
        r"(?:d|#)?\s*([1-5])\s*\)?\s*[.]?\s*", t)
    if opcion:
        idx = int(opcion.group(1)) - 1
        clave, nombre = _PDF_OPCIONES_COLOR[idx]
        return clave, nombre
    for typo, clave in _PDF_TIPOS_TITULO_COLOR.items():
        if _re.search(r"\b" + _re.escape(typo) + r"\w*\b", t):
            nombre = dict(_PDF_OPCIONES_COLOR).get(clave, clave.title())
            return clave, nombre
    return None, None


_COLORES_HEX_PDF = {
    "azul": "#1f3b57", "verde": "#276749", "rojo": "#c53030",
    "naranja": "#f39c12", "gris": "#718096",
}


def _pdf_edit_extraer_titulo(texto: str):
    """Devuelve el título escrito, '' si pidió cambio sin decir cuál, None si no habló de título."""
    original = str(texto or "").strip()
    normal = _qt(original).lower()
    if "titulo" not in normal:
        return None
    idx = normal.rfind("titulo")
    resto = original[idx + len("titulo"):].strip()
    resto = _re.sub(r"^(?:a|por|de|como|el|la|:|=)\s+", "", resto,
                    flags=_re.IGNORECASE).strip()
    resto = resto.strip('"').strip("'").strip()
    if not resto or _qt(resto).lower() in ("actual", "el actual", "igual"):
        return ""
    return resto[:120]


def _pdf_edit_menu_color(estado: dict) -> str:
    actual = str(estado.get("color") or "azul").split()[0]
    lineas = []
    for idx, (clave, nombre) in enumerate(_PDF_OPCIONES_COLOR, 1):
        sufijo = " (actual)" if clave == actual else ""
        lineas.append(f"{idx}. {nombre}{sufijo}")
    return "\n".join(lineas) + " (acepta número, texto o typo)"


def _slug_documento(nombre: str) -> str:
    """Nombre de archivo seguro a partir del título elegido por el usuario."""
    base = _unicodedata.normalize("NFKD", str(nombre or ""))
    base = "".join(c for c in base if not _unicodedata.combining(c))
    base = _re.sub(r"[^A-Za-z0-9]+", "_", base).strip("_").lower()
    return base[:60] or "reporte"


def _pdf_edit_regenerar(user: User, estado: dict, titulo: str = None,
                        color: str = None) -> dict:
    """Regenera solo los formatos con los que se generó el documento.

    Los estados históricos sin «formatos» siguen generando PDF y Excel.
    """
    from . import reportes_pdf as _reportes_pdf
    from .reportes_pdf import base as _base
    from .excel_generator import generar_excel_reporte
    from .excel_ventas import generar_excel_ventas

    formatos = str(estado.get("formatos") or "ambos")
    if formatos not in ("pdf", "excel", "ambos"):
        formatos = "ambos"

    datos = dict(estado.get("datos") or {})
    tipo = str(estado.get("tipo") or "")
    if tipo not in _PDF_TIPOS_TIPADOS:
        tipo = "listado"
    titulo_final = str(titulo or estado.get("titulo") or datos.get("titulo") or "Reporte")
    color_final = str(color or estado.get("color") or "azul")
    datos["titulo"] = titulo_final

    # La tabla del PDF usa EXACTAMENTE las columnas visibles actuales y en su
    # orden: se proyectan las filas de la fuente ancha (columnas_todas) para no
    # colar celdas sin encabezado, y se recortan al número de columnas visibles.
    cols_visibles = [str(c) for c in (datos.get("columnas") or [])]
    if cols_visibles:
        if datos.get("columnas_todas"):
            datos = _pdf_edit_datos_por_columnas(datos, cols_visibles)
        datos["filas"], datos["total"] = alinear_tabla(
            cols_visibles, cols_visibles, datos.get("filas"), datos.get("total"))
        datos["filas_excel"], datos["total_excel"] = alinear_tabla(
            cols_visibles, cols_visibles,
            datos.get("filas_excel"), datos.get("total_excel"))

    slug = _slug_documento(titulo_final)
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"

    archivo = None
    if formatos in ("pdf", "ambos"):
        datos["nombre_archivo"] = f"reporte_{slug}_{stamp}.pdf"
        with _base.color_tema(color_final):
            archivo = _reportes_pdf.generar_pdf(tipo, datos)
    else:
        datos.pop("nombre_archivo", None)

    # El Excel se guarda con el MISMO título y color, solo si se pidió Excel.
    tabla = datos.get("tabla") or {}
    columnas = datos.get("columnas") or tabla.get("columnas") or []
    filas = datos.get("filas") or tabla.get("filas") or []
    excel = None
    if formatos in ("excel", "ambos") and columnas and filas:
        try:
            ctx_user = get_user_context(user) or {}
            nombre_excel = f"reporte_{slug}_{stamp}.xlsx"
            if tipo == "ventas":
                # Mismo generador que en la creación, ahora con las columnas
                # resultantes de la edición (Número sigue siendo texto).
                excel = generar_excel_ventas(
                    pregunta=str(datos.get("pregunta") or ""),
                    titulo=titulo_final,
                    sucursal=str(datos.get("sucursal")
                                 or ctx_user.get("sucursal_nombre") or ""),
                    periodo=str(datos.get("periodo") or ""),
                    filas=datos.get("filas_excel") or filas,
                    total=datos.get("total_excel"),
                    tarjetas=datos.get("tarjetas") or [],
                    grafico=datos.get("grafico") or {},
                    username=str(ctx_user.get("username") or ""),
                    columnas=[str(c) for c in columnas],
                    nombre_archivo=nombre_excel,
                    color=color_final,
                )
            else:
                excel = generar_excel_reporte(
                    pregunta=str(datos.get("pregunta") or ""),
                    explicacion=titulo_final,
                    columnas=columnas,
                    filas=datos.get("filas_excel") or filas,
                    username=str(ctx_user.get("username") or ""),
                    sucursal=str(datos.get("sucursal")
                                 or ctx_user.get("sucursal_nombre") or ""),
                    nombre_archivo=nombre_excel,
                    color=color_final,
                )
        except Exception:
            logger.exception("edición: falló el Excel con el mismo título")

    # Versión persistente en «Mis reportes» (auditoría, sin tocar datos de negocio).
    log_id = None
    try:
        ctx_user = get_user_context(user) or {}
        log_id = log_query(
            user_id=user.id,
            username=str(ctx_user.get("username") or ""),
            sucursal_id=int(ctx_user.get("sucursal_id") or 0),
            pregunta=str(datos.get("pregunta") or "")[:500],
            sql_generado="",
            estado="OK",
            filas_devueltas=len(filas),
            tiempo_ejecucion_ms=0.0,
            excel_filename=(excel or {}).get("filename"),
            pdf_filename=(archivo or {}).get("filename"),
            categoria=tipo,
            explicacion=titulo_final[:200],
            resumen=f"Documento editado por chat: {titulo_final}"[:300],
        )
        if log_id and log_id > 0:
            crear_conversacion(user.id, log_id)
    except Exception:
        logger.exception("edición: no se pudo guardar en Mis reportes")

    estado["datos"] = datos
    estado["titulo"] = titulo_final
    estado["nombre"] = titulo_final
    estado["color"] = color_final
    estado["esperando"] = ""
    _pdf_edit_guardar_estado(user, estado)
    return {
        "archivo": archivo or {},
        "excel": excel or {},
        "log_id": log_id,
        "titulo": titulo_final,
        "color": color_final,
        "formatos": formatos,
    }


# ── Edición de columnas/orden por chat (post-generación) ────────────────────
_COL_EDIT_ALIAS = {
    "fecha": "Fecha", "fechas": "Fecha",
    "comprobante": "Comprobante", "comprobantes": "Comprobante",
    "tipo": "Comprobante",
    "serie": "Serie", "series": "Serie",
    "numero": "Número", "número": "Número", "numeros": "Número",
    "números": "Número", "codigo": "Número", "código": "Número",
    "total": "Total", "totales": "Total", "monto": "Total", "importe": "Total",
    "cliente": "Cliente", "clientes": "Cliente",
    "proveedor": "Proveedor", "proveedores": "Proveedor",
    "ruc": "RUC/DNI", "dni": "RUC/DNI", "ruc/dni": "RUC/DNI",
    "rucdni": "RUC/DNI", "documento": "RUC/DNI",
    "forma de pago": "Forma de pago", "formapago": "Forma de pago",
    "pago": "Forma de pago",
    "igv": "IGV", "iva": "IGV",
    "subtotal": "Subtotal", "sub total": "Subtotal",
    "estado": "Estado",
}
# Orden sugerido (solo se nombran columnas que realmente están en los datos).
_COL_EDIT_SUGERIDAS = [
    "Cliente", "RUC/DNI", "Forma de pago", "IGV", "Subtotal", "Estado",
]


def _cols_disponibles_msg(cols_reales: list[str]) -> str:
    disponibles = [c for c in _COL_EDIT_SUGERIDAS
                   if any(_col_norm(c) == _col_norm(r) for r in cols_reales)]
    if not disponibles:
        return ""
    if len(disponibles) == 1:
        return disponibles[0]
    return ", ".join(disponibles[:-1]) + " o " + disponibles[-1]


def _col_norm(nombre: str) -> str:
    return _qt(str(nombre or "")).lower().replace("  ", " ").strip()


def _col_canon(nombre: str) -> str | None:
    n = _col_norm(nombre)
    if n in _COL_EDIT_ALIAS:
        return _COL_EDIT_ALIAS[n]
    for k, v in _COL_EDIT_ALIAS.items():
        if k in n or n in k:
            return v
    return None


def _pdf_edit_cols_reales(datos: dict) -> list[str]:
    """Columnas reales disponibles en los datos (para no inventar)."""
    todas = datos.get("columnas_todas") or datos.get("columnas") or []
    return [str(c) for c in todas]


def _pdf_edit_datos_por_columnas(datos: dict, columnas_nuevas: list[str]) -> dict:
    """Reconstruye filas/pdf/excel/totales para un subconjunto/orden de columnas reales."""
    cols_todas = _pdf_edit_cols_reales(datos)
    cols_pdf_todas = datos.get("columnas_todas") or cols_todas
    filas_pdf_todas = datos.get("filas_pdf_todas") or datos.get("filas") or []
    filas_excel_todas = datos.get("filas_excel_todas") or datos.get("filas_excel") or datos.get("filas") or []
    total_pdf_todas = (datos.get("total_todas_pdf") or datos.get("total_todas")
                       or datos.get("total") or [])
    total_excel_todas = (datos.get("total_todas_excel") or datos.get("total_todas")
                         or datos.get("total_excel") or datos.get("total") or [])

    # Mapa por nombre normalizado a índice en la fuente "todas"
    def _idx(cols_src):
        m = {}
        for i, c in enumerate(cols_src):
            m[_col_norm(c)] = i
        return m

    idx_pdf = _idx(cols_pdf_todas)
    idx_xls = _idx(datos.get("columnas_todas") or datos.get("columnas") or [])
    # si no hay todas, usar columnas actuales
    if not datos.get("columnas_todas"):
        idx_pdf = _idx(datos.get("columnas") or [])
        idx_xls = _idx(datos.get("columnas") or [])
        filas_pdf_todas = datos.get("filas") or []
        filas_excel_todas = datos.get("filas_excel") or datos.get("filas") or []
        total_pdf_todas = datos.get("total") or []
        total_excel_todas = datos.get("total_excel") or datos.get("total") or []

    def _pick(fila, idx_map, cols_out, total=False):
        fila = list(fila or [])
        out = []
        for c in cols_out:
            k = _col_norm(c)
            i = idx_map.get(k)
            if i is None:
                # intentar alias
                canon = _col_canon(c)
                i = idx_map.get(_col_norm(canon)) if canon else None
            if i is None:
                out.append("TOTAL" if total and not out else ("" if not total else ""))
            else:
                out.append(fila[i] if i < len(fila) else ("" if not total else ""))
        if total and out:
            out[0] = "TOTAL"
        return out

    nuevas = [str(c) for c in columnas_nuevas]
    filas_pdf = [_pick(f, idx_pdf, nuevas) for f in filas_pdf_todas]
    filas_xls = [_pick(f, idx_xls, nuevas) for f in filas_excel_todas]
    total_pdf = _pick(total_pdf_todas, idx_pdf, nuevas, total=True) if total_pdf_todas else None
    total_xls = _pick(total_excel_todas, idx_xls, nuevas, total=True) if total_excel_todas else None

    # Recalcular totales numéricos para columnas numéricas conocidas
    def _es_num_col(c):
        k = _col_norm(c)
        return any(x in k for x in ("total", "igv", "subtotal", "monto", "importe"))
    for j, c in enumerate(nuevas):
        if not _es_num_col(c):
            continue
        suma = 0.0
        tiene = False
        for f in filas_xls:
            v = f[j] if j < len(f) else 0
            try:
                suma += float(v or 0)
                tiene = True
            except Exception:
                pass
        if tiene:
            if total_xls:
                total_xls[j] = round(suma, 2)
            if total_pdf:
                if total_pdf:
                    if any(x in _col_norm(c) for x in ("total", "igv", "subtotal", "monto", "importe", "precio")):
                        total_pdf[j] = f"S/ {float(suma):,.2f}"
                    else:
                        total_pdf[j] = f"{suma:,.2f}"

    d = dict(datos)
    d["columnas"] = nuevas
    d["filas"] = filas_pdf
    d["filas_excel"] = filas_xls
    if total_pdf is not None:
        d["total"] = total_pdf
    if total_xls is not None:
        d["total_excel"] = total_xls
    return d


def _pdf_edit_ordenar(datos: dict, por: str, descendente: bool) -> dict:
    """Ordena filas por una columna real existente."""
    col_obj = _col_canon(por) or por
    cols = [str(c) for c in (datos.get("columnas") or [])]
    idx = None
    for i, c in enumerate(cols):
        if _col_norm(c) == _col_norm(col_obj) or _col_norm(_col_canon(c) or c) == _col_norm(col_obj):
            idx = i
            break
    if idx is None:
        return datos
    filas_pdf = list(datos.get("filas") or [])
    filas_xls = list(datos.get("filas_excel") or datos.get("filas") or [])
    n = min(len(filas_pdf), len(filas_xls)) if filas_xls else len(filas_pdf)
    pares = list(zip(filas_pdf[:n], filas_xls[:n] if filas_xls else filas_pdf[:n]))

    def _key(par):
        v = par[1][idx] if idx < len(par[1]) else par[0][idx] if idx < len(par[0]) else ""
        if hasattr(v, "isoformat"):
            return (0, v.isoformat())
        try:
            return (0, float(v))
        except Exception:
            s = str(v or "")
            # dd/mm/yyyy
            m = _re.match(r"(\d{2})/(\d{2})/(\d{4})", s)
            if m:
                return (0, f"{m.group(3)}-{m.group(2)}-{m.group(1)}")
            return (1, s.lower())

    orden = sorted(range(len(pares)), key=lambda i: _key(pares[i]),
                   reverse=descendente)
    d = dict(datos)
    d["filas"] = [pares[i][0] for i in orden]
    d["filas_excel"] = [pares[i][1] for i in orden]

    # El orden también debe viajar en las fuentes anchas: al regenerar se
    # reconstruyen las filas visibles desde «filas_pdf_todas», y si no se
    # reordenan se perdía el «ordena por total».
    for clave, actual in (("filas_pdf_todas", len(filas_pdf)),
                          ("filas_excel_todas", len(filas_xls))):
        fuente = d.get(clave)
        if isinstance(fuente, list) and len(fuente) == actual:
            d[clave] = [fuente[i] for i in orden]
    return d


def _pdf_edit_detectar_cambio_columnas(texto: str, estado: dict):
    """Devuelve (accion, detalle) o None. Acciones: agregar, quitar, ordenar,
    separar_comprobante y configurar_comprobante_numero."""
    t = _qt(str(texto or "")).lower()
    # ordenar
    m_ord = _re.search(
        r"\bordena(?:r|me|lo)?\s+(?:por\s+)?(total|fecha|monto|importe|comprobante|serie|numero|n[uú]mero)"
        r"(?:\s+(?:de\s+)?)?(mayor\s+a\s+menor|menor\s+a\s+mayor|descendente|ascendente|reciente|antigua)?",
        t)
    if m_ord:
        por = m_ord.group(1)
        dir_txt = (m_ord.group(2) or "").lower()
        desc = True
        if any(x in dir_txt for x in ("menor a mayor", "ascendente", "antigua")):
            desc = False
        if "fecha" in por and not dir_txt:
            desc = True
        return ("ordenar", {"por": por, "desc": desc})

    # separar comprobante en serie y numero
    if ("comprobante" in t and "serie" in t and ("numero" in t or "número" in t)
            and any(x in t for x in ("separa", "separar", "divide", "dividir", "parte", "partir"))):
        return ("separar_comprobante", {})

    # «comprobante solo muestre boletas y facturas, y agregar columna numero
    # donde solo muestre su codigo»: ya son columnas reales del reporte.
    if ("comprobante" in t
            and any(x in t for x in ("boleta", "factura", "solo muestre"))
            and ("numero" in t or "número" in t)
            and any(x in t for x in ("codigo", "código", "su codigo"))):
        return ("configurar_comprobante_numero", {})

    # agregar / quitar / ocultar
    es_agregar = bool(_re.search(r"\b(agrega|agregar|a[nñ]ade|anadir|incluye|incluir|muestra|mostrar|pon|poner)\b", t))
    es_quitar = bool(_re.search(r"\b(quita|quitar|oculta|ocultar|saca|sacar|elimina|eliminar|borra|borrar)\b", t))
    if not es_agregar and not es_quitar:
        return None
    if not _re.search(r"\bcolumna|comprobante|serie|numero|n[uú]mero|cliente|ruc|dni|igv|subtotal|estado|forma\s+de\s+pago|proveedor|total\b", t):
        return None

    # detectar columnas mencionadas
    cols = []
    for k, canon in _COL_EDIT_ALIAS.items():
        if _re.search(r"\b" + _re.escape(k) + r"\b", t):
            if canon not in cols:
                cols.append(canon)
    # caso frase larga: "comprobante solo muestre boletas y facturas, y agregar columna numero..."
    if "comprobante" in t and any(x in t for x in ("boleta", "factura", "solo muestre")):
        # el usuario quiere que Comprobante muestre tipo; en nuestro modelo ya lo hace.
        if "Comprobante" not in cols and not es_quitar:
            cols.insert(0, "Comprobante")
    if not cols:
        return None
    return ("agregar" if es_agregar and not es_quitar else "quitar", {"columnas": cols})


def _pdf_edit_aplicar_cambio_columnas(user: User, estado: dict, texto: str) -> dict | None:
    cambio = _pdf_edit_detectar_cambio_columnas(texto, estado)
    if not cambio:
        return None
    accion, det = cambio
    datos = dict(estado.get("datos") or {})
    cols_actuales = [str(c) for c in (datos.get("columnas") or [])]
    cols_reales = _pdf_edit_cols_reales(datos)
    nombre_doc = str(estado.get("nombre") or estado.get("titulo") or "el reporte")

    if accion == "ordenar":
        por = det["por"]
        canon = _col_canon(por) or por
        if not any(_col_norm(c) == _col_norm(canon) for c in cols_actuales):
            return _resp_edicion_texto(
                f"No puedo ordenar por **{canon}** porque esa columna no está en el reporte. "
                f"Columnas actuales: {', '.join(cols_actuales)}.")
        datos2 = _pdf_edit_ordenar(datos, canon, det["desc"])
        dir_txt = "de mayor a menor" if det["desc"] else "de menor a mayor"
        if "fecha" in _col_norm(canon):
            dir_txt = "de más reciente a más antigua" if det["desc"] else "de más antigua a más reciente"
        estado["datos"] = datos2
        msg = f"Listo, ordené **{nombre_doc}** por **{canon}** {dir_txt}."
        return _responder_edicion_pdf(user, estado, mensaje=msg)

    if accion == "separar_comprobante":
        nuevas = []
        for c in cols_actuales:
            if _col_norm(c) == "comprobante":
                for x in ["Comprobante", "Serie", "Número"]:
                    if x not in nuevas:
                        nuevas.append(x)
            else:
                nuevas.append(c)
        for x in ["Serie", "Número"]:
            if x not in nuevas and any(_col_norm(r) == _col_norm(x) for r in cols_reales):
                # insert after Comprobante
                try:
                    i = nuevas.index("Comprobante") + 1
                    nuevas.insert(i, x)
                    if x == "Serie" and "Número" in nuevas and nuevas.index("Número") < nuevas.index("Serie"):
                        pass
                except ValueError:
                    nuevas.append(x)
        # dedupe preserve order
        seen = set()
        nuevas2 = []
        for c in nuevas:
            k = _col_norm(c)
            if k in seen:
                continue
            seen.add(k)
            nuevas2.append(c)
        datos2 = _pdf_edit_datos_por_columnas(datos, nuevas2)
        estado["datos"] = datos2
        return _responder_edicion_pdf(user, estado, mensaje=f"Listo, separé el comprobante en **Serie** y **Número** en **{nombre_doc}**.")

    if accion == "configurar_comprobante_numero":
        nuevas = list(cols_actuales)
        if not any(_col_norm(c) == "comprobante" for c in nuevas) and any(
                _col_norm(c) == "comprobante" for c in cols_reales):
            nuevas.append("Comprobante")
        if not any(_col_norm(c) == "numero" for c in nuevas) and any(
                _col_norm(c) == "numero" for c in cols_reales):
            idx = 0
            for i, c in enumerate(nuevas):
                if _col_norm(c) == "comprobante":
                    idx = i + 1
                    break
            nuevas.insert(idx, "Número")
        datos2 = _pdf_edit_datos_por_columnas(datos, nuevas)
        estado["datos"] = datos2
        return _responder_edicion_pdf(
            user, estado,
            mensaje=(f"Listo, dejé **Comprobante** mostrando solo Factura y "
                     f"Boleta y **Número** con su código en **{nombre_doc}**."))

    cols_pedidas = det.get("columnas") or []
    if accion == "agregar":
        nuevas = list(cols_actuales)
        agregadas = []
        faltantes = []
        for c in cols_pedidas:
            canon = _col_canon(c) or c
            if any(_col_norm(x) == _col_norm(canon) for x in nuevas):
                continue
            if any(_col_norm(x) == _col_norm(canon) for x in cols_reales):
                # La columna nueva se coloca antes del TOTAL, que se mantiene
                # como última columna del reporte.
                idx_total = next((i for i, c in enumerate(nuevas)
                                  if _col_norm(c) == "total"), None)
                if idx_total is None:
                    nuevas.append(canon)
                else:
                    nuevas.insert(idx_total, canon)
                agregadas.append(canon)
            else:
                faltantes.append(canon)
        if faltantes and not agregadas:
            disponibles = _cols_disponibles_msg(cols_reales)
            return _resp_edicion_texto(
                "Esa columna no existe en los datos. Puedo agregar: "
                + (disponibles + "." if disponibles else "ninguna otra columna."))
        if not agregadas:
            ya = ", ".join(cols_pedidas)
            return _resp_edicion_texto(
                f"**{nombre_doc}** ya tiene {ya}. Columnas actuales: {', '.join(cols_actuales)}.")
        datos2 = _pdf_edit_datos_por_columnas(datos, nuevas)
        estado["datos"] = datos2
        msg = f"Listo, agregué la columna **{agregadas[0]}** a **{nombre_doc}**."
        if len(agregadas) > 1:
            msg = f"Listo, agregué las columnas **{', '.join(agregadas)}** a **{nombre_doc}**."
        if faltantes:
            msg += f" No pude agregar {', '.join(faltantes)} porque no existe en los datos."
        return _responder_edicion_pdf(user, estado, mensaje=msg)

    # quitar
    quitar_norm = {_col_norm(_col_canon(c) or c) for c in cols_pedidas}
    nuevas = [c for c in cols_actuales if _col_norm(c) not in quitar_norm]
    quitadas = [c for c in cols_actuales if _col_norm(c) in quitar_norm]
    if not quitadas:
        return _resp_edicion_texto(
            f"Esa columna no está en **{nombre_doc}**. Columnas actuales: {', '.join(cols_actuales)}.")
    if not nuevas:
        return _resp_edicion_texto(
            "No puedo quitar todas las columnas. Déjame al menos una columna visible.")
    datos2 = _pdf_edit_datos_por_columnas(datos, nuevas)
    estado["datos"] = datos2
    msg = f"Listo, quité la columna **{quitadas[0]}** de **{nombre_doc}**."
    if len(quitadas) > 1:
        msg = f"Listo, quité las columnas **{', '.join(quitadas)}** de **{nombre_doc}**."
    return _responder_edicion_pdf(user, estado, mensaje=msg)


def _resp_edicion_texto(texto: str, pregunta: str = None) -> dict:
    """Respuesta conversacional de la edición con su pregunta final explícita."""
    r = _resp_vaga(texto)
    r["_pdf_edit_respuesta"] = True
    r["pregunta"] = _PDF_PREGUNTA_EDITAR if pregunta is None else pregunta
    return r


def _procesar_edicion_pdf_chat(user: User, pregunta: str,
                               contexto: dict) -> dict | None:
    """Edita título/color del último PDF generado. Devuelve None si no aplica."""
    if (contexto or {}).get("pregunta_pendiente") != _PDF_EDIT_PENDIENTE:
        return None
    estado = _pdf_edit_leer_estado(contexto)
    if not estado:
        return None
    texto = str(pregunta or "").strip()
    normal = _qt(texto).lower()
    esperando = str(estado.get("esperando") or "")

    # Un tema/periodo nuevo se responde como consulta nueva: se sale del modo
    # edición antes de interpretar el mensaje como cambio de título o color.
    if _es_pedido_nuevo_tras_pdf(texto):
        tema = dict((contexto or {}).get("tema_activo") or {})
        tema.pop("pdf_edit", None)
        upsert_contexto(user.id, None, tema, None)
        return None

    # Justo después de generar el PDF, «editar» es la edición del PDF (sin
    # Gemini). Fuera de ese estado sigue abriendo el wizard como antes.
    if normal in ("editar", "quiero editar"):
        estado["esperando"] = "opcion"
        _pdf_edit_guardar_estado(user, estado)
        return _resp_edicion_texto(_PDF_MENU_EDITAR, pregunta="")

    if esperando == "opcion":
        elegida = _re.fullmatch(
            r"\s*(?:el\s+|la\s+|opcion\s+|numero\s+|d\s*|#\s*)?([12])\s*\)?\s*[.]?\s*",
            normal)
        if elegida:
            cual = elegida.group(1)
        elif "titulo" in normal:
            cual = "1"
        elif "color" in normal:
            cual = "2"
        elif normal in _AFIRMATIVAS_RESULTADO or _re.fullmatch(
                r"\s*(?:d\s*|#\s*)?[3-9]\s*\)?\s*[.]?\s*", normal):
            return _resp_edicion_texto(_PDF_MENU_EDITAR, pregunta="")
        else:
            cual = ""
        if cual == "1":
            estado["esperando"] = "titulo"
            _pdf_edit_guardar_estado(user, estado)
            return _resp_edicion_texto("¿Qué título quieres?")
        if cual == "2":
            estado["esperando"] = "color"
            _pdf_edit_guardar_estado(user, estado)
            return _resp_edicion_texto(_pdf_edit_menu_color(estado),
                                       "¿Cuál quieres?")

    if esperando == "titulo":
        return _responder_edicion_pdf(
            user, estado, titulo=texto,
            mensaje="Listo, cambié el título.")

    if esperando == "color":
        valor, nombre = _pdf_edit_resolver_color(texto, estado.get("color"))
        if valor is None:
            return _resp_edicion_texto(_pdf_edit_menu_color(estado),
                                       "¿Cuál quieres?")
        return _responder_edicion_pdf(
            user, estado, color=valor,
            mensaje=f"Listo, cambié el color a {nombre.lower()}.")

    if esperando == "menu_general":
        elegida = _re.fullmatch(r"\s*(?:d\s*|#\s*)?([1-4])\s*\)?\s*[.]?\s*", normal)
        if elegida:
            cual = elegida.group(1)
            if cual == "1":
                estado["esperando"] = "titulo"
                _pdf_edit_guardar_estado(user, estado)
                return _resp_edicion_texto("¿Qué título quieres?")
            if cual == "2":
                estado["esperando"] = "color"
                _pdf_edit_guardar_estado(user, estado)
                return _resp_edicion_texto(_pdf_edit_menu_color(estado),
                                           "¿Cuál quieres?")
            _cols = _pdf_edit_cols_reales(estado.get("datos") or {})
            _disponibles = _cols_disponibles_msg(_cols)
            if cual == "3":
                return _resp_edicion_texto(
                    "Puedo agregar o quitar columnas que existan en los datos"
                    + (f": {_disponibles}." if _disponibles else "."),
                    pregunta="")
            return _resp_edicion_texto(
                "Puedo ordenar por una columna del reporte, por ejemplo "
                "«ordena por total de mayor a menor» o «ordena por fecha».",
                pregunta="")

    # El «1» suelto tras «Listo. Generé…» abre el menú de edición. Otros
    # números siguen su flujo anterior (p. ej. la opción 2 del menú de
    # documentos) para no romper las secuencias ya existentes.
    if not esperando and _re.fullmatch(r"\s*(?:d\s*|#\s*)?1\s*\)?\s*[.]?\s*",
                                       normal):
        estado["esperando"] = "menu_general"
        _pdf_edit_guardar_estado(user, estado)
        return _resp_edicion_texto(_PDF_MENU_GENERAL, pregunta="")

    # Edición de columnas/orden por chat (mismos datos reales).
    resp_cols = _pdf_edit_aplicar_cambio_columnas(user, estado, texto)
    if resp_cols is not None:
        return resp_cols

    titulo = _pdf_edit_extraer_titulo(texto)
    if titulo == "":
        estado["esperando"] = "titulo"
        _pdf_edit_guardar_estado(user, estado)
        return _resp_edicion_texto("¿Qué título quieres?")

    if titulo is not None:
        return _responder_edicion_pdf(
            user, estado, titulo=titulo,
            mensaje="Listo, cambié el título.")

    # Un número suelto NO cambia el color: solo se acepta dentro del menú de
    # color (esperando == "color") o con un color escrito explícitamente.
    if _pdf_edit_color_explicito(texto):
        valor, nombre = _pdf_edit_resolver_color(texto, estado.get("color"))
        if valor is not None:
            return _responder_edicion_pdf(
                user, estado, color=valor,
                mensaje=f"Listo, cambié el color a {nombre.lower()}.")

    if "color" in normal:
        estado["esperando"] = "color"
        _pdf_edit_guardar_estado(user, estado)
        return _resp_edicion_texto(_pdf_edit_menu_color(estado), "¿Cuál quieres?")

    # Lo que no se puede cambiar: responder antes de cualquier regeneración.
    if _re.search(
            r"\b(numeros?|cifras?|valores?|montos?|filas?|"
            r"fechas?|grafic\w*|datos?)\b", normal):
        return _resp_edicion_texto(_PDF_SOLO_TITULO_COLOR, _PDF_PREGUNTA_EDITAR)

    if _re.search(r"\b(cambia|cambiar|pon|ponle|agrega|quita|modifica)\b", normal):
        return _resp_edicion_texto(_PDF_SOLO_TITULO_COLOR, _PDF_PREGUNTA_EDITAR)
    if normal in _AFIRMATIVAS_RESULTADO:
        return _resp_edicion_texto(_PDF_PREGUNTA_EDITAR)

    # Nueva consulta: se libera el estado y continúa el flujo normal.
    tema = dict((contexto or {}).get("tema_activo") or {})
    tema.pop("pdf_edit", None)
    upsert_contexto(user.id, None, tema, None)
    return None


def _responder_edicion_pdf(user: User, estado: dict, mensaje: str,
                           titulo: str = None, color: str = None) -> dict:
    # El nombre del documento es el que vio el usuario al generarlo; se usa
    # también en los PDF creados por los flujos anteriores.
    _nombre = str(estado.get("nombre") or estado.get("titulo") or "").strip()
    _nombre_final = str(titulo or _nombre).strip()
    if _nombre_final and "**" not in mensaje:
        if mensaje.startswith("Listo, cambié el color a"):
            _valor = mensaje.rsplit(" a ", 1)[-1]
            mensaje = f"Listo, cambié el color de **{_nombre_final}** a {_valor}"
        elif mensaje.startswith("Listo, cambié el título."):
            mensaje = f"Listo, cambié el título a **{_nombre_final}**."
    try:
        generado = _pdf_edit_regenerar(user, estado, titulo, color)
    except Exception:
        logger.exception("edición: falló la regeneración")
        return _resp_edicion_texto(
            "No pude regenerar el documento con ese cambio. ¿Lo intentamos de nuevo?",
            "¿Lo intentamos de nuevo?")
    return {
        "success": True,
        "tipo_respuesta": "reporte_generado",
        "_pdf_edit_respuesta": True,
        "respuesta": mensaje,
        "pregunta": _PDF_PREGUNTA_EDITAR,
        "mostrar": "texto",
        "mostrar_tabla": False,
        "puede_generar_reporte": False,
        "columnas": [], "filas": [], "total_filas": 0,
        "totales": {}, "tiene_grafico": False,
        "titulo": generado["titulo"],
        "pdf_url": (generado["archivo"] or {}).get("url") or "",
        "pdf_nombre": (generado["archivo"] or {}).get("filename") or "",
        "excel_url": (generado["excel"] or {}).get("url") or "",
        "excel_nombre": (generado["excel"] or {}).get("filename") or "",
        "log_id": generado.get("log_id"),
    }


_RE_COMO_EDITAR_DOC = _re.compile(
    r"\b(?:como|c[oó]mo)\s+(?:puedo|podr[ií]a|podria)\s+editar\b|"
    r"\beditar\s+(?:el\s+)?(?:documento|reporte|pdf)\b",
    _re.IGNORECASE,
)


def _respuesta_como_editar_documento(contexto: dict) -> dict:
    """Guía al usuario para editar; distingue si ya generó un documento."""
    estado = _pdf_edit_leer_estado(contexto)
    nombre = str((estado or {}).get("nombre")
                 or (estado or {}).get("titulo") or "").strip()
    if nombre:
        cuerpo = (
            f"Puedes editar **{nombre}** escribiendo, por ejemplo:\n"
            " • «cambia el título a Ventas de noviembre»\n"
            " • «cambia el color a verde»\n"
            "También puedo agregar o quitar el gráfico si me lo pides.\n"
            "¿Qué quieres cambiar?"
        )
    else:
        cuerpo = (
            "Todavía no has generado ningún documento. Cuando me pidas uno, "
            "por ejemplo «un reporte de ventas de octubre en PDF», podré "
            "cambiarle el título y el color.\n"
            "¿Quieres que generemos uno?"
        )
    resp = _resp_vaga(cuerpo)
    resp.update({
        "success": True, "tipo_respuesta": "ayuda_edicion",
        "respuesta": cuerpo, "titulo": "Cómo editar el documento",
        "pregunta": ("¿Qué quieres cambiar?" if nombre
                     else "¿Quieres que generemos uno?"),
        "mostrar": "texto", "_texto_literal": True,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
        "puede_generar_reporte": False,
    })
    return resp


def procesar_consulta_asistente(user: User, pregunta: str, columnas_config=None, diseno_config=None, guardar_plantilla=True, accion=None) -> dict:
    """Entrada pública: ejecuta la consulta y aplica el formato estándar."""
    if not accion:
        _ctx_edicion = get_contexto_activo(user.id) or {}
        _pend_inicial = str(_ctx_edicion.get("pregunta_pendiente") or "")
        _pend_doc = _pend_inicial in (
            "doc_elegir_tipo", "doc_datos", "doc_confirmar", "doc_nombre",
            _PDF_EDIT_PENDIENTE,
        )
        if _pend_doc and _temas_documentos._es_cancelar(pregunta):
            _temas_documentos._limpiar_estados_reporte(
                user.id, _ctx_edicion.get("tema_activo"))
            _resp_cancelar = _temas_documentos._respuesta_cancelar()
            _registrar_tema_reciente(user, pregunta, _resp_cancelar)
            return _formatear_respuesta_estandar(_resp_cancelar, pregunta)
        if _RE_COMO_EDITAR_DOC.search(str(pregunta or "")):
            _resp_ayuda = _respuesta_como_editar_documento(_ctx_edicion)
            _registrar_tema_reciente(user, pregunta, _resp_ayuda)
            return _formatear_respuesta_estandar(_resp_ayuda, pregunta)
        _resp_edicion = _procesar_edicion_pdf_chat(user, pregunta, _ctx_edicion)
        if _resp_edicion is not None:
            _registrar_tema_reciente(user, pregunta, _resp_edicion)
            return _formatear_respuesta_estandar(_resp_edicion, pregunta)
        # Una comparación avanzada que ya pide PDF/Excel se resuelve en Python
        # ANTES del pre-check de comparación libre: debe mostrar el menú único.
        _txt_av = _qt(str(pregunta or "")).lower()
        if (_temas_documentos._RE_COMPARAR_AVANZADO.search(_txt_av)
                and _temas_documentos.detectar_formato(_txt_av)):
            _ctx_av = get_contexto_activo(user.id) or {}
            _resp_av = _temas_documentos.procesar_documentos(
                user, pregunta, get_user_context(user), _ctx_av, 500, time.time())
            if _resp_av is not None:
                _registrar_tema_reciente(user, pregunta, _resp_av)
                return _formatear_respuesta_estandar(_resp_av, pregunta)
        # Tras una consulta general de ventas, «en pdf» confirma antes de crear
        # el archivo; los flujos tipados anteriores siguen generando directo.
        _resp_conf = _temas_documentos.confirmar_desde_contexto(
            user, pregunta, _ctx_edicion)
        if _resp_conf is not None:
            _registrar_tema_reciente(user, pregunta, _resp_conf)
            return _formatear_respuesta_estandar(_resp_conf, pregunta)
        _ctx_antes_pdf = _ctx_edicion
        _resp_pdf_tipado = _generar_pdf_tipado_desde_contexto(
            user, pregunta, _ctx_antes_pdf)
        if _resp_pdf_tipado is None:
            _resp_pdf_tipado = _generar_pdf_desde_pendiente(
                user, pregunta, _ctx_antes_pdf)
        if _resp_pdf_tipado is not None:
            _registrar_tema_reciente(user, pregunta, _resp_pdf_tipado)
            return _formatear_respuesta_estandar(_resp_pdf_tipado, pregunta)
    # Normalizar ANTES de cualquier detección de intención: todas las intenciones
    # (periodos, gráficos, clientes, compras, reportes…) ven el mismo texto.
    _pregunta_norm = _normalizar_pregunta(pregunta) if not accion else (pregunta or "")
    _resp = _procesar_consulta_asistente_raw(
        user, _pregunta_norm, columnas_config, diseno_config, guardar_plantilla, accion
    )
    if not accion:
        _resp = _preparar_pdf_tipado(user, pregunta, _resp)
    if _resp.get("success") is False and _es_seguimiento_D(pregunta):
        # Un seguimiento nunca debe terminar en «No pude completar».
        _ctx_seg = get_contexto_activo(user.id) or {}
        _ultimo = _tema_reciente(
            (_ctx_seg.get("tema_activo") or {}).get("temas_recientes"), ())
        _resumen_seg = ((_ultimo or {}).get("sujeto")
                        or (_ultimo or {}).get("pregunta") or "el resultado anterior")
        _resp = _resp_vaga(
            f"Sigo con {_resumen_seg}. No encontré ese detalle en la consulta "
            "anterior. ¿Quieres que lo busque en la tabla o en un gráfico?")
    _registrar_tema_reciente(user, pregunta, _resp)
    return _formatear_respuesta_estandar(_resp, pregunta)


def generar_alertas_proactivas(user: User) -> list:
    """
    Ejecuta 2 consultas rápidas a MySQL y devuelve una lista de alertas
    para mostrar al usuario al cargar el chat del asistente.
    """
    context = get_user_context(user)
    alertas = []

    if not context["is_authorized"]:
        return alertas

    try:
        with connection.cursor() as cursor:
            # Alerta 1: Comprobantes anulados HOY en la sucursal del usuario
            if context["sucursal_id"]:
                cursor.execute(
                    """
                    SELECT COUNT(*) FROM factura
                    WHERE estado = 'ANU'
                      AND documen IN ('FAC', 'BOL')
                      AND fecha = CURDATE()
                      AND idsucursal = %s
                    """,
                    [context["sucursal_id"]]
                )
                count_anuladas = cursor.fetchone()[0]
                if count_anuladas > 0:
                    alertas.append({
                        "tipo": "warning",
                        "mensaje": (
                            f"Hay {count_anuladas} comprobante"
                            f"{'s' if count_anuladas != 1 else ''} anulado"
                            f"{'s' if count_anuladas != 1 else ''} hoy en tu sucursal."
                        )
                    })

            # Alerta 2: Artículos con stock por debajo del mínimo (columna de sucursal del usuario)
            if not context["is_admin"] and context["sucursal_id"]:
                _saldo_alerta = f"saldo{int(context['sucursal_id']):05d}"
            else:
                # Admin: suma dinámica de todas las sucursales
                try:
                    cursor.execute("SELECT idsucursal FROM sucursal ORDER BY idsucursal")
                    _suc_ids_al = [row[0] for row in cursor.fetchall()]
                except Exception:
                    _suc_ids_al = [1]
                if not _suc_ids_al:
                    _suc_ids_al = [1]
                _saldo_alerta = "(" + " + ".join(f"saldo{sid:05d}" for sid in _suc_ids_al) + ")"
            cursor.execute(
                f"SELECT COUNT(*) FROM articulos WHERE stockmin > 0 AND {_saldo_alerta} < stockmin"
            )
            count_stock_bajo = cursor.fetchone()[0]
            if count_stock_bajo > 0:
                alertas.append({
                    "tipo": "danger",
                    "mensaje": (
                        f"Hay {count_stock_bajo} producto"
                        f"{'s' if count_stock_bajo != 1 else ''} con stock "
                        f"por debajo del mínimo."
                    )
                })

    except Exception as e:
        logger.error("Error al generar alertas proactivas para %s: %s", user.username, e)

    return alertas
