# Mapa de bloques Python-first en services.py

Generado: 2026-12-01 (actualizado FASE 1b)
Función gigante: `_procesar_consulta_asistente_raw` (línea 3189–8929)
Total de bloques Python-first: 19 (dentro de la función) + 28 bloques de acción/orquestación pre-F1

---

## Bloques a nivel módulo (fuera de la función gigante)

### M1–M2: Constantes y resumen/alertas (líneas 690–882)

| # | Línea inicio | Línea fin aprox. | Qué detecta / hace | Tema destino |
|---|---|---|---|---|
| M1 | 690 | 710 | Constantes RE: `_RE_PERIODO_SIMPLE`, `_RE_CONTEO_VENTAS`, `_RE_PERIODO_SIMPLE_ULTIMOS` | `temas/periodos.py` |
| M2 | 711 | 882 | Constante `_RE_PDF_RESUMEN` + función `_procesar_resumen_alertas` (resúmenes y alertas sin Gemini) | `temas/resumen.py` / `temas/alertas.py` |

### M3: Funciones auxiliares del orquestador (líneas 883–3188)

Desglose real por función:

| Función | Línea | Línea fin aprox. | Tema destino |
|---|---|---|---|
| `_respuesta_resumen_anual` | 888 | 989 | `temas/resumen.py` |
| `_respuesta_clientes_tengo` | 990 | 1044 | `temas/clientes.py` |
| `_respuesta_clientes_nuevos` | 1045 | 1176 | `temas/clientes.py` |
| `_es_solo_intencion_grafico` | 1177 | 1200 | `temas/grafico.py` |
| `_respuesta_opciones_vago` | 1201 | 1230 | `temas/intent.py` |
| `_respuesta_opciones_grafico` | 1231 | 1242 | `temas/grafico.py` |
| `_respuesta_subopciones_grafico` | 1243 | 1251 | `temas/grafico.py` |
| `_respuesta_periodo_grafico` | 1252 | 1262 | `temas/grafico.py` |
| `_pregunta_periodo_vago` | 1263 | 1309 | `temas/intent.py` |
| `_detectar_mostrar_ambos` | 1310 | 1367 | `temas/intent.py` |
| `_armar_pendiente_resultado` | 1368 | 1416 | services.py (orquestador, no mover) |
| `_guardar_pendiente_resultado` | 1417 | 1436 | services.py (orquestador, no mover) |
| `_responder_pendiente_resultado` | 1437 | 1910 | services.py (orquestador, no mover) |
| `_label_mes_anio` | 1911 | 1918 | `temas/formato.py` |
| `_resp_comparacion_chat` | 1919 | 1993 | `temas/comparaciones.py` |
| `_respuesta_comparar_sobre_resultado` | 1994 | 2057 | `temas/comparaciones.py` |
| `_es_pregunta_completa_vaga` | 2058 | 2099 | `temas/intent.py` |
| `_es_respuesta_corta_pendiente` | 2100 | 2132 | services.py (orquestador, no mover) |
| `_es_pedido_nuevo_para_pendiente` | 2133 | 2165 | services.py (orquestador, no mover) |
| `_respuesta_top_clientes_vago` | 2166 | 2311 | services.py (no mover, usa DB directa) |
| `_respuesta_ayuda` | 2312 | 2347 | `temas/intent.py` |
| `_respuesta_capacidades` | 2348 | 2352 | services.py (no mover, per AGENTS.md) |
| `_respuesta_lista_nombres` | 2353 | 2426 | services.py (no mover, per AGENTS.md) |
| `_log_y_guardar_marcas` | 2427 | 2459 | services.py (orquestador, no mover) |
| `_respuesta_marcas` | 2460 | 2699 | `temas/productos.py` |
| `_tabla_detallada_clientes` | 2700 | 2758 | `temas/clientes.py` |
| `_reporte_desde_pendiente_clientes` | 2759 | 2827 | `temas/clientes.py` |
| `_es_seguimiento_D` | 2828 | 2833 | services.py (orquestador, no mover) |
| `_tema_reciente` | 2834 | 2856 | services.py (orquestador, no mover) |
| `_inferir_categoria_tema` | 2857 | 2874 | `temas/intent.py` |
| `_respuesta_seguimiento_D` | 2875 | 2924 | services.py (orquestador, no mover) |
| `_responder_D` | 2925 | 3188 | services.py (orquestador, no mover) |

