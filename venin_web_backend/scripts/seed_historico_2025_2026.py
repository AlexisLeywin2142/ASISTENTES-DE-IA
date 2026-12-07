"""Datos de prueba históricos: 01/01/2025 .. 31/07/2026 (extiende si no hay reales).

Genera ventas (factura + detfactu), notas de crédito (NCR), compras
(compras + detcompra) y cobranzas (ingreso + detcajaing) usando SOLO
clientes, artículos, proveedores, personal y sucursales que ya existen.

Mejoras vs versión anterior:
- Ventas en el 75-90 % de los días hábiles (lun-sáb). Domingos esporádicos.
- 2-10 comprobantes por día activo, con montos variados (chica/media/grande).
- Estacionalidad: más ventas en dic, mar, jul. Menos en feb.
- Crecimiento 5-15 % en 2026 respecto a 2025.
- Variedad de clientes, productos y vendedores por día.
- No inserta en días que ya tienen datos reales.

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
- Nada posterior al 31/07/2026 en el modo normal.
- Modo --completar: llena los días vacíos de agosto a diciembre 2026
  (solo salta los DÍAS que ya tienen datos reales, no el mes completo).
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

from django.db import connection, transaction  # noqa: E402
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
CORTE = date(2026, 7, 31)          # límite del seed normal (fase 1)
CORTE_COMPLETAR = date(2026, 12, 30)  # límite del seed completar (fase 2)
FIN_VERIFICACION = date(2026, 11, 30)

# Totales vendidos ago-dic 2025 (consultados en BD) para calcular el objetivo del boost
TOTAL_2025_AGO_DIC = {
    8:  Decimal("141606.39"),
    9:  Decimal("158337.27"),
    10: Decimal("181098.15"),
    11: Decimal("166447.61"),
    12: Decimal("257194.32"),
}
CRECIMIENTO_OBJETIVO = Decimal("1.10")  # objetivo: ~10 % encima de 2025 (rango 5-15 %)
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
IDS_JSON = Path(__file__).resolve().parent / "seed_historico_ids.json"

# ── Estacionalidad mensual (1.0 = normal) ──────────────────────────────────────
# Dic=navidad, Mar=campaña escolar, Jul=fiestas patrias. Feb=lento.
ESTACIONALIDAD = {
    1: 0.88,  # Enero: post-navidad
    2: 0.72,  # Febrero: más lento del año
    3: 1.12,  # Marzo: campaña escolar
    4: 1.00,
    5: 0.98,
    6: 0.93,
    7: 1.08,  # Julio: fiestas patrias
    8: 1.00,
    9: 0.93,
    10: 1.05,
    11: 1.10,
    12: 1.30,  # Diciembre: campaña navideña
}

# Crecimiento interanual: 5-15 % más en 2026
CRECIMIENTO_MIN = 1.05
CRECIMIENTO_MAX = 1.15

# Probabilidad de día activo según tipo de día
PROB_ACTIVO_LABORAL = 0.87   # Lun-Vie
PROB_ACTIVO_SABADO = 0.78    # Sábado
PROB_ACTIVO_DOMINGO = 0.10   # Domingo (esporádico)

# Rango de comprobantes por día activo (antes de aplicar factor)
RANGO_COMP_LABORAL = (2, 10)
RANGO_COMP_SABADO = (2, 7)
RANGO_COMP_DOMINGO = (1, 3)
COMP_MAX_DIA = 15  # tope absoluto por día × sucursal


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

    # Pesos estables: algunos clientes compran más que otros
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


def dias_con_datos_reales(anio, mes):
    """Días del mes que ya tienen datos reales (no-seed) en factura."""
    inicio = date(anio, mes, 1).isoformat()
    fin = fin_mes(anio, mes).isoformat()
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT DAY(fecha)
            FROM factura
            WHERE fecha BETWEEN %s AND %s
              AND documen != 'NCR'
              AND (referencia IS NULL OR referencia NOT LIKE %s)
            """,
            [inicio, fin, "SEED-HIST2025%"],
        )
        return {row[0] for row in cur.fetchall()}


def dias_con_cualquier_venta(anio, mes):
    """Días del mes con CUALQUIER venta (real o seed). Se usa en --completar para
    no duplicar seed en meses ago-nov que ya fueron sembrados parcialmente."""
    inicio = date(anio, mes, 1).isoformat()
    fin = fin_mes(anio, mes).isoformat()
    with connection.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT DAY(fecha) FROM factura "
            "WHERE fecha BETWEEN %s AND %s AND documen != 'NCR'",
            [inicio, fin],
        )
        return {row[0] for row in cur.fetchall()}


