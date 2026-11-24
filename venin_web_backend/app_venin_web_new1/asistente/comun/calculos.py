_SKIP_TOTALES = frozenset({
    "serie", "numero", "estado", "documen", "clasepago", "moneda",
    "anio", "año", "mes", "year", "month", "preuni", "precio",
    "tcambio", "periodo",
})
# [Fix 2] Substrings que no deben sumarse (deltas, porcentajes, promedios)
_SKIP_SUBSTR_TOTALES = ("diferencia", "variacion", "_pct", "porcentaje", "promedio", "tasa",
                        "precio", "costo", "unitario")
_PRIO_KPIS = ("total_vendido", "totalventa", "totalvta", "total_venta",
              "ganancia", "neto", "cantidad_comprobante", "cantidad",
              "igv", "importe", "monto", "saldo")


def calcular_totales_y_kpis(columnas: list, filas: list,
                             requerir_todos: bool = False) -> dict:
    """
    Calcula totales por columna numérica, excluyendo IDs, fechas y estados.
    requerir_todos=True: solo suma columnas donde TODAS las filas son numéricas (Excel).
    requerir_todos=False: suma columnas con al menos un valor numérico (PDF).
    Retorna {nombre_columna: valor_redondeado}.
    """
    if not columnas or not filas:
        return {}
    totales = {}
    for c_idx, col_name in enumerate(columnas):
        col_l = col_name.lower()
        if (col_l in _SKIP_TOTALES or col_l.startswith("id")
                or any(k in col_l for k in _SKIP_SUBSTR_TOTALES)):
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