---

## Bloques dentro de `_procesar_consulta_asistente_raw` (3189–8929)

### Pre-F1: Acciones directas, orquestación y pre-checks (3189–4919)

Estos bloques son inline `if` en la función gigante. La mayoría permanece en services.py como orquestador.

| # | Línea inicio | Línea fin aprox. | Qué detecta / hace | Tema destino |
|---|---|---|---|---|
| A1 | 3223 | 3274 | Acción directa del wizard: `accion='generar_reporte'` sin NLU | services.py (orquestador) |
| A2 | 3275 | 3313 | Acción directa: usar diseño estándar sin plantilla | services.py (orquestador) |
| A3 | 3314 | 3657 | Acción `comparar_libre`: dos períodos arbitrarios; llama `_resp_comparacion_chat` | `temas/comparaciones.py` (ya tiene la función) |
| A4 | 3658 | 3723 | Acción: comparar período anterior | `temas/comparaciones.py` |
| A5 | 3724 | 3762 | Etapa 4: consulta de plantillas guardadas | services.py (orquestador) |
| A6 | 3763 | 3838 | Respuestas rápidas locales: saludo, intro (sin Gemini) | services.py (orquestador) |
| A7 | 3852 | 3961 | Pre-check: comparación libre de dos períodos detectada en texto | `temas/comparaciones.py` |
| A8 | 3985 | 4078 | Ventas del principiante: Python sin Gemini | services.py (orquestador) |
| A9 | 4079 | 4108 | Pedido nuevo cancela pendiente y empieza de cero | services.py (orquestador) |
| A10 | 4109 | 4118 | Documentos: menú y generación directa (Python, sin Gemini) | `temas/documentos.py` (ya tiene el handler) |
| A11 | 4119 | 4125 | Resumen/alertas: Python con datos reales, sin Gemini | `temas/resumen.py` / `temas/alertas.py` |
| A12 | 4126 | 4146 | Capacidades / áreas: menú numerado con saludo | services.py (orquestador) |
| A13 | 4147 | 4168 | Eligió un área del menú de ayuda: «en inventario», «el 4», «ventas» | services.py (orquestador) |
| A14 | 4169 | 4190 | Ayuda general/por área: ejemplos sin datos | services.py (orquestador) |
| A15 | 4191 | 4213 | «de otro año» → preguntar año disponible | services.py (orquestador) |
| A16 | 4214 | 4266 | Seguimiento corto de periodo («y del año pasado», «en 2025») | `temas/periodos.py` |
| A17 | 4267 | 4274 | Marcas reales (articulos.marca): Python sin Gemini | `temas/productos.py` |
| A18 | 4275 | 4282 | Seguimientos sobre últimos temas (comprobantes, facturas/boletas) | services.py (orquestador) |
| A19 | 4283 | 4296 | Nombres de empresas/clientes/productos/proveedores: lista numerada | services.py (orquestador) |
| A20 | 4297 | 4383 | «sí» tras comparación → VP solo de comparación | `temas/comparaciones.py` |
| A21 | 4384 | 4479 | Comparación ya en VP: descarga directa sin repetir VP | `temas/comparaciones.py` |
| A22 | 4480 | 4568 | Afirmativas/comandos de vista sobre el ÚLTIMO resultado | services.py (orquestador) |
| A23 | 4569 | 4614 | Clientes nuevos: usuario aún no eligió el periodo | `temas/clientes.py` |
| A24 | 4615 | 4618 | Conteo directo de clientes (sin periodo, sin tabla de una fila) | `temas/clientes.py` |
| A25 | 4619 | 4662 | Clientes ganados/nuevos: con periodo y base explicada | `temas/clientes.py` |
| A26 | 4663 | 4757 | Cambio de tipo del gráfico ya mostrado (sin volver al menú) | `temas/grafico.py` |
| A27 | 4758 | 4895 | Flujo completo de intención de gráfico | `temas/grafico.py` |
| A28 | 4896 | 4919 | Intención suelta de gráfico: memorizar antes de pedir tema | `temas/grafico.py` |

### F1–F16: Python-first queries (4920–8111)

