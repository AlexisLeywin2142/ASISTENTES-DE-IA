#!/usr/bin/env python3
"""Mueve funciones y constantes de nivel superior entre archivos .py.

Modos:
    # 1) Una sola función o rango (compatibilidad)
    python docs/mover_funciones.py <fuente.py> <nombre_funcion> <destino.py>
    python docs/mover_funciones.py <fuente.py> <inicio>:<fin> <destino.py>
    (agregar --info para solo mostrar el rango)

    # 2) Tabla completa en una corrida
    python docs/mover_funciones.py --tabla docs/tabla_mover_todo.json

Formato de la tabla (JSON):
    {
      "fuente": "venin_web_backend/.../asistente/services.py",
      "movimientos": {
        "nombre_funcion_o_constante": "temas/destino.py",
        "...": "comun/otro.py"
      }
    }

El script:
- localiza cada definición de nivel superior con ast (lineno/end_lineno),
- corta TODOS los bloques de la fuente en una sola pasada (sin reescribir código),
- los pega al final del archivo destino conservando el orden original,
- asegura `from __future__ import annotations` en los destinos,
- agrega al final de la fuente un bloque de re-imports con los mismos nombres.
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path


# ── utilidades ────────────────────────────────────────────────────────────────

def _leer(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _escribir(path: Path, texto: str) -> None:
    path.write_text(texto, encoding="utf-8")


def _nodos_nivel_superior(texto: str) -> dict[str, tuple[int, int, str]]:
    """Devuelve {nombre: (inicio_1indexed, fin_1indexed, tipo)}."""
    tree = ast.parse(texto)
    salida: dict[str, tuple[int, int, str]] = {}
    for nodo in tree.body:
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            inicio = nodo.lineno
            if getattr(nodo, "decorator_list", None):
                inicio = min(d.lineno for d in nodo.decorator_list)
            salida[nodo.name] = (inicio, nodo.end_lineno, "def")
        elif isinstance(nodo, ast.Assign):
            for objetivo in nodo.targets:
                if isinstance(objetivo, ast.Name):
                    salida[objetivo.id] = (nodo.lineno, nodo.end_lineno, "const")
        elif isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            salida[nodo.target.id] = (nodo.lineno, nodo.end_lineno, "const")
    return salida


def _rango_funcion(texto: str, nombre: str) -> tuple[int, int] | None:
    nodos = _nodos_nivel_superior(texto)
    if nombre in nodos:
        inicio, fin, _ = nodos[nombre]
        return inicio, fin
    return None


def _asegurar_future(path: Path) -> None:
    """Inserta `from __future__ import annotations` si falta."""
    texto = _leer(path)
    if "from __future__ import annotations" in texto:
        return
    lineas = texto.splitlines(keepends=True)
    insertar = 0
    # Saltar shebang, comentarios iniciales y docstring del módulo.
    if lineas and lineas[0].startswith("#!"):
        insertar = 1
    try:
        arbol = ast.parse(texto)
        if (arbol.body and isinstance(arbol.body[0], ast.Expr)
                and isinstance(getattr(arbol.body[0], "value", None), ast.Constant)
                and isinstance(arbol.body[0].value.value, str)):
            insertar = arbol.body[0].end_lineno
    except SyntaxError:
        pass
    lineas.insert(insertar, "from __future__ import annotations\n\n")
    _escribir(path, "".join(lineas))


def _crear_destino(path: Path) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    nombre = path.stem
    _escribir(path, f'"""Módulo {nombre} (movido desde services.py)."""\n\n'
                    "from __future__ import annotations\n")


def _quitar_bloques(texto: str, rangos: list[tuple[int, int]]) -> str:
    lineas = texto.splitlines(keepends=True)
    for inicio, fin in sorted(rangos, reverse=True):
        del lineas[inicio - 1:fin]
    return "".join(lineas)


def _anexar_bloques(destino: Path, bloques: list[str]) -> None:
    _asegurar_future(destino)
    actual = _leer(destino).rstrip()
    unidos = "\n\n\n".join(b.rstrip() for b in bloques)
    _escribir(destino, actual + "\n\n\n" + unidos + "\n")


def _modulo_relativo(fuente: Path, destino: Path) -> str:
    """Ruta de import relativa a la carpeta que contiene la fuente."""
    base = fuente.parent.resolve()
    rel = destino.resolve().relative_to(base)
    partes = list(rel.with_suffix("").parts)
    return "." + ".".join(partes)


def _bloque_imports(fuente: Path, destinos: dict[Path, list[str]]) -> str:
    lineas = ["# ── Re-imports de compatibilidad ──────────────────────────────────────",
              "# Los nombres siguen disponibles como services.<nombre>."]
    for destino in sorted(destinos, key=lambda p: str(p)):
        nombres = sorted(set(destinos[destino]))
        mod = _modulo_relativo(fuente, destino)
        if len(nombres) <= 3:
            lineas.append(f"from {mod} import {', '.join(nombres)}")
        else:
            lineas.append(f"from {mod} import (")
            for n in nombres:
                lineas.append(f"    {n},")
            lineas.append(")")
    return "\n".join(lineas) + "\n"


def _resumen_por_archivo(destinos: dict[Path, list[str]]) -> str:
    partes = []
    for destino in sorted(destinos, key=lambda p: str(p)):
        partes.append(f"  {destino.name}: {len(destinos[destino])} bloque(s)")
    return "\n".join(partes)


# ── modo tabla ────────────────────────────────────────────────────────────────

def mover_tabla(tabla_path: Path, dry_run: bool = False) -> int:
    datos = json.loads(_leer(tabla_path))
    fuente = Path(datos["fuente"])
    movimientos: dict[str, str] = datos["movimientos"]
    if not fuente.exists():
        print(f"ERROR: no existe la fuente {fuente}")
        return 1

    texto = _leer(fuente)
    nodos = _nodos_nivel_superior(texto)
    faltantes = [n for n in movimientos if n not in nodos]
    if faltantes:
        print("ERROR: no se encontraron en la fuente:")
        for n in faltantes:
            print(f"  - {n}")
        return 1

    # Reunir bloques por destino (conservando el orden original).
    destinos: dict[Path, list[str]] = {}
    destinos_nombres: dict[Path, list[str]] = {}
    rangos: list[tuple[int, int]] = []
    lineas = texto.splitlines(keepends=True)
    for nombre, rel in movimientos.items():
        inicio, fin, tipo = nodos[nombre]
        destino = (fuente.parent / rel).resolve()
        bloque = "".join(lineas[inicio - 1:fin])
        destinos.setdefault(destino, []).append((inicio, bloque))  # type: ignore[arg-type]
        destinos_nombres.setdefault(destino, []).append(nombre)
        rangos.append((inicio, fin))
        print(f"  {tipo:4s} {nombre:42s} -> {rel}  ({fin - inicio + 1} líneas)")

    if dry_run:
        print("\n[INFO] Sin cambios (--info).")
        return 0

    # Quitar en una sola pasada y pegar en destinos.
    nuevo_texto = _quitar_bloques(texto, rangos)
    for destino, items in destinos.items():
        _crear_destino(destino)
        items_ordenados = [b for _, b in sorted(items, key=lambda x: x[0])]
        _anexar_bloques(destino, items_ordenados)

    # Re-imports al final de la fuente.
    nuevo_texto = nuevo_texto.rstrip() + "\n\n\n" + _bloque_imports(
        fuente, destinos_nombres)
    _escribir(fuente, nuevo_texto)

    print("\nMovidos:")
    print(_resumen_por_archivo(destinos_nombres))
    print(f"\nFuente actualizada: {fuente} ({len(nuevo_texto.splitlines())} líneas)")
    return 0


# ── modo antiguo (una función/rango) ──────────────────────────────────────────

def mover(fuente: Path, spec: str, destino: Path, dry_run: bool = False) -> None:
    texto_fuente = _leer(fuente)
    lineas = texto_fuente.splitlines(keepends=True)
    if ":" in spec and not spec.startswith("_") and not spec[0].isalpha():
        inicio, fin = (int(x) for x in spec.split(":", 1))
        descripcion = f"líneas {inicio}-{fin}"
    else:
        rango = _rango_funcion(texto_fuente, spec)
        if rango is None:
            print(f"ERROR: '{spec}' no encontrado en {fuente}")
            sys.exit(1)
        inicio, fin = rango
        descripcion = f"función '{spec}' líneas {inicio}-{fin}"
    total = fin - inicio + 1
    print(f"  {descripcion}  ({total} líneas)")
    if dry_run:
        return
    bloque = "".join(lineas[inicio - 1:fin])
    _escribir(fuente, _quitar_bloques(texto_fuente, [(inicio, fin)]))
    print(f"  recortado de {fuente.name}")
    _crear_destino(destino)
    _anexar_bloques(destino, [bloque])
    print(f"  pegado en  {destino.name}")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry_run = "--info" in sys.argv
    if "--tabla" in sys.argv:
        pos = sys.argv.index("--tabla")
        if pos + 1 >= len(sys.argv):
            print("ERROR: falta la ruta de la tabla")
            return 1
        return mover_tabla(Path(sys.argv[pos + 1]), dry_run=dry_run)
    if len(args) < 3:
        print(__doc__)
        return 1
    fuente_path, destino_path = Path(args[0]), Path(args[2])
    if not fuente_path.exists():
        print(f"ERROR: archivo fuente no existe: {fuente_path}")
        return 1
    mover(fuente_path, args[1], destino_path, dry_run=dry_run)
    if not dry_run:
        print("  listo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
