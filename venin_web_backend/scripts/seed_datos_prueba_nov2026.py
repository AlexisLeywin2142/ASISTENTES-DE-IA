"""Datos de prueba de noviembre 2026 para Compras, Caja Cobranzas y Notas de Crédito.

Uso (desde venin_web_backend):
    python scripts/seed_datos_prueba_nov2026.py

Solo se ejecuta una vez: los registros creados llevan el prefijo SEED-NOV2026.
Todo va dentro de una transaccion; si falla algo, se revierte completo.
"""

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

INICIO = date(2026, 11, 1)
HOY = date(2026, 11, 26)  # fecha del sistema indicada para esta tarea
SEED = "SEED-NOV2026"
CENTAVOS = Decimal("0.01")
IGV = Decimal("18")


def d2(valor):
    return Decimal(valor).quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def fecha_entre(dias):
    """Fecha determinista dentro del rango 01/11..26/11/2026."""
    return INICIO + timedelta(days=dias % 26)


def aplicar_delta_stock(cambios):
    """Aplica solo el delta calculado por la funcion de stock de la aplicacion.

    cambios: {(idproduct, idsucursal): delta}
    """
    for (producto_id, sucursal_id), delta in cambios.items():
        if delta == 0:
            continue
        articulo = Articulos.objects.get(pk=producto_id)
        campo = f"saldo{int(sucursal_id):05d}"
        if not hasattr(articulo, campo):
            raise AttributeError(f"El articulo {producto_id} no tiene {campo}")
        setattr(articulo, campo, getattr(articulo, campo) + delta)
        articulo.save(update_fields=[campo])


def medir_stock(productos, sucursales):
    """Valor que calcula la app antes de insertar, por producto y sucursal."""
    return {
        (pid, sid): calcular_saldo_articulo(pid, sid, HOY)
        for pid in productos
        for sid in sucursales
    }


def delta_por_insercion(antes):
    """Diferencia entre el calculo de la app despues y antes de insertar."""
    despues = medir_stock([pid for pid, _ in antes], [sid for _, sid in antes])
    return {clave: despues[clave] - valor for clave, valor in antes.items()}


def sembrar_compras():
    if Compras.objects.filter(observa__startswith=SEED).exists():
        print("  Compras: ya existen datos seed, se omite.")
        return 0, 0

    proveedores = list(
        Proveedor.objects.filter(idprovee__gte=21, idprovee__lte=30).order_by("idprovee")
    )
    articulos = list(Articulos.objects.filter(tipo="ART").order_by("idproduct"))
    if not proveedores or len(articulos) < 3:
        raise RuntimeError("No hay proveedores/articulos suficientes para generar compras")

    # Precio de compra mas reciente de cada articulo; si no hay, precio de venta con 15% de descuento.
    precios = {}
    for det in Detcompra.objects.order_by("id_det").values("idproduct_id", "precio", "precioreal"):
        if det["precio"]:
            precios[det["idproduct_id"]] = det["precio"]
        elif det["precioreal"]:
            precios[det["idproduct_id"]] = det["precioreal"]
    for articulo in articulos:
        if articulo.idproduct not in precios:
            base = articulo.valvta or Decimal("60")
            precios[articulo.idproduct] = d2(base * Decimal("0.85"))

    ultimo = Compras.objects.aggregate(Max("numero"))["numero__max"] or "00000000"
    correlativo = int(ultimo)
    productos_usados = set()
    sucursales_usadas = {1, 2}
    antes = None

    # 22 compras: 18 Yura (sucursal 1) y 4 Lima (sucursal 2).
    with transaction.atomic():
        antes = medir_stock([a.idproduct for a in articulos], sucursales_usadas)

        for i in range(22):
            correlativo += 1
            numero = f"{correlativo:08d}"
            sucursal_id = 1 if i < 18 else 2
            fecha = fecha_entre(i * 5)
            estado = "CAN" if i in (3, 8, 14, 19) else "EMI"
            pago = "CRE" if i in (1, 4, 7, 11, 16, 20) else "CON"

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

            valorcom = Decimal("0")
            total_igv = Decimal("0")
            total = Decimal("0")
            cantidad_items = 2 if i % 3 else 3

            for j in range(cantidad_items):
                articulo = articulos[(i * 3 + j) % len(articulos)]
                cantidad = Decimal(8 + (i * 7 + j * 5) % 33)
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
                productos_usados.add(articulo.idproduct)

            compra.valorcom = d2(valorcom)
            compra.igv = d2(total_igv)
            compra.total = d2(total)
            compra.save(update_fields=["valorcom", "igv", "total"])

        aplicar_delta_stock(delta_por_insercion(antes))

    return 22, Detcompra.objects.filter(idcompra__observa__startswith=SEED).count()


