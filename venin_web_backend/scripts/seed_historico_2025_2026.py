"""Datos de prueba históricos: 01/01/2025 .. 31/07/2026.

Genera ventas (factura + detfactu), notas de crédito (NCR), compras
(compras + detcompra) y cobranzas (ingreso + detcajaing) usando SOLO
clientes, artículos, proveedores, personal y sucursales que ya existen.

Uso (desde venin_web_backend):
    python scripts/seed_historico_2025_2026.py --simular
    python scripts/seed_historico_2025_2026.py

Reglas:
- Solo INSERT. No se modifica ni se borra ningún registro previo.
- Una transacción por mes: si un mes falla, se revierte ese mes y se detiene.
- Idempotente: si ya existen datos con el prefijo SEED-HIST2025, no inserta.
- Los IDs insertados se guardan en scripts/seed_historico_ids.json para que
  borrar_seed_historico.py pueda revertir SOLO lo creado aquí.
- Series de venta nuevas para no chocar correlativos con las actuales
  (FF01/BB01/FF02/BB02 ya están en uso): FH01/BH01 (Yura) y FH02/BH02 (Lima).
- Notas de crédito con serie FC01.
- Nada posterior al 31/07/2026 (desde agosto ya hay datos reales).
"""

import argparse
import json
import os
import random
import sys
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "venin_web_new1.settings")

import django  # noqa: E402

django.setup()

from django.db import transaction  # noqa: E402
from django.db.models import Sum  # noqa: E402

from app_venin_web_new1.models import (  # noqa: E402
    Articulos,
    Clientes,
    Compras,
    DetCajaIng,
    Detcompra,
    Detfactu,
    Factura,
    Ingreso,
    Personal,
    Proveedor,
    Sucursal,
)

SEED = "SEED-HIST2025"
DESDE = date(2025, 1, 1)
CORTE = date(2026, 7, 31)
FIN_VERIFICACION = date(2026, 11, 30)
CENTAVOS = Decimal("0.01")
MIL = Decimal("0.001")
IGV = Decimal("18.00")
FACTOR_IGV = Decimal("1.18")
TASA_IGV = Decimal("0.18")

SERIES_VENTA = {
    1: {"FAC": "FH01", "BOL": "BH01"},
    2: {"FAC": "FH02", "BOL": "BH02"},
}
SERIE_NCR = "FC01"
SERIE_COMPRA = "CH01"
MESES_ALTOS = {3, 4, 10, 11, 12}
IDS_JSON = Path(__file__).resolve().parent / "seed_historico_ids.json"


def d2(valor):
    return Decimal(valor).quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def d3(valor):
    return Decimal(valor).quantize(MIL, rounding=ROUND_HALF_UP)


def fmt_sol(valor):
    return f"S/ {Decimal(valor):,.2f}"


def fin_mes(anio, mes):
    return date(anio, mes, monthrange(anio, mes)[1])


def fin_mes_siguiente(anio, mes):
    if mes == 12:
        return fin_mes(anio + 1, 1)
    return fin_mes(anio, mes + 1)


def meses_objetivo():
    meses = []
    anio, mes = DESDE.year, DESDE.month
    while (anio, mes) <= (CORTE.year, CORTE.month):
        meses.append((anio, mes))
        mes += 1
        if mes == 13:
            anio, mes = anio + 1, 1
    return meses