def dias_con_venta_por_sucursal(anio, mes):
    """Días del mes con CUALQUIER venta, desglosados por sucursal.
    Retorna {idsucursal: set_of_days}. Usado en --completar para dic,
    donde una sucursal puede tener un día y otra no."""
    inicio = date(anio, mes, 1).isoformat()
    fin = fin_mes(anio, mes).isoformat()
    with connection.cursor() as cur:
        cur.execute(
            "SELECT idsucursal, DAY(fecha) FROM factura "
            "WHERE fecha BETWEEN %s AND %s AND documen != 'NCR'",
            [inicio, fin],
        )
        result = {}
        for sid, dia in cur.fetchall():
            result.setdefault(sid, set()).add(dia)
    return result


def dias_con_null_ref(anio, mes):
    """Días del mes con facturas de referencia NULL (seed previo no rastreado).
    El modo --boost salta solo estos días para no alterar datos no gestionados."""
    inicio = date(anio, mes, 1).isoformat()
    fin = fin_mes(anio, mes).isoformat()
    with connection.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT DAY(fecha) FROM factura "
            "WHERE fecha BETWEEN %s AND %s AND documen != 'NCR' AND referencia IS NULL",
            [inicio, fin],
        )
        return {row[0] for row in cur.fetchall()}


def linea_venta(rng, articulo, qty_max=8):
    cantidad = Decimal(rng.randint(1, qty_max))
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


def nueva_venta(rng, anio, mes, dia, sucursal_id, indice, documen, catalogo, tipo="media"):
    """
    Crea una venta para la fecha exacta (anio, mes, dia).
    tipo: 'chica' (1 item, montos bajos), 'media' (2-3 items), 'grande' (3-5 items, más cantidad).
    """
    articulos = catalogo["articulos"]
    cliente = rng.choices(catalogo["clientes"], weights=catalogo["pesos_clientes"], k=1)[0]
    vendedor = rng.choice(catalogo["vendedores"][sucursal_id])

    if tipo == "chica":
        n_items = 1
        qty_max = 2
    elif tipo == "grande":
        n_items = rng.choices([3, 4, 5], weights=[40, 35, 25], k=1)[0]
        qty_max = 10
    else:  # media
        n_items = rng.choices([2, 3], weights=[60, 40], k=1)[0]
        qty_max = 5

    # Rotar subconjunto de artículos por día+índice para más variedad
    offset = (dia * 7 + indice * 3) % len(articulos)
    pool = articulos[offset:] + articulos[:offset]
    elegidos = rng.sample(pool, k=min(n_items, len(pool)))
    lineas = [linea_venta(rng, art, qty_max) for art in elegidos]

    valorvta = d2(sum(l["impneto"] for l in lineas))
    igvt = d2(sum(l["igvi"] for l in lineas))
    total = d2(valorvta + igvt)

    fecha = date(anio, mes, dia)
    # Crédito más probable en ventas grandes
    prob_credito = 0.30 if tipo == "grande" else 0.18
    clasepago = "CRE" if rng.random() < prob_credito else "CON"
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
        "ref": f"{anio}-{mes:02d}-{dia:02d}-{sucursal_id}-{indice}",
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


