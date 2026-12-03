# Estado de la división de services.py

**Último commit:** `1455399` — MOVER TODO: services.py corto  
**services.py:** 296 líneas (antes 8 390)  
**flujo_principal.py:** 4 517 líneas (`_procesar_consulta_asistente_raw` completa)  
**Regresión:** 299 preguntas, 163 diferencias, **0 nuevas** por el movimiento
(la misma regresión daba 188 en el tag `antes-mover-todo`).

Ver el detalle en `docs/diferencias_mover_todo.md`.

---

## Cómo quedó organizado

| Archivo | Contenido |
|---|---|
| `asistente/services.py` | Solo lo público: `get_user_context`, `procesar_consulta_asistente`, `generar_alertas_proactivas`, `_TIPOS_REPORTE`, `logger`, re-exports y espejo de globals. |
| `asistente/flujo_principal.py` | `_procesar_consulta_asistente_raw` completa, sin cambios de lógica. |
| `asistente/imports_compat.py` | El bloque de imports que antes estaba en la cabecera de `services.py`. |
| `asistente/comun/utilidades.py` | Auxiliares del orquestador y Gemini (`_llamar_responder`, `_enriquecer_filas`, `_fallback_tipo`, `_revalidar_y_ejecutar`, `_sanitizar_sql_stock`, `_call_gemini_con_reintento`). |
| `asistente/comun/estado.py` | Pendientes, memoria de resultados y `_registrar_tema_reciente`. |
| `asistente/temas/seguimiento.py` | Sección D: `_RE_D_*`, `_es_seguimiento_D`, `_respuesta_seguimiento_D`, `_responder_D`, y las continuaciones "los puedes comparar / pero por día". |
| `asistente/temas/edicion_documento.py` | Edición del PDF/Excel por chat: `_pdf_edit_*`, `_pdf_*`, `_procesar_edicion_pdf_chat`, menús y colores. |
| `asistente/temas/reportes.py` | Payloads PDF tipados (`_payload_listado`, `_payload_ranking`, `_payload_comparativo`, `_payload_resumen_anual`). |
| `asistente/temas/documentos.py` | Clasificación y generación de PDF tipados, además del flujo de documentos. |
| `asistente/temas/helpers.py` | Opciones numeradas, `_OPCIONALES_TABLA`, `_OPTIONAL_COLS`, `_INTRO_OPCIONES`, `_PREGUNTA_PERIODO`. |
| `asistente/temas/{clientes,marcas,resumen,grafico,intent,local,vagos,comparaciones,formato,ventas}.py` | Los bloques que faltaban de cada tema, anexados al final del módulo. |

---

## Compatibilidad

Los cuerpos movidos se cortaron y pegaron **sin reescribirse**. Para que sigan
resolviendo los mismos nombres globales que tenían en `services.py`:

1. `services.py` carga `imports_compat` y copia sus nombres a su propio espacio.
2. Al final de `services.py` se re-exportan con el mismo nombre todos los símbolos
   movidos (`services._nombre` sigue funcionando para `views.py` y compañía).
3. `_espejo_globals()` copia, con `setdefault`, los globals de `services.py` a
   cada módulo destino. No pisa lo que el módulo ya define.

Solo se corrigieron imports relativos (profundidad de paquete) y la firma
`_es_pedido_nombres(texto, contexto=None)` para que acepte el segundo argumento
que el orquestador ya le pasaba.

---

## Reglas que se mantienen

- No se tocó `sql_guard.py`, `gemini_client.py` ni `asistente_config.json`.
- Nada de lógica nueva en `services.py`: los cambios de tema van a `temas/*.py`.
- No se movieron `procesar_consulta_asistente`, `generar_alertas_proactivas`,
  `get_user_context` ni `serialize_cell_value` (los usa `views.py`).
- El filtro por sucursal y la regla de solo `SELECT` siguen intactos.
