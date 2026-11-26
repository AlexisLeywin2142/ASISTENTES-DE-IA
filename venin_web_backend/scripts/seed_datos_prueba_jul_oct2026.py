"""Datos de prueba julio-octubre 2026 y complemento de noviembre.

Uso (desde venin_web_backend, con el entorno virtual):
    .\\venv\\Scripts\\python.exe scripts/seed_datos_prueba_jul_oct2026.py

Reglas:
- Unica transaccion: si falla algo, se revierte todo.
- Idempotente: los registros creados llevan el prefijo SEED-JULOCT2026.
- No se inventan facturas: las cobranzas y NCR usan documentos existentes.
- Ninguna fecha creada es posterior al 26/11/2026 (fecha del sistema).
"""

import calendar
import os
import sys
from datetime import date, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "venin_web_new1.settings")

import django  # noqa: E402

django.setup()

from django.db import transaction  # noqa: E402
from django.db.models import Max, Sum  # noqa: E402

from app_venin_web_new1.models import (  # noqa: E402
    Articulos,
    Compras,
    DetCajaIng,
    Detcompra,
    Detfactu,
    Factura,
    Ingreso,
    Numero,
    Proveedor,
)
from app_venin_web_new1.utils import calcular_saldo_articulo  # noqa: E402

HOY = date(2026, 11, 26)
SEED = "SEED-JULOCT2026"
CENTAVOS = Decimal("0.01")
IGV = Decimal("18")

