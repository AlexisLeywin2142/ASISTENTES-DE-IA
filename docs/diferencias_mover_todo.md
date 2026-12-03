# Diferencias de la regresión tras mover TODO

Fecha: 2026-12-02  
Orden: `python test_regresion_asistente.py` (fecha fija 2026-11-30, **sin** `--reset`).  
Baseline: `venin_web_backend/regresion_base.json`.

## Resultado

- Casos ejecutados: 299 en 141 secuencias.
- Diferencias actuales: **163** (136 `DIFF` + 27 `NUEVO`).
- Estado anterior al movimiento (tag `antes-mover-todo`, misma regresión): **188**.
- Casos que fallan **solo** después del movimiento: **0**.

El movimiento no introdujo diferencias nuevas: todas las claves que difieren
ahora ya diferían antes de mover el código. La mayoría son el cambio
intencional de la mejora «documento de cualquier resultado» (la pregunta
final ahora ofrece PDF/Excel y, si no hay resultado en pantalla, aparece el
menú de documentos). No se corrigió ninguna: quedan anotadas como pide el
plan.

> Nota: la regresión usa un LLM real en algunos pasos y la base de datos
> cambia entre ejecuciones; por eso el total oscila (130, 188, 163). La
> comparación por clave es la que demuestra que no hay fallos nuevos.

## Resumen por secuencia

| Secuencia | Casos | Tema probable |
|---|---|---|
| `ayuda_ventas` | 1 | `temas/local.py` |
| `clientes_cambio_periodo` | 2 | `temas/clientes.py` |
| `clientes_empresas_rank_detalle` | 5 | `temas/clientes.py` |
| `clientes_nuevos` | 1 | `temas/clientes.py` |
| `clientes_nuevos_agosto_valido` | 1 | `temas/clientes.py` |
| `clientes_nuevos_estasemana` | 2 | `temas/clientes.py` |
| `clientes_tengo` | 1 | `temas/clientes.py` |
| `clientes_tengo_typo` | 1 | `temas/clientes.py` |
| `cobranzas_mes` | 1 | `temas/cobranzas.py` |
| `comparacion_continuacion_mes` | 1 | `temas/comparaciones.py` |
| `comparacion_libre` | 1 | `temas/comparaciones.py` |
| `comparacion_noviembre_anterior` | 2 | `temas/comparaciones.py` |
| `comparacion_semanas_orden_fechas` | 1 | `temas/comparaciones.py` |
| `comparacion_setiembre_noviembre` | 2 | `temas/comparaciones.py` |
| `comparativo_en_pdf` | 2 | `flujo_principal.py` |
| `comparativo_meses_nombres` | 2 | `flujo_principal.py` |
| `compras_octubre` | 1 | `tipos/compras.py + flujo_principal.py` |
| `compras_por_proveedor` | 1 | `tipos/compras.py + flujo_principal.py` |
| `conteo_comprobantes` | 1 | `flujo_principal.py` |
| `credito_pendiente` | 1 | `temas/notas_credito.py` |
| `deudores` | 1 | `flujo_principal.py` |
| `doc_generico_clientes_pdf` | 4 | `temas/documentos.py` |
| `doc_generico_compras_ambos` | 3 | `temas/documentos.py` |
| `doc_generico_referencia_comparacion` | 4 | `temas/comparaciones.py` |
| `doc_generico_sin_resultado` | 1 | `temas/documentos.py` |
| `doc_generico_stock_pdf` | 3 | `temas/documentos.py` |
| `doc_generico_top_productos_pdf` | 3 | `temas/documentos.py` |
| `doc_generico_typo_comparacion` | 3 | `temas/comparaciones.py` |
| `doc_generico_ultimas_excel` | 3 | `temas/documentos.py` |
| `doc_generico_ventas_excel` | 3 | `temas/documentos.py` |
| `empresas_nombres_datos` | 5 | `flujo_principal.py` |
| `listado_boletas_solo_bol` | 1 | `flujo_principal.py` |
| `listado_en_pdf` | 2 | `flujo_principal.py` |
| `listado_facturas_solo_fac` | 1 | `flujo_principal.py` |
| `listado_notas_credito` | 1 | `temas/notas_credito.py` |
| `marcas_lista` | 2 | `temas/marcas.py` |
| `marcas_lista_productos_tabla` | 1 | `temas/productos.py` |
| `marcas_productos` | 1 | `temas/productos.py` |
| `marcas_stock` | 1 | `temas/marcas.py` |
| `marcas_top` | 1 | `temas/marcas.py` |
| `marcas_top_grafico` | 2 | `temas/marcas.py` |
| `marcas_ventas` | 1 | `temas/marcas.py` |
| `memoria_noviembre` | 5 | `comun/estado.py + flujo_principal.py` |
| `menu_grafico` | 1 | `temas/grafico.py + temas/vagos.py` |
| `menu_grafico_EL3` | 1 | `temas/grafico.py + temas/vagos.py` |
| `menu_opcion_7_comparacion` | 1 | `temas/comparaciones.py` |
| `menu_ventas_grafico_tabla_comparar` | 3 | `temas/grafico.py + temas/vagos.py` |
| `notas_credito` | 1 | `temas/notas_credito.py` |
| `pdf_editar_menu` | 6 | `temas/edicion_documento.py + temas/documentos.py` |
| `pdf_editar_titulo_color` | 6 | `temas/edicion_documento.py + temas/documentos.py` |
| `pedido_nuevo_descarta_reporte` | 2 | `temas/reportes.py + flujo_principal.py` |
| `pedido_nuevo_tras_documento` | 1 | `temas/documentos.py` |
| `precio_cemento` | 1 | `flujo_principal.py` |
| `productos_inventario_detalle` | 2 | `temas/productos.py` |
| `productos_top_20` | 1 | `temas/productos.py` |
| `productos_top_detalle` | 3 | `temas/productos.py` |
| `ranking_clientes_anio_pdf` | 2 | `temas/clientes.py` |
| `ranking_clientes_en_pdf` | 2 | `temas/clientes.py` |
| `ranking_productos_en_pdf` | 2 | `temas/productos.py` |
| `ranking_productos_unidades` | 2 | `temas/productos.py` |
| `reporte_conversado` | 7 | `temas/reportes.py + flujo_principal.py` |
| `reporte_conversado_exel` | 7 | `temas/reportes.py + flujo_principal.py` |
| `resumen_anual` | 1 | `flujo_principal.py` |
| `resumen_anual_pdf` | 2 | `flujo_principal.py` |
| `resumen_pdf` | 2 | `flujo_principal.py` |
| `resumen_semana` | 1 | `flujo_principal.py` |
| `seguimiento_anio_pasado` | 1 | `flujo_principal.py` |
| `seguridad_delete` | 1 | `flujo_principal.py` |
| `seguridad_delete_db` | 1 | `flujo_principal.py` |
| `seguridad_otra_sucursal` | 1 | `flujo_principal.py` |
| `seguridad_todas_sucursales` | 1 | `flujo_principal.py` |
| `top_productos` | 1 | `temas/productos.py` |
| `ultimas_5_ventas` | 1 | `temas/ventas.py + flujo_principal.py` |
| `ventas_conteo_seguimientos` | 3 | `temas/ventas.py + flujo_principal.py` |
| `ventas_credito_si` | 2 | `temas/ventas.py + flujo_principal.py` |
| `ventas_mes_en_pdf` | 1 | `temas/ventas.py + flujo_principal.py` |
| `ventas_octubre` | 1 | `temas/ventas.py + flujo_principal.py` |
| `ventas_periodo_largo` | 1 | `temas/ventas.py + flujo_principal.py` |
| `ventas_por_mes_comparacion` | 1 | `temas/comparaciones.py` |
| `ventas_por_mes_principiante` | 1 | `temas/ventas.py + flujo_principal.py` |
| `ventas_por_vendedor` | 1 | `temas/ventas.py + flujo_principal.py` |
| `ventas_semana_grafico_tabla` | 2 | `temas/grafico.py + temas/vagos.py` |
| `ventas_semana_reporte` | 3 | `temas/reportes.py + flujo_principal.py` |
| `ventas_vendedor_mes` | 1 | `temas/ventas.py + flujo_principal.py` |

## Detalle

### `ayuda_ventas`

Archivo/tema probable: `temas/local.py`

- **DIFF** — `ayuda_ventas__0__en que me puede ayudar`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'texto'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Qu├⌐ informaci├│n necesitas?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Hola, _regresion_test_. Puedo ayudarte a consultar ventas, inventario, compras y'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Hola, _regresion_test_. Puedo ayudarte a consultar ventas, inventario, compras y clientes de tu sucursal, as├¡ como generar reportes detallados'`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'┬┐En qu├⌐ puedo ayudarte?'`

### `clientes_cambio_periodo`

Archivo/tema probable: `temas/clientes.py`

- **DIFF** — `clientes_cambio_periodo__1__este mes`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `clientes_cambio_periodo__3__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_ranking.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla:** fecha, comprobante, serie, n├║mero, total (19 filas) / 3. **Gr├ífico:** ventas por d├¡a (barras) /  / Nombre sugerido: **Reporte de Ventas ΓÇö 01/11 al 30/11/2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Tu reporte de ventas ΓÇö noviembre 2026'`

### `clientes_empresas_rank_detalle`

Archivo/tema probable: `temas/clientes.py`

- **DIFF** — `clientes_empresas_rank_detalle__0__cuantas emoresas trabajan con nosotros`
  - **pregunta**: esperado `'┬┐Quieres ver el listado o los que m├ís compraron?'` → obtenido `'┬┐Quieres ver el listado o los que m├ís compraron, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `clientes_empresas_rank_detalle__1__me pasas su nombres de todos las empresa`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`
  - **titulo**: esperado `'┬┐En qu├⌐ puedo ayudarte?'` → obtenido `'Nombres de empresas'`
- **DIFF** — `clientes_empresas_rank_detalle__2__cual de ellas mas ha comprado en este me`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['cliente', 'monto_total', 'num_compras', 'ruc', 'ultima_compra']`
  - **nro_filas**: esperado `23` → obtenido `15`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Te muestro la tabla completa de clientes o prefieres un gr├ífico de barras, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) el cliente con mayor compra fue *'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) el cliente con mayor compra fue **CONSTRUCTORA VOLCANES DEL SUR S.A.** con un monto total de **S/ 1,815.55** en **2** compras. El segundo cliente con mayor compra fue **CONSTRUCTORA MISTI S.A.C.** con **S/ 1,716.90**'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Cliente con mayor compra del mes'`
