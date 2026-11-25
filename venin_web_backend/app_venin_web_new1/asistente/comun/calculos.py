# Solo columnas de importe/cantidad pueden aportar a la fila TOTAL.
# Nunca se suman RUC, DNI, códigos, números de comprobante, teléfonos, fechas ni porcentajes.
_EXCLUIDOS_TOTALES = (
    "ruc", "dni", "codigo", "código", "serie", "numero", "número", "nro",
    "telefono", "teléfono", "celular", "documen", "clasepago", "moneda",
    "id", "fecha", "anio", "año", "mes", "year", "month", "dia", "periodo",
    "estado", "posicion", "vendedor", "porcentaje", "_pct", "variacion",
    "diferencia", "promedio", "tasa", "precio", "costo", "unitario", "factor",
)
_COLUMNAS_IMPORTE = (
    "total", "subtotal", "igv", "monto", "importe", "cantidad", "saldo",
    "ganancia", "neto", "stock", "venta", "compra",
)
# Columnas de conteo (número de comprobantes, días, clientes, etc.) también se suman.
_COLUMNAS_CONTEO = (
    "facturas", "boletas", "comprobantes", "num_comprobantes", "num_clientes",
    "clientes", "productos", "articulos", "registros", "dias", "num_",
)
_PRIO_KPIS = ("total_vendido", "totalventa", "totalvta", "total_venta",
              "ganancia", "neto", "cantidad_comprobante", "cantidad",
              "igv", "importe", "monto", "saldo")


def _es_excluido_total(col: str) -> bool:
    """Excluye identificadores/fechas sin confundir 'id' dentro de 'vendido', etc."""
    import re
    claves_palabra = {"id", "anio", "año", "mes", "year", "month", "dia", "dias"}
    for clave in _EXCLUIDOS_TOTALES:
        if clave in claves_palabra:
            if re.search(rf"(?:^|_){re.escape(clave)}(?:_|$)", col):
                return True
        elif clave in col:
            return True
    return False


def es_columna_importe(nombre: str) -> bool:
    """True solo para columnas numéricas de importe/cantidad."""
    col = (nombre or "").lower()
    if _es_excluido_total(col):
        return False
    return any(k in col for k in _COLUMNAS_IMPORTE + _COLUMNAS_CONTEO)


def calcular_totales_y_kpis(columnas: list, filas: list,
                            requerir_todos: bool = False) -> dict:
    """
    Calcula totales solo para columnas de importe/cantidad.

    requerir_todos=True: solo suma columnas donde TODAS las filas son numéricas (Excel).
    requerir_todos=False: suma columnas con al menos un valor numérico (PDF/vista previa).
    Retorna {nombre_columna: valor_redondeado}.
    """
    if not columnas or not filas:
        return {}
    totales = {}
    for c_idx, col_name in enumerate(columnas):
        if not es_columna_importe(col_name):
            continue

        def _to_num(v):
            try:
                return float(v)
            except (TypeError, ValueError):
                return None

        vals = [_to_num(row[c_idx]) for row in filas]
        vals = [v for v in vals if v is not None]
        if vals and (not requerir_todos or len(vals) == len(filas)):
            totales[col_name] = round(sum(vals), 2)
    return totales


def ordenar_kpis(totales: dict) -> list:
    """Hasta 4 KPIs ordenadas por prioridad de negocio. Retorna lista de (clave, valor)."""
    def _rank(col):
        return next((i for i, k in enumerate(_PRIO_KPIS) if k in col.lower()), len(_PRIO_KPIS))
    return sorted(totales.items(), key=lambda x: _rank(x[0]))[:4]
