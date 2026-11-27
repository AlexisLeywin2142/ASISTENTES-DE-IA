"""Verificación con test client de las secuencias exactas del usuario.

Incluye el reinicio: un pedido nuevo cancela la pregunta pendiente.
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
    get_connection, get_contexto_activo, vaciar_contexto,
)
from app_venin_web_new1.asistente.services import _es_pedido_nuevo_para_pendiente

setup_test_environment()

URL = "/api/asistente/consultar/"


def limpiar(usuario):
    vaciar_contexto(usuario.id)
    with get_connection() as conn:
        conn.execute(
            "UPDATE asistente_conversacion SET estado='cancelado' WHERE user_id=?",
            (usuario.id,),
        )
        conn.commit()


def mostrar(paso, pregunta, r):
    print(f"\n--- {paso}: {pregunta!r}")
    print(" respuesta:", r.get("respuesta", ""))
    print(" columnas :", r.get("columnas"))
    filas = r.get("filas") or []
    print(" filas    :", len(filas))
    for fila in filas[:6]:
        print("   ", fila)
    print(" mostrar  :", r.get("mostrar"), "| grafico:", r.get("grafico_tipo"))
    return r


def clientes(filas):
    """Devuelve los RUC/DNI o nombres de cliente de las filas."""
    cl = []
    for fila in filas:
        if fila:
            cl.append(str(fila[0]))
    return cl


def main():
    usuario = get_user_model().objects.filter(is_staff=False, is_active=True).first()
    if not usuario:
        raise SystemExit("No hay usuario no-admin de pruebas")
    cliente = Client()
    cliente.force_login(usuario)

    print("=" * 78)
    print("SECUENCIA 1: gráfico → clientes → nuevos → este mes → tabla → datos")
    print("=" * 78)
    limpiar(usuario)
    r1 = []
    for i, texto in enumerate((
        "Quiero hacer un gráfico",
        "3",
        "con los nuevos",
        "de este mes",
        "me puedes mostrar en tabla",
        "me pasas los datos nuevos de eso 5 cliente nuevos",
    ), 1):
        resp = cliente.post(URL, {"pregunta": texto}, content_type="application/json")
        data = resp.json()
        if resp.status_code != 200 or not data.get("success"):
            raise SystemExit(f"Paso {i}: HTTP {resp.status_code}: {data}")
        r1.append(mostrar(i, texto, data))

    # Los tres últimos pasos deben traer los mismos 5 clientes.
    base = [str(f[1]) for f in r1[3].get("filas") or []]
    tabla = [str(f[1]) for f in r1[4].get("filas") or []]
    datos = [str(f[1]) for f in r1[5].get("filas") or []]
    assert len(base) == 5, f"Paso 4: se esperaban 5 filas, hay {len(base)}"
    assert base == tabla == datos, (
        f"Los clientes cambiaron entre pasos:\n{base}\n{tabla}\n{datos}"
    )
    assert r1[3].get("columnas") == [
        "ruc_dni", "cliente", "fecha_primera_compra", "comprobante",
        "monto_primera_compra", "total_comprado_periodo",
    ], r1[3].get("columnas")
    assert r1[5].get("columnas") == [
        "ruc_dni", "cliente", "direccion", "telefono",
        "fecha_primera_compra", "monto_primera_compra",
    ], r1[5].get("columnas")
    assert r1[3].get("grafico_tipo") == "barras_h", r1[3].get("grafico_tipo")
    assert r1[3].get("tiene_grafico") is True, r1[3]
    assert "Ganaste 5 clientes nuevos" in r1[3]["respuesta"], r1[3]["respuesta"]
    _ta_cn = (get_contexto_activo(usuario.id) or {}).get("tema_activo") or {}
    assert _ta_cn.get("categoria") == "clientes_nuevos", _ta_cn.get("categoria")
    assert _ta_cn.get("sql"), "tema_activo sin SQL de la lista de clientes nuevos"
    assert _ta_cn.get("periodo") == "este mes", _ta_cn.get("periodo")
    assert _ta_cn.get("filtros", {}).get("sucursal_id") == 1, _ta_cn.get("filtros")

    print("\n" + "=" * 78)
    print("SECUENCIA 2: clientes que más compran → este mes → tabla → octubre")
    print("=" * 78)
    limpiar(usuario)
    r2 = []
    for i, texto in enumerate((
        "clientes que más compran",
        "este mes",
        "en tabla",
        "y esos cuánto compraron en octubre",
    ), 1):
        resp = cliente.post(URL, {"pregunta": texto}, content_type="application/json")
        data = resp.json()
        if resp.status_code != 200 or not data.get("success"):
            raise SystemExit(f"Paso {i}: HTTP {resp.status_code}: {data}")
        r2.append(mostrar(i, texto, data))

    ids_mes = [int(v) for v in r2[1].get("idclientes") or []]
    assert ids_mes, "El resultado del mes no guardó idclientes"
    ids_oct = [int(v) for v in r2[3].get("idclientes") or []]
    assert ids_oct, "El resultado de octubre no guardó idclientes"
    assert set(ids_mes) == set(ids_oct), f"Los clientes cambiaron: {ids_mes} vs {ids_oct}"
    # El turno 2 ("este mes") consume el pendiente de periodo y cae en el
    # historial por el fix previo de "gráfico → clientes"; el seguimiento de
    # octubre debe traer las mismas filas del resultado anterior, no las del mes.
    ids_tabla = []
    for fila in r2[2].get("filas") or []:
        if fila:
            ids_tabla.append(str(fila[1]))
    ids_pas4 = [str(f[1]) for f in r2[3].get("filas") or []]
    assert set(ids_tabla) == set(ids_pas4), (
        f"El paso 4 cambió de clientes: {ids_tabla} vs {ids_pas4}"
    )
    assert "octubre" in r2[3].get("periodo", "").lower(), r2[3].get("periodo")
    assert r2[3].get("fecha_inicio", "").startswith("2026-10"), r2[3].get("fecha_inicio")

    # Clasificación de frases: pedido nuevo vs. respuesta al menú.
    for frase in (
        "quiero hacer un gráfico", "hazme un gráfico", "quiero un reporte",
        "hazme un informe", "nueva consulta", "empecemos de nuevo", "otra cosa",
        "ventas de octubre", "cuántos clientes tengo",
    ):
        assert _es_pedido_nuevo_para_pendiente(frase), f"Debe reiniciar: {frase}"
    for frase in (
        "3", "este mes", "con los nuevos", "sí", "no", "en tabla",
        "los nuevos", "esos 5", "de este mes", "en barras", "sus datos",
        "me pasas los datos nuevos de eso 5 cliente nuevos",
        "y esos cuánto compraron en octubre",
    ):
        assert not _es_pedido_nuevo_para_pendiente(frase), f"No debe reiniciar: {frase}"

    print("\n" + "=" * 78)
    print("SECUENCIA 3: pedido nuevo cancela el periodo pendiente de clientes")
    print("=" * 78)
    limpiar(usuario)
    r3 = []
    for i, texto in enumerate((
        "Quiero hacer un gráfico",
        "3",
        "con los nuevos",
        "Quiero hacer un gráfico",
    ), 1):
        resp = cliente.post(URL, {"pregunta": texto}, content_type="application/json")
        data = resp.json()
        if resp.status_code != 200 or not data.get("success"):
            raise SystemExit(f"Paso {i}: HTTP {resp.status_code}: {data}")
        r3.append(mostrar(i, texto, data))

    _pend_antes = (get_contexto_activo(usuario.id) or {}).get("pregunta_pendiente") or ""
    assert _pend_antes, "El paso 3 debía dejar una pregunta pendiente"
    assert "periodo" in (r3[2].get("respuesta") or "").lower(), r3[2].get("respuesta")
    _txt_final = r3[-1].get("respuesta") or ""
    assert "¿De qué tema quieres el gráfico?" in _txt_final, _txt_final
    assert "¿De qué periodo quieres consultar los clientes?" not in _txt_final, _txt_final
    _items = (r3[-1].get("opciones") or {}).get("items") or []
    assert _items == [
        "Ventas", "Compras", "Clientes", "Productos e inventario",
        "Cobranzas (caja)", "Notas de crédito", "Proveedores",
    ], _items
    _pend_despues = (get_contexto_activo(usuario.id) or {}).get("pregunta_pendiente") or ""
    assert "intencion_grafico" in _pend_despues, _pend_despues

    print("\n✅ TODAS LAS SECUENCIAS PASARON")


if __name__ == "__main__":
    main()