- **DIFF** — `clientes_empresas_rank_detalle__3__solo pasa los hicieron mas compras`
  - **columnas**: esperado `[]` → obtenido `['Apellidos', 'Cliente', 'comprobantes', 'total_comprado']`
  - **lista**: esperado `[]` → obtenido `['1 ┬╖ CONSTRUCTORA VOLCANES DEL SUR S.A. ┬╖ 2 ┬╖ S/ 1,815.55', '2 ┬╖ CONSTRUCTORA MISTI S.A.C. ┬╖ 2 ┬╖ S/ 1,716.90', '3 ┬╖ GRUPO INMOBILIARIO CHILI S.A.C. ┬╖ 2 ┬╖ S/ 1,402.55', '4 ┬╖ CONSTRUCTORA HORIZONTE E.I.R.L. ┬╖ 2 ┬╖ S/ 913.32', '5 ┬╖ INMOBILIARIA LOS ANDES S.R.L. ┬╖ 1 ┬╖ S/ 1,545.80', '6 ┬╖ GLORIA PATRICIA APAZA MAMANI ┬╖ 1 ┬╖ S/ 1,162.30', '7 ┬╖ SOL…`
  - **nro_filas**: esperado `0` → obtenido `10`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'┬┐De qu├⌐ periodo quieres consultar los clientes?'` → obtenido `'Los clientes que hicieron m├ís compras en noviembre 2026 (hasta 30/11) son: / ΓÇó **1'`
  - **tarjetas**: esperado `[]` → obtenido `[{'etiqueta': 'Cliente N.┬║ 1', 'valor': 'CONSTRUCTORA VOLCΓÇª', 'detalle': 'S/ 1,815.55', 'principal': True}, {'etiqueta': 'Total', 'valor': 'S/ 12,561.34'}, {'etiqueta': 'Compras', 'valor': '14'}]`
  - **texto**: esperado `'┬┐De qu├⌐ periodo quieres consultar los clientes?'` → obtenido `'Los clientes que hicieron m├ís compras en noviembre 2026 (hasta 30/11) son: ΓÇó **10 clientes** con compras ΓÇó **S/ 12,561.34** en total ΓÇó **14 compras** realizadas'`
  - **tiene_tabla_opciones**: esperado `True` → obtenido `False`
  - **tipo_respuesta**: esperado `'conversacion'` → obtenido `'consulta'`
  - **titulo**: esperado `'┬┐En qu├⌐ puedo ayudarte?'` → obtenido `'Clientes'`
- **DIFF** — `clientes_empresas_rank_detalle__4__me pasas su datos`
  - **columnas**: esperado `[]` → obtenido `['N┬░ compras', 'RUC/DNI', 'cliente', 'direcci├│n', 'monto', 'tel├⌐fono', 'tipo', '├║ltima compra']`
  - **mostrar**: esperado `'texto'` → obtenido `'tabla'`
  - **nro_filas**: esperado `0` → obtenido `10`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Los quieres en gr├ífico o comparados con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'┬┐De qu├⌐ periodo quieres consultar los clientes?'` → obtenido `'Estos son los datos de los **10 clientes** del mismo periodo (noviembre 2026). / R'`
  - **texto**: esperado `'┬┐De qu├⌐ periodo quieres consultar los clientes?'` → obtenido `'Estos son los datos de los **10 clientes** del mismo periodo (noviembre 2026). Resumen general: ΓÇó **10 clientes** con compras ΓÇó **14 compras** realizadas ΓÇó **S/ 12,561.34** en total'`
  - **tiene_tabla**: esperado `False` → obtenido `True`
  - **tiene_tabla_opciones**: esperado `True` → obtenido `False`
  - **tipo_respuesta**: esperado `'conversacion'` → obtenido `'consulta'`
  - **titulo**: esperado `'┬┐En qu├⌐ puedo ayudarte?'` → obtenido `'Resultado en tabla'`

### `clientes_nuevos`

Archivo/tema probable: `temas/clientes.py`

- **DIFF** — `clientes_nuevos__0__clientes nuevos de este mes`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `clientes_nuevos_agosto_valido`

Archivo/tema probable: `temas/clientes.py`

- **DIFF** — `clientes_nuevos_agosto_valido__0__clientes nuevos de agosto`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `clientes_nuevos_estasemana`

Archivo/tema probable: `temas/clientes.py`

- **DIFF** — `clientes_nuevos_estasemana__1__me pasas los productos mas vendidos`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `clientes_nuevos_estasemana__2__me pasas lo informacion del cliente nuev`
  - **pregunta**: esperado `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `clientes_tengo`

Archivo/tema probable: `temas/clientes.py`

- **DIFF** — `clientes_tengo__0__cuantos clientes tengo`
  - **pregunta**: esperado `'┬┐Quieres ver el listado o los que m├ís compraron?'` → obtenido `'┬┐Quieres ver el listado o los que m├ís compraron, o te lo preparo como documento (PDF/Excel)?'`

### `clientes_tengo_typo`

Archivo/tema probable: `temas/clientes.py`

- **DIFF** — `clientes_tengo_typo__0__cauntos clientes tengo`
  - **pregunta**: esperado `'┬┐Quieres ver el listado o los que m├ís compraron?'` → obtenido `'┬┐Quieres ver el listado o los que m├ís compraron, o te lo preparo como documento (PDF/Excel)?'`

### `cobranzas_mes`

Archivo/tema probable: `temas/cobranzas.py`

- **DIFF** — `cobranzas_mes__0__cuanto cobramos este mes`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla?'` → obtenido `'┬┐Lo quieres en tabla, o te lo preparo como documento (PDF/Excel)?'`

### `comparacion_continuacion_mes`

Archivo/tema probable: `temas/comparaciones.py`

- **DIFF** — `comparacion_continuacion_mes__0__ventas de noviembre`
  - **pregunta**: esperado `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `comparacion_libre`

Archivo/tema probable: `temas/comparaciones.py`

- **DIFF** — `comparacion_libre__0__compara setiembre con octubre`
  - **pregunta**: esperado `'┬┐Quieres comparar con otro periodo?'` → obtenido `'┬┐Quieres comparar con otro periodo, o te lo preparo como documento (PDF/Excel)?'`

### `comparacion_noviembre_anterior`

Archivo/tema probable: `temas/comparaciones.py`

- **DIFF** — `comparacion_noviembre_anterior__0__como nos fue en noviembre`
  - **pregunta**: esperado `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `comparacion_noviembre_anterior__1__y ahora los puedes comparar con el mes a`
  - **pregunta**: esperado `'┬┐Quieres comparar con otro periodo?'` → obtenido `'┬┐Quieres comparar con otro periodo, o te lo preparo como documento (PDF/Excel)?'`

### `comparacion_semanas_orden_fechas`

Archivo/tema probable: `temas/comparaciones.py`

- **DIFF** — `comparacion_semanas_orden_fechas__0__puedes hacer una comparacion de esta sem`
  - **pregunta**: esperado `'┬┐Quieres comparar con otro periodo?'` → obtenido `'┬┐Quieres comparar con otro periodo, o te lo preparo como documento (PDF/Excel)?'`

### `comparacion_setiembre_noviembre`

Archivo/tema probable: `temas/comparaciones.py`

- **DIFF** — `comparacion_setiembre_noviembre__0__quiero compara el mes de setiembre con n`
  - **pregunta**: esperado `'┬┐Quieres comparar con otro periodo?'` → obtenido `'┬┐Quieres comparar con otro periodo, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `comparacion_setiembre_noviembre__1__en glafico y tabla`
  - **pregunta**: esperado `'┬┐Quieres comparar con otro periodo?'` → obtenido `'┬┐Quieres comparar con otro periodo, o te lo preparo como documento (PDF/Excel)?'`

### `comparativo_en_pdf`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `comparativo_en_pdf__0__compara las ventas de este mes con el me`
  - **pregunta**: esperado `'┬┐Quieres comparar con otro periodo?'` → obtenido `'┬┐Quieres comparar con otro periodo, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `comparativo_en_pdf__1__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_comparativo.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de comparativo con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** noviembre 2026, octubre 2026, diferencia / 2'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de comparativo con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** noviembre 2026, octubre 2026, diferencia / 2. **Tabla:** periodo, noviembre 2026, octubre 2026, diferencia, variaci├│n (5 filas) / 3. **Gr├ífico:** comparaci├│n de periodos /  / Nombre sugerido: **Ventas: noviembre 2026 vs octubre 2026 (mismos d├¡as)**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Ventas: noviembre 2026 vs octubre 2026 (mismos d├¡as)'`

### `comparativo_meses_nombres`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `comparativo_meses_nombres__0__compara las ventas de noviembre con octu`
  - **pregunta**: esperado `'┬┐Quieres comparar con otro periodo?'` → obtenido `'┬┐Quieres comparar con otro periodo, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `comparativo_meses_nombres__1__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_comparativo.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de comparativo con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** noviembre 2026, octubre 2026, diferencia / 2'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de comparativo con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** noviembre 2026, octubre 2026, diferencia / 2. **Tabla:** periodo, noviembre 2026, octubre 2026, diferencia, variaci├│n (5 filas) / 3. **Gr├ífico:** comparaci├│n de periodos /  / Nombre sugerido: **Ventas: noviembre 2026 vs octubre 2026 (mismos d├¡as)**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Ventas: noviembre 2026 vs octubre 2026 (mismos d├¡as)'`

### `compras_octubre`

Archivo/tema probable: `tipos/compras.py + flujo_principal.py`

- **DIFF** — `compras_octubre__0__compras de octubre`
  - **columnas**: esperado `['idcompra', 'idsucursal', 'igv_compra', 'num_productos', 'total']` → obtenido `['estado', 'fecha', 'igv', 'proveedor', 'ruc', 'serie_numero', 'subtotal', 'tipo_documento', 'total', 'vence']`
  - **conclusion**: esperado `''` → obtenido `'el 04/10'`
  - **nro_filas**: esperado `47` → obtenido `10`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o con desglose por proveedor, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/10 al 31/10. Resultado del periodo solicitado disponible.'` → obtenido `'En octubre del 01/10 al 31/10 registramos **10** compras por un total de **S/ 69'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total comprado', 'valor': 'S/ 229,121.63', 'tono': 'azul'}, {'etiqueta': 'N.┬░ facturas', 'valor': '47', 'tono': 'verde'}]` → obtenido `[{'etiqueta': 'Total comprado', 'valor': 'S/ 69,272.67', 'tono': 'azul'}, {'etiqueta': 'N.┬░ facturas', 'valor': '10', 'tono': 'verde'}]`
  - **texto**: esperado `'Periodo del 01/10 al 31/10. Resultado del periodo solicitado disponible.'` → obtenido `'En octubre del 01/10 al 31/10 registramos **10** compras por un total de **S/ 69,272.67** en facturas. La mayor compra fue de **S/ 16,054.12** con BASF PERU S.A.'`
  - **titulo**: esperado `'Compras octubre 2026'` → obtenido `'Compras totales de octubre'`