def cargar_catalogos():
    sucursales = [
        s.idsucursal
        for s in Sucursal.objects.all().order_by("idsucursal")
        if Factura.objects.exclude(documen="NCR").filter(idsucursal_id=s.idsucursal).exists()
    ]
    clientes = list(Clientes.objects.all().order_by("idcliente"))
    articulos = list(
        Articulos.objects.filter(tipo="ART", valvta__gt=0)
        .select_related("unidad")
        .order_by("idproduct")
    )
    proveedores = list(Proveedor.objects.all().order_by("idprovee"))
    personal = list(
        Personal.objects.exclude(nombre__startswith="_").order_by("idpersonal")
    )
    if not sucursales:
        raise RuntimeError("No hay sucursales con ventas")
    if len(clientes) < 5 or len(articulos) < 5 or len(proveedores) < 3 or not personal:
        raise RuntimeError(
            f"Catálogos insuficientes: clientes={len(clientes)} articulos={len(articulos)} "
            f"proveedores={len(proveedores)} personal={len(personal)}"
        )

    vendedores = {}
    for sid in sucursales:
        propios = [p for p in personal if p.idsucursal_id == sid]
        vendedores[sid] = propios or personal

    precios_compra = {}
    for det in Detcompra.objects.order_by("id_det").values(
        "idproduct_id", "precio", "precioreal"
    ):
        if det["precio"]:
            precios_compra[det["idproduct_id"]] = det["precio"]
        elif det["precioreal"]:
            precios_compra[det["idproduct_id"]] = det["precioreal"]
    for articulo in articulos:
        if articulo.idproduct not in precios_compra:
            precios_compra[articulo.idproduct] = d2(
                (articulo.valvta or Decimal("60")) * Decimal("0.85")
            )

    # Pesos estables para que algunos clientes compren más que otros.
    rng_pesos = random.Random(7)
    pesos_clientes = [1 + (i % 5) + rng_pesos.randint(0, 2) for i in range(len(clientes))]

    return {
        "sucursales": sucursales,
        "clientes": clientes,
        "articulos": articulos,
        "proveedores": proveedores,
        "vendedores": vendedores,
        "precios_compra": precios_compra,
        "pesos_clientes": pesos_clientes,
    }


def cantidad_items(rng):
    return rng.choices([1, 2, 3, 4, 5], weights=[25, 35, 25, 10, 5], k=1)[0]


def linea_venta(rng, articulo):
    cantidad = Decimal(rng.randint(1, 8))
    valorunit = d2(articulo.valvta)
    preuni = d2(valorunit * FACTOR_IGV)
    impneto = d2(cantidad * valorunit)
    igvi = d2(impneto * TASA_IGV)
    impnetoct = d2(impneto + igvi)
    return {
        "idproduct": articulo.idproduct,
        "descrip": (articulo.nombre or "")[:150],
        "cantidad": cantidad,
        "valorunit": valorunit,
        "preuni": preuni,
        "impneto": impneto,
        "igvi": igvi,
        "impnetoct": impnetoct,
        "idunidad": articulo.unidad_id,
        "unidad": articulo.unidad.unidad if articulo.unidad_id else None,
    }


def nueva_venta(rng, anio, mes, sucursal_id, indice, documen, catalogo):
    articulos = catalogo["articulos"]
    cliente = rng.choices(
        catalogo["clientes"], weights=catalogo["pesos_clientes"], k=1
    )[0]
    vendedor = rng.choice(catalogo["vendedores"][sucursal_id])
    elegidos = rng.sample(articulos, k=min(cantidad_items(rng), len(articulos)))
    lineas = [linea_venta(rng, art) for art in elegidos]

    valorvta = d2(sum(l["impneto"] for l in lineas))
    igvt = d2(sum(l["igvi"] for l in lineas))
    total = d2(valorvta + igvt)

    fecha = date(anio, mes, rng.randint(1, monthrange(anio, mes)[1]))
    clasepago = "CRE" if rng.random() < 0.20 else "CON"
    if clasepago == "CON":
        estado_inicial = "CAN" if rng.random() < 0.85 else "EMI"
        saldo = Decimal("0.00")
        efectivo = total
        fvcto = fecha
    else:
        estado_inicial = "EMI"
        saldo = total
        efectivo = Decimal("0.00")
        fvcto = fecha + timedelta(days=30)

    return {
        "ref": f"{anio}-{mes:02d}-{sucursal_id}-{indice}",
        "sucursal_id": sucursal_id,
        "documen": documen,
        "serie": SERIES_VENTA[sucursal_id][documen],
        "numero": None,
        "fecha": fecha,
        "cliente_id": cliente.idcliente,
        "cliente_ruc": cliente.ruc,
        "cliente_dir": cliente.direccion,
        "vendedor_id": vendedor.idpersonal,
        "clasepago": clasepago,
        "estado_inicial": estado_inicial,
        "estado": estado_inicial,
        "saldo": saldo,
        "fvcto": fvcto,
        "efectivo": efectivo,
        "lineas": lineas,
        "valorvta": valorvta,
        "igvt": igvt,
        "total": total,
    }


