"""Verificación con test client de gráficos sobre el resultado activo.

Simula lo que consume el frontend: POST /api/asistente/consultar/ y revisión
de los campos que usan asistente.component.ts / .html para dibujar el chart.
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


def dibujable(r):
    """Emula la decisión de _buildGraficoDatos del frontend."""
    cols = [str(c).lower() for c in (r.get("columnas") or [])]
    filas = r.get("filas") or []
    if not cols or not isinstance(filas, list) or len(filas) < 2:
        return False
    cl = [c for c in cols]
    label_idx = next((i for i, c in enumerate(cl)
                      if any(k in c for k in ("fecha", "dia", "semana",
                                              "periodo", "mes"))), -1)
    if label_idx == -1:
        label_idx = next((i for i, c in enumerate(cl)
                          if any(k in c for k in (
                              "cliente", "linea", "producto", "articulo",
                              "sucursal", "categoria", "vendedor",
                              "proveedor"))), -1)
        if label_idx == -1:
            return False
    valor_idx = next((i for i, c in enumerate(cl)
                      if i != label_idx and any(k in c for k in (
                          "total_vendido", "total_comprado", "total",
                          "monto", "venta", "importe", "stock", "saldo",
                          "cantidad", "comprobante"))), -1)
    if valor_idx == -1:
        return False
    labels = [str(f[label_idx]) for f in filas
              if isinstance(f, (list, tuple)) and len(f) > label_idx]
    return any(s.strip() for s in labels)


def mostrar(paso, pregunta, r):
    print(f"\n--- {paso}: {pregunta!r}")
    print(" texto   :", r.get("respuesta", ""))
    print(" mostrar :", r.get("mostrar"), "| tiene_grafico:", r.get("tiene_grafico"))
    print(" tipo    :", r.get("grafico_tipo"))
    print(" columnas:", r.get("columnas"))
    print(" filas   :", len(r.get("filas") or []))
    print(" dibujable:", dibujable(r))
    return r


def consultar(cliente, texto):
    resp = cliente.post(URL, {"pregunta": texto}, content_type="application/json")
    data = resp.json()
    if resp.status_code != 200 or not data.get("success"):
        raise SystemExit(f"HTTP {resp.status_code}: {data}")
    return data


def main():
    usuario = get_user_model().objects.filter(is_staff=False, is_active=True).first()
    if not usuario:
        raise SystemExit("No hay usuario no-admin de pruebas")
    cliente = Client()
    cliente.force_login(usuario)

    print("=" * 78)
    print("a) clientes que más compran → este mes → pedido NUEVO de gráfico")
    print("=" * 78)
    limpiar(usuario)
    a1 = mostrar(1, "clientes que mas compran", consultar(cliente, "clientes que mas compran"))
    a2 = mostrar(2, "este mes", consultar(cliente, "este mes"))
    a3 = mostrar(3, "Quiero hacer un gráfico", consultar(cliente, "Quiero hacer un gráfico"))
    assert "¿De qué tema quieres el gráfico?" in a3["respuesta"], a3["respuesta"]
    _items = (a3.get("opciones") or {}).get("items") or []
    assert len(_items) == 7, _items

    print("\n" + "=" * 78)
    print("b) clientes que más compran → este mes → gráfico SOBRE el resultado")
    print("=" * 78)
    limpiar(usuario)
    consultar(cliente, "clientes que mas compran")
    b2 = mostrar(2, "este mes", consultar(cliente, "este mes"))
    b3 = mostrar(3, "agrégale un gráfico", consultar(cliente, "agrégale un gráfico"))
    assert b3.get("mostrar") in ("grafico", "tabla_grafico"), b3
    assert b3.get("tiene_grafico") is True, b3
    assert b3.get("grafico_tipo") == "barras_h", b3.get("grafico_tipo")
    assert dibujable(b3), b3
    assert "líneas" not in b3.get("respuesta", "").lower(), b3.get("respuesta")

    print("\n" + "=" * 78)
    print("c) como nos fue en noviembre → lo quiero en gráfico")
    print("=" * 78)
    limpiar(usuario)
    c1 = mostrar(1, "como nos fue en noviembre", consultar(cliente, "como nos fue en noviembre"))
    c2 = mostrar(2, "lo quiero en gráfico", consultar(cliente, "lo quiero en gráfico"))
    assert c2.get("tiene_grafico") is True, c2
    assert c2.get("grafico_tipo") in ("lineas", "barras", "barras_h"), c2.get("grafico_tipo")
    assert dibujable(c2), c2

    print("\n" + "=" * 78)
    print("d) reinicio: gráfico → 3 → con los nuevos → gráfico")
    print("=" * 78)
    limpiar(usuario)
    for i, texto in enumerate((
        "Quiero hacer un gráfico", "3", "con los nuevos",
        "Quiero hacer un gráfico",
    ), 1):
        r = mostrar(i, texto, consultar(cliente, texto))
    assert "¿De qué tema quieres el gráfico?" in r["respuesta"], r["respuesta"]
    assert (r.get("opciones") or {}).get("items"), r
    _pend = (get_contexto_activo(usuario.id) or {}).get("pregunta_pendiente") or ""
    assert "intencion_grafico" in _pend, _pend

    print("\n" + "=" * 78)
    print("e) lista de nombres + «y en línea» → barras horizontales con aviso")
    print("=" * 78)
    limpiar(usuario)
    consultar(cliente, "clientes que mas compran")
    consultar(cliente, "este mes")
    e3 = mostrar(3, "y en línea", consultar(cliente, "y en línea"))
    assert e3.get("tiene_grafico") is True, e3
    assert e3.get("grafico_tipo") == "barras_h", e3.get("grafico_tipo")
    assert "barras horizontales" in e3.get("respuesta", "").lower(), e3.get("respuesta")
    assert dibujable(e3), e3

    print("\n✅ TODOS LOS CASOS PASARON")


if __name__ == "__main__":
    main()