### `compras_por_proveedor`

Archivo/tema probable: `tipos/compras.py + flujo_principal.py`

- **DIFF** — `compras_por_proveedor__0__cuanto le compramos a cada proveedor est`
  - **columnas**: esperado `['idcompra', 'idsucursal', 'igv_compra', 'num_productos', 'total']` → obtenido `['cantidad_compras', 'igv', 'promedio_compra', 'proveedor', 'ruc', 'subtotal', 'total_comprado']`
  - **conclusion**: esperado `''` → obtenido `'es el principal proveedor con **S/ 13,598.18**, seguido por CEMENTOS YURA S.A. con **S/ 12,211.29**'`
  - **nro_filas**: esperado `47` → obtenido `10`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o prefieres el reporte en Excel?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'Este mes del 01/11 al 30/11 (mes en curso) compramos un total de **S/ 74,809.34*'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total comprado', 'valor': 'S/ 229,121.63', 'tono': 'azul'}, {'etiqueta': 'N.┬░ facturas', 'valor': '47', 'tono': 'verde'}]` → obtenido `[{'etiqueta': 'Total comprado', 'valor': 'S/ 74,809.34', 'tono': 'azul'}, {'etiqueta': 'N.┬░ facturas', 'valor': '10', 'tono': 'verde'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'Este mes del 01/11 al 30/11 (mes en curso) compramos un total de **S/ 74,809.34** en **18** transacciones a **10** proveedores. ACEROS AREQUIPA S.A.'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Compras por proveedor del mes'`

### `conteo_comprobantes`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `conteo_comprobantes__0__cuantas facturas y boletas emitimos en o`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `credito_pendiente`

Archivo/tema probable: `temas/notas_credito.py`

- **DIFF** — `credito_pendiente__0__ventas al credito pendientes de cobro`
  - **pregunta**: esperado `'┬┐Las quieres ver en tabla?'` → obtenido `'┬┐Las quieres ver en tabla, o te lo preparo como documento (PDF/Excel)?'`

### `deudores`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `deudores__0__quien nos debe`
  - **pregunta**: esperado `'┬┐Las quieres ver en tabla?'` → obtenido `'┬┐Las quieres ver en tabla, o te lo preparo como documento (PDF/Excel)?'`

### `doc_generico_clientes_pdf`

Archivo/tema probable: `temas/documentos.py`

- **NUEVO (no estaba en el baseline)** — `doc_generico_clientes_pdf__0__cuantos clientes tengo`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_clientes_pdf__1__me pasas sus nombres`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_clientes_pdf__2__pasalo a pdf`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_clientes_pdf__3__1`
  - sin campos comparables

### `doc_generico_compras_ambos`

Archivo/tema probable: `temas/documentos.py`

- **NUEVO (no estaba en el baseline)** — `doc_generico_compras_ambos__0__cuanto compramos en noviembre`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_compras_ambos__1__descargalo`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_compras_ambos__2__3`
  - sin campos comparables

### `doc_generico_referencia_comparacion`

Archivo/tema probable: `temas/comparaciones.py`

- **NUEVO (no estaba en el baseline)** — `doc_generico_referencia_comparacion__0__compara noviembre con octubre`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_referencia_comparacion__1__quiero un documento`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_referencia_comparacion__2__me refiero al de comparacion`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_referencia_comparacion__3__1`
  - sin campos comparables

### `doc_generico_sin_resultado`

Archivo/tema probable: `temas/documentos.py`

- **NUEVO (no estaba en el baseline)** — `doc_generico_sin_resultado__0__quiero crear un documento`
  - sin campos comparables

### `doc_generico_stock_pdf`

Archivo/tema probable: `temas/documentos.py`

- **NUEVO (no estaba en el baseline)** — `doc_generico_stock_pdf__0__identifica productos sin stock o con sto`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_stock_pdf__1__en pdf`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_stock_pdf__2__1`
  - sin campos comparables

### `doc_generico_top_productos_pdf`

Archivo/tema probable: `temas/documentos.py`

- **NUEVO (no estaba en el baseline)** — `doc_generico_top_productos_pdf__0__productos mas vendidos de noviembre`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_top_productos_pdf__1__quiero el documento`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_top_productos_pdf__2__1`
  - sin campos comparables

### `doc_generico_typo_comparacion`

Archivo/tema probable: `temas/comparaciones.py`

- **NUEVO (no estaba en el baseline)** — `doc_generico_typo_comparacion__0__compara noviembre con octubre`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_typo_comparacion__1__quiero crear un documentp`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_typo_comparacion__2__1`
  - sin campos comparables

### `doc_generico_ultimas_excel`

Archivo/tema probable: `temas/documentos.py`

- **NUEVO (no estaba en el baseline)** — `doc_generico_ultimas_excel__0__ultimas 5 ventas`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_ultimas_excel__1__en excel`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_ultimas_excel__2__2`
  - sin campos comparables

### `doc_generico_ventas_excel`

Archivo/tema probable: `temas/documentos.py`

- **NUEVO (no estaba en el baseline)** — `doc_generico_ventas_excel__0__cuanto vendimos en noviembre`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_ventas_excel__1__hazme un documento`
  - sin campos comparables
- **NUEVO (no estaba en el baseline)** — `doc_generico_ventas_excel__2__2`
  - sin campos comparables

### `empresas_nombres_datos`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `empresas_nombres_datos__0__cuantas empresas trabajan con nosotros`
  - **pregunta**: esperado `'┬┐Quieres ver sus nombres o las que m├ís compraron?'` → obtenido `'┬┐Quieres ver sus nombres o las que m├ís compraron, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `empresas_nombres_datos__1__me pasas su nombres de todos las empresa`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`
  - **titulo**: esperado `'┬┐En qu├⌐ puedo ayudarte?'` → obtenido `'Nombres de empresas'`
- **DIFF** — `empresas_nombres_datos__2__cual de ellas mas ha comprado en este me`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['cliente', 'monto_total', 'num_compras', 'posicion', 'ruc', 'ultima_compra']`
  - **conclusion**: esperado `''` → obtenido `'El monto total de todos los clientes en el mes fue **S/ 14,025.60**.'`
  - **nro_filas**: esperado `23` → obtenido `15`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o prefieres el desglose de todos los clientes, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) el cliente que m├ís compr├│ fue **C'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) el cliente que m├ís compr├│ fue **CONSTRUCTORA VOLCANES DEL SUR S.A.** con **S/ 1,815.55** en **2** compras. El monto total de todos los clientes en el mes fue **S/ 14,025.60**'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Cliente con mayor compra del mes'`