MESES = (7, 8, 9, 10, 11)
NOMBRES_MES = {7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov"}
OBJETIVO_COBRANZAS = {7: 0, 8: 7, 9: 7, 10: 7, 11: 3}
OBJETIVO_NCR = {7: 0, 8: 7, 9: 7, 10: 7, 11: 2}


def d2(valor):
    return Decimal(valor).quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def fin_mes(mes):
    return min(HOY, date(2026, mes, calendar.monthrange(2026, mes)[1]))


def fecha_en_mes(mes, offset):
    inicio = date(2026, mes, 1)
    rango = (fin_mes(mes) - inicio).days
    return inicio + timedelta(days=offset % (rango + 1))


def medir_stock(productos, sucursales):
    return {
        (pid, sid): calcular_saldo_articulo(pid, sid, HOY)
        for pid in productos
        for sid in sucursales
    }


def delta_por_insercion(antes):
    despues = medir_stock([pid for pid, _ in antes], [sid for _, sid in antes])
    return {clave: despues[clave] - valor for clave, valor in antes.items()}


def aplicar_delta_stock(cambios):
    for (producto_id, sucursal_id), delta in cambios.items():
        if delta == 0:
            continue
        articulo = Articulos.objects.get(pk=producto_id)
        campo = f"saldo{int(sucursal_id):05d}"
        if not hasattr(articulo, campo):
            raise AttributeError(f"El articulo {producto_id} no tiene {campo}")
        setattr(articulo, campo, getattr(articulo, campo) + delta)
        articulo.save(update_fields=[campo])


def sembrar_compras():
    """Solo julio: los demas meses ya tienen 7 o mas compras."""
    if Compras.objects.filter(observa__startswith=SEED).exists():
        print("  Compras: ya existen datos seed, se omite.")
        return 0, 0

    proveedores = list(
        Proveedor.objects.filter(idprovee__gte=21, idprovee__lte=30).order_by("idprovee")
    )
    articulos = list(Articulos.objects.filter(tipo="ART").order_by("idproduct"))
    if not proveedores or len(articulos) < 3:
        raise RuntimeError("No hay proveedores/articulos suficientes")

    precios = {}
    for det in Detcompra.objects.order_by("id_det").values("idproduct_id", "precio", "precioreal"):
        if det["precio"]:
            precios[det["idproduct_id"]] = det["precio"]
        elif det["precioreal"]:
            precios[det["idproduct_id"]] = det["precioreal"]
    for articulo in articulos:
        if articulo.idproduct not in precios:
            precios[articulo.idproduct] = d2((articulo.valvta or Decimal("60")) * Decimal("0.85"))

    correlativo = int(Compras.objects.aggregate(Max("numero"))["numero__max"] or "00000000")
    sucursales = {1, 2}
    with transaction.atomic():
        antes = medir_stock([a.idproduct for a in articulos], sucursales)
        for i in range(7):
            correlativo += 1
            numero = f"{correlativo:08d}"
            sucursal_id = 1 if i < 5 else 2
            fecha = fecha_en_mes(7, i * 4)
            pago = "CRE" if i in (1, 4) else "CON"
            estado = "CAN" if i == 5 else "EMI"

            compra = Compras.objects.create(
                documento="FAC",
                serie="COMP",
                numero=numero,
                idprovee=proveedores[i % len(proveedores)],
                fecemi=fecha,
                fectra=fecha,
                fvcto=fecha + timedelta(days=30) if pago == "CRE" else None,
                estado=estado,
                pago=pago,
                moneda="PEN",
                tcambio=Decimal("1"),
                idsucursal_id=sucursal_id,
                observa=f"{SEED}-C{numero}"[:50],
                habilitado=None,
            )

            valorcom = total_igv = total = Decimal("0")
            cantidad_items = 2 if i % 2 else 3
            for j in range(cantidad_items):
                articulo = articulos[(i * 3 + j) % len(articulos)]
                cantidad = Decimal(6 + (i * 7 + j * 5) % 29)
                precio = d2(precios[articulo.idproduct])
                subtotal1 = d2(cantidad * precio)
                igv_linea = d2(subtotal1 * IGV / Decimal("100"))
                subtotal2 = d2(subtotal1 + igv_linea)
                Detcompra.objects.create(
                    idcompra=compra,
                    idproduct=articulo,
                    item=j + 1,
                    cantidad=cantidad,
                    precio=precio,
                    neto=precio,
                    igv=IGV,
                    igv_unit=igv_linea,
                    precioreal=d2(precio * (Decimal("1") + IGV / Decimal("100"))),
                    preciobrut=d2(precio * (Decimal("1") + IGV / Decimal("100"))),
                    afectoigv="S",
                    subtotal1=subtotal1,
                    subtotal2=subtotal2,
                )
                valorcom += subtotal1
                total_igv += igv_linea
                total += subtotal2
            compra.valorcom = d2(valorcom)
            compra.igv = d2(total_igv)
            compra.total = d2(total)
            compra.save(update_fields=["valorcom", "igv", "total"])

        aplicar_delta_stock(delta_por_insercion(antes))

    return 7, Detcompra.objects.filter(idcompra__observa__startswith=SEED).count()


def candidatos_cobranza(mes):
    usadas_antes = set(
        DetCajaIng.objects.filter(idingreso__concepto__startswith="SEED-NOV2026")
        .values_list("idfactura_id", flat=True)
    )
    qs = (
        Factura.objects.filter(
            fecha__range=(date(2026, mes, 1), fin_mes(mes)), clasepago="CRE", estado="EMI"
        )
        .exclude(documen="NCR")
        .order_by("idfactura")
    )
    resultado = []
    for factura in qs:
        saldo = d2(factura.saldo if factura.saldo is not None else factura.total or 0)
        if saldo <= 0:
            continue
        if mes == 11:
            # En noviembre solo quedan las 5 facturas parcialmente cobradas por el seed anterior.
            if factura.idfactura not in usadas_antes:
                continue
        elif factura.idfactura in usadas_antes:
            continue
        resultado.append((factura, saldo))
    return resultado


def sembrar_cobranzas():
    if Ingreso.objects.filter(concepto__startswith=SEED).exists():
        print("  Cobranzas: ya existen datos seed, se omite.")
        return 0, 0

    total_ingresos = total_detalles = 0
    with transaction.atomic():
        for mes in MESES:
            objetivo = OBJETIVO_COBRANZAS[mes]
            if objetivo == 0:
                continue
            candidatos = candidatos_cobranza(mes)
            if len(candidatos) < objetivo:
                raise RuntimeError(
                    f"Mes {mes}: se necesitan {objetivo} facturas CRE con saldo; hay {len(candidatos)}"
                )
            for indice, (factura, saldo_anterior) in enumerate(candidatos[:objetivo]):
                es_total = indice == objetivo - 1
                apagar = saldo_anterior if es_total else d2(saldo_anterior * Decimal("0.40"))
                if apagar <= 0:
                    raise RuntimeError(f"Cobro no valido en factura {factura.idfactura}")
                nuevo_saldo = d2(saldo_anterior - apagar)
                fecha_cobro = max(factura.fecha, fecha_en_mes(mes, 3 + indice * 2))
                fecha_cobro = min(HOY, fecha_cobro)

                ingreso = Ingreso.objects.create(
                    concepto=f"{SEED}-Cobranza cliente mes {mes:02d}"[:50],
                    total=apagar,
                    fecha=fecha_cobro,
                    hora=time(9 + indice % 8, (indice * 7) % 60),
                    estado="EMI",
                    moneda="PEN",
                    tcambio=Decimal("1"),
                    idcliente_id=factura.idcliente_id,
                    idsucursal_id=factura.idsucursal_id,
                    importe=apagar,
                    formapago="10",
                    habilitado=False,
                )
                DetCajaIng.objects.create(
                    tipodoc="1",
                    apagar=apagar,
                    saldo=saldo_anterior,
                    nue_saldo=nuevo_saldo,
                    idfactura=factura,
                    idingreso=ingreso,
                )
                # Misma regla que add-ingreso.component.ts: saldo 0 implica estado CAN.
                factura.saldo = nuevo_saldo
                campos = ["saldo"]
                if nuevo_saldo == 0:
                    factura.estado = "CAN"
                    campos.append("estado")
                factura.save(update_fields=campos)
                total_ingresos += 1
                total_detalles += 1

    return total_ingresos, total_detalles


def serie_ncr(sucursal_id, documen):
    if documen == "FAC":
        return "FF01" if sucursal_id == 1 else "FF02"
    return "BB01" if sucursal_id == 1 else "BB02"


def candidatos_ncr(mes):
    originales_seed = set()
    for nota in Factura.objects.filter(documen="NCR", referencia__startswith="SEED-NOV2026"):
        originales_seed.add((nota.cserie, nota.cnumero))
    qs = (
        Factura.objects.filter(fecha__range=(date(2026, mes, 1), fin_mes(mes)), documen__in=["FAC", "BOL"])
        .exclude(estado="ANU")
        .order_by("idfactura")
    )
    ids_con_detalle = set(
        Detfactu.objects.filter(idfactura_id__in=qs.values_list("idfactura", flat=True))
        .values_list("idfactura_id", flat=True)
    )
    return [
        f for f in qs
        if f.idfactura in ids_con_detalle and (f.serie, f.numero) not in originales_seed
    ]


def sembrar_notas_credito():
    if Factura.objects.filter(documen="NCR", referencia__startswith=SEED).exists():
        print("  Notas de credito: ya existen datos seed, se omite.")
        return 0, 0, 0

    correlativos = {
        fila.serie: int(fila.ultimo or 0)
        for fila in Numero.objects.filter(clasedoc="NCR")
    }
    total_notas = total_detalles = 0
    with transaction.atomic():
        for mes in MESES:
            objetivo = OBJETIVO_NCR[mes]
            if objetivo == 0:
                continue
            candidatos = candidatos_ncr(mes)
            if len(candidatos) < objetivo:
                raise RuntimeError(
                    f"Mes {mes}: se necesitan {objetivo} facturas con detalle; hay {len(candidatos)}"
                )
            # Repartir entre las dos sucursales cuando sea posible.
            elegidos = []
            for sucursal_id in (1, 2):
                elegidos += [f for f in candidatos if f.idsucursal_id == sucursal_id][:4]
            if len(elegidos) < objetivo:
                elegidos += [f for f in candidatos if f not in elegidos]
            elegidos = elegidos[:objetivo]

            for indice, original in enumerate(elegidos):
                detalle_origen = (
                    Detfactu.objects.filter(idfactura=original)
                    .select_related("idproduct", "idunidad")
                    .order_by("item")
                    .first()
                )
                if detalle_origen is None:
                    raise RuntimeError(f"La factura {original.idfactura} no tiene detalle")
                serie = serie_ncr(original.idsucursal_id, original.documen)
                correlativos[serie] = correlativos.get(serie, 0) + 1
                numero = f"{correlativos[serie]:08d}"
                articulo = detalle_origen.idproduct
                cantidad = min(Decimal("1"), detalle_origen.cantidad or Decimal("1"))
                precio = d2(detalle_origen.preuni or Decimal("0"))
                if precio <= 0:
                    raise RuntimeError(f"Precio invalido en factura {original.idfactura}")
                impneto = d2(cantidad * precio)
                igvi = d2(impneto * IGV / Decimal("100"))
                impnetoct = d2(impneto + igvi)
                fecha_ncr = min(HOY, fecha_en_mes(mes, 5 + indice))

                antes = medir_stock([articulo.idproduct], [original.idsucursal_id])
                nota = Factura.objects.create(
                    serie=serie,
                    numero=numero,
                    fecha=fecha_ncr,
                    moneda="PEN",
                    tcambio=Decimal("1"),
                    idsucursal_id=original.idsucursal_id,
                    idcliente_id=original.idcliente_id,
                    idvende_id=original.idvende_id,
                    documen="NCR",
                    clasepago="CON",
                    estado="EMI",
                    igv=IGV,
                    valorvta=impneto,
                    igvt=igvi,
                    total=impnetoct,
                    totalfactu=impnetoct,
                    efectivo=impnetoct,
                    cdoc=original.documen,
                    cserie=original.serie,
                    cnumero=original.numero,
                    cfecha=original.fecha,
                    referencia=f"{SEED}-NCR {serie}-{numero} orig {original.serie}-{original.numero}"[:100],
                    motivonota="Devolucion parcial - datos de prueba julio-octubre"[:100],
                    saldo=Decimal("0"),
                    habilitado=False,
                )
                Detfactu.objects.create(
                    idfactura=nota,
                    idproduct=articulo,
                    cantidad=cantidad,
                    preuni=precio,
                    igv=IGV,
                    descrip=(articulo.nombre or "")[:150],
                    impneto=impneto,
                    igvi=igvi,
                    impnetoct=impnetoct,
                    unidad=articulo.unidad.unidad if articulo.unidad_id else None,
                    idunidad_id=articulo.unidad_id,
                    afectoigv="S",
                )
                aplicar_delta_stock(delta_por_insercion(antes))
                total_notas += 1
                total_detalles += 1

        for serie, ultimo in correlativos.items():
            fila, _ = Numero.objects.get_or_create(
                serie=serie, clasedoc="NCR", defaults={"ultimo": ultimo}
            )
            if fila.ultimo < ultimo:
                fila.ultimo = ultimo
                fila.save(update_fields=["ultimo"])

    return total_notas, total_detalles, len(correlativos)


def verificar():
    print("\n--- Verificacion por mes y pantalla ---")
    compras = Compras.objects.filter(observa__startswith=SEED)
    ingresos = Ingreso.objects.filter(concepto__startswith=SEED)
    notas = Factura.objects.filter(documen="NCR", referencia__startswith=SEED)

    print("Mes     Compras   Cobranzas   NCR")
    for mes in MESES:
        c = Compras.objects.filter(fecemi__range=(date(2026, mes, 1), fin_mes(mes))).count()
        i = Ingreso.objects.filter(fecha__range=(date(2026, mes, 1), fin_mes(mes))).count()
        n = Factura.objects.filter(
            documen="NCR", fecha__range=(date(2026, mes, 1), fin_mes(mes))
        ).count()
        print(f"{NOMBRES_MES[mes]:5}    {c:5}      {i:5}     {n:5}")

    print("Seed insertado: compras", compras.count(), "cobranzas", ingresos.count(), "NCR", notas.count())
    fechas = (
        [c.fecemi for c in compras if c.fecemi]
        + [i.fecha for i in ingresos if i.fecha]
        + [n.fecha for n in notas if n.fecha]
    )
    if any(f > HOY for f in fechas):
        raise RuntimeError("Hay fechas posteriores a la fecha del sistema")
    if any(f < date(2026, 7, 1) for f in fechas):
        raise RuntimeError("Hay fechas anteriores al 01/07/2026")
    print("Fechas: todas entre 2026-07-01 y 2026-11-26 OK")

    numeros = list(compras.values_list("numero", flat=True))
    if len(numeros) != len(set(numeros)):
        raise RuntimeError("Correlativos COMP repetidos")
    print("Correlativos COMP: sin repetir")

    cobros = DetCajaIng.objects.filter(idingreso__concepto__startswith=SEED)
    incoherentes = []
    for det in cobros.select_related("idfactura"):
        esperado = d2(det.saldo - det.apagar)
        if d2(det.nue_saldo) != esperado or d2(det.idfactura.saldo or 0) != esperado:
            incoherentes.append(det.id)
        if esperado == 0 and det.idfactura.estado != "CAN":
            incoherentes.append(det.id)
    if incoherentes:
        raise RuntimeError(f"Detalles de cobranza incoherentes: {incoherentes}")
    print("Cobranzas: saldo, apagar, nue_saldo y estado CAN coherentes")


def main():
    print(f"Seed julio-octubre + noviembre (fecha sistema {HOY.isoformat()})")
    with transaction.atomic():
        n_compras, n_detcompra = sembrar_compras()
        n_ingresos, n_detalles = sembrar_cobranzas()
        n_notas, n_detnotas, n_series = sembrar_notas_credito()
        verificar()
        print(
            f"\nInsertados: compras={n_compras}, detcompra={n_detcompra}, "
            f"ingreso={n_ingresos}, detcajaing={n_detalles}, NCR={n_notas}, "
            f"detfactu_NCR={n_detnotas}, series_numero={n_series}"
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
        print("Rollback completo: no se conservo ningun cambio.")
        sys.exit(1)
