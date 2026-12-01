# Mapa de bloques Python-first en services.py

Generado: 2026-12-01  
Función gigante: `_procesar_consulta_asistente_raw` (línea 3189–10973)  
Total de bloques Python-first: 19

---

## Bloques a nivel módulo (fuera de la función gigante)

| # | Línea inicio | Línea fin aprox. | Qué detecta / hace | Tema destino |
|---|---|---|---|---|
| M1 | 690 | 710 | Constantes RE: `_RE_PERIODO_SIMPLE`, `_RE_CONTEO_VENTAS`, `_RE_PERIODO_SIMPLE_ULTIMOS` | `temas/periodos.py` |
| M2 | 711 | 882 | Constante `_RE_PDF_RESUMEN` + función `_procesar_resumen_alertas` (resúmenes y alertas sin Gemini) | `temas/resumen.py` / `temas/alertas.py` |
| M3 | 883 | 3188 | Constante `_MESES_CORTOS` + funciones `_respuesta_resumen_anual`, `_respuesta_clientes_tengo`, `_respuesta_clientes_nuevos`, y auxiliares hasta la func gigante | `temas/resumen.py` / `temas/clientes.py` |

---

## Bloques dentro de `_procesar_consulta_asistente_raw`

| # | Línea inicio | Línea fin aprox. | Qué detecta / hace | Tema destino |
|---|---|---|---|---|
| F1 | 4920 | 5182 | Temas vagos ("ventas", "clientes", …): muestra menú sin datos, guarda pendiente `tema_vago` | `temas/intent.py` |
| F2 | 5183 | 5211 | Top productos más vendidos directo (sin periodo → este mes) | `temas/productos.py` |
| F3 | 5212 | 5239 | Ventas por vendedor (stub: responde que no está implementado) | `temas/ventas.py` |
| F4 | 5240 | 5258 | Crédito pendiente vago (`_es_credito_pendente`) | `temas/notas_credito.py` |
| F5 | 5259 | 5278 | Notas de crédito emitidas (`documen='NCR'`) | `temas/notas_credito.py` |
| F6 | 5279 | 5298 | Cobranzas (`_es_cobranza`) | `temas/cobranzas.py` |
| F7 | 5299 | 5445 | Periodos simples sin Gemini (hoy/semana/mes/mes pasado/meses concretos/últimos N días) | `temas/periodos.py` |
| F8 | 5446 | 6740 | "Últimas N ventas/compras/clientes": SQL determinista con `_RE_ULTIMAS_N` | `temas/periodos.py` |
| F9 | 6741 | 6885 | Cambio de tipo de gráfico sin nueva SQL (reporte activo) | `temas/grafico.py` |
| F10 | 6886 | 7025 | Cambio de gráfico en comparación libre activa (`es_comparacion`) | `temas/comparaciones.py` / `temas/grafico.py` |
| F11 | 7026 | 7097 | "Solo facturas" / "solo boletas": reemplaza filtro `documen` en SQL anterior | `temas/documentos.py` / `temas/formato.py` |
| F12 | 7098 | 7135 | Categoría suelta ("las ventas") con conversación activa: pide aclaración | `temas/intent.py` |
| F13 | 7136 | 7300 | "En tabla" después de comparación libre activa | `temas/comparaciones.py` |
| F14 | 7301 | 7416 | "Muéstrame esos" / "esos": re-ejecuta misma SQL sin Gemini | `temas/intent.py` |
| F15 | 7417 | 8111 | "Compáralo con X" / "vs X" usando contexto activo | `temas/comparaciones.py` |
| F16 | 8112 | ~8200 | Parsear operaciones de edición de reporte sin Gemini (`parsear_operaciones_python`) | `temas/reportes.py` |

---

## Notas para la división

- Los bloques M2 y M3 ya son funciones independientes; la división solo mueve su definición.
- Los bloques F1–F16 están incrustados inline dentro de la función gigante como bloques `if`; cada uno deberá convertirse en una función auxiliar en su tema y ser llamado desde el orquestador.
- Los bloques F9/F10 comparten lógica de `_CAMBIO_GRAFICO_RE` / `_TIPO_GRAFICO_MAP` → revisar imports al mover.
- El bloque F16 está anidado dentro de un bloque de edición de reporte (no al nivel raíz del `if`); requiere cuidado especial.