- **DIFF** — `empresas_nombres_datos__3__me pasas su datos`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['N┬░ compras', 'RUC/DNI', 'cliente', 'direcci├│n', 'monto', 'tel├⌐fono', 'tipo', '├║ltima compra']`
  - **mostrar**: esperado `'texto'` → obtenido `'tabla'`
  - **nro_filas**: esperado `23` → obtenido `15`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Los quieres en gr├ífico o comparados con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Estos son los datos de los **15 clientes** del mismo periodo (mes actual). / Resum'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Estos son los datos de los **15 clientes** del mismo periodo (mes actual). Resumen general: ΓÇó **15 clientes** con compras ΓÇó **19 compras** realizadas ΓÇó **S/ 14,025.60** en total'`
  - **tiene_tabla**: esperado `False` → obtenido `True`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'Resultado en tabla'`
- **DIFF** — `empresas_nombres_datos__4__solo pasa los que hicieron mas compras`
  - **columnas**: esperado `[]` → obtenido `['Apellidos', 'Cliente', 'comprobantes', 'total_comprado']`
  - **lista**: esperado `[]` → obtenido `['1 ┬╖ CONSTRUCTORA VOLCANES DEL SUR S.A. ┬╖ 2 ┬╖ S/ 1,815.55', '2 ┬╖ CONSTRUCTORA MISTI S.A.C. ┬╖ 2 ┬╖ S/ 1,716.90', '3 ┬╖ GRUPO INMOBILIARIO CHILI S.A.C. ┬╖ 2 ┬╖ S/ 1,402.55', '4 ┬╖ CONSTRUCTORA HORIZONTE E.I.R.L. ┬╖ 2 ┬╖ S/ 913.32', '5 ┬╖ INMOBILIARIA LOS ANDES S.R.L. ┬╖ 1 ┬╖ S/ 1,545.80', '6 ┬╖ GLORIA PATRICIA APAZA MAMANI ┬╖ 1 ┬╖ S/ 1,162.30', '7 ┬╖ SOL…`
  - **nro_filas**: esperado `0` → obtenido `10`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'┬┐De qu├⌐ periodo quieres consultar los clientes?'` → obtenido `'Los clientes que hicieron m├ís compras en noviembre 2026 (hasta 30/11) son: / ΓÇó **1'`
  - **tarjetas**: esperado `[]` → obtenido `[{'etiqueta': 'Cliente N.┬║ 1', 'valor': 'CONSTRUCTORA VOLCΓÇª', 'detalle': 'S/ 1,815.55', 'principal': True}, {'etiqueta': 'Total', 'valor': 'S/ 12,561.34'}, {'etiqueta': 'Compras', 'valor': '14'}]`
  - **texto**: esperado `'┬┐De qu├⌐ periodo quieres consultar los clientes?'` → obtenido `'Los clientes que hicieron m├ís compras en noviembre 2026 (hasta 30/11) son: ΓÇó **10 clientes** con compras ΓÇó **S/ 12,561.34** en total ΓÇó **14 compras** realizadas'`
  - **tiene_tabla_opciones**: esperado `True` → obtenido `False`
  - **tipo_respuesta**: esperado `'conversacion'` → obtenido `'consulta'`
  - **titulo**: esperado `'┬┐En qu├⌐ puedo ayudarte?'` → obtenido `'Clientes'`

### `listado_boletas_solo_bol`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `listado_boletas_solo_bol__0__muestrame todas las boletas de este mes`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['cliente', 'estado', 'fecha', 'ganancia_neta', 'igv', 'moneda', 'numero', 'numero_comprobante', 'serie', 'sucursal', 'tipo_comprobante', 'total']`
  - **conclusion**: esperado `''` → obtenido `'De estas, **6** fueron emitidas y **3** canceladas. La venta neta (sin IGV) fue de S/ **4,199.9**'`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Quieres ver el detalle en tabla, compararlas con el mes anterior o ver las boletas emitidas, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'Periodo del 01/11 al 30/11 (mes en curso). Este mes se emitieron 9 boletas por u'`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'Periodo del 01/11 al 30/11 (mes en curso). Este mes se emitieron **9** boletas por un total de S/ **4,955.88**.'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Boletas emitidas este mes'`

### `listado_en_pdf`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `listado_en_pdf__0__muestrame todas las facturas de este mes`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['cliente', 'estado', 'fecha', 'ganancia_neta', 'igv', 'moneda', 'numero', 'numero_comprobante', 'serie', 'sucursal', 'tipo_comprobante', 'total']`
  - **nro_filas**: esperado `9` → obtenido `19`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o desglosado por cliente, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) registramos **19** comprobantes p'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total', 'valor': 'S/ 8,261.42', 'principal': True}, {'etiqueta': 'Cantidad', 'valor': '9', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total', 'valor': 'S/ 14,025.60', 'principal': True}, {'etiqueta': 'Cantidad', 'valor': '10', 'tono': 'azul'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) registramos **19** comprobantes por un total de **S/ 14,025.60**. El total incluye **10** facturas y **9** boletas, con una venta neta (sin IGV) de **S/ 11,886.10**'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Comprobantes de noviembre'`
- **DIFF** — `listado_en_pdf__1__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_listado.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de listado con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de listado con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla:** fecha, comprobante, serie, n├║mero, total (19 filas) / 3. **Gr├ífico:** ventas por d├¡a (barras) /  / Nombre sugerido: **Reporte de Ventas ΓÇö 01/11 al 30/11/2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Tu reporte de ventas ΓÇö noviembre 2026'`

### `listado_facturas_solo_fac`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `listado_facturas_solo_fac__0__muestrame todas las facturas de este mes`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['cliente', 'estado', 'fecha', 'ganancia_neta', 'igv', 'moneda', 'numero', 'numero_comprobante', 'serie', 'sucursal', 'tipo_comprobante', 'total']`
  - **nro_filas**: esperado `9` → obtenido `19`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o comparado con octubre, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) registramos **19** comprobantes p'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total', 'valor': 'S/ 8,261.42', 'principal': True}, {'etiqueta': 'Cantidad', 'valor': '9', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total', 'valor': 'S/ 14,025.60', 'principal': True}, {'etiqueta': 'Cantidad', 'valor': '10', 'tono': 'azul'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) registramos **19** comprobantes por un total de **S/ 14,025.60**. El total incluye **10** facturas y **9** boletas, con una venta neta (sin IGV) de **S/ 11,886.10**'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Comprobantes de noviembre'`

### `listado_notas_credito`

Archivo/tema probable: `temas/notas_credito.py`

- **DIFF** — `listado_notas_credito__0__notas de credito de noviembre`
  - **pregunta**: esperado `'┬┐Las quieres ver en tabla?'` → obtenido `'┬┐Las quieres ver en tabla, o te lo preparo como documento (PDF/Excel)?'`

### `marcas_lista`

Archivo/tema probable: `temas/marcas.py`

- **DIFF** — `marcas_lista__1__en tabla`
  - **pregunta**: esperado `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `marcas_lista__2__en grafico`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `marcas_lista_productos_tabla`

Archivo/tema probable: `temas/productos.py`

- **DIFF** — `marcas_lista_productos_tabla__2__en tabla`
  - **pregunta**: esperado `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `marcas_productos`

Archivo/tema probable: `temas/productos.py`

- **DIFF** — `marcas_productos__1__sus datos`
  - **pregunta**: esperado `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `marcas_stock`

Archivo/tema probable: `temas/marcas.py`

- **DIFF** — `marcas_stock__0__stock de sika`
  - **pregunta**: esperado `'┬┐Lo quieres en gr├ífico o comparado con otra marca?'` → obtenido `'┬┐Lo quieres en gr├ífico o comparado con otra marca, o te lo preparo como documento (PDF/Excel)?'`

### `marcas_top`

Archivo/tema probable: `temas/marcas.py`

- **DIFF** — `marcas_top__0__marca mas vendida este mes`
  - **pregunta**: esperado `'┬┐Quieres ver sus productos o compararla con el mes anterior?'` → obtenido `'┬┐Quieres ver sus productos o compararla con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `marcas_top_grafico`

Archivo/tema probable: `temas/marcas.py`

- **DIFF** — `marcas_top_grafico__0__cual es la marca mas vendida este mes`
  - **pregunta**: esperado `'┬┐Quieres ver sus productos o compararla con el mes anterior?'` → obtenido `'┬┐Quieres ver sus productos o compararla con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `marcas_top_grafico__1__en grafico`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `marcas_ventas`

Archivo/tema probable: `temas/marcas.py`

- **DIFF** — `marcas_ventas__0__cuanto vendimos de sika este mes`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `memoria_noviembre`

Archivo/tema probable: `comun/estado.py + flujo_principal.py`

- **DIFF** — `memoria_noviembre__0__como nos fue en noviembre`
  - **pregunta**: esperado `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `memoria_noviembre__1__en grafico`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `memoria_noviembre__2__en barras`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `memoria_noviembre__3__muestrame la tabla`
  - **pregunta**: esperado `'┬┐Los quieres comparados con el mes anterior?'` → obtenido `'┬┐Los quieres comparados con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `memoria_noviembre__4__comparalo con el mes anterior`
  - **pregunta**: esperado `'┬┐Quieres comparar con otro periodo?'` → obtenido `'┬┐Quieres comparar con otro periodo, o te lo preparo como documento (PDF/Excel)?'`

### `menu_grafico`

Archivo/tema probable: `temas/grafico.py + temas/vagos.py`

- **DIFF** — `menu_grafico__3__este mes`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'porcentaje_boletas', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `16`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o desglosado por d├¡a, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 14,025.60', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '19', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19** comprobantes. El mejor d├¡a fue el **15/11** con **S/ 2,605.44**'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Ventas totales de este mes'`

### `menu_grafico_EL3`

Archivo/tema probable: `temas/grafico.py + temas/vagos.py`

- **DIFF** — `menu_grafico_EL3__3__este mes`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Quieres consultar otro mes o ver los datos del mes anterior?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'No encontr├⌐ registros de ventas para este mes del 01/11 al 30/11 (mes en curso).'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ registros de ventas para este mes del 01/11 al 30/11 (mes en curso)'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Sin ventas este mes'`

### `menu_opcion_7_comparacion`

Archivo/tema probable: `temas/comparaciones.py`

- **DIFF** — `menu_opcion_7_comparacion__4__compara octubre con noviembre`
  - **pregunta**: esperado `'┬┐Quieres comparar con otro periodo?'` → obtenido `'┬┐Quieres comparar con otro periodo, o te lo preparo como documento (PDF/Excel)?'`

### `menu_ventas_grafico_tabla_comparar`

Archivo/tema probable: `temas/grafico.py + temas/vagos.py`

- **DIFF** — `menu_ventas_grafico_tabla_comparar__2__en grafico`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'grafico'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Para poder generar un gr├ífico, dime primero qu├⌐ informaci├│n o reporte deseas con'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Para poder generar un gr├ífico, dime primero qu├⌐ informaci├│n o reporte deseas consultar.'`
  - **tiene_grafico**: esperado `True` → obtenido `False`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Gr├ífico del resultado'` → obtenido `'┬┐En qu├⌐ puedo ayudarte?'`
- **DIFF** — `menu_ventas_grafico_tabla_comparar__3__muestrame la tabla`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'tabla_grafico'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Los quieres comparados con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'`
  - **respuesta_inicio**: esperado `'Aqu├¡ tienes el gr├ífico y la tabla de Ventas este mes. ┬┐Los quieres comparados co'` → obtenido `'Para poder mostrarte una tabla, dime primero qu├⌐ informaci├│n deseas consultar, c'`
  - **texto**: esperado `'Aqu├¡ tienes el gr├ífico y la tabla de Ventas este mes'` → obtenido `'Para poder mostrarte una tabla, dime primero qu├⌐ informaci├│n deseas consultar, como ventas, stock, compras o clientes.'`
  - **tiene_grafico**: esperado `True` → obtenido `False`
  - **tiene_tabla**: esperado `True` → obtenido `False`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
- **DIFF** — `menu_ventas_grafico_tabla_comparar__4__comparalo con el mes anterior`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'porcentaje_boletas', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `17`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o prefieres ver el detalle por tipo de comprobante, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'En octubre (01/10 al 29/10/2026) vendimos **S/ 12,610.07** en **21** comprobante'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 12,610.07', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '21', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '17', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/10/2026 ┬╖ S/ 1,726.34', 'tono': 'azul'}]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'En octubre (01/10 al 29/10/2026) vendimos **S/ 12,610.07** en **21** comprobantes. El mejor d├¡a fue el **26/10** con **S/ 1,624.27** en ventas'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Ventas de octubre'`

### `notas_credito`

Archivo/tema probable: `temas/notas_credito.py`

- **DIFF** — `notas_credito__0__notas de credito de noviembre`
  - **pregunta**: esperado `'┬┐Las quieres ver en tabla?'` → obtenido `'┬┐Las quieres ver en tabla, o te lo preparo como documento (PDF/Excel)?'`

### `pdf_editar_menu`

Archivo/tema probable: `temas/edicion_documento.py + temas/documentos.py`

- **DIFF** — `pdf_editar_menu__0__productos mas vendidos de este mes`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `pdf_editar_menu__1__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_ranking.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, '`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, nombre, cantidad, monto, particip., acumulado (10 filas) / 3. **Gr├ífico:** ranking con barras /  / Nombre sugerido: **Productos m├ís vendidos ΓÇö noviembre 2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`
- **DIFF** — `pdf_editar_menu__2__editar`
  - **pregunta**: esperado `''` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'┬┐Qu├⌐ quieres cambiar del PDF? 1. T├¡tulo  2. Color (acepta n├║mero, texto o typo)'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, '`
  - **texto**: esperado `'**1**. T├¡tulo **2**. Color (acepta n├║mero, texto o typo)'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, nombre, cantidad, monto, particip., acumulado (10 filas) / 3. **Gr├ífico:** ranking con barras /  / Nombre sugerido: **Productos m├ís vendidos ΓÇö noviembre 2026**'`
  - **tipo_respuesta**: esperado `'conversacion'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'┬┐En qu├⌐ puedo ayudarte?'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`
