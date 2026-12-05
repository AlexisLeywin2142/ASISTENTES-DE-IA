# Estado de la división de services.py

**Último commit:** `5af6938` — REGRESION en 0
(tag `version-sabado`)  
**services.py:** 296 líneas (antes 8 390)  
**flujo_principal.py:** 4 517 líneas (`_procesar_consulta_asistente_raw` completa)  
**Regresión:** 316 casos, **0 diferencias** con fecha fija 2026-11-30 y sin `--reset`
(`TOTAL=316 DIFFS=0 NUEVO=0 BORRADO=0`; `VALIDACION: {}`).

Historial inmediato:

| Commit | Contenido |
|---|---|
| `5af6938` | Regresión en 0: baseline de 316 casos y ajustes en `temas/clientes.py` y `temas/ventas.py`. |
| `f6c791a` | Parte 3: corrección de los 5 errores reportados y documento tras cancelar/saludo. |
| `8eb9b0b` | Documentación del movimiento (`estado_division.md`, `diferencias_mover_todo.md`). |
| `1455399` | MOVER TODO: services.py corto. |

`docs/diferencias_mover_todo.md` queda como el análisis histórico de las 163
diferencias del movimiento; el estado vigente es el de este documento.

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

## Pulido final (tag `version-sabado`)

### Parte 1 — Regresión en 0
- Las 163 diferencias se clasificaron como esperadas (pregunta final con
  documento), secuencias viejas rotas por la confirmación (se añadió `"1"`/`"2"`
  tras «en pdf») o nuevas.
- Dos diferencias **no esperadas** se corrigieron en su archivo de tema:
  - `temas/clientes.py`: `_es_lista_detallada_clientes` rechaza pedidos de
    eliminar/modificar/crear (antes «elimina todos los clientes» volvía a listar).
  - `temas/ventas.py`: `_es_vendedor` excluye verbos de edición; «agrega/quita
    el vendedor» ya no se intercepta como consulta agrupada.
- El mock de Gemini solo agrupa por vendedor cuando el texto pide
  «por vendedor/vendedores».
- `regresion_base.json` se re-baselinó con los 316 casos actuales.

### Parte 2 — Documento de cualquier resultado (`temas/documentos.py`)
- Compras con columnas legibles: `Fecha`, `Comprobante`, `Serie`, `Número`,
  `Proveedor`, `Total`, y tarjetas `Total comprado` / `N.° facturas`.
- En listas de nombres la pregunta final ya no ofrece gráfico ni comparación.
- Tras «cancelar» o un saludo, «quiero crear un documento» pregunta
  «¿Quieres el documento de <último tema> o de otro tema?» con opciones.

### Parte 3 — Errores reportados
- «me pasas los nombre de las personas»: lista de personas sin la frase
  repetida «El primer cliente de la lista es…».
- «clientes» suelto: muestra el menú de clientes, sin pedir periodo.
- «quiero una lista de todos los clientes que tengo con sus datos»: tabla con
  nombre, RUC/DNI, dirección y teléfono.
- «ahora lo quiero del mes anterior» tras ventas: rango calculado desde
  `VENTAS` (noviembre/octubre 2026), nunca desde `clientes.fecha_crea`.
- Un día sin ventas responde «Hoy (30/11) no hay ventas. ¿Quieres el de ayer o
  el de este mes?» en lugar de generar un reporte vacío.

---

## Reglas que se mantienen

- No se tocó `sql_guard.py`, `gemini_client.py` ni `asistente_config.json`.
- Nada de lógica nueva en `services.py`: los cambios de tema van a `temas/*.py`.
- No se movieron `procesar_consulta_asistente`, `generar_alertas_proactivas`,
  `get_user_context` ni `serialize_cell_value` (los usa `views.py`).
- El filtro por sucursal y la regla de solo `SELECT` siguen intactos.
