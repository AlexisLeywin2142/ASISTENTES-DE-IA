#!/usr/bin/env python3
"""
docs/mover_funciones.py – Corta una función o bloque de líneas de un .py y lo
pega al final de otro archivo.

Uso:
    python docs/mover_funciones.py <fuente.py> <nombre_función> <destino.py>
    python docs/mover_funciones.py <fuente.py> <inicio>:<fin>   <destino.py>

Opciones:
    --info   Solo muestra el rango de líneas, no modifica ningún archivo.

Notas:
    - Con nombre de función: usa ast para encontrar lineno / end_lineno.
    - Con rango "inicio:fin" (1-indexed, ambos inclusive): corta ese bloque literal.
    - El bloque se agrega al final del archivo destino separado por dos líneas en blanco.
    - En el archivo fuente, las líneas cortadas se reemplazan por una línea en blanco
      (para no desplazar números de línea de lo que sigue).
"""

import ast
import sys
from pathlib import Path


def _rango_funcion(texto: str, nombre: str) -> tuple[int, int] | None:
    """Devuelve (lineno_inicio, lineno_fin) 1-indexed de la función/clase."""
    try:
        tree = ast.parse(texto)
    except SyntaxError as exc:
        print(f"ERROR: no se pudo parsear el archivo: {exc}")
        sys.exit(1)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name == nombre:
                return node.lineno, node.end_lineno
    return None


def mover(fuente: Path, spec: str, destino: Path, dry_run: bool = False) -> None:
    texto_fuente = fuente.read_text(encoding="utf-8")
    lineas = texto_fuente.splitlines(keepends=True)

    # Resolver rango
    if ":" in spec and not spec.startswith("_") and not spec[0].isalpha():
        partes = spec.split(":")
        inicio = int(partes[0])
        fin = int(partes[1])
        descripcion = f"líneas {inicio}–{fin}"
    else:
        rango = _rango_funcion(texto_fuente, spec)
        if rango is None:
            print(f"ERROR: '{spec}' no encontrado en {fuente}")
            sys.exit(1)
        inicio, fin = rango
        descripcion = f"función '{spec}' líneas {inicio}–{fin}"

    total = fin - inicio + 1
    print(f"  {descripcion}  ({total} líneas)")

    if dry_run:
        return

    # Extraer (0-indexed)
    i0, i1 = inicio - 1, fin  # lineas[i0:i1]
    bloque = "".join(lineas[i0:i1])

    # Reemplazar en fuente por líneas vacías (preserva números de línea)
    nuevas = lineas[:i0] + ["\n"] * total + lineas[i1:]
    fuente.write_text("".join(nuevas), encoding="utf-8")
    print(f"  recortado de {fuente.name}")

    # Agregar al destino
    if destino.exists():
        texto_destino = destino.read_text(encoding="utf-8").rstrip()
        sep = "\n\n\n"
    else:
        texto_destino = ""
        sep = ""
    destino.write_text(
        texto_destino + sep + bloque.rstrip() + "\n",
        encoding="utf-8",
    )
    print(f"  pegado en  {destino.name}")


def _compact_blanks(path: Path) -> None:
    """Reduce tramos de >3 líneas en blanco a exactamente 2."""
    texto = path.read_text(encoding="utf-8")
    import re
    texto2 = re.sub(r"\n{4,}", "\n\n\n", texto)
    if texto2 != texto:
        path.write_text(texto2, encoding="utf-8")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry_run = "--info" in sys.argv

    if len(args) < 3:
        print(__doc__)
        sys.exit(1)

    fuente_path = Path(args[0])
    destino_path = Path(args[2])

    if not fuente_path.exists():
        print(f"ERROR: archivo fuente no existe: {fuente_path}")
        sys.exit(1)

    mover(fuente_path, args[1], destino_path, dry_run=dry_run)

    if not dry_run:
        print("  listo.")