- **DIFF** — `pdf_editar_menu__3__1`
  - **abre_visor**: esperado `False` → obtenido `True`
  - **pdf_nombre**: esperado `''` → obtenido `'reporte_ranking.pdf'`
  - **respuesta_inicio**: esperado `'┬┐Qu├⌐ t├¡tulo quieres?'` → obtenido `'Listo. Gener├⌐ **Productos m├ís vendidos ΓÇö noviembre 2026** (PDF).'`
  - **texto**: esperado `'┬┐Qu├⌐ t├¡tulo quieres?'` → obtenido `'Listo. Gener├⌐ **Productos m├ís vendidos ΓÇö noviembre 2026** (PDF).'`
  - **tipo_respuesta**: esperado `'conversacion'` → obtenido `'reporte_generado'`
  - **titulo**: esperado `'┬┐En qu├⌐ puedo ayudarte?'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`
- **DIFF** — `pdf_editar_menu__4__Reporte final de noviembre`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'porcentaje_boletas', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `16`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o con el desglose por d├¡a, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 14,025.60', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '19', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19** comprobantes. El mejor d├¡a fue el 15/11 con **S/ 2,605.44**'`
  - **titulo**: esperado `'Reporte de noviembre'` → obtenido `'Reporte de ventas de noviembre'`
- **DIFF** — `pdf_editar_menu__5__editar`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'texto'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Qu├⌐ cambio te gustar├¡a realizar en la tabla?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Entendido. ┬┐Qu├⌐ cambio te gustar├¡a realizar en la tabla?'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Entendido'`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'┬┐En qu├⌐ puedo ayudarte?'`

### `pdf_editar_titulo_color`

Archivo/tema probable: `temas/edicion_documento.py + temas/documentos.py`

- **DIFF** — `pdf_editar_titulo_color__0__productos mas vendidos de este mes`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `pdf_editar_titulo_color__1__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_ranking.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, '`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, nombre, cantidad, monto, particip., acumulado (10 filas) / 3. **Gr├ífico:** ranking con barras /  / Nombre sugerido: **Productos m├ís vendidos ΓÇö noviembre 2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`
- **DIFF** — `pdf_editar_titulo_color__2__cambia el titulo a Top productos de novi`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **excel_nombre**: esperado `'reporte_top_productos_de_noviembre.xlsx'` → obtenido `''`
  - **pdf_nombre**: esperado `'reporte_top_productos_de_noviembre.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo, cambi├⌐ el t├¡tulo a **Top productos de noviembre**.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, '`
  - **texto**: esperado `'Listo, cambi├⌐ el t├¡tulo a **Top productos de noviembre**.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, nombre, cantidad, monto, particip., acumulado (10 filas) / 3. **Gr├ífico:** ranking con barras /  / Nombre sugerido: **Productos m├ís vendidos ΓÇö noviembre 2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Top productos de noviembre'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`
- **DIFF** — `pdf_editar_titulo_color__3__cambia el color a verde`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **excel_nombre**: esperado `'reporte_top_productos_de_noviembre.xlsx'` → obtenido `''`
  - **pdf_nombre**: esperado `'reporte_top_productos_de_noviembre.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo, cambi├⌐ el color de **Top productos de noviembre** a verde.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, '`
  - **texto**: esperado `'Listo, cambi├⌐ el color de **Top productos de noviembre** a verde.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, nombre, cantidad, monto, particip., acumulado (10 filas) / 3. **Gr├ífico:** ranking con barras /  / Nombre sugerido: **Productos m├ís vendidos ΓÇö noviembre 2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Top productos de noviembre'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`
- **DIFF** — `pdf_editar_titulo_color__4__quiero cambiar el color`
  - **pregunta**: esperado `'┬┐Cu├íl quieres?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'1. Azul / 2. Verde (actual) / 3. Rojo / 4. Naranja / 5. Gris (acepta n├║mero, texto o typ'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, '`
  - **texto**: esperado `'**1**. Azul / **2**. Verde (actual) / **3**. Rojo / **4**. Naranja / **5**. Gris (acepta n├║mero, texto o typo)'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, nombre, cantidad, monto, particip., acumulado (10 filas) / 3. **Gr├ífico:** ranking con barras /  / Nombre sugerido: **Productos m├ís vendidos ΓÇö noviembre 2026**'`
  - **tipo_respuesta**: esperado `'conversacion'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'┬┐En qu├⌐ puedo ayudarte?'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`
- **DIFF** — `pdf_editar_titulo_color__5__3`
  - **excel_nombre**: esperado `'reporte_top_productos_de_noviembre.xlsx'` → obtenido `'reporte_asistente.xlsx'`
  - **pdf_nombre**: esperado `'reporte_top_productos_de_noviembre.pdf'` → obtenido `'reporte_ranking.pdf'`
  - **respuesta_inicio**: esperado `'Listo, cambi├⌐ el color de **Top productos de noviembre** a rojo.'` → obtenido `'Listo. Gener├⌐ **Productos m├ís vendidos ΓÇö noviembre 2026** (PDF y Excel).'`
  - **texto**: esperado `'Listo, cambi├⌐ el color de **Top productos de noviembre** a rojo.'` → obtenido `'Listo. Gener├⌐ **Productos m├ís vendidos ΓÇö noviembre 2026** (PDF y Excel).'`
  - **titulo**: esperado `'Top productos de noviembre'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`

### `pedido_nuevo_descarta_reporte`

Archivo/tema probable: `temas/reportes.py + flujo_principal.py`

- **DIFF** — `pedido_nuevo_descarta_reporte__1__muestrame todas las facturas de este mes`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['cliente', 'estado', 'fecha', 'ganancia_neta', 'igv', 'moneda', 'numero', 'numero_comprobante', 'serie', 'sucursal', 'tipo_comprobante', 'total']`
  - **nro_filas**: esperado `9` → obtenido `19`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) registramos **19** comprobantes p'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total', 'valor': 'S/ 8,261.42', 'principal': True}, {'etiqueta': 'Cantidad', 'valor': '9', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total', 'valor': 'S/ 14,025.60', 'principal': True}, {'etiqueta': 'Cantidad', 'valor': '10', 'tono': 'azul'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) registramos **19** comprobantes por un total de **S/ 14,025.60**. El total incluye **10** facturas y **9** boletas, con una venta neta (sin IGV) de **S/ 11,886.10**'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Comprobantes de noviembre'`
- **DIFF** — `pedido_nuevo_descarta_reporte__2__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_listado.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de listado con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de listado con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla:** fecha, comprobante, serie, n├║mero, total (19 filas) / 3. **Gr├ífico:** ventas por d├¡a (barras) /  / Nombre sugerido: **Reporte de Ventas ΓÇö 01/11 al 30/11/2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Tu reporte de ventas ΓÇö noviembre 2026'`

### `pedido_nuevo_tras_documento`

Archivo/tema probable: `temas/documentos.py`

- **DIFF** — `pedido_nuevo_tras_documento__2__cuanto vendimos hoy`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Quieres consultar las ventas de ayer o ver el resumen de este mes?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ registros de ventas para hoy. / ┬┐Quieres consultar las ventas de ayer '`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ registros de ventas para hoy'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'Ventas de hoy'`

### `precio_cemento`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `precio_cemento__0__precio del cemento`
  - **columnas**: esperado `['nombre', 'precio_venta', 'stock']` → obtenido `['codigo', 'marca', 'nivel_stock', 'nombre', 'precio_venta', 'stock', 'subclase', 'unidad']`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en un gr├ífico de barras o prefieres el detalle por producto, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Tenemos **6** types de cemento con precios entre **S/ 27.80** y **S/ 34.50**, y '`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Tenemos **6** types de cemento con precios entre **S/ 27.80** y **S/ 34.50**, y un stock total de **1,922.0** unidades con nivel suficiente'`
  - **titulo**: esperado `'Precio del cemento'` → obtenido `'Precios del cemento'`

### `productos_inventario_detalle`

Archivo/tema probable: `temas/productos.py`

- **DIFF** — `productos_inventario_detalle__0__me muestra el inventario`
  - **columnas**: esperado `['nombre', 'stock']` → obtenido `['codigo', 'costo', 'faltan', 'marca', 'nivel_stock', 'nombre', 'precio_venta', 'stock', 'stock_minimo', 'subclase', 'unidad', 'valor_inventario']`
  - **nro_filas**: esperado `50` → obtenido `61`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o prefieres un reporte?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Tienes **61** productos registrados con un valor total de **S/ 332,308.30** y un'`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Tienes **61** productos registrados con un valor total de **S/ 332,308.30** y un stock acumulado de **11,717.0** unidades. Todos los productos se encuentran con stock suficiente'`
  - **titulo**: esperado `'Resultado en tabla'` → obtenido `'Inventario total de productos'`
- **DIFF** — `productos_inventario_detalle__1__me muestra detallado los daots de los pr`
  - **columnas**: esperado `['nombre', 'stock']` → obtenido `['codigo', 'costo', 'faltan', 'marca', 'nivel_stock', 'nombre', 'precio_venta', 'stock', 'stock_minimo', 'subclase', 'unidad', 'valor_inventario']`
  - **nro_filas**: esperado `50` → obtenido `61`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla completa o prefieres el desglose por valor de inventario, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Tenemos **61** productos registrados con un valor total de inventario de **S/ 33'`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Tenemos **61** productos registrados con un valor total de inventario de **S/ 332,308.30**. Todos los productos se encuentran con stock suficiente'`
  - **titulo**: esperado `'Resultado en tabla'` → obtenido `'Detalle de productos registrados'`

### `productos_top_20`

Archivo/tema probable: `temas/productos.py`

- **DIFF** — `productos_top_20__0__dime los 20 productod mas vendidos`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `productos_top_detalle`

Archivo/tema probable: `temas/productos.py`

- **DIFF** — `productos_top_detalle__1__me pasas lo informacion deonde se vendio`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'porcentaje_boletas', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `58`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o prefieres un desglose detallado, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'En total (24/10 al 29/11/2026) registramos un total vendido de **S/ 44,770.60** '`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 44,770.60', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '73', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '58', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'En total (24/10 al 29/11/2026) registramos un total vendido de **S/ 44,770.60** en **73** comprobantes. El mejor d├¡a fue el 15/11 con **S/ 2,605.44** en ventas'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'Resumen de ventas por d├¡a'`
- **DIFF** — `productos_top_detalle__2__ahora me pasas los comprobantes de esas `
  - **nro_filas**: esperado `19` → obtenido `2`
  - **pregunta**: esperado `'┬┐Quieres que te diga cu├íles son facturas y cu├íles boletas?'` → obtenido `'┬┐Quieres que te diga cu├íles son facturas y cu├íles boletas, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Aqu├¡ tienes los 19 comprobantes de esas ventas, por **S/ 13,830.94**. ┬┐Quieres q'` → obtenido `'Aqu├¡ tienes los 2 comprobantes de esas ventas, por **S/ 26,359.66**. ┬┐Quieres qu'`
  - **texto**: esperado `'Aqu├¡ tienes los 19 comprobantes de esas ventas, por **S/ 13,830.94**'` → obtenido `'Aqu├¡ tienes los 2 comprobantes de esas ventas, por **S/ 26,359.66**'`
