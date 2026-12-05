"""Revierte SOLO los datos creados por seed_historico_2025_2026.py.

Uso (desde venin_web_backend):
    python scripts/borrar_seed_historico.py --confirmar

Lee scripts/seed_historico_ids.json y borra los IDs allí registrados:
primero los detalles (detfactu, detcompra, detcajaing) y luego las
cabeceras (factura, compras, ingreso). Además exige que el registro
pertenezca al prefijo SEED-HIST2025 para no tocar datos ajenos.
"""

import argparse
import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "venin_web_new1.settings")

import django  # noqa: E402

django.setup()

from django.db import transaction  # noqa: E402

from app_venin_web_new1.models import (  # noqa: E402
    Compras,
    DetCajaIng,
    Detcompra,
    Detfactu,
    Factura,
    Ingreso,
)

SEED = "SEED-HIST2025"
IDS_JSON = Path(__file__).resolve().parent / "seed_historico_ids.json"


def cargar_ids():
    if not IDS_JSON.exists():
        raise RuntimeError(f"No existe {IDS_JSON}. No hay nada que revertir.")
    datos = json.loads(IDS_JSON.read_text(encoding="utf-8"))
    if datos.get("seed") != SEED:
        raise RuntimeError("El JSON no corresponde a este seed")
    return datos


def main():
    parser = argparse.ArgumentParser(description="Borra SOLO los datos del seed histórico")
    parser.add_argument("--confirmar", action="store_true", help="Confirma el borrado")
    args = parser.parse_args()

    datos = cargar_ids()
    totales = {
        "detfactu": len(datos.get("detfactu", [])),
        "detcompra": len(datos.get("detcompra", [])),
        "detcajaing": len(datos.get("detcajaing", [])),
        "factura": len(datos.get("factura_venta", [])) + len(datos.get("factura_ncr", [])),
        "compras": len(datos.get("compras", [])),
        "ingreso": len(datos.get("ingreso", [])),
    }
    print("IDs registrados:", json.dumps(totales, ensure_ascii=False))
    if not args.confirmar:
        print("Vista previa: no se borra nada. Ejecuta con --confirmar para revertir.")
        return

    facturas = list(datos.get("factura_venta", [])) + list(datos.get("factura_ncr", []))
    with transaction.atomic():
        det_fact = Detfactu.objects.filter(
            id_det__in=datos.get("detfactu", []),
            idfactura__referencia__startswith=SEED,
        ).delete()[0]
        det_comp = Detcompra.objects.filter(
            id_det__in=datos.get("detcompra", []),
            idcompra__observa__startswith=SEED,
        ).delete()[0]
        det_caja = DetCajaIng.objects.filter(
            iddet__in=datos.get("detcajaing", []),
            idingreso__concepto__startswith=SEED,
        ).delete()[0]
        fact = Factura.objects.filter(
            idfactura__in=facturas, referencia__startswith=SEED
        ).delete()[0]
        comp = Compras.objects.filter(
            idcompra__in=datos.get("compras", []), observa__startswith=SEED
        ).delete()[0]
        ing = Ingreso.objects.filter(
            idingreso__in=datos.get("ingreso", []), concepto__startswith=SEED
        ).delete()[0]

    print("Borrados:")
    print(f"  detfactu={det_fact} detcompra={det_comp} detcajaing={det_caja}")
    print(f"  factura={fact} compras={comp} ingreso={ing}")
    sobrantes = (
        Factura.objects.filter(referencia__startswith=SEED).count()
        + Compras.objects.filter(observa__startswith=SEED).count()
        + Ingreso.objects.filter(concepto__startswith=SEED).count()
    )
    if sobrantes:
        print(f"ATENCION: quedan {sobrantes} registros con prefijo {SEED}.")
        sys.exit(1)
    print("Reversion completa: no queda ningun registro del seed.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
        sys.exit(1)
