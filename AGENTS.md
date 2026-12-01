# Reglas del proyecto Serpico – Asistente conversacional

Proyecto de tesis: asistente conversacional (Django 5.2 + Angular 8 + Gemini Text-to-SQL) sobre MariaDB (XAMPP, puerto 3308).
Carpeta de trabajo: D:\duplicado\serpico\serpico

## Reglas obligatorias
- NO modificar: `asistente/sql_guard.py`, `asistente/gemini_client.py`, `asistente_config.json`.
- Nunca escribir claves, contraseñas ni tokens en el código ni en mensajes.
- Solo consultas SELECT. Nunca modificar datos ni la estructura de la base (sin migraciones, sin INSERT/UPDATE/DELETE).
- Mantener SIEMPRE el filtro por sucursal para usuarios no admin (incluido el stock: columna saldo de su sucursal).
- Nunca inventar datos: si un campo no existe en la base, decirlo con honestidad.
- No hacer `git push`. Commit local solo si el usuario lo pide.
- No lanzar agentes en segundo plano. Leer solo las funciones necesarias y editar directo.
- Al terminar cada tarea: verificar que compila (`npx tsc --noEmit -p tsconfig.app.json` en venin_web_frontend y `python -m py_compile` de los .py cambiados) y dar un resumen corto: archivos cambiados, qué se hizo y qué falta.
- Probar de verdad (test client de Django con force_login, sin contraseñas), no "mentalmente".
- **PROHIBIDO agregar lógica nueva a `services.py`**. Toda lógica nueva va en su archivo de tema (`asistente/temas/*.py`). services.py es solo el orquestador.

## Se mantiene (no eliminar ni rediseñar)
- Diseño de las tablas, gráficos de línea y de comparación, edición del gráfico (Gráfico ▼) y de columnas (Columnas ▼), vista previa del reporte y descargas PDF/Excel.
- Opciones de menú ocultadas temporalmente (Transportistas, Conductores, Vehículos, Guías electrónicas): ver `venin_web_frontend/OPCIONES_OCULTAS.md`; no borrar el código, reintegrar quitando las marcas de comentario.

## Cómo debe responder el asistente (objetivo de la tesis)
- Responde SOLO lo que el usuario pidió:
  - Pregunta general ("¿cómo nos fue la semana pasada?") → solo texto: dato principal + periodo con fechas exactas + 2-3 datos clave. Sin tabla ni gráfico.
  - Pide lista/registro/listado/detalle → muestra la tabla.
  - Pide gráfico o comparación → muestra solo eso.
- Termina con UNA pregunta útil según lo pedido (p. ej. "¿Lo quieres en tabla, en gráfico o comparado con la semana anterior?"). Las opciones van escritas en el mensaje; sin botones fijos de Sí/No.
- Recuerda la conversación: "esos", "en barras", "ahora en línea", "solo facturas", "compáralo con…" se aplican sobre lo anterior.
- Reporte/registro/listado/informe/documento/cuadro/reseña/resumen son sinónimos.
- Crear un reporte es conversado: el asistente pregunta en texto (tipo, columnas principales y opcionales existentes, periodo, "¿agrego gráfico de barras, línea o comparación?") y el usuario responde escribiendo.
- Tolerar faltas de ortografía.

## Dónde está cada tema (asistente/temas/)

| Archivo | Contenido |
|---|---|
| `periodos.py` | Detección y resolución de periodos, fechas, trimestres y comparación libre |
| `grafico.py` | Constantes de cambio de gráfico, tipos, detección de pedido y preparación de series |
| `intent.py` | Constantes de intención (`_GRAFICO_PALABRAS`, `_REPORTE_KEYWORDS`, etc.) y detección de tipo |
| `formato.py` | Formateo de texto de respuesta, limpieza, resúmenes y desglose por tipo de doc |
| `clientes.py` | Detección de consultas de clientes (tengo/nuevos) y resumen detallado |
| `documentos.py` | Menú de documentos reales y generación directa PDF/Excel con periodo y filtro de sucursal (sin Gemini) |
| `resumen.py` | Resumen de ventas calculado en Python con datos reales (hoy/semana/mes/semana pasada) |
| `alertas.py` | Alertas al día de hoy: stock sin mínimo/umbral configurable y facturas vencidas reales |
| `productos.py` | SQL de stock bajo, top productos, texto natural de stock |
| `notas_credito.py` | Detección y respuesta de créditos pendientes |
| `cobranzas.py` | Detección y respuesta de cobranzas |
| `ventas.py` | Texto natural para ventas agrupadas por vendedor |
| `comparaciones.py` | Comparación de periodos, series de gráfico de comparación, `_armar_comparacion_reporte` |
| `reportes.py` | Diseño, modelos (listado/registro/reporte) y generación de archivos PDF/Excel descargables |
| `helpers.py` | `serialize_cell_value`, extracción de IDs/RUCs y periodo desde estado pendiente |
| `asistente/reportes_pdf/` | Diseño común de PDF (`base.py`: cabecera, píldora, tarjetas, tabla con fila TOTAL, gráficos de barras agrupadas/horizontales, conclusión y pie) y los 5 tipos registrados en `__init__.py`: `listado.py`, `comparativo.py`, `resumen.py`, `ranking.py`, `alertas.py` |

**Nota:** Las consultas SQL de compras y proveedores están en `asistente/tipos/compras.py`.

**PDF tipados:** al mostrar un listado, una comparación o un ranking se guarda el tipo y los datos reales en `tema_activo`; un posterior «en pdf» genera el archivo reutilizando lo ya conversado (sin volver a preguntar y sin datos inventados). Muestras en `docs/muestras/`: `listado_muestra.pdf`, `comparativo_muestra.pdf`, `ranking_muestra.pdf`, además de `resumen_muestra.pdf` y `alertas_muestra.pdf`.

### Qué sigue en services.py (no movible)
- Orquestador principal: `procesar_consulta_asistente`, `_revalidar_y_ejecutar`, `upsert_contexto`
- Respuestas directas con DB: `_respuesta_capacidades`, `_respuesta_lista_nombres`, `_respuesta_top_clientes_vago`, `_respuesta_resumen_anual`
- Lógica de pendiente: `_es_respuesta_corta_pendiente`, `_es_pedido_nuevo_para_pendiente`, `_armar_pendiente_resultado`, `_guardar_pendiente_resultado`, `_responder_pendiente_resultado`
- Auxiliares del orquestador: `_enriquecer_filas`, `_llamar_responder`, `_fallback_tipo`, `_sanitizar_sql_stock`
- PDF tipados: `_clasificar_tipo_pdf`, `_preparar_pdf_tipado`, `_generar_pdf_tipado_desde_contexto` y los payloads `_payload_listado`, `_payload_comparativo`, `_payload_ranking`
- Constantes globales del orquestador (`_AFIRMATIVAS_RESULTADO`, `_VER_RESULTADO_*`, `_REINICIO_CONVERSACION_RE`, etc.)