def sembrar_cobranzas():
    if Ingreso.objects.filter(concepto__startswith=SEED).exists():
        print("  Cobranzas: ya existen datos seed, se omite.")
        return 0, 0

    facturas = list(
        Factura.objects.filter(
            fecha__range=(INICIO, HOY), clasepago="CRE", estado="EMI"
        )
        .exclude(documen="NCR")
        .order_by("idfactura")
    )
    if len(facturas) < 10:
        raise RuntimeError(f"Se necesitan 10 facturas CRE EMI de noviembre; hay {len(facturas)}")

    # 5 Yura con 1 factura y 3 Lima (2, 2 y 1 facturas) = 10 facturas cobradas.
    grupos = [
        [f for f in facturas if f.idsucursal_id == 1][:5],
        [f for f in facturas if f.idsucursal_id == 2][0:2],
        [f for f in facturas if f.idsucursal_id == 2][2:4],
        [f for f in facturas if f.idsucursal_id == 2][4:5],
    ]
    if any(len(g) == 0 for g in grupos) or sum(len(g) for g in grupos) != 10:
        raise RuntimeError("No hay suficientes facturas CRE por sucursal para 8 cobranzas")

    totales = {0, 2, 4, 5, 7}  # 5 cobros totales; el resto parciales
    with transaction.atomic():
        detalle_id = 0
        for grupo in grupos:
            sucursal_id = grupo[0].idsucursal_id
            fecha_cobro = min(
                HOY, max(facturas[0].fecha, max(f.fecha for f in grupo) + timedelta(days=4))
            )
            total_grupo = Decimal("0")
            planes = []
            for factura in grupo:
                saldo_anterior = d2(factura.saldo if factura.saldo is not None else factura.total)
                if saldo_anterior <= 0:
                    raise RuntimeError(f"La factura {factura.idfactura} no tiene saldo cobrable")
                es_total = detalle_id in totales
                apagar = saldo_anterior if es_total else d2(saldo_anterior * Decimal("0.40"))
                if apagar <= 0:
                    raise RuntimeError("Importe de cobro no valido")
                nuevo_saldo = d2(saldo_anterior - apagar)
                planes.append((factura, saldo_anterior, apagar, nuevo_saldo))
                total_grupo += apagar
                detalle_id += 1

            ingreso = Ingreso.objects.create(
                concepto=f"{SEED}-Cobranza cliente"[:50],
                total=d2(total_grupo),
                fecha=fecha_cobro,
                hora=time(9 + detalle_id % 8, (detalle_id * 7) % 60),
                estado="EMI",
                moneda="PEN",
                tcambio=Decimal("1"),
                idcliente_id=grupo[0].idcliente_id,
                idsucursal_id=sucursal_id,
                importe=d2(total_grupo),
                formapago="10",
                habilitado=False,
            )

            for factura, saldo_anterior, apagar, nuevo_saldo in planes:
                DetCajaIng.objects.create(
                    tipodoc="1",
                    apagar=apagar,
                    saldo=saldo_anterior,
                    nue_saldo=nuevo_saldo,
                    idfactura=factura,
                    idingreso=ingreso,
                )
                # Misma actualizacion que hace add-ingreso.component.ts (solo saldo).
                factura.saldo = nuevo_saldo
                factura.save(update_fields=["saldo"])

    return Ingreso.objects.filter(concepto__startswith=SEED).count(), DetCajaIng.objects.filter(
        idingreso__concepto__startswith=SEED
    ).count()


def sembrar_notas_credito():
    if Factura.objects.filter(documen="NCR", referencia__startswith=SEED).exists():
        print("  Notas de credito: ya existen datos seed, se omite.")
        return 0, 0, 0

    # (idfactura original, serie NCR segun sucursal, dia de la NCR)
    objetivos = [
        (465, "FF01", 10),  # Yura, factura
        (470, "FF01", 16),  # Yura, factura
        (563, "BB01", 12),  # Yura, boleta
        (462, "FF02", 8),   # Lima, factura
        (561, "BB02", 7),   # Lima, boleta
    ]
    correlativos = {}

    with transaction.atomic():
        articulos_afectados = []
        for original_id, serie, dia in objetivos:
            original = Factura.objects.select_related("idcliente").get(pk=original_id)
            if original.documen not in ("FAC", "BOL") or original.estado == "ANU":
                raise RuntimeError(f"La factura {original_id} no es valida para NCR")
            detalle_origen = (
                Detfactu.objects.filter(idfactura=original)
                .select_related("idproduct", "idunidad")
                .order_by("item")
                .first()
            )
            if detalle_origen is None:
                raise RuntimeError(f"La factura {original_id} no tiene detalle")

            correlativos[serie] = correlativos.get(serie, 0) + 1
            numero = f"{correlativos[serie]:08d}"
            articulo = detalle_origen.idproduct
            cantidad = min(Decimal("1"), detalle_origen.cantidad or Decimal("1"))
            precio = d2(detalle_origen.preuni or Decimal("0"))
            if precio <= 0:
                raise RuntimeError(f"Precio invalido en el detalle de la factura {original_id}")
            impneto = d2(cantidad * precio)
            igvi = d2(impneto * IGV / Decimal("100"))
            impnetoct = d2(impneto + igvi)
            fecha_ncr = min(HOY, INICIO + timedelta(days=dia - 1))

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
                motivonota="Devolucion parcial - datos de prueba"[:100],
                saldo=Decimal("0"),
                habilitado=False,
            )

            # Detfactu.save() asigna el item global como lo hace la aplicacion.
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
            articulos_afectados.append(articulo.idproduct)

        # La app busca la serie con clasedoc='NCR' en la tabla numero para el siguiente correlativo.
        for serie, ultimo in correlativos.items():
            fila, _ = Numero.objects.get_or_create(
                serie=serie, clasedoc="NCR", defaults={"ultimo": ultimo}
            )
            if fila.ultimo < ultimo:
                fila.ultimo = ultimo
                fila.save(update_fields=["ultimo"])

    return (
        Factura.objects.filter(documen="NCR", referencia__startswith=SEED).count(),
        Detfactu.objects.filter(idfactura__referencia__startswith=SEED).count(),
        len(correlativos),
    )