def plan_mes(rng, anio, mes, catalogo, contadores, dias_reales, corte=None,
             target_por_sucursal=None):
    """
    Genera el plan día a día:
    - Lun-Vie: 87% activos × factor_estacionalidad
    - Sáb:    78% activos × factor_estacionalidad
    - Dom:    10% activos (esporádico)
    - Comprobantes por día activo: 2-10 (antes del factor), tipo chica/media/grande
    - Crecimiento interanual aplicado en 2026
    - corte: fecha límite (default: CORTE global)
    - target_por_sucursal: {sid: float} — si se pasa, detiene la generación por sucursal
      cuando el total acumulado alcanza el target.
    """
    corte_ef = corte if corte is not None else CORTE
    factor_est = ESTACIONALIDAD[mes]
    factor_crecimiento = rng.uniform(CRECIMIENTO_MIN, CRECIMIENTO_MAX) if anio == 2026 else 1.0
    factor_total = factor_est * factor_crecimiento

    sucursales = catalogo["sucursales"]
    datos = {sid: {"ventas": [], "compras": [], "ncr": [], "cobranzas": []}
             for sid in sucursales}
    ventas_mes = []
    acum_suc = {sid: 0.0 for sid in sucursales} if target_por_sucursal else None

    dias_del_mes = monthrange(anio, mes)[1]

    for dia in range(1, dias_del_mes + 1):
        d = date(anio, mes, dia)
        if d > corte_ef:
            break
        if isinstance(dias_reales, set) and dia in dias_reales:
            continue

        dow = d.weekday()  # 0=Lun, 5=Sáb, 6=Dom

        if dow == 6:  # Domingo
            if rng.random() > PROB_ACTIVO_DOMINGO:
                continue
            rango_base = RANGO_COMP_DOMINGO
        elif dow == 5:  # Sábado
            if rng.random() > min(PROB_ACTIVO_SABADO * factor_total, 0.97):
                continue
            rango_base = RANGO_COMP_SABADO
        else:  # Lun-Vie
            if rng.random() > min(PROB_ACTIVO_LABORAL * factor_total, 0.97):
                continue
            rango_base = RANGO_COMP_LABORAL

        for sid in sucursales:
            if isinstance(dias_reales, dict) and dia in dias_reales.get(sid, set()):
                continue
            if acum_suc is not None and acum_suc[sid] >= target_por_sucursal.get(sid, float("inf")):
                continue
            n_base = rng.randint(*rango_base)
            n_comp = max(1, min(int(round(n_base * factor_total)), COMP_MAX_DIA))

            # Mezcla de tipos: 30% chica, 50% media, 20% grande
            tipos_venta = rng.choices(
                ["chica", "media", "grande"], weights=[30, 50, 20], k=n_comp
            )
            for i, tipo in enumerate(tipos_venta):
                documen = "FAC" if rng.random() < 0.55 else "BOL"
                venta = nueva_venta(rng, anio, mes, dia, sid, i, documen, catalogo, tipo)
                datos[sid]["ventas"].append(venta)
                ventas_mes.append(venta)
                if acum_suc is not None:
                    acum_suc[sid] += float(venta["total"])

    # Numeración por serie en orden de fecha
    for venta in sorted(ventas_mes, key=lambda v: (v["fecha"], v["ref"])):
        clave = (venta["documen"], venta["serie"])
        contadores[clave] = contadores.get(clave, 0) + 1
        venta["numero"] = f"{contadores[clave]:08d}"

    # Compras: proporcional al mes, 6-18 por mes según estacionalidad
    n_compras_base = rng.randint(6, 18)
    n_compras = max(4, int(round(n_compras_base * factor_est)))
    n_suc1 = max(2, min(n_compras - 2, int(round(n_compras * 0.55))))
    reparto = {sucursales[0]: n_suc1}
    if len(sucursales) > 1:
        reparto[sucursales[1]] = n_compras - n_suc1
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

    # Notas de crédito: 0-2 por mes
    n_ncr = rng.choices([0, 1, 2], weights=[25, 50, 25], k=1)[0]
    candidatos = [v for v in ventas_mes if v["lineas"]]
    rng.shuffle(candidatos)
    elegidos_ncr = []
    for venta in candidatos:
        if len(elegidos_ncr) >= n_ncr:
            break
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
        fecha_ncr = min(venta["fecha"] + timedelta(days=rng.randint(0, 10)), fin_mes(anio, mes), corte_ef)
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

    # Cobranzas: algunas ventas al crédito del mes
    credito = [v for v in ventas_mes if v["clasepago"] == "CRE"]
    n_cobros = min(len(credito), rng.randint(2, 7))
    for venta in (rng.sample(credito, k=n_cobros) if n_cobros else []):
        saldo_anterior = d2(venta["saldo"])
        if saldo_anterior <= 0:
            continue
        fraccion = rng.choice([Decimal("1"), Decimal("0.4"), Decimal("0.5"), Decimal("0.6")])
        apagar = saldo_anterior if fraccion == 1 else d2(saldo_anterior * fraccion)
        if apagar <= 0:
            continue
        nuevo_saldo = d2(saldo_anterior - apagar)
        tope = min(fin_mes_siguiente(anio, mes), corte_ef)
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
    plan = []
    for anio, mes in meses_objetivo():
        reales = dias_con_datos_reales(anio, mes)
        plan.append(plan_mes(rng, anio, mes, catalogo, contadores, reales))
    return plan


# ── Funciones para el modo --completar (ago-dic 2026) ──────────────────────────

def meses_completar():
    """Meses agosto-diciembre 2026 para el modo --completar."""
    return [(2026, m) for m in range(8, 13) if date(2026, m, 1) <= CORTE_COMPLETAR]


def mes_tiene_seed(anio, mes):
    """¿Ya hay registros seed en este mes?"""
    return Factura.objects.filter(
        referencia__startswith=SEED,
        fecha__year=anio,
        fecha__month=mes,
    ).exists()