| # | Línea inicio | Línea fin aprox. | Qué detecta / hace | Tema destino |
|---|---|---|---|---|
| F1 | 4920 | 5182 | Temas vagos («ventas», «clientes», …): muestra menú sin datos, guarda pendiente `tema_vago` | `temas/intent.py` |
| F2 | 5183 | 5211 | Top productos más vendidos directo (sin periodo → este mes) | `temas/productos.py` |
| F3 | 5212 | 5239 | Ventas por vendedor (stub: responde que no está implementado) | `temas/ventas.py` |
| F4 | 5240 | 5258 | Crédito pendiente vago (`_es_credito_pendente`) | `temas/notas_credito.py` |
| F5 | 5259 | 5278 | Notas de crédito emitidas (`documen='NCR'`) | `temas/notas_credito.py` |
| F6 | 5279 | 5298 | Cobranzas (`_es_cobranza`) | `temas/cobranzas.py` |
| F7 | 5299 | 5445 | Periodos simples sin Gemini (hoy/semana/mes/mes pasado/meses concretos/últimos N días) | `temas/periodos.py` |
| F8 | 5446 | 5576 | «Últimas N ventas/compras/clientes»: SQL determinista con `_RE_ULTIMAS_N` | `temas/periodos.py` |
| — | 5577 | 5863 | Pre-checks Python (cancelar/plantilla) + descarga/plantillas por texto post-VP | services.py (orquestador) |
| B | 5864 | 6714 | Máquina de estados B0–B5: creación conversacional de reporte | services.py (orquestador) |
| — | 6715 | 6740 | Pre-check undo + pre-check mensajes ambiguos sin referente | services.py (orquestador) |
| F9 | 6741 | 6885 | Cambio de tipo de gráfico sin nueva SQL (reporte activo) | `temas/grafico.py` |
| F10 | 6886 | 7025 | Cambio de gráfico en comparación libre activa (`es_comparacion`) | `temas/comparaciones.py` / `temas/grafico.py` |
| F11 | 7026 | 7097 | «Solo facturas» / «solo boletas»: reemplaza filtro `documen` en SQL anterior | `temas/documentos.py` / `temas/formato.py` |
| F12 | 7098 | 7135 | Categoría suelta («las ventas») con conversación activa: pide aclaración | `temas/intent.py` |
| F13 | 7136 | 7300 | «En tabla» después de comparación libre activa | `temas/comparaciones.py` |
| F14 | 7301 | 7416 | «Muéstrame esos» / «esos»: re-ejecuta misma SQL sin Gemini | `temas/intent.py` |
| F15 | 7417 | 8111 | «Compáralo con X» / «vs X» usando contexto activo | `temas/comparaciones.py` |

### G1: Ruta Gemini + dispatch por tipo (7655–8111)

| # | Línea inicio | Línea fin aprox. | Qué hace | Tema destino |
|---|---|---|---|---|
| G1 | 7655 | 7772 | Construir contexto enriquecido para ENTENDER (historial + tema activo) | services.py (orquestador) |
| G2 | 7773 | 7826 | ENTENDER: llamada única a Gemini (NLU) | services.py (orquestador) |
| G3 | 7827 | 8084 | Dispatch por tipo: enruta el resultado de Gemini al handler correcto | services.py (orquestador) |

### G4: Edición de diseño de reporte (8085–8929)

| # | Línea inicio | Línea fin aprox. | Qué hace | Tema destino |
|---|---|---|---|---|
| G4a | 8085 | 8111 | Re-ejecutar SQL para columnas/filas actuales; diseño actual persiste; historial undo | services.py (orquestador) |
| G4b | 8112 | 8116 | F16: intentar parsear operaciones sin Gemini (`parsear_operaciones_python`) | `temas/reportes.py` |
| G4c | 8117 | 8156 | Deshacer (undo) diseño | services.py (orquestador) |
| G4d | 8157 | 8232 | Obtener ops: Python primero; si falla → DISENO_PROMPT (Gemini) | services.py (orquestador) |
| G4e | 8233 | 8253 | Guardar diseño en historial + aplicar operaciones | services.py (orquestador) |
| G4f | 8254 | 8828 | Vista previa + confirmación con encabezados visibles | services.py (orquestador) |
| G4g | 8829 | 8929 | Actualizar contexto de conversación (fin de la función gigante) | services.py (orquestador) |