def nueva_compra(rng, anio, mes, sucursal_id, indice, catalogo):
    articulos = catalogo["articulos"]
    proveedor = rng.choice(catalogo["proveedores"])
    n_items = rng.choices([1, 2, 3, 4], weights=[20, 40, 30, 10], k=1)[0]
    elegidos = rng.sample(articulos, k=min(n_items, len(articulos)))
    lineas = []
    valorcom = Decimal("0.000")
    total_igv = Decimal("0.000")
    total = Decimal("0.000")
    for art in elegidos:
        cantidad = Decimal(rng.randint(5, 40))
        precio = d3(catalogo["precios_compra"][art.idproduct])
        subtotal1 = d3(cantidad * precio)
        igv_linea = d3(subtotal1 * TASA_IGV)
        subtotal2 = d3(subtotal1 + igv_linea)
        lineas.append({
            "idproduct": art.idproduct,
            "cantidad": cantidad,
            "precio": precio,
            "subtotal1": subtotal1,
            "subtotal2": subtotal2,
            "igv_linea": igv_linea,
        })
        valorcom += subtotal1
        total_igv += igv_linea
        total += subtotal2

    clavepago = "CRE" if rng.random() < 0.20 else "CON"
    fecha = date(anio, mes, rng.randint(1, monthrange(anio, mes)[1]))
    return {
        "ref": f"c-{anio}-{mes:02d}-{sucursal_id}-{indice}",
        "sucursal_id": sucursal_id,
        "serie": SERIE_COMPRA,
        "numero": None,
        "fecha": fecha,
        "proveedor_id": proveedor.idprovee,
        "pago": clavepago,
        "estado": "CAN" if rng.random() < 0.80 else "EMI",
        "fvcto": fecha + timedelta(days=30) if clavepago == "CRE" else None,
        "lineas": lineas,
        "valorcom": d3(valorcom),
        "igv": d3(total_igv),
        "total": d3(total),
    }


