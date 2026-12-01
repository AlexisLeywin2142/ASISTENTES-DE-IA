# Plan de división de services.py

Fecha: 2026-12-01  
Estado actual: 11 112 líneas, función gigante `_procesar_consulta_asistente_raw` con 5 741 líneas.  
Objetivo: services.py queda como director corto (~500 líneas); cada tema en su archivo.

## Regla de oro

Solo MOVER código, NO cambiar lo que hace.  
Las 272 pruebas de regresión deben dar exactamente las mismas respuestas después de cada fase (SIN --reset).

---

## FASE 1 – Preparación (infraestructura, sin mover código)

- [x] Respaldo de `asistente/` en `D:\respaldos\asistente_antes_division_20261201\`
- [x] `git tag antes-division`
- [x] `docs/mapa_services.md` con todos los bloques Python-first (línea inicio–fin, qué detecta, tema)
- [x] Regla en AGENTS.md: "PROHIBIDO agregar lógica nueva a services.py"
- [ ] `venin_web_backend/app_venin_web_new1/asistente/test_tamano_services.py` que falle si services.py supera 11 112 líneas
- [ ] Regresión sin --reset: 272 entradas, 0 diffs
- [ ] Commit: `DIVISION FASE 1`

---

## FASE 2 – Mover funciones de nivel módulo ya independientes

Bloques M2 y M3 ya son funciones (`_procesar_resumen_alertas`, `_respuesta_resumen_anual`, etc.).  
Solo mover la definición a su tema y actualizar el import en services.py.

Archivos destino:
- `temas/resumen.py` ← `_procesar_resumen_alertas`, `_respuesta_resumen_anual`, `_MESES_CORTOS`, `_RE_PDF_RESUMEN`
- `temas/clientes.py` ← `_respuesta_clientes_tengo`, `_respuesta_clientes_nuevos`
- `temas/periodos.py` ← `_RE_PERIODO_SIMPLE`, `_RE_CONTEO_VENTAS`, `_RE_PERIODO_SIMPLE_ULTIMOS`

Verificación: regresión sin --reset, 0 diffs. Commit: `DIVISION FASE 2`.

---

## FASE 3 – Extraer bloques inline F1–F8 (pre-Gemini básicos)

Convertir cada bloque inline en función auxiliar en su tema:

| Bloque | Función nueva | Archivo |
|--------|--------------|---------|
| F1 (temas vagos) | `_manejar_tema_vago` | `temas/intent.py` |
| F2 (top productos) | `_manejar_top_productos_directo` | `temas/productos.py` |
| F3 (vendedor stub) | `_manejar_vendedor_stub` | `temas/ventas.py` |
| F4 (crédito pendiente) | `_manejar_credito_pendiente` | `temas/notas_credito.py` |
| F5 (NCR emitidas) | `_manejar_nc_emitida` | `temas/notas_credito.py` |
| F6 (cobranzas) | `_manejar_cobranza` | `temas/cobranzas.py` |
| F7 (periodos simples) | `_manejar_periodo_simple` | `temas/periodos.py` |
| F8 (últimas N) | `_manejar_ultimas_n` | `temas/periodos.py` |

Verificación: regresión sin --reset, 0 diffs. Commit: `DIVISION FASE 3`.

---

## FASE 4 – Extraer bloques inline F9–F16 (gráficos, comparaciones, contexto)

| Bloque | Función nueva | Archivo |
|--------|--------------|---------|
| F9 (cambio gráfico reporte) | `_manejar_cambio_grafico_reporte` | `temas/grafico.py` |
| F10 (cambio gráfico comparación) | `_manejar_cambio_grafico_comparacion` | `temas/comparaciones.py` |
| F11 (solo facturas/boletas) | `_manejar_filtro_tipo_doc` | `temas/documentos.py` |
| F12 (categoría suelta) | `_manejar_categoria_suelta` | `temas/intent.py` |
| F13 (en tabla comparación) | `_manejar_tabla_comparacion` | `temas/comparaciones.py` |
| F14 (mostrar esos) | `_manejar_mostrar_esos` | `temas/intent.py` |
| F15 (comparar con X) | `_manejar_comparar_con` | `temas/comparaciones.py` |
| F16 (parsear sin Gemini) | ya existe `parsear_operaciones_python` | `temas/reportes.py` |

Verificación: regresión sin --reset, 0 diffs. Commit: `DIVISION FASE 4`.

---

## FASE 5 – Limpiar services.py

- Eliminar código muerto tras los movimientos
- Reducir imports a lo estrictamente necesario
- Verificar que services.py quede bajo 2 000 líneas
- Regresión final sin --reset, 0 diffs
- Commit: `DIVISION FASE 5 – services limpio`