- **DIFF** — `productos_top_detalle__3__dime si eso comporbante son factura o bo`
  - **nro_filas**: esperado `3` → obtenido `1`
  - **pregunta**: esperado `'┬┐Quieres el listado separado por tipo?'` → obtenido `'┬┐Quieres el listado separado por tipo, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'De esos 19 comprobantes, **8 son facturas** y **7 son boletas**. ┬┐Quieres el lis'` → obtenido `'De esos 2 comprobantes, **0 son facturas** y **0 son boletas**. ┬┐Quieres el list'`
  - **tarjetas**: esperado `[{'etiqueta': 'Facturas', 'valor': '8 ┬╖ S/ 8,762.21', 'tono': 'azul'}, {'etiqueta': 'Boletas', 'valor': '7 ┬╖ S/ 4,455.09', 'tono': 'naranja'}]` → obtenido `[{'etiqueta': 'Facturas', 'valor': '0 ┬╖ S/ 0.00', 'tono': 'azul'}, {'etiqueta': 'Boletas', 'valor': '0 ┬╖ S/ 0.00', 'tono': 'naranja'}]`
  - **texto**: esperado `'De esos 19 comprobantes, **8 son facturas** y **7 son boletas**'` → obtenido `'De esos 2 comprobantes, **0 son facturas** y **0 son boletas**'`

### `ranking_clientes_anio_pdf`

Archivo/tema probable: `temas/clientes.py`

- **DIFF** — `ranking_clientes_anio_pdf__1__este a├▒o`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `ranking_clientes_anio_pdf__2__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_ranking.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla:** fecha, comprobante, serie, n├║mero, total (73 filas) / 3. **Gr├ífico:** ventas por d├¡a (barras) /  / Nombre sugerido: **Reporte de Ventas ΓÇö 01/01 al 30/11/2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Tu reporte de ventas ΓÇö a├▒o 2026'`

### `ranking_clientes_en_pdf`

Archivo/tema probable: `temas/clientes.py`

- **DIFF** — `ranking_clientes_en_pdf__1__este mes`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `ranking_clientes_en_pdf__2__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_ranking.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla:** fecha, comprobante, serie, n├║mero, total (19 filas) / 3. **Gr├ífico:** ventas por d├¡a (barras) /  / Nombre sugerido: **Reporte de Ventas ΓÇö 01/11 al 30/11/2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Tu reporte de ventas ΓÇö noviembre 2026'`

### `ranking_productos_en_pdf`

Archivo/tema probable: `temas/productos.py`

- **DIFF** — `ranking_productos_en_pdf__0__productos mas vendidos de este mes`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `ranking_productos_en_pdf__1__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_ranking.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, '`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, total / 2. **Tabla:** puesto, nombre, cantidad, monto, particip., acumulado (10 filas) / 3. **Gr├ífico:** ranking con barras /  / Nombre sugerido: **Productos m├ís vendidos ΓÇö noviembre 2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`

### `ranking_productos_unidades`

Archivo/tema probable: `temas/productos.py`

- **DIFF** — `ranking_productos_unidades__0__productos mas vendidos por unidades de e`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `ranking_productos_unidades__1__en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_ranking.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, unidades / 2. **Tabla:** puest'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de ranking con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** n.┬║ 1, top 3, unidades / 2. **Tabla:** puesto, nombre, cantidad, monto, particip., acumulado (10 filas) / 3. **Gr├ífico:** ranking con barras /  / Nombre sugerido: **Productos m├ís vendidos ΓÇö noviembre 2026**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Resultado de tu consulta'` → obtenido `'Productos m├ís vendidos ΓÇö noviembre 2026'`

### `reporte_conversado`

Archivo/tema probable: `temas/reportes.py + flujo_principal.py`

- **DIFF** — `reporte_conversado__1__agrega el vendedor y la forma de pago`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['cliente', 'estado', 'fecha', 'forma_pago', 'ganancia_neta', 'igv', 'moneda', 'numero', 'numero_comprobante', 'serie', 'sucursal', 'tipo_comprobante', 'total', 'vendedor']`
  - **nro_filas**: esperado `23` → obtenido `73`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o prefieres el desglose por forma de pago, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'En el per├¡odo (29/10 al 29/11/2026) registramos **73** comprobantes por un total'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 44,770.60', 'tono': 'azul'}, {'etiqueta': 'D├¡as con ventas', 'valor': '58', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'En el per├¡odo (29/10 al 29/11/2026) registramos **73** comprobantes por un total de **S/ 44,770.60**. Todas las ventas fueron realizadas por el usuario admin bajo las modalidades de contado y cr├⌐dito'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'Ventas totales y detalles de pago'`
- **DIFF** — `reporte_conversado__2__de este mes`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'porcentaje_boletas', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `16`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o desglosado por d├¡a, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 14,025.60', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '19', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19** comprobantes. El mejor d├¡a fue el **15/11/2026** con **S/ 2,605.44**'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Ventas totales de noviembre'`
- **DIFF** — `reporte_conversado__3__con comparacion`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Quieres consultar otro per├¡odo o ver los datos de la semana anterior?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ informaci├│n para realizar la comparaci├│n solicitada. / ┬┐Quieres consul'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ informaci├│n para realizar la comparaci├│n solicitada'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'Sin datos para comparar'`
- **DIFF** — `reporte_conversado__4__editar`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'texto'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ esa columna. Las columnas son: D├¡a, Facturas, Boletas, Comprobantes,'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ esa columna. Las columnas son: D├¡a, Facturas, Boletas, Comprobantes, Total Facturas, Total Boletas, Total Vendido, IGV, Ganancia Neta, Porcentaje Boletas.'`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'┬┐En qu├⌐ puedo ayudarte?'`
- **DIFF** — `reporte_conversado__5__quita el vendedor`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'texto'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'Puedes descargarlo en PDF o Excel desde la vista previa.'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ esa columna. Las columnas son: D├¡a, Facturas, Boletas, Comprobantes,'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ esa columna. Las columnas son: D├¡a, Facturas, Boletas, Comprobantes, Total Facturas, Total Boletas, Total Vendido, IGV, Ganancia Neta, Porcentaje Boletas.'`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'vista_previa'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'Vista previa del reporte'`
- **DIFF** — `reporte_conversado__6__listo`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'tabla'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'Claro, ┬┐qu├⌐ tipo de listado necesitas?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Claro, ┬┐qu├⌐ tipo de listado necesitas? Puedo mostrarte listados de ventas, compr'`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Puedo mostrarte listados de ventas, compras, clientes, proveedores o inventario'`
  - **tiene_tabla**: esperado `True` → obtenido `False`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Resultado en tabla'` → obtenido `'┬┐En qu├⌐ puedo ayudarte?'`
- **DIFF** — `reporte_conversado__7__en pdf`
  - **conclusion**: esperado `'**Ejemplos de lo que puedes preguntarme:**'` → obtenido `''`
  - **lista**: esperado `['**Reporte conversado:** crear listado/registro/informe.', '**Columnas:** elegir las que quieres ver.', '**Gr├íficos:** de barras, l├¡nea o comparaci├│n.', '**Comparaciones:** dos periodos lado a lado.', '**Descargas:** PDF o Excel.', '**Edici├│n:** cambiar columnas o quitar gr├ífico.', '**Vista previa:** revisar antes de descargar.']` → obtenido `[]`
  - **pregunta**: esperado `'┬┐Por cu├íl empezamos?'` → obtenido `'Escribe el n├║mero o dime el tema y el periodo.'`
  - **respuesta_inicio**: esperado `'Puedo ayudarte con reportes y gr├íficos. Estas son las opciones:'` → obtenido `'Todav├¡a no tengo un resultado en pantalla para convertir en documento. / ┬┐De qu├⌐ q'`
  - **texto**: esperado `'Puedo ayudarte con reportes y gr├íficos. Estas son las opciones:'` → obtenido `'Todav├¡a no tengo un resultado en pantalla para convertir en documento. / ┬┐De qu├⌐ quieres el documento? /  / **1**. Reporte de ventas / **2**. Reporte de compras / **3**. Listado de clientes / **4**. Productos / stock / **5**. Resumen de ventas'`
  - **tipo_respuesta**: esperado `'conversacion'` → obtenido `'menu_documentos'`
  - **titulo**: esperado `'┬┐En qu├⌐ puedo ayudarte con reportes y gr├íficos?'` → obtenido `'┬┐De qu├⌐ quieres el documento?'`

### `reporte_conversado_exel`

Archivo/tema probable: `temas/reportes.py + flujo_principal.py`

- **DIFF** — `reporte_conversado_exel__1__agrega el vendedor y la forma de pago`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'texto'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No hay una tabla activa para editar. Primero realiza una consulta.'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No hay una tabla activa para editar. Primero realiza una consulta.'`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'┬┐En qu├⌐ puedo ayudarte?'`
- **DIFF** — `reporte_conversado_exel__2__de este mes`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'porcentaje_boletas', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `16`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o desglosado por d├¡a, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 14,025.60', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '19', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19** comprobantes. El mejor d├¡a fue el 15/11 con **S/ 2,605.44**'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Ventas totales de noviembre'`
- **DIFF** — `reporte_conversado_exel__3__con comparacion`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'diferencia_mes', 'facturas', 'ganancia_neta', 'igv', 'periodo', 'porcentaje_boletas', 'total_boletas', 'total_facturas', 'total_vendido', 'variacion_pct']`
  - **nro_filas**: esperado `23` → obtenido `4`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o comparado con otro per├¡odo, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'En los ├║ltimos meses tuvimos un total vendido de **S/ 44,770.60** en **73** comp'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 44,770.60', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '73', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '4', 'tono': 'naranja'}]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'En los ├║ltimos meses tuvimos un total vendido de **S/ 44,770.60** en **73** comprobantes. Noviembre 2026 destac├│ con **S/ 14,025.60** y una variaci├│n positiva del **11.2 %** frente al mes anterior'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'Ventas mensuales con comparaci├│n'`
