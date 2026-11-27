"""Prueba end-to-end (test client) de las 7 correcciones del chat del asistente.

Usa force_login (sin contraseñas) y simula exactamente lo que hace el frontend:
POST /api/asistente/consultar/ con {"pregunta": "..."}. Solo consulta SELECT.
"""
import os
import sys
from datetime import date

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


def reiniciar():
    """Limpia solo el estado conversacional del asistente (BD de auditoría)."""
    vaciar_contexto(usuario.id)
    with get_connection() as conn:
        conn.execute(
            "UPDATE asistente_conversacion SET estado='cancelado' WHERE user_id=?",
            (usuario.id,),
        )
        conn.commit()


def botones(r):
    """Réplica de las reglas de asistente.component.html para la tarjeta de chat."""
    cols = r.get("columnas") or []
    filas = r.get("filas") or []
    graf = r.get("tiene_grafico") is True and bool(filas) and len(filas) <= 31
    solic = r.get("grafico_solicitado") is True or r.get("mostrar") in ("grafico", "tabla_grafico")
    salida = []
    if cols and filas and r.get("mostrar_tabla") is True:
        salida.append("Ocultar tabla" if r.get("mostrar") in ("tabla", "tabla_grafico") else "Mostrar tabla")
    if graf and solic and any("periodo" in str(c).lower() or "dia" in str(c).lower() or "mes" in str(c).lower() for c in cols):
        salida.append("Comparación")
    return salida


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
        print(f"\n{i}. {frase!r}")
        print(f"   tipo_respuesta : {r.get('tipo_respuesta')}")
        print(f"   texto          : {r.get('respuesta')}")
        if opciones.get("items"):
            print(f"   opciones       : {opciones['items']}")
        print(f"   mostrar        : {r.get('mostrar')} | tiene_grafico={r.get('tiene_grafico')} "
              f"| tipo={r.get('grafico_tipo')}")
        if r.get("columnas"):
            print(f"   columnas       : {r['columnas']}")
            for fila in (r.get("filas") or [])[:12]:
                print(f"   fila           : {fila}")
        print(f"   botones        : {botones(r)}")
    RESULTADOS[clave] = guardado


SECUENCIAS = [
    ("a", "a) gráfico + todo el año", [
        "Quiero hacer un gráfico.",
        "Me gustaría uno de ventas.",
        "quiero del todo el anos",
    ]),
    ("b", "b) gráfico → este mes → barras → comparación", [
        "Quiero hacer un gráfico.",
        "1",
        "este mes",
        "lo puede hacer en barras",
        "compáralo con el mes anterior",
    ]),
    ("c", "c) consulta → agregar gráfico → comparación", [
        "el mes de noviembre",
        "agrégale un gráfico de línea",
        "compáralo con el mes anterior",
    ]),
    ("d", "d) cuántos clientes tengo", ["cuantos clientes tengo"]),
    ("e", "e) cuántos clientes gané", [
        "cuantos clientes gane",
        "3",
    ]),
    ("e2", "e2) cuantos clientes fgane → este mes", [
        "cuantos clientes fgane",
        "este mes",
    ]),
    ("e3", "e3) nuevos clientes → este mes", [
        "nuevos clientes",
        "3",
    ]),
    ("1", "1) opciones numeradas / menú vago / no entendí", [
        "ventas",
        "blabla",
    ]),
    ("2a", "2a) lo quiero de todos los meses", ["lo quiero de todos los meses"]),
    ("2b", "2b) todo el año", ["todo el año"]),
    ("2c", "2c) este año", ["este año"]),
    ("2d", "2d) el año 2026", ["el año 2026"]),
    ("2e", "2e) ano", ["ano"]),
    ("2f", "2f) anio", ["anio"]),
    ("2g", "2g) anos", ["anos"]),
    ("3", "3) sin botones de gráfico al consultar", [
        "el mes de noviembre",
        "agrégale un gráfico",
    ]),
    ("4", "4) recordar que pidió gráfico (línea por defecto)", [
        "Quiero hacer un gráfico.",
        "Me gustaría uno de ventas.",
        "el mes de noviembre",
    ]),
    ("5", "5) cambiar tipo de gráfico sin menú de temas", [
        "Quiero hacer un gráfico.",
        "1",
        "este mes",
        "lo puede hacer en barras",
        "en barras",
        "cámbialo a barras",
    ]),
    ("6", "6) cuántos clientes tengo (nuevamente)", ["CUÁNTOS CLIENTES TENGO"]),
    ("7", "7) cuántos clientes gané (variante)", [
        "CUÁNTOS CLIENTES GANÉ", "este mes",
    ]),
]

for clave, titulo, pasos in SECUENCIAS:
    correr(clave, titulo, pasos)


# ── Aserciones ──────────────────────────────────────────────────────────────
def falla(mensaje):
    raise AssertionError(mensaje)


# 1. Opciones estructuradas: menú de gráfico, menú vago y "no entendí".
for clave in ("a", "b", "4", "5"):
    r = RESULTADOS[clave][0]
    ops = r.get("opciones") or {}
    if len(ops.get("items") or []) != 7:
        falla(f"{clave}: el menú del gráfico no trae 7 opciones")
    if not (r.get("tabla_opciones") or {}).get("filas"):
        falla(f"{clave}: falta tabla_opciones para pintar la lista numerada")