def plan_mes(rng, anio, mes, catalogo, contadores):
    sucursales = catalogo["sucursales"]
    datos = {sid: {"ventas": [], "compras": [], "ncr": [], "cobranzas": []}
             for sid in sucursales}
    ventas_mes = []

    for sid in sucursales:
        n_ventas = (21 if mes in MESES_ALTOS else 18) + rng.randint(-2, 2)
        n_ventas = max(15, min(25, n_ventas))
        n_fac = int(round(n_ventas * 0.55))
        tipos = ["FAC"] * n_fac + ["BOL"] * (n_ventas - n_fac)
        rng.shuffle(tipos)
        for i, tipo in enumerate(tipos):
            venta = nueva_venta(rng, anio, mes, sid, i, tipo, catalogo)
            datos[sid]["ventas"].append(venta)
            ventas_mes.append(venta)

    # Numeración por serie en orden de fecha (los meses ya van en orden).
    for venta in sorted(ventas_mes, key=lambda v: (v["fecha"], v["ref"])):
        clave = (venta["documen"], venta["serie"])
        contadores[clave] = contadores.get(clave, 0) + 1
        venta["numero"] = f"{contadores[clave]:08d}"

    # Compras: 8 a 15 por mes, repartidas entre las sucursales.
    total_compras = rng.randint(8, 15)
    n_suc1 = max(3, min(total_compras - 3, int(round(total_compras * 0.55))))
    reparto = {sucursales[0]: n_suc1}
    reparto[sucursales[1]] = total_compras - n_suc1
    compras_mes = []
    for sid in sucursales:
        for i in range(reparto.get(sid, 0)):
            compra = nueva_compra(rng, anio, mes, sid, i, catalogo)
            datos[sid]["compras"].append(compra)
            compras_mes.append(compra)
    for compra in sorted(compras_mes, key=lambda c: (c["fecha"], c["ref"])):
        contadores[(compra["serie"], "COMPRA")] = contadores.get(
            (compra["serie"], "COMPRA"), 0
        ) + 1
        compra["numero"] = f"{contadores[(compra['serie'], 'COMPRA')]:08d}"

    # Notas de crédito: 0 a 2 por mes, pequeñas y sobre una venta del mes.
    n_ncr = rng.choices([0, 1, 2], weights=[25, 50, 25], k=1)[0]
    candidatos = [v for v in ventas_mes if v["lineas"]]
    rng.shuffle(candidatos)
    elegidos_ncr = []
    for venta in candidatos:
        if len(elegidos_ncr) >= n_ncr:
            break
        if any(e["sucursal_id"] == venta["sucursal_id"] for e in elegidos_ncr) and len(elegidos_ncr) < 2:
            # Preferir una nota por sucursal antes de repetir.
            alterna = [v for v in candidatos if v["sucursal_id"] != venta["sucursal_id"]]
            if alterna:
                continue
        elegidos_ncr.append(venta)

    ncr_mes = []
    for venta in elegidos_ncr:
        origen = venta["lineas"][-1]
        cantidad = Decimal("1")
        valorunit = origen["valorunit"]
        preuni = origen["preuni"]
        impneto = d2(cantidad * valorunit)
        igvi = d2(impneto * TASA_IGV)
        impnetoct = d2(impneto + igvi)
        fecha_ncr = min(venta["fecha"] + timedelta(days=rng.randint(0, 10)), fin_mes(anio, mes), CORTE)
        ncr = {
            "ref": f"ncr-{venta['ref']}",
            "origen_ref": venta["ref"],
            "sucursal_id": venta["sucursal_id"],
            "serie": SERIE_NCR,
            "numero": None,
            "fecha": fecha_ncr,
            "cliente_id": venta["cliente_id"],
            "vendedor_id": venta["vendedor_id"],
            "linea": {
                "idproduct": origen["idproduct"],
                "descrip": origen["descrip"],
                "cantidad": cantidad,
                "valorunit": valorunit,
                "preuni": preuni,
                "impneto": impneto,
                "igvi": igvi,
                "impnetoct": impnetoct,
                "idunidad": origen["idunidad"],
                "unidad": origen["unidad"],
            },
            "valorvta": impneto,
            "igvt": igvi,
            "total": impnetoct,
        }
        datos[venta["sucursal_id"]]["ncr"].append(ncr)
        ncr_mes.append(ncr)
    for ncr in sorted(ncr_mes, key=lambda n: (n["fecha"], n["ref"])):
        contadores[(SERIE_NCR, "NCR")] = contadores.get((SERIE_NCR, "NCR"), 0) + 1
        ncr["numero"] = f"{contadores[(SERIE_NCR, 'NCR')]:08d}"

    # Cobranzas: algunas ventas al crédito del mes, mismo mes o el siguiente.
    credito = [v for v in ventas_mes if v["clasepago"] == "CRE"]
    n_cobros = min(len(credito), rng.randint(2, 5))
    for venta in (rng.sample(credito, k=n_cobros) if n_cobros else []):
        saldo_anterior = d2(venta["saldo"])
        if saldo_anterior <= 0:
            continue
        fraccion = rng.choice([Decimal("1"), Decimal("0.4"), Decimal("0.5"), Decimal("0.6")])
        apagar = saldo_anterior if fraccion == 1 else d2(saldo_anterior * fraccion)
        if apagar <= 0:
            continue
        nuevo_saldo = d2(saldo_anterior - apagar)
        tope = min(fin_mes_siguiente(anio, mes), CORTE)
        fecha_cobro = min(venta["fecha"] + timedelta(days=rng.randint(3, 20)), tope)
        fecha_cobro = max(fecha_cobro, venta["fecha"])
        if nuevo_saldo == 0:
            venta["estado"] = "CAN"
        venta["saldo"] = nuevo_saldo
        datos[venta["sucursal_id"]]["cobranzas"].append({
            "origen_ref": venta["ref"],
            "fecha": fecha_cobro,
            "apagar": apagar,
            "saldo_anterior": saldo_anterior,
            "nuevo_saldo": nuevo_saldo,
        })

    return {"anio": anio, "mes": mes, "sucursales": datos}


def construir_plan(catalogo):
    rng = random.Random(20250101)
    contadores = {}
    return [plan_mes(rng, anio, mes, catalogo, contadores) for anio, mes in meses_objetivo()]


def resumen_plan(plan):
    filas = []
    for mes in plan:
        for sid, datos in mes["sucursales"].items():
            ventas = datos["ventas"]
            compras = datos["compras"]
            ncr = datos["ncr"]
            cobros = datos["cobranzas"]
            filas.append({
                "periodo": f"{mes['anio']}-{mes['mes']:02d}",
                "sucursal": sid,
                "ventas_n": len(ventas),
                "ventas_fac": sum(1 for v in ventas if v["documen"] == "FAC"),
                "ventas_bol": sum(1 for v in ventas if v["documen"] == "BOL"),
                "ventas_total": sum((v["total"] for v in ventas), Decimal("0")),
                "compras_n": len(compras),
                "compras_total": sum((c["total"] for c in compras), Decimal("0")),
                "ncr_n": len(ncr),
                "ncr_total": sum((n["total"] for n in ncr), Decimal("0")),
                "cobros_n": len(cobros),
                "cobros_total": sum((c["apagar"] for c in cobros), Decimal("0")),
            })
    return filas