def max_contadores_series():
    """Lee el MAX(numero) actual por serie para continuar la numeración sin duplicados."""
    contadores = {}
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT documen, serie, MAX(CAST(numero AS UNSIGNED))
            FROM factura
            WHERE serie IN ('FH01','BH01','FH02','BH02','FC01')
            GROUP BY documen, serie
            """
        )
        for documen, serie, max_num in cur.fetchall():
            if documen == "NCR":
                contadores[(serie, "NCR")] = int(max_num or 0)
            else:
                contadores[(documen, serie)] = int(max_num or 0)
        cur.execute(
            "SELECT MAX(CAST(numero AS UNSIGNED)) FROM compras WHERE serie = 'CH01'"
        )
        row = cur.fetchone()
        contadores[("CH01", "COMPRA")] = int(row[0] or 0) if row else 0
    return contadores


def construir_plan_completar(catalogo):
    """Construye el plan para ago-dic 2026 con rng independiente y contadores reales.

    Ago-nov: salta todos los días con actividad (no duplica seed ya existente).
    Dic: salta solo días con referencia NULL para sembrar dic 5-30 correctamente.
    """
    rng = random.Random(20260801)
    contadores = max_contadores_series()
    plan = []
    for anio, mes in meses_completar():
        if mes < 12:
            # Ago-nov ya tienen seed; ocupar todos los días activos evita duplicados
            reales = dias_con_cualquier_venta(anio, mes)
        else:
            # Dic: check por sucursal — días ocupados en Lima no bloquean a Yura
            reales = dias_con_venta_por_sucursal(anio, mes)
        plan.append(plan_mes(rng, anio, mes, catalogo, contadores, reales, corte=CORTE_COMPLETAR))
    return plan


def insertar_plan_completar(plan):
    """Inserta el plan de ago-dic 2026 y appende los IDs al JSON existente."""
    if IDS_JSON.exists():
        track = json.loads(IDS_JSON.read_text(encoding="utf-8"))
        for k in ("factura_venta", "factura_ncr", "detfactu", "compras",
                  "detcompra", "ingreso", "detcajaing"):
            if k not in track:
                track[k] = []
    else:
        track = {
            "seed": SEED,
            "generado": datetime.now().isoformat(timespec="seconds"),
            "rango": [DESDE.isoformat(), CORTE_COMPLETAR.isoformat()],
            "factura_venta": [], "factura_ncr": [], "detfactu": [],
            "compras": [], "detcompra": [], "ingreso": [], "detcajaing": [],
        }
    track["completar_generado"] = datetime.now().isoformat(timespec="seconds")
    track["rango_completar"] = [date(2026, 8, 1).isoformat(), CORTE_COMPLETAR.isoformat()]

    for numero_mes, mes_data in enumerate(plan, start=1):
        etiqueta = f"{mes_data['anio']}-{mes_data['mes']:02d}"
        total_ventas = sum(len(d["ventas"]) for d in mes_data["sucursales"].values())
        if total_ventas == 0:
            print(f"[{numero_mes:02d}/{len(plan)}] {etiqueta}: sin ventas nuevas (todos los días ocupados).")
            continue
        print(
            f"[{numero_mes:02d}/{len(plan)}] Insertando {etiqueta} ({total_ventas} ventas)...",
            end=" ", flush=True,
        )
        refs = {}
        nuevo = {k: [] for k in ("factura_venta", "factura_ncr", "detfactu",
                                  "compras", "detcompra", "ingreso", "detcajaing")}
        try:
            with transaction.atomic():
                for sid, datos in mes_data["sucursales"].items():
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

    print("IDs guardados en:", IDS_JSON)
    return track


def resumen_bd_completar():
    """Muestra tabla mensual ago-dic 2026 con días activos, ventas y total."""
    print("\n=== Ago-Dic 2026: días activos, ventas, total ===")
    print(f"{'Mes':7}  {'Días':>5}  {'Ventas':>7}  {'Total ventas':>15}  "
          f"{'Reales':>6}  {'Seed':>5}")
    for anio, mes in meses_completar():
        ventas_todas = Factura.objects.exclude(documen="NCR").filter(
            fecha__year=anio, fecha__month=mes
        )
        ventas_seed = ventas_todas.filter(referencia__startswith=SEED)
        dias_set = set(
            ventas_todas.values_list("fecha__day", flat=True).distinct()
        )
        t_v = ventas_todas.aggregate(s=Sum("total"))["s"] or 0
        print(
            f"{anio}-{mes:02d}  {len(dias_set):>5}  {ventas_todas.count():>7}  "
            f"{fmt_sol(t_v):>15}  {ventas_todas.count() - ventas_seed.count():>6}  "
            f"{ventas_seed.count():>5}"
        )


def resumen_plan(plan):
    filas = []
    for mes in plan:
        for sid, datos in mes["sucursales"].items():
            ventas = datos["ventas"]
            compras = datos["compras"]
            ncr = datos["ncr"]
            cobros = datos["cobranzas"]
            # Días únicos con ventas
            dias_activos = len({v["fecha"].day for v in ventas})
            filas.append({
                "periodo": f"{mes['anio']}-{mes['mes']:02d}",
                "sucursal": sid,
                "dias_activos": dias_activos,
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
    print(f"{'Mes':7} {'Suc':>3} {'DíasV':>5} {'Ventas':>6} {'FAC':>4} {'BOL':>4} "
          f"{'Total ventas':>14} {'Compras':>7} {'NC':>3} {'Cobros':>6}")
    for f in filas:
        print(f"{f['periodo']:7} {f['sucursal']:>3} {f['dias_activos']:>5} {f['ventas_n']:>6} "
              f"{f['ventas_fac']:>4} {f['ventas_bol']:>4} "
              f"{fmt_sol(f['ventas_total']):>14} {f['compras_n']:>7} "
              f"{f['ncr_n']:>3} {f['cobros_n']:>6}")

    print("\n=== Totales por año ===")
    for anio in (2025, 2026):
        propias = [f for f in filas if f["periodo"].startswith(str(anio))]
        print(f"{anio}: ventas {sum(f['ventas_n'] for f in propias):,} "
              f"({fmt_sol(sum((f['ventas_total'] for f in propias), Decimal('0')))}) | "
              f"compras {sum(f['compras_n'] for f in propias):,} "
              f"({fmt_sol(sum((f['compras_total'] for f in propias), Decimal('0')))}) | "
              f"NC {sum(f['ncr_n'] for f in propias):,} | "
              f"cobros {sum(f['cobros_n'] for f in propias):,}")

    print(f"\nGlobal: ventas {sum(f['ventas_n'] for f in filas):,} "
          f"({fmt_sol(sum((f['ventas_total'] for f in filas), Decimal('0')))}) | "
          f"días activos (prom/mes/suc): "
          f"{sum(f['dias_activos'] for f in filas)/max(1,len(filas)):.1f}")
    print("Series de venta:", SERIES_VENTA, "| NCR:", SERIE_NCR, "| compras:", SERIE_COMPRA)


def plan_mes_boost(rng, anio, mes, catalogo, contadores, dias_null, brecha):
    """Genera ventas extra para un mes hasta cubrir `brecha` (en soles).
    Salta solo días con referencia NULL. Permite agregar a días ya con seed."""
    sucursales = catalogo["sucursales"]
    datos = {sid: {"ventas": [], "compras": [], "ncr": [], "cobranzas": []}
             for sid in sucursales}
    ventas_mes = []
    generado = Decimal("0")

    dias_del_mes = monthrange(anio, mes)[1]
    dias_disp = [
        d for d in range(1, dias_del_mes + 1)
        if d not in dias_null
        and date(anio, mes, d).weekday() < 6
        and date(anio, mes, d) <= CORTE_COMPLETAR
    ]
    # Mezclar con rng reproducible para distribuir uniformemente
    rng_local = random.Random(anio * 100 + mes + 7)
    rng_local.shuffle(dias_disp)

    for dia in dias_disp:
        if generado >= brecha:
            break
        for sid in sucursales:
            n_comp = min(rng.randint(4, 10), COMP_MAX_DIA)
            # Más ventas grandes para recuperar volumen más rápido
            tipos = rng.choices(["media", "grande"], weights=[55, 45], k=n_comp)
            for i, tipo in enumerate(tipos):
                if generado >= brecha:
                    break
                documen = "FAC" if rng.random() < 0.55 else "BOL"
                # Offset alto (2000+) para no colisionar refs con seed previo
                venta = nueva_venta(rng, anio, mes, dia, sid,
                                    2000 + len(ventas_mes), documen, catalogo, tipo)
                datos[sid]["ventas"].append(venta)
                ventas_mes.append(venta)
                generado += venta["total"]

    for venta in sorted(ventas_mes, key=lambda v: (v["fecha"], v["ref"])):
        clave = (venta["documen"], venta["serie"])
        contadores[clave] = contadores.get(clave, 0) + 1
        venta["numero"] = f"{contadores[clave]:08d}"

    return {"anio": anio, "mes": mes, "sucursales": datos}


def construir_plan_boost(catalogo):
    """Construye el plan de boost para ago-dic 2026 hasta alcanzar 10 % sobre 2025."""
    rng = random.Random(20261205)
    contadores = max_contadores_series()
    plan = []
    for mes in range(8, 13):
        anio = 2026
        actual = (
            Factura.objects.exclude(documen="NCR")
            .filter(fecha__year=anio, fecha__month=mes)
            .aggregate(s=Sum("total"))["s"] or Decimal("0")
        )
        target = TOTAL_2025_AGO_DIC[mes] * CRECIMIENTO_OBJETIVO
        brecha = target - actual
        if brecha <= 0:
            print(f"  {anio}-{mes:02d}: ya en objetivo "
                  f"(actual={fmt_sol(actual)}, target={fmt_sol(target)})")
            continue
        print(f"  {anio}-{mes:02d}: actual={fmt_sol(actual)}, "
              f"target={fmt_sol(target)}, brecha={fmt_sol(brecha)}")
        dias_null = dias_con_null_ref(anio, mes)
        mes_plan = plan_mes_boost(rng, anio, mes, catalogo, contadores, dias_null, brecha)
        plan.append(mes_plan)
    return plan


def insertar_plan_boost(plan):
    """Inserta el plan de boost y appende los IDs al JSON existente."""
    if IDS_JSON.exists():
        track = json.loads(IDS_JSON.read_text(encoding="utf-8"))
        for k in ("factura_venta", "factura_ncr", "detfactu", "compras",
                  "detcompra", "ingreso", "detcajaing"):
            if k not in track:
                track[k] = []
    else:
        track = {
            "seed": SEED,
            "generado": datetime.now().isoformat(timespec="seconds"),
            "rango": [DESDE.isoformat(), CORTE_COMPLETAR.isoformat()],
            "factura_venta": [], "factura_ncr": [], "detfactu": [],
            "compras": [], "detcompra": [], "ingreso": [], "detcajaing": [],
        }
    track["boost_generado"] = datetime.now().isoformat(timespec="seconds")

    for numero_mes, mes_data in enumerate(plan, start=1):
        etiqueta = f"{mes_data['anio']}-{mes_data['mes']:02d}"
        total_ventas = sum(len(d["ventas"]) for d in mes_data["sucursales"].values())
        if total_ventas == 0:
            print(f"[{numero_mes:02d}/{len(plan)}] {etiqueta}: sin ventas nuevas.")
            continue
        print(
            f"[{numero_mes:02d}/{len(plan)}] Boost {etiqueta} ({total_ventas} ventas)...",
            end=" ", flush=True,
        )
        refs = {}
        nuevo = {k: [] for k in ("factura_venta", "factura_ncr", "detfactu",
                                  "compras", "detcompra", "ingreso", "detcajaing")}
        try:
            with transaction.atomic():
                for sid, datos in mes_data["sucursales"].items():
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
            raise
        for clave, valores in nuevo.items():
            track[clave].extend(valores)
        guardar_ids(track)
        print(
            f"OK ventas={len(nuevo['factura_venta'])} NC={len(nuevo['factura_ncr'])} "
            f"compras={len(nuevo['compras'])} cobros={len(nuevo['ingreso'])}"
        )

    print("IDs guardados en:", IDS_JSON)
    return track


def resumen_comparativo():
    """Tabla comparativa ago-dic: 2025 vs 2026 (días activos, ventas, total, Δ%)."""
    print(f"\n{'Mes':7}  {'V-2025':>6}  {'Dias-25':>7}  {'Total 2025':>15}  "
          f"{'V-2026':>6}  {'Dias-26':>7}  {'Total 2026':>15}  {'vs 2025':>8}")
    print("-" * 80)
    for mes in range(8, 13):
        v25 = Factura.objects.exclude(documen="NCR").filter(fecha__year=2025, fecha__month=mes)
        v26 = Factura.objects.exclude(documen="NCR").filter(fecha__year=2026, fecha__month=mes)
        t25 = v25.aggregate(s=Sum("total"))["s"] or Decimal("0")
        t26 = v26.aggregate(s=Sum("total"))["s"] or Decimal("0")
        d25 = v25.values("fecha__day").distinct().count()
        d26 = v26.values("fecha__day").distinct().count()
        pct = ((t26 / t25) - 1) * 100 if t25 else Decimal("0")
        signo = "+" if pct >= 0 else ""
        print(f"2025/26-{mes:02d}  {v25.count():>5}  {d25:>4}  {fmt_sol(t25):>14}  "
              f"{v26.count():>5}  {d26:>4}  {fmt_sol(t26):>14}  {signo}{pct:.1f}%")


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
        total_ventas = sum(
            len(d["ventas"]) for d in mes["sucursales"].values()
        )
        print(f"[{numero_mes:02d}/{len(plan)}] Insertando {etiqueta} ({total_ventas} ventas)...",
              end=" ", flush=True)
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
    if antes != despues:
        raise RuntimeError("Cambiaron los totales de agosto-noviembre 2026")
    print("Agosto-noviembre 2026: SIN CAMBIOS")
    print("IDs guardados en:", IDS_JSON)
    return track


def resumen_bd():
    print("\n=== Verificación en BD (ene 2025 .. jul 2026) ===")
    print(f"{'Mes':7}  {'Días':>5}  {'Ventas':>7}  {'Total ventas':>15}  "
          f"{'Compras':>8}  {'Total compras':>15}")
    total_venta_global = Decimal("0")
    for anio, mes in meses_objetivo():
        ventas = Factura.objects.exclude(documen="NCR").filter(
            fecha__year=anio, fecha__month=mes
        )
        compras = Compras.objects.filter(fecemi__year=anio, fecemi__month=mes)
        dias_set = set(
            Factura.objects.exclude(documen="NCR")
            .filter(fecha__year=anio, fecha__month=mes)
            .values_list("fecha__day", flat=True)
            .distinct()
        )
        t_v = ventas.aggregate(s=Sum("total"))["s"] or 0
        total_venta_global += Decimal(str(t_v))
        print(f"{anio}-{mes:02d}  {len(dias_set):>5}  {ventas.count():>7}  "
              f"{fmt_sol(t_v):>15}  {compras.count():>8}  "
              f"{fmt_sol(compras.aggregate(s=Sum('total'))['s'] or 0):>15}")
    print(f"\nTotal ventas seed: {fmt_sol(total_venta_global)}")


def validar_seed(corte=None):
    corte_val = corte if corte is not None else CORTE
    print("\n=== Validaciones ===")
    ventas = Factura.objects.filter(referencia__startswith=SEED).exclude(documen="NCR")
    notas = Factura.objects.filter(documen="NCR", referencia__startswith=SEED)
    compras = Compras.objects.filter(observa__startswith=SEED)
    cobros = Ingreso.objects.filter(concepto__startswith=SEED)

    if ventas.filter(fecha__gt=corte_val).exists():
        raise RuntimeError(f"Hay ventas del seed posteriores al {corte_val}")
    print(f"Fechas: ninguna posterior al {corte_val}")

    pares = list(Factura.objects.values_list("documen", "serie", "numero"))
    if len(pares) != len(set(pares)):
        raise RuntimeError("Hay correlativos (documen, serie, numero) duplicados en factura")
    print("Correlativos factura: sin duplicados")

    incoherentes = []
    for factura in ventas[:500]:  # muestra
        suma = Detfactu.objects.filter(idfactura=factura).aggregate(
            imp=Sum("impneto"), igv=Sum("igvi")
        )
        if d2(suma["imp"] or 0) != d2(factura.valorvta or 0):
            incoherentes.append(factura.idfactura)
    if incoherentes:
        raise RuntimeError(f"Facturas con valorvta incoherente: {incoherentes[:10]}")
    print("Ventas: valorvta = suma de impneto (muestra OK)")

    if cobros.exists():
        for det in DetCajaIng.objects.filter(
            idingreso__concepto__startswith=SEED
        ).select_related("idfactura"):
            if det.apagar > det.saldo:
                raise RuntimeError(f"Cobranza mayor al saldo en detcajaing {det.iddet}")
    print("Cobranzas: importe <= saldo")

    print("Ventas seed:", ventas.count(), "| NC seed:", notas.count(),
          "| Compras seed:", compras.count(), "| Cobros seed:", cobros.count())


def reseed_enero_2026(catalogo):
    """Borra seed enero 2026 y lo re-genera apuntando a +8% sobre enero 2025 por sucursal."""
    # 1. Base enero 2025 por sucursal
    with connection.cursor() as cur:
        cur.execute(
            "SELECT idsucursal, COALESCE(SUM(total), 0) FROM factura "
            "WHERE YEAR(fecha)=2025 AND MONTH(fecha)=1 AND documen != 'NCR' "
            "GROUP BY idsucursal"
        )
        base_2025 = {int(row[0]): float(row[1]) for row in cur.fetchall()}

    targets = {sid: tot * 1.08 for sid, tot in base_2025.items()}
    print("Targets enero 2026 por sucursal:")
    for sid, t in targets.items():
        print(f"  Sucursal {sid}: base 2025 S/ {base_2025[sid]:,.2f} -> target S/ {t:,.2f}")

    # 2. Borrar seed enero 2026 (ventas + NCR)
    ids_borrar = list(
        Factura.objects.filter(
            fecha__year=2026, fecha__month=1, referencia__startswith=SEED
        ).values_list("idfactura", flat=True)
    )
    if ids_borrar:
        det_caja = DetCajaIng.objects.filter(idfactura__in=ids_borrar)
        ingreso_ids = list(det_caja.values_list("idingreso", flat=True).distinct())
        det_caja.delete()
        Ingreso.objects.filter(idingreso__in=ingreso_ids).delete()
        Detfactu.objects.filter(idfactura__in=ids_borrar).delete()
        Factura.objects.filter(idfactura__in=ids_borrar).delete()
        print(f"Borradas {len(ids_borrar)} facturas seed enero 2026.")
    else:
        print("No hay seed enero 2026 para borrar.")

    # 3. Re-generar con cap de total por sucursal.
    # El estado del RNG al entrar a enero 2026 en construir_plan es random.Random(20250101)
    # sin cambios: los 12 meses de 2025 saltan todos los días (datos reales) y no llaman a rng.
    rng = random.Random(20250101)
    contadores = max_contadores_series()
    plan = [plan_mes(
        rng, 2026, 1, catalogo, contadores,
        dias_reales=set(),
        corte=date(2026, 1, 31),
        target_por_sucursal=targets,
    )]

    # 4. Insertar (loop directo, sin el snapshot-check de ago-nov)
    track = {
        "seed": SEED, "generado": datetime.now().isoformat(timespec="seconds"),
        "rango": [date(2026, 1, 1).isoformat(), date(2026, 1, 31).isoformat()],
        "factura_venta": [], "factura_ncr": [], "detfactu": [],
        "compras": [], "detcompra": [], "ingreso": [], "detcajaing": [],
    }
    mes_data = plan[0]
    total_ventas = sum(len(d["ventas"]) for d in mes_data["sucursales"].values())
    print(f"Insertando 2026-01 ({total_ventas} ventas)...", end=" ", flush=True)
    refs = {}
    nuevo = {k: [] for k in track if isinstance(track[k], list)}
    with transaction.atomic():
        for sid, datos in mes_data["sucursales"].items():
            for venta in datos["ventas"]:
                insertar_venta(venta, nuevo, refs)
            for ncr in datos["ncr"]:
                insertar_ncr(ncr, nuevo, refs)
            for cobranza in datos["cobranzas"]:
                insertar_cobranza(cobranza, nuevo, refs)
    print(f"OK ventas={len(nuevo['factura_venta'])} cobros={len(nuevo['ingreso'])}")

    # 5. Verificar resultado
    total_26 = (
        Factura.objects.filter(fecha__year=2026, fecha__month=1)
        .exclude(documen="NCR")
        .aggregate(s=Sum("total"))["s"] or 0
    )
    total_25 = sum(base_2025.values())
    pct = ((float(total_26) / total_25) - 1) * 100 if total_25 else 0
    print(
        f"\nEnero: 2025 S/ {total_25:,.2f} -> 2026 S/ {float(total_26):,.2f} ({pct:+.1f}%)"
    )


def main():
    parser = argparse.ArgumentParser(description="Seed histórico 2025-01 a 2026-12")
    parser.add_argument("--simular", action="store_true", help="No inserta; solo muestra el plan")
    parser.add_argument(
        "--completar",
        action="store_true",
        help="Llena dic 2026 hasta el 30/12 (ago-nov: salta todos los días activos)",
    )
    parser.add_argument(
        "--boost",
        action="store_true",
        help="Rellena la brecha ago-dic 2026 hasta ~10 %% encima de 2025",
    )
    parser.add_argument(
        "--reseed-enero",
        action="store_true",
        dest="reseed_enero",
        help="Borra seed enero 2026 y lo re-siembra apuntando a +8%% sobre enero 2025",
    )
    args = parser.parse_args()

    catalogo = cargar_catalogos()

    if args.boost:
        print("\n=== Calculando brecha ago-dic 2026 vs objetivo (+10 %% sobre 2025) ===")
        plan = construir_plan_boost(catalogo)
        filas = resumen_plan(plan)
        mostrar_simulacion(filas)
        if args.simular:
            print("\nModo simulación --boost: no se insertó nada.")
            return
        print("\n=== Inserción real (boost ago-dic 2026) ===")
        insertar_plan_boost(plan)
        resumen_comparativo()
        validar_seed(corte=CORTE_COMPLETAR)
        print("\nLISTO: boost ago-dic 2026 insertado.")
        return

    if args.completar:
        plan = construir_plan_completar(catalogo)
        filas = resumen_plan(plan)
        mostrar_simulacion(filas)
        if args.simular:
            print("\nModo simulación --completar: no se insertó nada.")
            return
        print("\n=== Inserción real (completar dic 2026 hasta 30/12) ===")
        insertar_plan_completar(plan)
        resumen_bd_completar()
        validar_seed(corte=CORTE_COMPLETAR)
        print("\nLISTO: completar dic 2026 insertado.")
        return

    if args.reseed_enero:
        reseed_enero_2026(catalogo)
        return

    plan = construir_plan(catalogo)
    filas = resumen_plan(plan)
    mostrar_simulacion(filas)

    if args.simular:
        print("\nModo simulación: no se insertó nada.")
        return

    if ya_existe_seed():
        print(f"\nYa existen datos con el prefijo {SEED}. No se inserta nada.")
        print("Para regenerar: python scripts/borrar_seed_historico.py --confirmar")
        return

    print("\n=== Inserción real ===")
    insertar_plan(plan)
    resumen_bd()
    validar_seed()
    print("\nLISTO: datos históricos insertados.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nERROR: {type(exc).__name__}: {exc}")
        sys.exit(1)
