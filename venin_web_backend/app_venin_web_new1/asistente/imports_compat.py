"""Imports compartidos del asistente (movidos desde services.py).

services.py los carga y los expone en su propio espacio de nombres; los
módulos de tema reciben una copia por el espejo de globals.
"""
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
from .cerebros.periodos import (
    _MESES_NOMBRE, _MESES_ESP, _SEMANA_NUM, _HISTORIAL_DESDE, _PERIODO_OPCIONES,
    _qt, _numero_opcion, _periodo_desde_opcion, _es_anio, _anio_solicitado,
    _rango_desde_etiqueta, _parsear_periodo_libre, _parsear_con_contexto_a,
    _cap_periodo_fin, _detectar_periodo_en_curso, _sql_toca_periodo_actual,
    _limitar_sql_a_hoy, _anotar_periodo_en_curso, _d_from_iso,
    _detectar_periodo_simple, _texto_comparando_cronologico,
    _respuesta_mes_futuro, _sql_periodo_simple,
    _detectar_comparacion_libre,
)
from .cerebros.vagos import (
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
from .cerebros.local import (
    _CAPACIDADES_ITEMS, _AYUDA_AREAS, _AYUDA_DETALLE, _AYUDA_PREGUNTAS,
    _RE_SALUDO_INICIAL,
    _quitar_saludo, _es_capacidades, _es_ayuda, _area_de_ayuda,
    _area_solo_ayuda,
    _es_pedido_nombres, _es_ranking_clientes, _es_seguimiento_reporte_datos,
)
from .cerebros.intent import (
    _AFIRMATIVAS_RESPONDIDO, _AFIRMATIVAS_VISTAPREVIA, _CANCELAR,
    _USAR_PLANTILLA, _NUEVO_DISENO,
    _REPORTE_KEYWORDS, _REPORTE_CATEGORIAS_SING, _RE_REPORTE_CATEGORIA,
    _REPORTE_SINONIMOS_SUELTOS, _RE_ULTIMAS_N, _RE_CATEGORIA_SUELTA,
    _STOCK_BAJO_KEYS, _RE_SALDO_COL,
    _fallback_tipo, _normalizar_pregunta,
    _responder_categoria_suelta, _responder_mostrar_esos,
)
from .cerebros.sugerencias import (_generar_preguntas_relacionadas,)
from .cerebros.grafico import (
    _CAMBIO_GRAFICO_RE, _TIPO_GRAFICO_MAP, _PIDE_GRAFICO_RE,
    _PRONOMBRE_RESULTADO_RE, _VERBO_CREAR_GRAFICO_RE,
    _es_pedido_nuevo_grafico, _tipo_cambio_grafico, _pide_agregar_grafico,
    _SIN_GRAFICO_RE, _CON_COMPARACION_RE, _QUITAR_COMPARACION_RE,
    _MOSTRAR_ESOS_RE, _RE_SOLO_TIPO_DOC, _TEMPORAL_KEYS, _RE_COMPARAR_CON,
    _GRAFICO_FECHA_RE, _GRAFICO_ETIQUETA_CLAVES,
    _GRAFICO_MONEY_CLAVES, _GRAFICO_CANT_CLAVES,
    _numero_para_grafico, _preparar_serie_grafico,
    _responder_cambio_grafico,
)
from .cerebros.clientes import (
    _es_clientes_tengo, _es_clientes_nuevos,
    _tema_activo_clientes_nuevos, _resumen_detallado_clientes,
    _respuesta_clientes_tengo, _respuesta_clientes_nuevos,
    _respuesta_top_clientes_vago, _respuesta_lista_nombres,
    _tabla_detallada_clientes, _reporte_desde_pendiente_clientes,
    _es_lista_detallada_clientes, _responder_lista_detallada_clientes,
)
from .cerebros.productos import (
    _build_stock_bajo_sql, _texto_stock_bajo_natural, _respuesta_top_productos_vago,
    _responder_top_productos,
)
from .cerebros import marcas as _temas_marcas
from .cerebros.marcas import _respuesta_marcas, _log_y_guardar_marcas
from .cerebros.ultimas import _responder_ultimas_n
from .cerebros.documentos import (
    PREGUNTA_FINAL_DOCUMENTO, procesar_documentos,
    _responder_solo_tipo_doc,
)
from .cerebros.resumen import calcular as _calcular_resumen, es_resumen as _es_resumen
from .cerebros.alertas import calcular as _calcular_alertas
from .cerebros.notas_credito import (
    _es_credito_pendente, _respuesta_credito_pendiente_vago,
    _responder_credito_pendiente,
)
from .cerebros.notas_credito_nc import (
    _es_nc_emitida, _respuesta_nc_emitida_vago,
    _responder_nc_emitida,
)
from .cerebros.comparaciones import (
    _es_diseno_comparacion, _filas_comparacion_desde_diseno,
    _construir_serie_grafico, _armar_comparacion_reporte,
    _responder_comparar_con, _responder_tabla_comparacion,
    _responder_solo_dias_comparados,
)
from .cerebros.reportes import (
    _aplicar_diseno_a_datos, _generar_archivos_reporte,
    _diseno_desde_conversacion, _modelo_reporte_desde_texto,
    _aplicar_modelo_a_diseno, _intencion_descarga, _aplicar_diseno_config,
)
from .cerebros.cobranzas import (
    _es_cobranza, _respuesta_cobranza_vago,
    _responder_cobranza,
)
from .cerebros.ventas import (
    _texto_ventas_por_vendedor, _texto_conteo_ventas,
    _respuesta_ventas_por_mes, _respuesta_conteo_comprobantes,
    _es_vendedor, _respuesta_vendedor_vago, _responder_ventas_vendedor,
)
from .cerebros import documentos as _temas_documentos
from .cerebros.helpers import (
    serialize_cell_value, _ids_y_rucs_desde_pendiente, _periodo_del_pendiente,
    _detectar_limite_pedido, _construir_lista_ranking, _construir_tarjetas,
    _fecha_ddmmaaaa, alinear_tabla,
)
from .cerebros.formato import (
    _resumen_claro_o_total, _limpiar_texto_respuesta,
    _limpiar_titulo_plantilla, _fallback_texto_natural, _desglose_tipo_doc_semana,
    _pregunta_final_con_documento,
)
from .comun.estado import (
    _PENDIENTE_RESULTADO_HANDLER, _PENDIENTE_INTENCION_GRAFICO_HANDLER,
    _PENDIENTE_CLIENTES_NUEVOS_HANDLER, _AFIRMATIVAS_RESULTADO,
    _VER_RESULTADO_TABLA_RE, _VER_RESULTADO_GRAFICO_RE, _VER_RESULTADO_COMP_RE,
    _SEGUIMIENTO_TABLA_RE, _SEGUIMIENTO_ESOS_RE, _SEGUIMIENTO_DATOS_RE,
    _REINICIO_CONVERSACION_RE, _ACCION_PEDIDO_NUEVO, _SEGUIMIENTO_ESOS_CON_Y_RE,
    _CATEGORIAS_MARCA,
    _armar_pendiente_resultado, _guardar_pendiente_resultado,
    _responder_pendiente_resultado,
    _es_respuesta_corta_pendiente, _es_pedido_nuevo_para_pendiente,
    _tema_reciente, registrar_tema_reciente,
)
