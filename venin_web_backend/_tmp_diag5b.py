import os, sys, json
from pathlib import Path
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "venin_web_new1.settings")
import django
django.setup()
from django.conf import settings
settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ["testserver"]
from django.test import Client
import test_regresion_asistente as T
from app_venin_web_new1.asistente.cerebros.periodos import _detectar_comparacion_libre
from app_venin_web_new1.asistente.cerebros.documentos import _json_leer

print("=== deteccion directa ===")
for q in ("compara 2025 con 2026", "compara este año con el año pasado",
          "compara 2025 con 2024"):
    print(q, "->", json.dumps(_detectar_comparacion_libre(q), ensure_ascii=False, default=str))

user = T.setup_usuario()
cli = Client()
cli.force_login(user)

def ask(pregunta, accion=None):
    body = {"pregunta": pregunta}
    if accion:
        body["accion"] = accion
    r = cli.post("/api/asistente/consultar/",
                 data=json.dumps(body), content_type="application/json")
    return r.json()

def show(label, d, keys):
    print("\n" + "=" * 20, label, "=" * 20)
    for k in keys:
        if k in d:
            v = d[k]
            if isinstance(v, (list, dict)):
                print(f"{k}: {json.dumps(v, ensure_ascii=False, default=str)[:1200]}")
            else:
                print(f"{k}: {v}")

try:
    print("\n\n### 1) compara 2025 con 2026 ###")
    d = ask("compara 2025 con 2026")
    show("inicial", d, ["tipo_respuesta", "respuesta", "inicio_a", "fin_a",
                        "inicio_b", "fin_b", "label_a", "label_b", "granularidad"])
    # simular la llamada del frontend (compararLibre)
    payload = json.dumps({
        "inicio_a": d.get("inicio_a"), "fin_a": d.get("fin_a"),
        "inicio_b": d.get("inicio_b"), "fin_b": d.get("fin_b"),
        "fin_b_comparado": d.get("fin_b_comparado"),
        "granularidad": d.get("granularidad"),
        "label_a": d.get("label_a"), "label_b": d.get("label_b"),
    })
    da = ask(payload, accion="comparar_libre")
    show("accion comparar_libre", da, ["success", "respuesta_texto",
                                       "granularidad", "tarjetas"])

    print("\n\n### 2) luego quiero un documento ###")
    d2 = ask("quiero un documento")
    show("documento", d2, ["tipo_respuesta", "respuesta", "titulo", "nombre",
                           "periodo", "columnas", "pregunta"])

    print("\n\n### 1b) compara este año con el año pasado ###")
    d = ask("compara este año con el año pasado")
    show("inicial", d, ["tipo_respuesta", "respuesta", "inicio_a", "fin_a",
                        "inicio_b", "fin_b", "label_a", "label_b", "granularidad"])

    print("\n\n### 3) cuanto vendimos en 2025 ###")
    d = ask("cuanto vendimos en 2025")
    show("consulta", d, ["tipo_respuesta", "respuesta", "tarjetas"])

    print("\n\n### 4) reporte de ventas de 2025 ###")
    d = ask("reporte de ventas de 2025")
    show("confirmacion", d, ["tipo_respuesta", "respuesta", "titulo", "pregunta"])
    from app_venin_web_new1.asistente.audit_logger import get_contexto_activo
    ta = (get_contexto_activo(user.id) or {}).get("tema_activo") or {}
    cfg = _json_leer(ta.get("doc_conf"))
    if isinstance(cfg, dict):
        print("cfg.descripcion_grafico:", cfg.get("descripcion_grafico"))
        g = cfg.get("grafico") or {}
        print("cfg.grafico.titulo:", g.get("titulo"))
        print("cfg.grafico.etiquetas:", json.dumps(g.get("etiquetas"), ensure_ascii=False))
        print("cfg.periodo:", cfg.get("periodo"))

    print("\n\n### 4b) reporte de ventas de 2026 (año en curso) ###")
    d = ask("reporte de ventas de 2026")
    ta = (get_contexto_activo(user.id) or {}).get("tema_activo") or {}
    cfg = _json_leer(ta.get("doc_conf"))
    if isinstance(cfg, dict):
        print("cfg.descripcion_grafico:", cfg.get("descripcion_grafico"))
        g = cfg.get("grafico") or {}
        print("cfg.grafico.titulo:", g.get("titulo"))
        print("cfg.grafico.etiquetas:", json.dumps(g.get("etiquetas"), ensure_ascii=False))

    print("\n\n### 5) ventas de noviembre 2026 -> ahora lo quiero del mes anterior ###")
    d = ask("ventas de noviembre 2026")
    show("noviembre", d, ["tipo_respuesta", "respuesta", "periodo",
                          "periodo_etiqueta", "fecha_inicio", "fecha_fin"])
    d = ask("ahora lo quiero del mes anterior")
    show("mes anterior", d, ["tipo_respuesta", "respuesta", "titulo", "periodo",
                             "periodo_etiqueta", "fecha_inicio", "fecha_fin",
                             "filas"])
finally:
    T.teardown_usuario(user)