def mostrar_simulacion(filas):
    print("\n=== SIMULACION (no inserta nada) ===")
    print(f"{'Mes':7} {'Suc':>3} {'Ventas':>6} {'FAC':>4} {'BOL':>4} "
          f"{'Total ventas':>14} {'Compras':>7} {'Total compras':>15} "
          f"{'NC':>3} {'Total NC':>11} {'Cobros':>6} {'Cobrado':>13}")
    for f in filas:
        print(f"{f['periodo']:7} {f['sucursal']:>3} {f['ventas_n']:>6} "
              f"{f['ventas_fac']:>4} {f['ventas_bol']:>4} "
              f"{fmt_sol(f['ventas_total']):>14} {f['compras_n']:>7} "
              f"{fmt_sol(f['compras_total']):>15} {f['ncr_n']:>3} "
              f"{fmt_sol(f['ncr_total']):>11} {f['cobros_n']:>6} "
              f"{fmt_sol(f['cobros_total']):>13}")

    print("\n=== Totales por año ===")
    for anio in (2025, 2026):
        propias = [f for f in filas if f["periodo"].startswith(str(anio))]
        print(f"{anio}: ventas {sum(f['ventas_n'] for f in propias):,} "
              f"({fmt_sol(sum((f['ventas_total'] for f in propias), Decimal('0')))}) | "
              f"compras {sum(f['compras_n'] for f in propias):,} "
              f"({fmt_sol(sum((f['compras_total'] for f in propias), Decimal('0')))}) | "
              f"NC {sum(f['ncr_n'] for f in propias):,} "
              f"({fmt_sol(sum((f['ncr_total'] for f in propias), Decimal('0')))}) | "
              f"cobros {sum(f['cobros_n'] for f in propias):,} "
              f"({fmt_sol(sum((f['cobros_total'] for f in propias), Decimal('0')))})")

    print(f"\nGlobal: ventas {sum(f['ventas_n'] for f in filas):,} "
          f"({fmt_sol(sum((f['ventas_total'] for f in filas), Decimal('0')))}) | "
          f"compras {sum(f['compras_n'] for f in filas):,} "
          f"({fmt_sol(sum((f['compras_total'] for f in filas), Decimal('0')))}) | "
          f"NC {sum(f['ncr_n'] for f in filas):,} | "
          f"cobros {sum(f['cobros_n'] for f in filas):,}")
    print("Series de venta:", SERIES_VENTA, "| NCR:", SERIE_NCR, "| compras:", SERIE_COMPRA)


def ya_existe_seed():
    return (
        Factura.objects.filter(referencia__startswith=SEED).exists()
        or Compras.objects.filter(observa__startswith=SEED).exists()
        or Ingreso.objects.filter(concepto__startswith=SEED).exists()
    )


def snapshot_meses(meses):
    snap = {}
    for anio, mes in meses:
        ventas = Factura.objects.exclude(documen="NCR").filter(
            fecha__year=anio, fecha__month=mes
        )
        compras = Compras.objects.filter(fecemi__year=anio, fecemi__month=mes)
        snap[f"{anio}-{mes:02d}"] = {
            "ventas_n": ventas.count(),
            "ventas_total": str(ventas.aggregate(s=Sum("total"))["s"] or 0),
            "compras_n": compras.count(),
            "compras_total": str(compras.aggregate(s=Sum("total"))["s"] or 0),
        }
    return snap