for clave in ("a", "4"):
    r = RESULTADOS[clave][1]
    if (r.get("respuesta") != "¿De qué periodo quieres consultar las ventas?"
            or (r.get("opciones") or {}).get("items") != [
                "Hoy", "Esta semana", "Este mes",
                "Un mes específico (ej.: octubre)", "Todo el año",
                "Un rango de fechas (ej.: del 1 al 15 de noviembre)"]):
        falla(f"{clave}: menú de periodo incorrecto")
r = RESULTADOS["1"][1]
if not str(r.get("respuesta", "")).startswith("No entendí"):
    falla("1: falta el mensaje 'No entendí'")
if not (r.get("opciones") or {}).get("items"):
    falla("1: 'No entendí' sin opciones estructuradas")

# 2. Año completo hasta hoy, tabla mensual cronológica y TOTAL GENERAL.
COL_ANUAL = ["Mes", "Comprobantes", "Facturas", "Boletas",
             "Venta neta (sin IGV)", "IGV", "Total"]
hoy = date.today()
for clave in ("a", "2a", "2b", "2c", "2d", "2e", "2f", "2g"):
    r = RESULTADOS[clave][-1]
    if r.get("columnas") != COL_ANUAL:
        falla(f"{clave}: columnas del resumen anual incorrectas")
    filas = r.get("filas") or []
    if not filas or filas[-1][0] != "TOTAL GENERAL":
        falla(f"{clave}: falta la fila TOTAL GENERAL")
    meses = [f[0] for f in filas[:-1]]
    if meses != ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago",
                 "Sep", "Oct", "Nov", "Dic"][:hoy.month]:
        falla(f"{clave}: meses futuros o desordenados {meses}")
    if f"01/01 al {hoy.day:02d}/{hoy.month:02d}" not in (r.get("respuesta") or ""):
        falla(f"{clave}: el texto no indica el periodo exacto")
if RESULTADOS["a"][-1].get("mostrar") != "grafico":
    falla("2: el año pedido dentro de un gráfico no mostró gráfico")
if RESULTADOS["2a"][-1].get("tiene_grafico") is not False:
    falla("2: resumen anual sin pedir gráfico mostró gráfico")

# 3. Al consultar no hay gráfico ni comparación; con gráfico, una sola comparación.
r = RESULTADOS["3"][0]
if r.get("tiene_grafico") is not False or r.get("mostrar") != "texto":
    falla("3: una consulta normal mostró gráfico")
if "Comparación" in botones(r):
    falla("3: una consulta normal mostró botón de comparación")
r = RESULTADOS["3"][1]
if r.get("grafico_solicitado") is not True or "Comparación" not in botones(r):
    falla("3: el gráfico pedido no ofrece el botón Comparación")

# 4. Flujo gráfico → ventas → noviembre termina en gráfico de línea.
r = RESULTADOS["4"][2]
if r.get("mostrar") != "grafico" or r.get("grafico_tipo") != "lineas":
    falla("4: no se dibujó directamente el gráfico de línea")

# 5. Cambio de tipo sobre el mismo gráfico, sin menú de temas.
for idx in (3, 4, 5):
    r = RESULTADOS["5"][idx]
    if r.get("mostrar") != "grafico" or r.get("grafico_tipo") != "barras":
        falla(f"5: el cambio {idx} no dejó el gráfico en barras")
    if (r.get("opciones") or {}).get("items"):
        falla(f"5: el cambio {idx} mostró el menú de temas")

# 6. Conteo directo de clientes, sin menú de periodo ni botón de tabla.
for clave in ("d", "6"):
    r = RESULTADOS[clave][0]
    if (r.get("opciones") or {}).get("items"):
        falla(f"{clave}: pidió periodo para contar clientes")
    if "Mostrar tabla" in botones(r):
        falla(f"{clave}: botón de tabla para una sola fila")
    if r.get("total_filas") != 1:
        falla(f"{clave}: el conteo no devolvió una sola fila")

# 7. Clientes nuevos: pide periodo, explica la base y devuelve la LISTA.
for clave in ("e", "e2", "e3", "7"):
    pasos = RESULTADOS[clave]
    primero, final = pasos[0], pasos[-1]
    if (primero.get("opciones") or {}).get("items") != [
            "Hoy", "Esta semana", "Este mes",
            "Un mes específico (ej.: octubre)", "Todo el año",
            "Un rango de fechas (ej.: del 1 al 15 de noviembre)"]:
        falla(f"{clave}: no pidió el periodo con el menú correcto")
    if "clientes" not in (primero.get("respuesta") or "").lower():
        falla(f"{clave}: el periodo no nombra los clientes")
    txt = final.get("respuesta") or ""
    if "Ganaste" not in txt or "primera compra" not in txt or "01/11" not in txt:
        falla(f"{clave}: texto sin periodo/base: {txt}")
    esperadas = ["ruc_dni", "cliente", "fecha_primera_compra",
                 "comprobante", "monto_primera_compra", "total_comprado_periodo"]
    if final.get("columnas") != esperadas:
        falla(f"{clave}: columnas de clientes nuevos incorrectas: {final.get('columnas')}")
    if int(final.get("total_filas") or 0) < 1:
        falla(f"{clave}: la lista de clientes nuevos está vacía")
    if not any("tabla" in b.lower() for b in botones(final)):
        falla(f"{clave}: la lista de clientes nuevos debe ofrecer tabla")

print("\n" + "=" * 78)
print("✅ TODAS LAS SECUENCIAS Y ASSERTIONS PASARON")
print("=" * 78)
