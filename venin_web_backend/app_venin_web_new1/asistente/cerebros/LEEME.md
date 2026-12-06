# cerebros/ — Guía rápida del asistente

Esta carpeta contiene **todos los cerebros especializados** del asistente más el
**router principal** (`flujo_principal.py`).  
Cada archivo es autónomo: detecta un tipo de pregunta, construye la respuesta y
la devuelve al router.

---

## El router

| Archivo | Qué hace |
|---|---|
| `flujo_principal.py` | Recibe la pregunta del usuario y decide qué cerebro llamar. Es el único archivo que toca casi todos los demás. **No agregar lógica de negocio aquí.** |

---

## Los cerebros (por tema)

| Archivo | Qué hace |
|---|---|
| `periodos.py` | Convierte expresiones de tiempo ("esta semana", "julio", "últimos 3 meses") en fechas concretas. Casi todos los demás cerebros lo llaman. |
| `intent.py` | Detecta qué quiere hacer el usuario: ver tabla, gráfico, reporte, etc. Define constantes de intención (`_GRAFICO_PALABRAS`, `_REPORTE_KEYWORDS`). |
| `vagos.py` | Responde cuando la pregunta es muy vaga ("¿cómo vamos?") y construye submenús para guiar al usuario. |
| `resumen.py` | Calcula en Python el resumen de ventas del día, semana, mes o semana pasada usando datos reales. |
| `ventas.py` | Genera texto natural sobre ventas agrupadas por vendedor y cuenta comprobantes. |
| `comparaciones.py` | Compara dos periodos entre sí, construye las series del gráfico de comparación. |
| `productos.py` | Consultas de stock bajo, top productos y texto natural de inventario. |
| `clientes.py` | Detecta preguntas sobre clientes (nuevos, con compras) y arma el resumen detallado. |
| `cobranzas.py` | Detecta y responde consultas sobre cobranzas pendientes. |
| `notas_credito.py` | Responde consultas sobre ventas al crédito (clientes que compraron a crédito, saldos pendientes). |
| `notas_credito_nc.py` | Responde sobre notas de crédito reales (documentos tipo NC que anulan o reducen facturas). |
| `marcas.py` | Consultas por marca de producto. |
| `alertas.py` | Genera alertas del día: stock sin mínimo y facturas vencidas. |
| `seguimiento.py` | Resuelve continuaciones de la conversación ("esos", "por día", "compáralos"). |
| `grafico.py` | Detecta pedidos de gráfico, tipos de gráfico y prepara las series de datos. |
| `formato.py` | Formatea el texto de la respuesta: limpieza, negritas, resumen, desglose por tipo de documento. |
| `helpers.py` | Funciones auxiliares pequeñas: serializar celdas, construir rankings, detectar límites, alinear tablas. |
| `documentos.py` | Genera directamente PDF/Excel con periodo y filtro de sucursal (sin pasar por Gemini). Menú de tipos de documento. |
| `edicion_documento.py` | Permite al usuario editar el PDF/Excel por chat: cambiar columnas, título, colores. |
| `reportes.py` | Diseño del reporte conversacional: tipos (listado/registro/reporte), payloads PDF y archivos descargables. |
| `local.py` | Responde preguntas sobre las capacidades del asistente ("¿qué puedes hacer?") y ayuda. |
| `ultimas.py` | Responde "las últimas N facturas / ventas" con tabla. |
| `sugerencias.py` | Genera preguntas relacionadas al final de la respuesta. |

---

## Dónde agregar algo nuevo

### Nuevo tema (ej. "transportistas")
1. Crea `cerebros/transportistas.py` con:
   - Una función `detectar_transportistas(pregunta)` que devuelve `True/False`.
   - Una función `responder_transportistas(pregunta, context)` con toda la lógica.
2. En `flujo_principal.py` agrega solo la llamada: `if detectar_transportistas(pregunta): return responder_transportistas(...)`.
   La detección y la lógica viven en el cerebro, no en el router.
3. Registra los re-exports en `services.py` → diccionario `_REEXPORTS`.
4. Registra el módulo en `_espejo_globals()` dentro de `services.py`.

### Nueva constante o helper compartido
Va en `helpers.py` (si es pequeño) o en `comun/utilidades.py` (si lo usan varios cerebros).

### Nueva forma de periodo ("el bimestre pasado")
Edita `periodos.py` → función `_detectar_periodo_simple`.

### Nuevo tipo de gráfico
Edita `grafico.py` → constante `_TIPOS_GRAFICO` y función `_preparar_series`.

---

## Regla de oro
> **`services.py` es solo el orquestador.** Toda lógica nueva va en un archivo
> de esta carpeta. Nunca en `services.py`.
