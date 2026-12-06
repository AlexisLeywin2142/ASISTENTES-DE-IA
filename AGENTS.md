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
- **PROHIBIDO agregar lógica nueva a `services.py`**. Toda lógica nueva va en su archivo de tema (`asistente/cerebros/*.py`). services.py es solo el orquestador.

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

## Dónde está cada tema

**Punto de entrada:** `asistente/services.py` (296 líneas) solo conserva
`get_user_context`, `procesar_consulta_asistente`, `generar_alertas_proactivas`,
`_TIPOS_REPORTE`, `logger`, los re-exports `services.<nombre>` y el espejo de
globals que mantiene compatibles los módulos movidos.
`asistente/imports_compat.py` guarda el bloque de imports compartido.

| Archivo | Contenido |
|---|---|
| `cerebros/flujo_principal.py` | Router principal: `_procesar_consulta_asistente_raw` completa (4 517 líneas), sin cambios de lógica |
| `comun/utilidades.py` | Auxiliares del orquestador: `_llamar_responder`, `_enriquecer_filas`, `_fallback_tipo`, `_revalidar_y_ejecutar`, `_sanitizar_sql_stock`, `_call_gemini_con_reintento` |
| `comun/estado.py` | Pendientes, memoria de resultados y `_registrar_tema_reciente` |
| `cerebros/seguimiento.py` | Sección D: `_RE_D_*`, `_es_seguimiento_D`, `_respuesta_seguimiento_D`, `_responder_D` y continuaciones "los puedes comparar / pero por día" |
| `cerebros/edicion_documento.py` | Edición del PDF/Excel por chat: `_pdf_edit_*`, `_pdf_*`, `_procesar_edicion_pdf_chat`, menús y colores |
| `cerebros/periodos.py` | Detección y resolución de periodos, fechas, trimestres y comparación libre |
| `cerebros/grafico.py` | Constantes de cambio de gráfico, tipos, detección de pedido y preparación de series |
| `cerebros/intent.py` | Constantes de intención (`_GRAFICO_PALABRAS`, `_REPORTE_KEYWORDS`, etc.) y detección de tipo |
| `cerebros/formato.py` | Formateo de texto de respuesta, limpieza, resúmenes y desglose por tipo de doc |
| `cerebros/clientes.py` | Detección de consultas de clientes (tengo/nuevos) y resumen detallado |
| `cerebros/documentos.py` | Menú de documentos reales y generación directa PDF/Excel con periodo y filtro de sucursal (sin Gemini), además de los PDF tipados |
| `cerebros/resumen.py` | Resumen de ventas calculado en Python con datos reales (hoy/semana/mes/semana pasada) y resumen anual |
| `cerebros/alertas.py` | Alertas al día de hoy: stock sin mínimo/umbral configurable y facturas vencidas reales |
| `cerebros/productos.py` | SQL de stock bajo, top productos, texto natural de stock |
| `cerebros/notas_credito.py` | Detección y respuesta de créditos pendientes |
| `cerebros/cobranzas.py` | Detección y respuesta de cobranzas |
| `cerebros/ventas.py` | Texto natural para ventas agrupadas por vendedor y conteo de comprobantes |
| `cerebros/comparaciones.py` | Comparación de periodos, series de gráfico de comparación, `_armar_comparacion_reporte` |
| `cerebros/reportes.py` | Diseño, modelos (listado/registro/reporte), payloads PDF tipados y generación de archivos descargables |
| `cerebros/local.py` | Ayuda, capacidades y detección de pedidos de nombres |
| `cerebros/helpers.py` | `serialize_cell_value`, IDs/RUCs y periodo desde pendiente, opciones numeradas, `_OPCIONALES_TABLA` y `_OPTIONAL_COLS` |
| `cerebros/vagos.py` | Temas vagos, submenús y detección de tipo de gráfico |
| `asistente/reportes_pdf/` | Diseño común de PDF (`base.py`: cabecera, píldora, tarjetas, tabla con fila TOTAL, gráficos de barras agrupadas/horizontales, conclusión y pie) y los 5 tipos registrados en `__init__.py`: `listado.py`, `comparativo.py`, `resumen.py`, `ranking.py`, `alertas.py` |

**Nota:** Las consultas SQL de compras y proveedores están en `asistente/tipos/compras.py`.
**Guía detallada de cerebros/:** ver `asistente/cerebros/LEEME.md`.

**PDF tipados:** al mostrar un listado, una comparación o un ranking se guarda el tipo y los datos reales en `tema_activo`; un posterior «en pdf» genera el archivo reutilizando lo ya conversado (sin volver a preguntar y sin datos inventados). Muestras en `docs/muestras/`: `listado_muestra.pdf`, `comparativo_muestra.pdf`, `ranking_muestra.pdf`, además de `resumen_muestra.pdf` y `alertas_muestra.pdf`.

### Qué queda en services.py (no movible)
- `procesar_consulta_asistente`, `get_user_context`, `generar_alertas_proactivas` (los usa `views.py`).
- `_TIPOS_REPORTE`, `logger`, los re-exports de compatibilidad y `_espejo_globals()`.
- Cualquier lógica nueva va a `cerebros/*.py` o `comun/*.py`; nunca a `services.py`.