def verificar():
    print("\n--- Verificacion (SELECT) ---")
    compras = Compras.objects.filter(observa__startswith=SEED)
    detalles = Detcompra.objects.filter(idcompra__observa__startswith=SEED)
    ingresos = Ingreso.objects.filter(concepto__startswith=SEED)
    cobros = DetCajaIng.objects.filter(idingreso__concepto__startswith=SEED)
    notas = Factura.objects.filter(documen="NCR", referencia__startswith=SEED)
    detnotas = Detfactu.objects.filter(idfactura__referencia__startswith=SEED)

    print("Compras:", compras.count(), "detcompra:", detalles.count(),
          "max fecemi:", compras.aggregate(Max("fecemi"))["fecemi__max"])
    for sid, nombre in [(1, "Yura"), (2, "Lima")]:
        qs = compras.filter(idsucursal_id=sid)
        print(f"  sucursal {sid} ({nombre}):", qs.count(),
              "total S/.:", d2(qs.aggregate(Sum("total"))["total__sum"] or 0))
    print("Total compras S/.:", d2(compras.aggregate(Sum("total"))["total__sum"] or 0))

    print("Ingresos:", ingresos.count(), "detcajaing:", cobros.count(),
          "max fecha:", ingresos.aggregate(Max("fecha"))["fecha__max"])
    for sid in (1, 2):
        qs = ingresos.filter(idsucursal_id=sid)
        print(f"  sucursal {sid}:", qs.count(),
              "cobrado S/.:", d2(qs.aggregate(Sum("total"))["total__sum"] or 0))
    print("Total cobrado S/.:", d2(ingresos.aggregate(Sum("total"))["total__sum"] or 0))

    print("NCR:", notas.count(), "detfactu NCR:", detnotas.count(),
          "max fecha:", notas.aggregate(Max("fecha"))["fecha__max"])
    for sid in (1, 2):
        qs = notas.filter(idsucursal_id=sid)
        print(f"  sucursal {sid}:", qs.count(),
              "total S/.:", d2(qs.aggregate(Sum("total"))["total__sum"] or 0))
    print("Total NCR S/.:", d2(notas.aggregate(Sum("total"))["total__sum"] or 0))

    fechas = (
        [c.fecemi for c in compras if c.fecemi]
        + [i.fecha for i in ingresos if i.fecha]
        + [n.fecha for n in notas if n.fecha]
    )
    if any(f > HOY for f in fechas):
        raise RuntimeError("Hay fechas posteriores a la fecha del sistema")
    if any(f < INICIO for f in fechas):
        raise RuntimeError("Hay fechas anteriores al 01/11/2026")
    print("Fechas: todas entre 2026-11-01 y 2026-11-26 OK")

    numeros = list(compras.values_list("numero", flat=True))
    if len(numeros) != len(set(numeros)):
        raise RuntimeError("Correlativos de compras repetidos")
    print("Correlativos compras: sin repetir")


def main():
    print(f"Seed noviembre 2026 (fecha sistema {HOY.isoformat()})")
    with transaction.atomic():
        n_compras, n_detcompra = sembrar_compras()
        n_ingresos, n_cobros = sembrar_cobranzas()
        n_notas, n_detnotas, n_series = sembrar_notas_credito()
        verificar()
        print(
            f"\nInsertados: compras={n_compras}, detcompra={n_detcompra}, "
            f"ingreso={n_ingresos}, detcajaing={n_cobros}, NCR={n_notas}, "
            f"detfactu_NCR={n_detnotas}, series_numero={n_series}"
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
        print("Rollback completo: no se conservo ningun cambio.")
        sys.exit(1)