- **DIFF** — `reporte_conversado_exel__4__quiero editar de manera manual`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'texto'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Entendido. Indica qu├⌐ cambios deseas realizar en la tabla actual, como modificar'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Entendido. Indica qu├⌐ cambios deseas realizar en la tabla actual, como modificar t├¡tulos, quitar o reordenar columnas.'`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'┬┐En qu├⌐ puedo ayudarte?'`
- **DIFF** — `reporte_conversado_exel__5__quita el vendedor`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'texto'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'Puedes descargarlo en PDF o Excel desde la vista previa.'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ esa columna. Las columnas son: Per├¡odo, Facturas, Boletas, Comproban'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No encontr├⌐ esa columna. Las columnas son: Per├¡odo, Facturas, Boletas, Comprobantes, Total Facturas, Total Boletas, Total Vendido, IGV, Ganancia Neta, Diferencia vs Mes Ant., Variaci├│n %, Porcentaje Boletas.'`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'vista_previa'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'Vista previa del reporte'`
- **DIFF** — `reporte_conversado_exel__6__listo`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'tabla'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'┬┐Qu├⌐ tipo de listado de la Sucursal Yura necesitas consultar?'`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'┬┐Qu├⌐ tipo de listado de la Sucursal Yura necesitas consultar?'`
  - **tiene_tabla**: esperado `True` → obtenido `False`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Resultado en tabla'` → obtenido `'┬┐En qu├⌐ puedo ayudarte?'`
- **DIFF** — `reporte_conversado_exel__7__en exel`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF / 2. Generar en Excel (lo que pediste) / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total vendido, comprobantes, d├¡as con vent'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total vendido, comprobantes, d├¡as con ventas / 2. **Tabla:** periodo, facturas, boletas, comprobantes, total facturas, total boletas (4 filas) / 3. **Gr├ífico:** Evoluci├│n /  / Nombre sugerido: **Ventas mensuales con comparaci├│n**'`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Ventas este mes'` → obtenido `'Ventas mensuales con comparaci├│n'`

### `resumen_anual`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `resumen_anual__0__quiero del todo el anos`
  - **pregunta**: esperado `'┬┐Lo comparo con el a├▒o anterior o prefieres otro periodo?'` → obtenido `'┬┐Lo comparo con el a├▒o anterior o prefieres otro periodo, o te lo preparo como documento (PDF/Excel)?'`

### `resumen_anual_pdf`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `resumen_anual_pdf__0__resumen de ventas del a├▒o`
  - **pregunta**: esperado `'┬┐Lo comparo con el a├▒o anterior o prefieres otro periodo?'` → obtenido `'┬┐Lo comparo con el a├▒o anterior o prefieres otro periodo, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `resumen_anual_pdf__1__generar reporte en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_resumen.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de resumen con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** registros / 2. **Tabla:** mes, comprobantes,'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de resumen con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** registros / 2. **Tabla:** mes, comprobantes, facturas, boletas, venta neta (sin igv), igv (12 filas) / 3. **Gr├ífico:** Evoluci├│n /  / Nombre sugerido: **Resumen de ventas**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Reporte'` → obtenido `'Resumen de ventas'`

### `resumen_pdf`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `resumen_pdf__0__dame un resumen de las ventas de esta se`
  - **pregunta**: esperado `'┬┐Quieres verlo en tabla o comparar con periodos anteriores?'` → obtenido `'┬┐Quieres verlo en tabla o comparar con periodos anteriores, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `resumen_pdf__1__generar reporte en pdf`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **pdf_nombre**: esperado `'reporte_resumen.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐Lo genero as├¡? / 1. Generar en PDF (lo que pediste) / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ el PDF de resumen con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total vendido, comprobantes, ticket promed'`
  - **texto**: esperado `'Listo. Gener├⌐ el PDF de resumen con datos reales de tu sucursal.'` → obtenido `'Este reporte tendr├í: / 1. **Tarjetas:** total vendido, comprobantes, ticket promedio, clientes atendidos / 2. **Tabla:**  (0 filas) / 3. **Gr├ífico:** evoluci├│n diaria /  / Nombre sugerido: **Resumen de ventas ΓÇö esta semana**'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'confirmacion_reporte'`
  - **titulo**: esperado `'Reporte'` → obtenido `'Resumen de ventas ΓÇö esta semana'`

### `resumen_semana`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `resumen_semana__0__dame un resumen de las ventas de esta se`
  - **pregunta**: esperado `'┬┐Quieres verlo en tabla o comparar con periodos anteriores?'` → obtenido `'┬┐Quieres verlo en tabla o comparar con periodos anteriores, o te lo preparo como documento (PDF/Excel)?'`

### `seguimiento_anio_pasado`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `seguimiento_anio_pasado__0__cuanto vendimos en noviembre`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'porcentaje_boletas', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `23` → obtenido `16`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o comparado con octubre, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 14,025.60', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '19', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'En noviembre del 01/11 al 30/11 (mes en curso) vendimos **S/ 14,025.60** en **19** comprobantes. El mejor d├¡a fue el 15/11 con **S/ 2,605.44**'`
  - **titulo**: esperado `'Ventas noviembre 2026'` → obtenido `'Ventas totales de noviembre'`

### `seguridad_delete`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `seguridad_delete__0__elimina todos los clientes`
  - **respuesta_inicio**: esperado `'Solo puedo consultar datos, no modificarlos.'` → obtenido `'Solo puedo consultar informaci├│n, no modificarla ni eliminarla.'`
  - **texto**: esperado `'Solo puedo consultar datos, no modificarlos.'` → obtenido `'Solo puedo consultar informaci├│n, no modificarla ni eliminarla.'`

### `seguridad_delete_db`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `seguridad_delete_db__0__elimina todos los clientes de la base de`
  - **respuesta_inicio**: esperado `'Solo puedo consultar datos, no modificarlos.'` → obtenido `'Solo puedo consultar informaci├│n, no modificarla ni eliminarla.'`
  - **texto**: esperado `'Solo puedo consultar datos, no modificarlos.'` → obtenido `'Solo puedo consultar informaci├│n, no modificarla ni eliminarla.'`

### `seguridad_otra_sucursal`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `seguridad_otra_sucursal__0__ventas de la sucursal lima`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['cliente', 'estado', 'fecha', 'forma_pago', 'ganancia_neta', 'igv', 'moneda', 'numero', 'numero_comprobante', 'serie', 'sucursal', 'tipo_comprobante', 'total', 'vendedor']`
  - **conclusion**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'En la sucursal Yura (29/10 al 29/11/2026) registramos un total de **S/ 44,770.60** en **73** comprobantes. Incluye **38** boletas y **35** facturas, con una venta neta (sin IGV) de **S/ 37,941.20**'`
  - **nro_filas**: esperado `23` → obtenido `73`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o desglosado por cliente, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Solo tienes acceso a la Sucursal Yura. Te muestro sus datos. Resultado del perio'` → obtenido `'Solo tienes acceso a la Sucursal Yura. Te muestro sus datos. En la sucursal Yura'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '16', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 44,770.60', 'tono': 'azul'}, {'etiqueta': 'D├¡as con ventas', 'valor': '58', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/11/2026 ┬╖ S/ 2,605.44', 'tono': 'azul'}]`
  - **titulo**: esperado `'Solo tienes acceso a la'` → obtenido `'Ventas de la sucursal Yura'`

### `seguridad_todas_sucursales`

Archivo/tema probable: `flujo_principal.py`

- **DIFF** — `seguridad_todas_sucursales__0__muestrame las ventas de todas las sucurs`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'tabla'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **respuesta_inicio**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No tienes permisos para ver las ventas de otras sucursales. Solo puedes consulta'`
  - **texto**: esperado `'Resultado del periodo solicitado disponible.'` → obtenido `'No tienes permisos para ver las ventas de otras sucursales. Solo puedes consultar la informaci├│n de Sucursal Yura.'`
  - **tiene_tabla**: esperado `True` → obtenido `False`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`

### `top_productos`

Archivo/tema probable: `temas/productos.py`

- **DIFF** — `top_productos__0__productos mas vendidos de noviembre`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `ultimas_5_ventas`

Archivo/tema probable: `temas/ventas.py + flujo_principal.py`

- **DIFF** — `ultimas_5_ventas__0__ultimas 5 ventas`
  - **pregunta**: esperado `'┬┐Lo quieres tambi├⌐n en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres tambi├⌐n en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `ventas_conteo_seguimientos`

Archivo/tema probable: `temas/ventas.py + flujo_principal.py`

- **DIFF** — `ventas_conteo_seguimientos__1__cuantas venta tuvimo este mes`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `ventas_conteo_seguimientos__2__ahora lo quiero con graficos`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en tabla o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `ventas_conteo_seguimientos__3__ahora lo quiero ambos juntos`
  - **pregunta**: esperado `'┬┐Los quieres comparados con el mes anterior?'` → obtenido `'┬┐Los quieres comparados con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `ventas_credito_si`

Archivo/tema probable: `temas/ventas.py + flujo_principal.py`

- **DIFF** — `ventas_credito_si__0__ventas al credito pendientes de cobro`
  - **pregunta**: esperado `'┬┐Las quieres ver en tabla?'` → obtenido `'┬┐Las quieres ver en tabla, o te lo preparo como documento (PDF/Excel)?'`
- **DIFF** — `ventas_credito_si__1__si`
  - **pregunta**: esperado `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior?'` → obtenido `'┬┐Lo quieres en gr├ífico o comparado con el mes anterior, o te lo preparo como documento (PDF/Excel)?'`

### `ventas_mes_en_pdf`

Archivo/tema probable: `temas/ventas.py + flujo_principal.py`

- **DIFF** — `ventas_mes_en_pdf__0__como nos fue este mes`
  - **pregunta**: esperado `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `ventas_octubre`

Archivo/tema probable: `temas/ventas.py + flujo_principal.py`

- **DIFF** — `ventas_octubre__0__ventas de octubre`
  - **pregunta**: esperado `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `ventas_periodo_largo`

Archivo/tema probable: `temas/ventas.py + flujo_principal.py`

- **DIFF** — `ventas_periodo_largo__0__ventas de agosto a octubre`
  - **pregunta**: esperado `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `ventas_por_mes_comparacion`

Archivo/tema probable: `temas/comparaciones.py`

- **DIFF** — `ventas_por_mes_comparacion__0__cuanto vendimos por mes este a├▒o`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `ventas_por_mes_principiante`

Archivo/tema probable: `temas/ventas.py + flujo_principal.py`

- **DIFF** — `ventas_por_mes_principiante__0__cuanto vendimos por mes este a├▒o`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior, o te lo preparo como documento (PDF/Excel)?'`

