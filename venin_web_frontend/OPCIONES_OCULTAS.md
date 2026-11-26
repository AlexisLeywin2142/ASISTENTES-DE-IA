# Opciones de menú ocultadas temporalmente

Ocultadas el 26/11/2026 a pedido de gerencia. **No se borró código**: componentes, servicios, rutas y tablas siguen intactos. Para reintegrar, basta con quitar los comentarios marcados; no hace falta restaurar nada desde Git.

| Opción | Archivo (relativo a `venin_web_frontend/`) | Líneas (marcas INICIO / FIN) | Cómo reintegrar paso a paso |
|---|---|---|---|
| Transportistas (ARCHIVO) | `src/app/Components/Default/navbar/navbar.component.html` | 24 / 27 | 1. Abrir el archivo. 2. Borrar solo la línea 24 (`INICIO OCULTO: Transportistas`) y la línea 27 (`FIN OCULTO: Transportistas`). 3. Dejar el `<li>` de las líneas 25–26 sin cambios. 4. `npx tsc --noEmit -p tsconfig.app.json`. |
| Conductores (ARCHIVO) | `src/app/Components/Default/navbar/navbar.component.html` | 28 / 31 | 1. Abrir el archivo. 2. Borrar la línea 28 (`INICIO OCULTO: Conductores`) y la línea 31 (`FIN OCULTO: Conductores`). 3. Dejar el `<li>` de las líneas 29–30 sin cambios. 4. Compilar con `npx tsc --noEmit -p tsconfig.app.json`. |
| Vehículos (ARCHIVO) | `src/app/Components/Default/navbar/navbar.component.html` | 32 / 35 | 1. Abrir el archivo. 2. Borrar la línea 32 (`INICIO OCULTO: Vehículos`) y la línea 35 (`FIN OCULTO: Vehículos`). 3. Dejar el `<li>` de las líneas 33–34 sin cambios (el texto del menú dice `Vehiculos`, se respeta tal cual). 4. Compilar. |
| Guías electrónicas (VENTAS) | `src/app/Components/Default/navbar/navbar.component.html` | 68 / 71 | 1. Abrir el archivo. 2. Borrar la línea 68 (`INICIO OCULTO: Guías electrónicas`) y la línea 71 (`FIN OCULTO: Guías electrónicas`). 3. Dejar el `<li>` de las líneas 69–70 sin cambios. 4. Compilar. |
| Guías electrónicas (tarjeta del Escritorio, "Guías de Remisión") | `src/app/Components/escritorio/escritorio.component.html` | 61 / 73 | 1. Abrir el archivo. 2. Borrar la línea 61 (`INICIO OCULTO: Guías electrónicas`) y la línea 73 (`FIN OCULTO: Guías electrónicas`). 3. Dejar el `<button>` de las líneas 62–72 sin cambios (el comentario de numeración de la línea 60 no se tocó). 4. Compilar. |

## Notas

- Las rutas `/transportistas`, `/conductores`, `/vehiculos` y `/guias` siguen registradas en `src/app/app-routing.module.ts` (líneas 42–44 y 58) y protegidas por `AuthGuard`. Se puede entrar escribiendo la URL directamente; solo se ocultaron los accesos visuales.
- `src/app/Components/Default/sidebar/sidebar.component.html` también menciona Conductores y Vehiculos, pero ese componente **no se renderiza** en `src/app/app.component.html` (solo se usa `<app-navbar>`), por lo que no se modificó.
- En ARCHIVO, para un usuario no aprobador quedan visibles exactamente: Artículos, Proveedores, Clientes y Salir del Sistema. Para un usuario aprobador siguen visibles además Personal, Unidades de medida y Editar Empresa (no estaban en la lista de ocultamiento; no se tocaron).
- Formato de marca usado: el bloque completo es **un solo comentario HTML**. Arranca con `<!-- ===== INICIO OCULTO: <opción> | ocultado 26/11/2026 a pedido de gerencia | para reintegrar: quitar este comentario =====` (sin `-->` al final) y termina con `===== FIN OCULTO: <opción> ===== -->` (sin `<!--` al principio). Así el navegador no muestra el código intermedio. Si se ponen dos comentarios separados, el código entre ellos seguiría visible.
- Para reintegrar, se borran esas dos líneas de marca y se deja el código del medio exactamente como está.
- No hay marcas en TypeScript porque ninguna de estas opciones tiene lógica propia en `navbar.component.ts` ni en `escritorio.component.ts`; solo se ocultaron las plantillas.
