"""Prueba end-to-end del menú numerado del gráfico (secuencias a-e).

Usa el test client de Django con force_login (sin contraseñas) y simula
exactamente lo que hace el frontend: POST /api/asistente/consultar/.
"""
import os
import sys

import django

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "venin_web_new1.settings")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
django.setup()

from django.contrib.auth import get_user_model
from django.test import Client
from django.test.utils import setup_test_environment

from app_venin_web_new1.asistente.audit_logger import (
    get_connection,
    vaciar_contexto,
)

setup_test_environment()
User = get_user_model()
usuario = User.objects.filter(is_staff=False, is_active=True).first()
if not usuario:
    raise SystemExit("No hay usuario no-admin activo para probar")

cliente = Client()
cliente.force_login(usuario)
RESULTADOS = {}
TEMAS = ["Ventas", "Compras", "Clientes", "Productos e inventario",
         "Cobranzas (caja)", "Notas de crédito", "Proveedores"]
PERIODO = ["Hoy", "Esta semana", "Este mes",
           "Un mes específico (ej.: octubre)", "Todo el año",
           "Un rango de fechas (ej.: del 1 al 15 de noviembre)"]
CLIENTES_SUB = ["Clientes que más compran", "Clientes nuevos",
                "Clientes con deuda", "Total de clientes"]
PRODUCTOS_SUB = ["Productos más vendidos", "Productos con stock bajo",
                 "Stock por producto"]


def reiniciar():
    """Borra solo el estado conversacional del asistente."""
    vaciar_contexto(usuario.id)
    with get_connection() as conn:
        conn.execute(
            "UPDATE asistente_conversacion SET estado='cancelado' WHERE user_id=?",
            (usuario.id,),
        )
        conn.commit()


def preguntar(texto):
    resp = cliente.post(
        "/api/asistente/consultar/",
        data={"pregunta": texto},
        content_type="application/json",
    )
    if resp.status_code != 200:
        raise SystemExit(f"HTTP {resp.status_code} en {texto!r}: {resp.content[:300]}")
    return resp.json()


def correr(clave, titulo, pasos):
    print("\n" + "=" * 78)
    print(titulo)
    print("=" * 78)
    reiniciar()
    guardado = []
    for i, frase in enumerate(pasos, 1):
        r = preguntar(frase)
        guardado.append(r)
        opciones = r.get("opciones") or {}
        tabla = r.get("tabla_opciones") or {}
        print(f"\n{i}. {frase!r}")
        print(f"   texto          : {r.get('respuesta')}")
        if opciones.get("items"):
            print(f"   opciones       : {opciones['items']}")
        print(f"   mostrar        : {r.get('mostrar')} | tiene_grafico="
              f"{r.get('tiene_grafico')} | grafico_solicitado="
              f"{r.get('grafico_solicitado')} | tipo={r.get('grafico_tipo')}")
    RESULTADOS[clave] = guardado
    return guardado


def falla(mensaje):
    raise AssertionError(mensaje)


def items(r):
    return (r.get("opciones") or {}).get("items") or []


def una_instruccion(r):
    if (r.get("opciones") or {}).get("pregunta_final"):
        falla("hay una instrucción duplicada al final de la lista")
    if (r.get("tabla_opciones") or {}).get("pregunta_final"):
        falla("hay una instrucción duplicada en tabla_opciones")
    if (r.get("opciones") or {}).get("intro") != (
            "Elige una opción escribiendo su número o el texto."):
        falla("falta la instrucción única de la lista")


def es_grafico(r, tipo=None):
    if r.get("mostrar") != "grafico":
        falla(f"no mandó el gráfico: mostrar={r.get('mostrar')}")
    if r.get("tiene_grafico") is not True:
        falla("tiene_grafico no es True")
    if r.get("grafico_solicitado") is not True:
        falla("grafico_solicitado no es True")
    if not (r.get("columnas") and r.get("filas")):
        falla("el gráfico no trae datos")
    if tipo and r.get("grafico_tipo") != tipo:
        falla(f"tipo de gráfico {r.get('grafico_tipo')} != {tipo}")


# a) Número con artículo y mayúsculas -> clientes -> opción 1 -> este mes
a = correr("a", "a) 'EL 3' -> 1 -> este mes (top clientes, barras horizontales)", [
    "Quiero hacer un gráfico", "EL 3", "1", "este mes",
])
if items(a[0]) != TEMAS:
    falla("a: el menú inicial no tiene los 7 temas")
