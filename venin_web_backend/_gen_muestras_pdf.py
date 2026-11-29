"""Genera PDFs de muestra con el test client de Django (force_login, sin contraseñas)."""
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "venin_web_new1.settings")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import django
django.setup()

from django.conf import settings
settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ["testserver"]

from django.contrib.auth.models import User
from django.test import Client
from app_venin_web_new1.asistente.audit_logger import vaciar_contexto

BASE = Path(__file__).resolve().parent.parent
DOCS = BASE / "docs" / "muestras"
DOCS.mkdir(parents=True, exist_ok=True)

user = User.objects.get(username="_regresion_test_")
vaciar_contexto(user.id)
client = Client()
client.force_login(user)

SEQS = [
    ("resumen", ["dame un resumen de las ventas de esta semana", "generar reporte en pdf"]),
    ("alertas", ["identifica productos sin stock o con stock bajo", "generar reporte en pdf"]),
]

for nombre, preguntas in SEQS:
    vaciar_contexto(user.id)
    for i, pregunta in enumerate(preguntas):
        resp = client.post("/api/asistente/consultar/", {"pregunta": pregunta},
                           content_type="application/json")
        data = resp.json()
        print(nombre, i, resp.status_code, data.get("tipo_respuesta"))
        if i == len(preguntas) - 1:
            pdf = data.get("pdf_nombre") or data.get("pdf_url")
            print("  pdf:", pdf)
            if pdf:
                from app_venin_web_new1.asistente.comun.archivos import get_exports_dir
                archivo = get_exports_dir() / (pdf if str(pdf).endswith(".pdf") else Path(str(pdf)).name)
                if archivo.exists():
                    destino = DOCS / f"{nombre}_muestra.pdf"
                    shutil.copy2(archivo, destino)
                    print("  guardado:", destino.name, destino.stat().st_size, "bytes")
                    # Verificar descarga HTTP real.
                    r = client.get(f"/api/asistente/descargar_pdf/{archivo.name}/")
                    print("  descarga HTTP:", r.status_code, r.get("Content-Type"))
