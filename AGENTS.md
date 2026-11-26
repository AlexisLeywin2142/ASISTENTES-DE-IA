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