def guardar_ids(track):
    IDS_JSON.write_text(
        json.dumps(track, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def insertar_venta(venta, track, refs):
    factura = Factura.objects.create(
        serie=venta["serie"],
        numero=venta["numero"],
        fecha=venta["fecha"],
        fvcto=venta["fvcto"],
        moneda="PEN",
        tcambio=Decimal("1.000"),
        idsucursal_id=venta["sucursal_id"],
        idvende_id=venta["vendedor_id"],
        idcliente_id=venta["cliente_id"],
        documen=venta["documen"],
        clasepago=venta["clasepago"],
        estado=venta["estado_inicial"],
        igv=IGV,
        valorvta=venta["valorvta"],
        igvt=venta["igvt"],
        total=venta["total"],
        totalfactu=venta["total"],
        efectivo=venta["efectivo"],
        saldo=venta["saldo"],
        ruc=venta["cliente_ruc"],
        direccion=venta["cliente_dir"],
        referencia=f"{SEED} {venta['serie']}-{venta['numero']}"[:100],
        habilitado=None,
    )
    track["factura_venta"].append(factura.idfactura)
    refs[venta["ref"]] = factura
    for item, linea in enumerate(venta["lineas"], start=1):
        detalle = Detfactu.objects.create(
            idfactura=factura,
            idproduct_id=linea["idproduct"],
            item=item,
            cantidad=linea["cantidad"],
            valorunit=linea["valorunit"],
            preuni=linea["preuni"],
            igv=IGV,
            descrip=linea["descrip"],
            impneto=linea["impneto"],
            igvi=linea["igvi"],
            impnetoct=linea["impnetoct"],
            unidad=linea["unidad"],
            idunidad_id=linea["idunidad"],
            afectoigv="S",
            descuento=Decimal("0"),
            totdscto=Decimal("0"),
        )
        track["detfactu"].append(detalle.id_det)


def insertar_ncr(ncr, track, refs):
    origen = refs[ncr["origen_ref"]]
    nota = Factura.objects.create(
        serie=ncr["serie"],
        numero=ncr["numero"],
        fecha=ncr["fecha"],
        moneda="PEN",
        tcambio=Decimal("1.000"),
        idsucursal_id=ncr["sucursal_id"],
        idvende_id=ncr["vendedor_id"],
        idcliente_id=ncr["cliente_id"],
        documen="NCR",
        clasepago="CON",
        estado="EMI",
        igv=IGV,
        valorvta=ncr["valorvta"],
        igvt=ncr["igvt"],
        total=ncr["total"],
        totalfactu=ncr["total"],
        efectivo=ncr["total"],
        saldo=Decimal("0"),
        cdoc=origen.documen,
        cserie=origen.serie,
        cnumero=origen.numero,
        cfecha=origen.fecha,
        referencia=f"{SEED}-NCR {ncr['serie']}-{ncr['numero']} orig {origen.serie}-{origen.numero}"[:100],
        motivonota="Devolucion parcial - datos de prueba"[:100],
        habilitado=False,
    )
    track["factura_ncr"].append(nota.idfactura)
    linea = ncr["linea"]
    detalle = Detfactu.objects.create(
        idfactura=nota,
        idproduct_id=linea["idproduct"],
        item=1,
        cantidad=linea["cantidad"],
        valorunit=linea["valorunit"],
        preuni=linea["preuni"],
        igv=IGV,
        descrip=linea["descrip"],
        impneto=linea["impneto"],
        igvi=linea["igvi"],
        impnetoct=linea["impnetoct"],
        unidad=linea["unidad"],
        idunidad_id=linea["idunidad"],
        afectoigv="S",
        descuento=Decimal("0"),
        totdscto=Decimal("0"),
    )
    track["detfactu"].append(detalle.id_det)


def insertar_compra(compra, track):
    cabecera = Compras.objects.create(
        documento="FAC",
        serie=compra["serie"],
        numero=compra["numero"],
        idprovee_id=compra["proveedor_id"],
        fecemi=compra["fecha"],
        fectra=compra["fecha"],
        fvcto=compra["fvcto"],
        estado=compra["estado"],
        pago=compra["pago"],
        moneda="PEN",
        tcambio=Decimal("1.000"),
        idsucursal_id=compra["sucursal_id"],
        valorcom=compra["valorcom"],
        igv=compra["igv"],
        total=compra["total"],
        observa=f"{SEED}-C{compra['numero']}"[:50],
        habilitado=None,
    )
    track["compras"].append(cabecera.idcompra)
    for item, linea in enumerate(compra["lineas"], start=1):
        detalle = Detcompra.objects.create(
            idcompra=cabecera,
            idproduct_id=linea["idproduct"],
            item=item,
            cantidad=linea["cantidad"],
            precio=linea["precio"],
            neto=linea["precio"],
            igv=IGV,
            igv_unit=linea["igv_linea"],
            precioreal=d3(linea["precio"] * FACTOR_IGV),
            preciobrut=d3(linea["precio"] * FACTOR_IGV),
            afectoigv="S",
            subtotal1=linea["subtotal1"],
            subtotal2=linea["subtotal2"],
        )
        track["detcompra"].append(detalle.id_det)


def insertar_cobranza(cobranza, track, refs):
    factura = refs[cobranza["origen_ref"]]
    ingreso = Ingreso.objects.create(
        concepto=f"{SEED}-Cobranza {factura.serie}-{factura.numero}"[:50],
        total=cobranza["apagar"],
        fecha=cobranza["fecha"],
        hora=time(9 + (factura.idfactura % 8), (factura.idfactura * 7) % 60),
        estado="EMI",
        moneda="PEN",
        tcambio=Decimal("1.000"),
        idcliente_id=factura.idcliente_id,
        idsucursal_id=factura.idsucursal_id,
        importe=cobranza["apagar"],
        formapago="10",
        habilitado=False,
    )
    track["ingreso"].append(ingreso.idingreso)
    detalle = DetCajaIng.objects.create(
        tipodoc="1",
        apagar=cobranza["apagar"],
        saldo=cobranza["saldo_anterior"],
        nue_saldo=cobranza["nuevo_saldo"],
        idfactura=factura,
        idingreso=ingreso,
    )
    track["detcajaing"].append(detalle.iddet)
    factura.saldo = cobranza["nuevo_saldo"]
    campos = ["saldo"]
    if cobranza["nuevo_saldo"] == 0:
        factura.estado = "CAN"
        campos.append("estado")
    factura.save(update_fields=campos)


def insertar_plan(plan):
    track = {
        "seed": SEED,
        "generado": datetime.now().isoformat(timespec="seconds"),
        "rango": [DESDE.isoformat(), CORTE.isoformat()],
        "factura_venta": [],
        "factura_ncr": [],
        "detfactu": [],
        "compras": [],
        "detcompra": [],
        "ingreso": [],
        "detcajaing": [],
    }
    meses_antes = [(2026, m) for m in range(8, 12)]
    antes = snapshot_meses(meses_antes)

    for numero_mes, mes in enumerate(plan, start=1):
        etiqueta = f"{mes['anio']}-{mes['mes']:02d}"
        print(f"[{numero_mes:02d}/{len(plan)}] Insertando {etiqueta} ...", end=" ", flush=True)
        refs = {}
        nuevo = {k: [] for k in track if isinstance(track[k], list)}
        try:
            with transaction.atomic():
                for sid, datos in mes["sucursales"].items():
                    for venta in datos["ventas"]:
                        insertar_venta(venta, nuevo, refs)
                    for ncr in datos["ncr"]:
                        insertar_ncr(ncr, nuevo, refs)
                    for cobranza in datos["cobranzas"]:
                        insertar_cobranza(cobranza, nuevo, refs)
                    for compra in datos["compras"]:
                        insertar_compra(compra, nuevo)
        except Exception as exc:
            print("ERROR")
            print(f"Rollback del mes {etiqueta}: {type(exc).__name__}: {exc}")
            print("Los meses anteriores ya confirmados se conservan en el JSON.")
            raise
        for clave, valores in nuevo.items():
            track[clave].extend(valores)
        guardar_ids(track)
        print(
            f"OK ventas={len(nuevo['factura_venta'])} NC={len(nuevo['factura_ncr'])} "
            f"compras={len(nuevo['compras'])} cobros={len(nuevo['ingreso'])}"
        )

    despues = snapshot_meses(meses_antes)
    print("\n=== Control de meses existentes (ago-nov 2026) ===")
    print("Antes:  ", json.dumps(antes, ensure_ascii=False))
    print("Despues:", json.dumps(despues, ensure_ascii=False))
    if antes != despues:
        raise RuntimeError("Cambiaron los totales de agosto-noviembre 2026")
    print("Agosto-noviembre 2026: SIN CAMBIOS")
    print("IDs guardados en:", IDS_JSON)
    return track


def resumen_bd():
    print("\n=== Verificacion en BD (2025-01 .. 2026-11) ===")
    print(f"{'Mes':7} {'Ventas':>7} {'Total ventas':>15} {'Compras':>8} {'Total compras':>16}")
    for anio, mes in meses_objetivo() + [(2026, m) for m in range(8, 12)]:
        ventas = Factura.objects.exclude(documen="NCR").filter(
            fecha__year=anio, fecha__month=mes
        )
        compras = Compras.objects.filter(fecemi__year=anio, fecemi__month=mes)
        print(f"{anio}-{mes:02d} {ventas.count():>7} "
              f"{fmt_sol(ventas.aggregate(s=Sum('total'))['s'] or 0):>15} "
              f"{compras.count():>8} "
              f"{fmt_sol(compras.aggregate(s=Sum('total'))['s'] or 0):>16}")

    print("\n=== Totales del seed por año ===")
    for anio in (2025, 2026):
        hasta = CORTE if anio == 2026 else date(anio, 12, 31)
        ventas = Factura.objects.filter(
            referencia__startswith=SEED, fecha__range=(date(anio, 1, 1), hasta)
        ).exclude(documen="NCR")
        compras = Compras.objects.filter(
            observa__startswith=SEED, fecemi__range=(date(anio, 1, 1), hasta)
        )
        print(f"{anio}: ventas {ventas.count()} "
              f"({fmt_sol(ventas.aggregate(s=Sum('total'))['s'] or 0)}) | "
              f"compras {compras.count()} "
              f"({fmt_sol(compras.aggregate(s=Sum('total'))['s'] or 0)})")


def validar_seed():
    print("\n=== Validaciones ===")
    ventas = Factura.objects.filter(referencia__startswith=SEED).exclude(documen="NCR")
    notas = Factura.objects.filter(documen="NCR", referencia__startswith=SEED)
    compras = Compras.objects.filter(observa__startswith=SEED)
    cobros = Ingreso.objects.filter(concepto__startswith=SEED)

    if ventas.filter(fecha__gt=CORTE).exists():
        raise RuntimeError("Hay ventas del seed posteriores al 31/07/2026")
    if notas.filter(fecha__gt=CORTE).exists() or compras.filter(fecemi__gt=CORTE).exists():
        raise RuntimeError("Hay NC/compras del seed posteriores al 31/07/2026")
    print("Fechas: ninguna posterior al 31/07/2026")

    # Se compara (documen, serie, numero): NCR y FAC pueden compartir serie
    # porque llevan numeración independiente.
    pares = list(Factura.objects.values_list("documen", "serie", "numero"))
    if len(pares) != len(set(pares)):
        raise RuntimeError("Hay correlativos (documen, serie, numero) duplicados en factura")
    print("Correlativos factura: sin duplicados")

    incoherentes = []
    for factura in ventas:
        suma = Detfactu.objects.filter(idfactura=factura).aggregate(
            imp=Sum("impneto"), igv=Sum("igvi")
        )
        if d2(suma["imp"] or 0) != d2(factura.valorvta or 0):
            incoherentes.append(factura.idfactura)
    if incoherentes:
        raise RuntimeError(f"Facturas con valorvta incoherente: {incoherentes[:10]}")
    print("Ventas: valorvta = suma de impneto")

    if cobros.exists():
        for det in DetCajaIng.objects.filter(idingreso__concepto__startswith=SEED).select_related("idfactura"):
            if det.apagar > det.saldo:
                raise RuntimeError(f"Cobranza mayor al saldo en detcajaing {det.iddet}")
    print("Cobranzas: importe <= saldo")

    print("Ventas seed:", ventas.count(), "| NC seed:", notas.count(),
          "| Compras seed:", compras.count(), "| Cobros seed:", cobros.count())


def main():
    parser = argparse.ArgumentParser(description="Seed histórico 2025-01 a 2026-07")
    parser.add_argument("--simular", action="store_true", help="No inserta; solo muestra el plan")
    args = parser.parse_args()

    catalogo = cargar_catalogos()
    plan = construir_plan(catalogo)
    filas = resumen_plan(plan)
    mostrar_simulacion(filas)

    if args.simular:
        print("\nModo simulacion: no se inserto nada.")
        return

    if ya_existe_seed():
        print(f"\nYa existen datos con el prefijo {SEED}. No se inserta nada.")
        print("Para regenerar, ejecuta primero scripts/borrar_seed_historico.py --confirmar")
        return

    print("\n=== Insercion real ===")
    insertar_plan(plan)
    resumen_bd()
    validar_seed()
    print("\nLISTO: datos historicos insertados.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nERROR: {type(exc).__name__}: {exc}")
        sys.exit(1)