---

## Funciones módulo-nivel fuera de `_procesar_consulta_asistente_raw` (8930–10973)

| Función(es) | Línea inicio | Línea fin aprox. | Tema destino |
|---|---|---|---|
| `_fmt_titulo_respuesta`, `_fmt_sin_markdown`, `_fmt_negritas`, `_fmt_separar_pregunta`, `_fmt_pregunta_por_tipo`, `_fmt_lista_respuesta`, `_formatear_respuesta_estandar` | 8930 | 9104 | `temas/formato.py` (candidatas a mover en FASE 5) |
| `_registrar_tema_reciente` | 9105 | 9206 | services.py (orquestador) |
| `_es_pedido_nuevo_tras_pdf`, `_pdf_edit_color_explicito`, `_pdf_txt`, `_pdf_num`, `_pdf_money`, `_pdf_es_moneda`, `_pdf_es_cantidad`, `_pdf_columnas`, `_pdf_etiqueta_columna`, `_pdf_periodo`, `_pdf_periodo_desde_pregunta`, `_pdf_rango_fechas`, `_pdf_periodo_rango`, `_pdf_etiqueta_periodo`, `_pdf_tipo_comprobante`, `_pdf_fecha_ddmmyyyy`, `_pdf_cortar`, `_pdf_enriquecer_comprobantes`, `_pdf_indice` | 9207 | 9460 | services.py (auxiliares PDF, no mover) |
| `_payload_listado` | 9461 | 9594 | services.py (orquestador, no mover per AGENTS.md) |
| `_payload_ranking` | 9595 | 9706 | services.py (orquestador, no mover per AGENTS.md) |
| `_pdf_fechas_comparativo`, `_pdf_flechas`, `_payload_comparativo` | 9707 | 9856 | services.py (orquestador, no mover per AGENTS.md) |
| `_payload_resumen_anual` | 9857 | 9907 | services.py (orquestador) |
| `_clasificar_tipo_pdf`, `_sucursal_para_pdf`, `_preparar_pdf_tipado`, `_generar_pdf_tipado_desde_contexto`, `_generar_pdf_desde_pendiente` | 9908 | 10118 | services.py (orquestador, no mover per AGENTS.md) |
| `_pdf_edit_leer_estado`, `_pdf_edit_guardar_estado`, `_pdf_edit_iniciar_estado`, `_pdf_edit_resolver_color`, `_pdf_edit_extraer_titulo`, `_pdf_edit_menu_color`, `_slug_documento`, `_pdf_edit_regenerar` | 10119 | 10381 | services.py (edición PDF) |
| `_cols_disponibles_msg`, `_col_norm`, `_col_canon`, `_pdf_edit_cols_reales`, `_pdf_edit_datos_por_columnas`, `_pdf_edit_ordenar`, `_pdf_edit_detectar_cambio_columnas`, `_pdf_edit_aplicar_cambio_columnas`, `_resp_edicion_texto`, `_procesar_edicion_pdf_chat`, `_responder_edicion_pdf`, `_respuesta_como_editar_documento` | 10382 | 10973 | services.py (edición columnas/orden por chat) |
| `procesar_consulta_asistente` (público) | 10974 | 11045 | services.py (orquestador, no mover) |
| `generar_alertas_proactivas` | 11046 | 11112 | services.py / `temas/alertas.py` |

---

## Notas para la división

- Los bloques M2 y M3 (parcialmente) ya son funciones independientes; la FASE 2 solo mueve su definición.
- Los bloques F1–F16 están incrustados inline dentro de la función gigante como bloques `if`; cada uno deberá convertirse en una función auxiliar en su tema y ser llamado desde el orquestador (FASE 3 y 4).
- Los bloques A1–A28 son la parte de orquestación del inicio de la función gigante; la mayoría permanece en services.py.
- Los bloques F9/F10 comparten lógica de `_CAMBIO_GRAFICO_RE` / `_TIPO_GRAFICO_MAP` → revisar imports al mover.
- El bloque F16 (G4b) está anidado dentro del bloque de edición de reporte — requiere cuidado especial.
- Las funciones `_fmt_*` (8930–9104) son candidatas a mover a `temas/formato.py` en FASE 5.
- Todo lo que per AGENTS.md está marcado "no mover" permanece en services.py.
