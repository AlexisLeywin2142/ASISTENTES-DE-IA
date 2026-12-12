"""Regresiones congeladas: verifica que los bugs corregidos no vuelvan a aparecer.
Uso: python reg_frozen.py
Requiere el servidor NOT corriendo; usa Django test client + force_login.
"""
import os
import sys
import json

import django

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "venin_web_new1.settings")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
django.setup()

from django.contrib.auth import get_user_model
from django.test import Client
from django.test.utils import setup_test_environment
from app_venin_web_new1.asistente.audit_logger import get_connection, vaciar_contexto

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
_ok = True


def post(cliente, frase):
    r = cliente.post(
        "/api/asistente/consultar/",
        {"pregunta": frase},
        content_type="application/json",
    )
    return r.json()


def check(nombre, cond, detalle=""):
    global _ok
    estado = PASS if cond else FAIL
    print(f"  {estado}  {nombre}" + (f"  ({detalle})" if detalle else ""))
    if not cond:
        _ok = False


setup_test_environment()


def setup_cliente():
    usuario = get_user_model().objects.filter(is_staff=False, is_active=True).first()
    assert usuario is not None, "No hay usuario no-staff activo"
    vaciar_contexto(usuario.id)
    with get_connection() as conn:
        conn.execute(
            "UPDATE asistente_conversacion SET estado='cancelado' WHERE user_id=?",
            (usuario.id,),
        )
        conn.commit()
    c = Client()
    c.force_login(usuario)
    return c


# ── Bug A: seguimiento de periodo «y en marzo de este año» ────────────────────
print("\n=== Bug A: seguimiento de periodo «y en marzo de este año» ===")
cl = setup_cliente()
post(cl, "cuanto vendimos en marzo de 2025")
r2 = post(cl, "y en marzo de este año")
ini = r2.get("columnas") or []
# La respuesta debe mencionar marzo y NO debe contener "01/01" (inicio de año)
respuesta_a = r2.get("respuesta") or ""
periodo_a = str(r2.get("titulo") or "") + respuesta_a
check("tipo_respuesta no es error",
      r2.get("success") is True,
      f"success={r2.get('success')}")
check("responde marzo (no todo 2026)",
      "marzo" in periodo_a.lower() or "03/2026" in periodo_a or "03/" in periodo_a,
      periodo_a[:120])
check("NO empieza en 01/01",
      "01/01" not in periodo_a,
      periodo_a[:120])

# ── Bug B: comparación «esta semana vs semana pasada» mismos días ─────────────
print("\n=== Bug B: «compara esta semana con la semana pasada» — mismos días ===")
cl2 = setup_cliente()
rb = post(cl2, "compara esta semana con la semana pasada")
from datetime import date, timedelta
hoy = date.today()
# Inicio de esta semana (lunes)
lunes = hoy - timedelta(days=hoy.weekday())
# La semana pasada debe terminar el mismo día de la semana que hoy
fin_b_esperado = (lunes - timedelta(days=7)) + timedelta(days=hoy.weekday())
fin_b_str = str(rb.get("fin_b") or rb.get("fin_b_comparado") or "")
check("success", rb.get("success") is True, f"success={rb.get('success')}")
check(f"fin_b = {fin_b_esperado} (mismo día semana pasada)",
      fin_b_str[:10] == str(fin_b_esperado),
      f"fin_b recibido={fin_b_str[:10]}")

print()
print("RESULTADO GLOBAL:", PASS if _ok else FAIL)
sys.exit(0 if _ok else 1)