una_instruccion(a[0])
if "clientes" not in (a[1].get("respuesta") or "").lower():
    falla("a: la segunda pregunta no nombra los clientes")
if items(a[1]) != CLIENTES_SUB:
    falla(f"a: submenú de clientes incorrecto: {items(a[1])}")
una_instruccion(a[1])
if (a[2].get("respuesta") or "") != "¿De qué periodo quieres consultar los clientes?":
    falla(f"a: periodo incorrecto: {a[2].get('respuesta')}")
if items(a[2]) != PERIODO:
    falla("a: menú de periodo incorrecto")
una_instruccion(a[2])
es_grafico(a[3], "barras_h")
if "Cliente" not in (a[3].get("columnas") or []):
    falla("a: faltan nombres de cliente en el resultado")

# b) 'EL CLIENTES' después de elegir clientes no debe llevar a ventas
b = correr("b", "b) 'el 3' -> 'EL CLIENTES' (sin ventas)", [
    "Quiero hacer un gráfico", "el 3", "EL CLIENTES",
])
if "ventas" in (b[2].get("respuesta") or "").lower():
    falla("b: volvió a preguntar por ventas")
if "clientes" not in (b[2].get("respuesta") or "").lower():
    falla("b: la pregunta no nombra los clientes")
if items(b[2]) != PERIODO:
    falla("b: después de 'EL CLIENTES' no pidió el periodo de clientes")

# c) Cambio de tema en medio del periodo: ventas -> mejor compras -> octubre
c = correr("c", "c) 1 -> 'mejor compras' -> octubre (cambio de tema)", [
    "Quiero hacer un gráfico", "1", "mejor compras", "octubre",
])
if (c[1].get("respuesta") or "") != "¿De qué periodo quieres consultar las ventas?":
    falla("c: el tema 1 no pidió el periodo de ventas")
if "¿De qué periodo quieres consultar las compras?" not in (c[2].get("respuesta") or ""):
    falla(f"c: no cambió a compras: {c[2].get('respuesta')}")
if "ventas" in (c[2].get("respuesta") or "").lower():
    falla("c: repitió la pregunta de ventas")
es_grafico(c[3])
if "octubre" not in (c[3].get("respuesta") or "").lower():
    falla("c: el texto final no nombra octubre")

# d) Opción por texto -> productos -> stock bajo, sin pedir periodo
d = correr("d", "d) 'opción 4' -> 2 (stock bajo, sin periodo)", [
    "Quiero hacer un gráfico", "opción 4", "2",
])
if "productos" not in (d[1].get("respuesta") or "").lower():
    falla("d: la segunda pregunta no nombra productos")
if items(d[1]) != PRODUCTOS_SUB:
    falla(f"d: submenú de productos incorrecto: {items(d[1])}")
if items(d[2]):
    falla("d: pidió periodo para stock bajo")
es_grafico(d[2], "barras_h")

# e) Opción no reconocida: misma lista y mensaje exacto
e = correr("e", "e) 'xyz' (no entendí, misma lista)", [
    "Quiero hacer un gráfico", "xyz",
])
if (e[1].get("respuesta") or "") != "No entendí, elige un número del 1 al 7":
    falla(f"e: mensaje incorrecto: {e[1].get('respuesta')}")
if items(e[1]) != TEMAS:
    falla("e: no se mostró la misma lista de 7 temas")
una_instruccion(e[1])

# Normalización adicional exigida para el tema Clientes.
print("\n" + "=" * 78)
print("f) normalización: 'la 3', 'la número 3', 'el tercero', 'clintes', "
      "'de clientes', 'quiero clientes'")
print("=" * 78)
for frase in ("la 3", "la número 3", "el tercero", "clintes",
              "de clientes", "quiero clientes"):
    reiniciar()
    preguntar("Quiero hacer un gráfico")
    r = preguntar(frase)
    print(f"\n{frase!r} -> {r.get('respuesta')}")
    if items(r) != CLIENTES_SUB:
        falla(f"f: {frase!r} no reconoció Clientes: {r.get('respuesta')}")
    if "clientes" not in (r.get("respuesta") or "").lower():
        falla(f"f: {frase!r} no nombra el tema elegido")

print("\n" + "=" * 78)
print("✅ TODAS LAS SECUENCIAS Y ASSERTIONS PASARON")
print("=" * 78)
