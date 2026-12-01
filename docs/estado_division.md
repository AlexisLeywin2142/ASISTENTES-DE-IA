# Estado de la división de services.py

**Último commit:** a7e3eda — DIVISION FASE 3k: F14 → temas/intent.py  
**Líneas actuales de services.py:** 8 433  
**Regresión:** 272 preguntas OK, 0 diferencias (fecha fija 2026-11-30)

---

## Bloques ya movidos a temas/

| Fase | Bloque | Destino | Función |
|------|--------|---------|---------|
| 3b | Marcas/branching inicial | (servicios internos) | — |
| 3c | F8 — últimas N ventas/compras/clientes | `temas/ultimas.py` | `_responder_ultimas_n` |
| 3d | F15 — "compáralo con X" / "vs X" | `temas/comparaciones.py` | `_responder_comparar_con` |
| 3e | F7 — periodos simples sin Gemini | `temas/periodos.py` | `_responder_periodo_simple` |
| 3f | F2 — top productos | `temas/productos.py` | `_responder_top_productos` |
| 3f | F3 — ventas por vendedor | `temas/ventas.py` | `_responder_ventas_vendedor` |
| 3f | F4 — crédito pendiente | `temas/notas_credito.py` | `_responder_credito_pendiente` |
| 3f | F5 — notas de crédito emitidas | `temas/notas_credito.py` | `_responder_notas_credito_nc` |
| 3f | F6 — cobranzas | `temas/cobranzas.py` | `_responder_cobranza` |
| 3g | F9+F10 — cambio de gráfico | `temas/grafico.py` | `_responder_cambio_grafico` |
| 3h | F11 — "solo facturas" / "solo boletas" | `temas/documentos.py` | `_responder_solo_tipo_doc` |
| 3i | F12 — categoría suelta con conv activa | `temas/intent.py` | `_responder_categoria_suelta` |
| 3j | F13 — "en tabla" tras comparación libre | `temas/comparaciones.py` | `_responder_tabla_comparacion` |
| 3k | F14 — "muéstrame esos" / "esos" | `temas/intent.py` | `_responder_mostrar_esos` |

---

## Bloques que quedan en services.py (inline, pendientes de mover)

| Bloque | Línea aprox. | Descripción |
|--------|-------------|-------------|
| Temas vagos | ~3 450 | Gran bloque Python-first: "ventas", "clientes", "compras", etc. (~260 líneas) |
| Acción: wizard reporte | ~1 753 | Acción directa del wizard (generar reporte sin NLU) |
| Acción: diseño estándar | ~1 805 | Usar diseño estándar sin plantilla |
| Acción: comparar_libre | ~1 844 | Dos períodos arbitrarios |
| Acción: comparar período anterior | ~2 188 | Período anterior automático |

> Los bloques de Acción (1 753–2 188) están ligados al orquestador y probablemente deban quedarse en services.py según AGENTS.md.  
> El bloque de **temas vagos** (~3 450) es el mayor pendiente extraíble.

---

## Criterio de parada

Cuando services.py llegue a ≈ 7 500 líneas o queden solo los auxiliares del orquestador listados en AGENTS.md, la división estará completa.
