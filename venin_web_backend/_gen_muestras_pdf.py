"""Genera PDFs de muestra con el test client de Django (force_login, sin contraseñas)."""
import os
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "venin_web_new1.settings")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import django
django.setup()

from django.conf import settings
settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ["testserver"]

from django.contrib.auth.models import User
from django.test import Client
from app_venin_web_new1.asistente.audit_logger import vaciar_contexto

# Se reutiliza el mock determinista de la regresión para no depender de Gemini.
import test_regresion_asistente as _tr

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
    # PDFs tipados: reutilizan los datos reales ya mostrados en el chat.
    ("listado", ["muestrame todas las facturas de este mes", "en pdf"]),
    ("comparativo", ["compara las ventas de este mes con el mes pasado", "en pdf"]),
    ("ranking", ["productos mas vendidos de este mes", "en pdf"]),
    ("ranking_verde", ["productos mas vendidos de este mes", "en pdf",
                       "cambia el titulo a Top productos de noviembre",
                       "cambia el color a verde"]),
    # Reporte de ventas con el diseño nuevo de reportes_pdf/.
    ("ventas", ["como nos fue este mes", "en pdf", "1"]),
]

with patch("app_venin_web_new1.asistente.services.call_gemini",
           side_effect=_tr._gemini_mock):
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
                        if nombre == "ventas":
                            import pdfplumber
                            pdf_doc = pdfplumber.open(destino)
                            try:
                                paginas = len(pdf_doc.pages)
                                texto = "\n".join(
                                    pagina.extract_text() or ""
                                    for pagina in pdf_doc.pages)
                            finally:
                                pdf_doc.close()
                            print("  paginas:", paginas,
                                  "| Pág. 1 de 1:", "Pág. 1 de 1" in texto,
                                  "| barra 1,162:", "1,162" in texto)
                            assert paginas == 1, "el PDF de ventas debe caber en 1 página"
                            assert "Pág. 1 de 1" in texto
                            assert "1,162" in texto, "las barras deben usar coma de miles"

# Muestra del Excel de ventas: montos numéricos, fechas reales y hoja Resumen.
with patch("app_venin_web_new1.asistente.services.call_gemini",
           side_effect=_tr._gemini_mock):
    vaciar_contexto(user.id)
    for pregunta in ("puedes hacer un reporte en excel de ventas de este mes", "si"):
        resp = client.post("/api/asistente/consultar/", {"pregunta": pregunta},
                           content_type="application/json")
        data = resp.json()
        print("ventas_excel", pregunta, resp.status_code, data.get("tipo_respuesta"))
    excel = data.get("excel_nombre") or data.get("excel_url")
    print("  excel:", excel)
    if excel:
        from app_venin_web_new1.asistente.comun.archivos import get_exports_dir
        archivo = get_exports_dir() / (excel if str(excel).endswith(".xlsx") else Path(str(excel)).name)
        if archivo.exists():
            destino = DOCS / "ventas_muestra.xlsx"
            shutil.copy2(archivo, destino)
            print("  guardado:", destino.name, destino.stat().st_size, "bytes")
            r = client.get(f"/api/asistente/descargar/{archivo.name}/")
            print("  descarga HTTP:", r.status_code, r.get("Content-Type"))
            r = client.get(f"/api/asistente/vista_previa_excel/{archivo.name}/")
            vista = r.json()
            filas_preview = vista.get("filas") or []
            print("  vista previa HTTP:", r.status_code,
                  vista.get("columnas"), len(filas_preview))
            assert len(filas_preview) <= 50, "la vista previa muestra máximo 50 filas"

            from openpyxl import load_workbook
            wb = load_workbook(destino, data_only=False)
            ws = wb["Ventas"]
            print("  encabezados:", [ws.cell(row=7, column=c).value for c in range(1, 6)])
            tipos = [type(ws.cell(row=f, column=5).value).__name__ for f in range(8, 12)]
            print("  montos numéricos:", tipos)
            print("  fecha real:", type(ws.cell(row=8, column=1).value).__name__)
            numero = ws.cell(row=8, column=4).value
            print("  número texto:", numero, type(numero).__name__)
            print("  hojas:", wb.sheetnames,
                  "gráficos:", len(getattr(wb["Resumen"], "_charts", [])))
            celda_total = ws.cell(row=ws.max_row, column=5)
            formula = str(celda_total.value or "")
            print("  fórmula TOTAL:", formula,
                  "| negrita:", celda_total.font.bold,
                  "| formato:", celda_total.number_format)
            assert [ws.cell(row=7, column=c).value for c in range(1, 6)] == [
                "Fecha", "Comprobante", "Serie", "Número", "Total"]
            assert formula.startswith("=SUM("), "la fórmula debe usar SUM en inglés"
            assert "=SUMA(" not in formula
            assert celda_total.font.bold
            assert celda_total.number_format == '"S/ "#,##0.00'
            assert isinstance(numero, str) and numero, "Número debe conservarse como texto"
            wb.close()
