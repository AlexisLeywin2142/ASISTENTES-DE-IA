from datetime import datetime
from .formatos import _MONEY_PRIORITY, _MONTH_NAMES

_SKIP_NUM      = ("id", "serie", "numero", "codigo", "preuni", "precio",
                  "moneda", "tcambio", "clasepago", "estado")
_DOC_FIRST_COL = ("serie", "numero", "codigo", "idfactura", "idcompra",
                  "idproduct", "idcliente", "idprovee", "ruc", "dni", "documen")
_SKIP_LABEL    = ("idfactura", "idproduct", "idcliente", "idvende",
                  "idsucursal", "idcompra", "idprovee")
_TIME_KEYS     = ("fecha", "mes", "month", "semana", "week",
                  "dia", "day", "anio", "year", "periodo", "trimestre")

_STOCK_TYPE_KEYS  = ("stock", "existencia", "saldo00001", "nivel_stock")
_CLIENT_TYPE_KEYS = ("cliente", "ruc", "dni", "direccion")
_COMPRA_TYPE_KEYS = ("proveedor", "orden_compra", "razonsocial")
_MONEY_TYPE_KEYS  = ("total", "ganancia", "igv", "monto", "valorvta", "precio", "importe")


def detectar_tipo_reporte(columnas: list) -> str:
    col_l = [c.lower() for c in columnas]
    has_stock  = any(any(k in c for k in _STOCK_TYPE_KEYS)  for c in col_l)
    has_money  = any(any(k in c for k in _MONEY_TYPE_KEYS)  for c in col_l)
    has_compra = any(any(k in c for k in _COMPRA_TYPE_KEYS) for c in col_l)
    has_client = any(any(k in c for k in _CLIENT_TYPE_KEYS) for c in col_l)
    if has_stock and not has_money:
        return "inventario"
    if has_compra:
        return "compras"
    if has_client:
        return "clientes"
    if has_money:
        return "financiero"
    return "conteo"


def _is_num(col: str, val) -> bool:
    return isinstance(val, (int, float)) and not any(k in col for k in _SKIP_NUM)


def _is_label(col: str, val) -> bool:
    return not isinstance(val, (int, float)) and not any(k in col for k in _SKIP_LABEL)


def _resolver_ejes(col_l: list, filas: list):
    """
    Devuelve (num_idx, labels, filas_out):
    - num_idx:   columna numérica más relevante (prioriza dinero > cantidad).
    - labels:    lista de strings para el eje X, nunca enteros puros.
    - filas_out: filas originales o filas agregadas (opción 1.5).
    """
    sample = filas[0]

    # Eje Y: buscar columna de dinero por prioridad → fallback: primera numérica válida
    num_idx = None
    for key in _MONEY_PRIORITY:
        idx = next((i for i, c in enumerate(col_l)
                    if key in c and _is_num(c, sample[i])), None)
        if idx is not None:
            num_idx = idx
            break
    if num_idx is None:
        num_idx = next((i for i, (c, v) in enumerate(zip(col_l, sample))
                        if _is_num(c, v)), None)

    # Eje X opción 1: columna de texto tipo "periodo" (DATE_FORMAT)
    periodo_idx = next((i for i, c in enumerate(col_l)
                        if c in ("periodo", "fecha_texto", "periodo_txt")
                        and isinstance(sample[i], str)), None)
    if periodo_idx is not None:
        return num_idx, [str(r[periodo_idx])[:20] for r in filas], filas

    # Eje X opción 1.5: columna "fecha" → agrupar por fecha, sumar Y
    fecha_idx = next((i for i, c in enumerate(col_l) if "fecha" in c), None)
    if fecha_idx is not None and num_idx is not None:
        grupos: dict = {}
        for r in filas:
            fv = r[fecha_idx]
            if fv is None:
                continue
            if hasattr(fv, "strftime"):
                key = fv.strftime("%b %Y")
            else:
                s = str(fv)
                try:
                    key = datetime.strptime(s[:10], "%Y-%m-%d").strftime("%b %Y")
                except (ValueError, TypeError):
                    key = s[:10]
            grupos[key] = grupos.get(key, 0.0) + float(r[num_idx] if r[num_idx] is not None else 0)
        if grupos:
            filas_agr = []
            for suma in grupos.values():
                row = [None] * len(col_l)
                row[num_idx] = suma
                filas_agr.append(row)
            return num_idx, list(grupos.keys()), filas_agr

    # Eje X opción 2: columna mes numérica → formatear "Ene 2026"
    mes_idx  = next((i for i, c in enumerate(col_l) if c in ("mes", "month")), None)
    anio_idx = next((i for i, c in enumerate(col_l) if c in ("anio", "año", "year")), None)
    if mes_idx is not None:
        def _fmt_mes(row):
            try:
                nombre = _MONTH_NAMES.get(int(row[mes_idx]), str(row[mes_idx]))
            except (ValueError, TypeError):
                nombre = str(row[mes_idx])[:10]
            return f"{nombre} {row[anio_idx]}" if anio_idx is not None else nombre
        return num_idx, [_fmt_mes(r) for r in filas], filas

    # Eje X opción 3: primera columna de texto válida — excluye _DOC_FIRST_COL
    text_idx = next((i for i, (c, v) in enumerate(zip(col_l, sample))
                     if _is_label(c, v) and not any(k in c for k in _DOC_FIRST_COL)), None)
    if text_idx is not None:
        return num_idx, [str(r[text_idx])[:20] for r in filas], filas

    # Fallback: "Fila N"
    return num_idx, [f"Fila {i + 1}" for i in range(len(filas))], filas