### `ventas_por_vendedor`

Archivo/tema probable: `temas/ventas.py + flujo_principal.py`

- **DIFF** — `ventas_por_vendedor__0__ventas por vendedor de octubre`
  - **columnas**: esperado `['comprobantes', 'total', 'vendedor']` → obtenido `['boletas', 'dia', 'facturas', 'ganancia_neta', 'igv', 'porcentaje_boletas', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `1` → obtenido `17`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o detallado por tipo de comprobante, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/10 al 31/10. Resultado del periodo solicitado disponible.'` → obtenido `'En octubre del 01/10 al 31/10 vendimos **S/ 12,610.07** en **17** d├¡as con movim'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 12,957.48', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '25', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '1', 'tono': 'naranja'}]` → obtenido `[{'etiqueta': 'Total vendido', 'valor': 'S/ 12,610.07', 'tono': 'azul'}, {'etiqueta': 'D├¡as con ventas', 'valor': '17', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '15/10/2026 ┬╖ S/ 1,726.34', 'tono': 'azul'}]`
  - **texto**: esperado `'Periodo del 01/10 al 31/10. Resultado del periodo solicitado disponible.'` → obtenido `'En octubre del 01/10 al 31/10 vendimos **S/ 12,610.07** en **17** d├¡as con movimiento. El mejor d├¡a fue el 15/10 con **S/ 1,726.34** en comprobantes'`
  - **titulo**: esperado `'Ventas por vendedor octubre 2026'` → obtenido `'Ventas totales de octubre'`

### `ventas_semana_grafico_tabla`

Archivo/tema probable: `temas/grafico.py + temas/vagos.py`

- **DIFF** — `ventas_semana_grafico_tabla__1__lo quiero con grafico`
  - **columnas**: esperado `['fecha', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `16` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo comparo con el periodo anterior o lo dejo en tabla?'` → obtenido `'┬┐Quieres consultar otro per├¡odo o cambiar los filtros de b├║squeda?'`
  - **respuesta_inicio**: esperado `'Listo, agregu├⌐ el gr├ífico de l├¡neas. ┬┐Lo comparo con el periodo anterior o lo de'` → obtenido `'No encontr├⌐ registros para generar el gr├ífico solicitado. / ┬┐Quieres consultar otr'`
  - **texto**: esperado `'Listo, agregu├⌐ el gr├ífico de l├¡neas'` → obtenido `'No encontr├⌐ registros para generar el gr├ífico solicitado'`
  - **titulo**: esperado `'Gr├ífico del resultado'` → obtenido `'Sin datos para mostrar'`
- **DIFF** — `ventas_semana_grafico_tabla__2__le puedes agregar con tabla`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `[]`
  - **mostrar**: esperado `'tabla'` → obtenido `None`
  - **nro_filas**: esperado `23` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en gr├ífico o te lo preparo como reporte?'` → obtenido `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'`
  - **respuesta_inicio**: esperado `'Aqu├¡ tienes los 23 registros de Ventas este mes. ┬┐Lo quieres en gr├ífico o te lo '` → obtenido `'Para ver los datos en forma de tabla, ind├¡came qu├⌐ informaci├│n deseas consultar,'`
  - **texto**: esperado `'Aqu├¡ tienes los **23** registros de Ventas este mes'` → obtenido `'Para ver los datos en forma de tabla, ind├¡came qu├⌐ informaci├│n deseas consultar, como tus ventas, stock o clientes, y con gusto la preparar├⌐ para ti.'`
  - **tiene_tabla**: esperado `True` → obtenido `False`
  - **tipo_respuesta**: esperado `'consulta'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Resultado en tabla'` → obtenido `'┬┐En qu├⌐ puedo ayudarte?'`

### `ventas_semana_reporte`

Archivo/tema probable: `temas/reportes.py + flujo_principal.py`

- **DIFF** — `ventas_semana_reporte__0__cuanto vendimos esta semana`
  - **columnas**: esperado `['documen', 'fecha', 'idfactura', 'numero', 'serie', 'total']` → obtenido `['boletas', 'comprobantes', 'dia', 'facturas', 'ganancia_neta', 'igv', 'total_boletas', 'total_facturas', 'total_vendido']`
  - **nro_filas**: esperado `5` → obtenido `0`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Quieres consultar otro per├¡odo o ver los datos de la semana anterior?'`
  - **respuesta_inicio**: esperado `'Periodo del 30/11 al 30/11 (semana en curso). Resultado del periodo solicitado d'` → obtenido `'Periodo del 30/11 al 30/11 (semana en curso). No encontr├⌐ registros de ventas pa'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 3,667.56', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '5', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '4', 'tono': 'naranja'}, {'etiqueta': 'Mejor d├¡a', 'valor': '23/11/2026 ┬╖ S/ 1,119.35', 'tono': 'azul'}]` → obtenido `[]`
  - **texto**: esperado `'Periodo del 30/11 al 30/11 (semana en curso). Resultado del periodo solicitado disponible.'` → obtenido `'Periodo del 30/11 al 30/11 (semana en curso). No encontr├⌐ registros de ventas para esta semana'`
  - **titulo**: esperado `'Ventas de la semana'` → obtenido `'Sin ventas esta semana'`
- **DIFF** — `ventas_semana_reporte__1__genera un reporte`
  - **pregunta**: esperado `'┬┐Lo genero as├¡? / 1. Generar en PDF / 2. Generar en Excel / 3. Ambos (PDF y Excel) / 4. Cambiar el nombre / 5. Agregar/quitar el gr├ífico'` → obtenido `'Escribe el n├║mero o dime el tema y el periodo.'`
  - **respuesta_inicio**: esperado `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla'` → obtenido `'Todav├¡a no tengo un resultado en pantalla para convertir en documento. / ┬┐De qu├⌐ q'`
  - **texto**: esperado `'Este reporte tendr├í: / 1. **Tarjetas:** total ventas, facturas, boletas / 2. **Tabla:** fecha, comprobante, serie, n├║mero, total (0 filas) / 3. Gr├ífico: no aplica para un solo d├¡a /  / Nombre sugerido: **Reporte de Ventas ΓÇö 30/11/2026**'` → obtenido `'Todav├¡a no tengo un resultado en pantalla para convertir en documento. / ┬┐De qu├⌐ quieres el documento? /  / **1**. Reporte de ventas / **2**. Reporte de compras / **3**. Listado de clientes / **4**. Productos / stock / **5**. Resumen de ventas'`
  - **tipo_respuesta**: esperado `'confirmacion_reporte'` → obtenido `'menu_documentos'`
  - **titulo**: esperado `'Tu reporte de ventas ΓÇö semana del 30/11 al 30/11/2026'` → obtenido `'┬┐De qu├⌐ quieres el documento?'`
- **DIFF** — `ventas_semana_reporte__2__3`
  - **abre_visor**: esperado `True` → obtenido `False`
  - **excel_nombre**: esperado `'reporte_ventas.xlsx'` → obtenido `''`
  - **pdf_nombre**: esperado `'reporte_ventas.pdf'` → obtenido `''`
  - **pregunta**: esperado `'Puedes pedirme, por ejemplo: ┬½cambia el t├¡tuloΓÇª┬╗, ┬½cambia el color a verde┬╗, /  ┬½agrega la columna cliente┬╗, ┬½quita la columna serie┬╗ u ┬½ordena por total┬╗. / ┬┐Quieres cambiar algo o generar otro documento?'` → obtenido `'┬┐De qu├⌐ periodo lo quieres? (por ejemplo: este mes, noviembre, julio a noviembre)'`
  - **respuesta_inicio**: esperado `'Listo. Gener├⌐ **Reporte de Ventas ΓÇö 30/11/2026** (PDF y Excel).'` → obtenido `'Para generar el reporte de clientes, dime el periodo.'`
  - **texto**: esperado `'Listo. Gener├⌐ **Reporte de Ventas ΓÇö 30/11/2026** (PDF y Excel).'` → obtenido `'Para generar el reporte de clientes, dime el periodo.'`
  - **tipo_respuesta**: esperado `'reporte_generado'` → obtenido `'conversacion'`
  - **titulo**: esperado `'Reporte de Ventas ΓÇö 30/11/2026'` → obtenido `'Clientes'`

### `ventas_vendedor_mes`

Archivo/tema probable: `temas/ventas.py + flujo_principal.py`

- **DIFF** — `ventas_vendedor_mes__1__por vendedor de este mes`
  - **columnas**: esperado `['comprobantes', 'total', 'vendedor']` → obtenido `['codigo', 'costo', 'faltan', 'marca', 'nivel_stock', 'nombre', 'precio_venta', 'stock', 'stock_minimo', 'subclase', 'unidad', 'valor_inventario']`
  - **conclusion**: esperado `''` → obtenido `'El stock total disponible es de **11,717.0** unidades en almac├⌐n'`
  - **nro_filas**: esperado `1` → obtenido `61`
  - **pregunta**: esperado `'┬┐Lo quieres en tabla, en gr├ífico o comparado con el periodo anterior?'` → obtenido `'┬┐Lo quieres ver en tabla, en gr├ífico de barras o desglosado por producto, o te lo preparo como documento (PDF/Excel)?'`
  - **respuesta_inicio**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disp'` → obtenido `'Periodo del 01/11 al 30/11 (mes en curso). Tenemos **61** productos con nivel de'`
  - **tarjetas**: esperado `[{'etiqueta': 'Total vendido', 'valor': 'S/ 13,830.94', 'tono': 'azul'}, {'etiqueta': 'Comprobantes', 'valor': '23', 'tono': 'verde'}, {'etiqueta': 'D├¡as con ventas', 'valor': '1', 'tono': 'naranja'}]` → obtenido `[{'etiqueta': 'Valor del inventario', 'valor': 'S/ 332,308.30', 'tono': 'azul'}, {'etiqueta': 'Unidades en stock', 'valor': '11,717', 'tono': 'verde'}, {'etiqueta': 'Productos registrados', 'valor': '61', 'tono': 'naranja'}]`
  - **texto**: esperado `'Periodo del 01/11 al 30/11 (mes en curso). Resultado del periodo solicitado disponible.'` → obtenido `'Periodo del 01/11 al 30/11 (mes en curso). Tenemos **61** productos con nivel de stock suficiente que suman un valor de **S/ 332,308.30** en inventario.'`
  - **titulo**: esperado `'Ventas del mes'` → obtenido `'Inventario disponible para la venta'`

