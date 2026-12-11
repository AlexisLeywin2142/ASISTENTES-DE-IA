# cerebros/ — Guía rápida del asistente

Esta carpeta contiene **todos los cerebros especializados** del asistente, más
el **director** y el **router** que los encadenan.

Cada cerebro es autónomo: detecta un tipo de pregunta, construye la respuesta y
la devuelve (o devuelve `None` para que siga la siguiente etapa).

---

## El recorrido de una consulta

| Archivo | Qué hace |
|---|---|
| `flujo_principal.py` | Punto de entrada. Prepara el contexto (usuario, sucursal, permisos), atiende las acciones directas del wizard/estándar y entrega el control al director. No tiene lógica de negocio. |
| `director.py` | Recorre las etapas **en el orden de siempre** llamando a `router.procesar_router(...)` y al final delega en `gemini_flujo` (ENTENDER + Gemini + dispatch). Aquí se ve el orden completo del flujo. |
| `router.py` | Mapa de etapas: cada `etapa` agrupa los cerebros de un tema y devuelve la primera respuesta distinta de `None`. No decide el orden; solo despacha. |
| `acciones.py` | Acciones directas `wizard_generar` y `estandar` (generar/vista previa sin pasar por NLU). |
| `gemini_flujo.py` | Construye el contexto enriquecido para ENTENDER, llama a Gemini, valida/ejecuta el SQL y despacha según el tipo entendido. |

### Orden de etapas (lo fija `director.py`)

1. `comparaciones_accion`, `lista_plantillas`, `respuestas_rapidas`.
2. Mes futuro, `comparaciones_precheck`.
3. Contexto: `conv`, `contexto_activo`, `sucursales`, `max_rows`.
4. `ventas_inicio`, `comparaciones_continuacion`.
5. Pedido nuevo → limpiar pendientes.
6. `documentos`, `resumen_alertas`, `capacidades_ayuda`,
   `comparaciones_otro_anio`, `seguimiento_periodo`, `marcas`,
   `seguimiento_d`, nombres de empresas/clientes/productos, `comparaciones_si`.
7. Comparación ya en vista previa → descarga directa.
8. Pendientes/afirmativas del último resultado (`seguimiento`, `comparaciones`).
9. `clientes`, `grafico_cambio`, `grafico_intencion`, `grafico_suelta`,
   `vagos_pendiente`, año completo, `ranking_clientes`, `consultas_python`,
   `vagos_tema`, `credito`, `nc`, `cobranza`, `periodo_simple`, `ultimas`.
10. `prechecks_cancelar`, `plantillas_descarga`, `reporte_conversado`.
11. Detección temprana de «crear reporte» (B1/B2, usar plantilla, vista previa).
12. `prechecks_python` (deshacer, ambiguos, atajos F9–F14).
13. `gemini_flujo` (ENTENDER + Gemini + dispatch).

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
| `reporte_conversado.py` | Máquina de estados B0→B5 del reporte creado por chat: tipo, columnas, periodo y gráfico, con preguntas en texto. |
| `plantillas.py` | Lista, guarda y usa plantillas de reporte, además de las descargas por texto («en pdf», «en excel») tras la vista previa. |
| `prechecks.py` | Atajos previos a Gemini: «cancela», deshacer, mensajes ambiguos y cambios de gráfico/tabla de las secciones F9–F14. |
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
2. Registra una etapa nueva en `router.py` (`elif etapa == "transportistas": ...`)
   y llama a `procesar_router("transportistas", ...)` desde `director.py`, en el
   punto del orden donde debe decidir.
3. **No** agregues la lógica ni la llamada en `flujo_principal.py` (solo prepara
   contexto y delega).
4. Registra los re-exports en `services.py` → diccionario `_REEXPORTS` solo si
   otro módulo los necesita.
5. No hace falta tocar `_espejo_globals()`: los cerebros nuevos importan sus
   dependencias explícitamente.

### Nueva etapa o nuevo orden
El orden vive en `director.py`. Agrega la llamada a `procesar_router(...)` en el
lugar exacto; el router solo implementa el despacho de esa etapa.

### Nueva constante o helper compartido
Va en `helpers.py` (si es pequeño) o en `comun/utilidades.py` (si lo usan varios
cerebros).

### Nueva forma de periodo ("el bimestre pasado")
Edita `periodos.py` → función `_detectar_periodo_simple`.

### Nuevo tipo de gráfico
Edita `grafico.py` → constante `_TIPOS_GRAFICO` y función `_preparar_series`.

---

## Regla de oro
> **`services.py` es solo el orquestador.** Toda lógica nueva va en un archivo
> de esta carpeta. Nunca en `services.py` ni en `flujo_principal.py`.
