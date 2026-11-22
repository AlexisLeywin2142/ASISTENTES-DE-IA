import re
from datetime import date, datetime

_MONEY_KEYS = ("total", "venta", "ganancia", "neto", "importe", "monto",
               "igv", "precio", "saldo", "costo", "valor", "bruto", "pagar")
_MONTH_NAMES = {
    1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic",
}
_MONEY_PRIORITY = ("total_vendido", "totalventa", "total_venta", "monto_total",
                   "ganancia_neta", "ganancia", "total", "neto", "importe",
                   "monto", "valor", "bruto")

# ── columnas de dinero (lista exacta) ────────────────────────────────────────
_MONEY_COLS = (
    "total_vendido", "total_facturas", "total_boletas", "igv",
    "ganancia_neta", "monto_total", "subtotal", "total", "diferencia_mes",
    "valor_inventario", "costo", "precio_venta",
)

# ── columnas de conteo (enteros, sin S/) ─────────────────────────────────────
_COUNT_KEYS = (
    "num_", "facturas", "boletas", "comprobantes", "cantidad",
    "total_productos", "con_stock", "sin_stock", "criticos", "en_alerta",
)

# ── columnas de texto puro (sin formato numérico) ────────────────────────────
_TEXT_KEYS = (
    "ruc", "dni", "codigo", "serie", "numero",
    "telefono", "anio", "mes",
)

# ── columnas de fecha reconocidas ────────────────────────────────────────────
_DATE_COLS = (
    "fecha", "fecha_emision", "fecha_registro", "fecha_creacion",
    "fecha_venta", "fecha_compra", "fecha_pago",
    "ultima_compra", "fecha_ingreso", "fecha_vencimiento",
)

# ── mapeo de estados y tipos de comprobante ───────────────────────────────────
_ESTADO_MAP = {
    "EMI": "Emitido",  "CAN": "Cancelado", "CJE": "Canje",    "ANU": "Anulado",
    "FAC": "Factura",  "BOL": "Boleta",    "NCR": "Nota de crédito",
}

# ── encabezados legibles ──────────────────────────────────────────────────────
_HEADER_MAP = {
    "posicion":         "#",
    "ruc":              "RUC / DNI",
    "num_compras":      "N° Compras",
    "num_facturas":     "N° Facturas",
    "num_boletas":      "N° Boletas",
    "num_comprobantes": "N° Comprobantes",
    "monto_total":      "Monto Total",
    "ultima_compra":    "Última Compra",
    "facturas":         "Facturas",
    "boletas":          "Boletas",
    "comprobantes":     "Comprobantes",
    "total_facturas":   "Total Facturas",
    "total_boletas":    "Total Boletas",
    "total_vendido":    "Total Vendido",
    "igv":              "IGV",
    "ganancia_neta":    "Ganancia Neta",
    "diferencia_mes":   "Diferencia vs Mes Ant.",
    "variacion_pct":    "Variación %",
    "dia":              "Día",
    "periodo":          "Período",
    "tipo_documento":   "Tipo",
    "vence":            "Vence",
    "porcentaje_total": "% del Total",
    "stock_minimo":     "Stock Mín.",
    "valor_inventario": "Valor Inventario",
    "precio_venta":     "Precio Venta",
    "nivel_stock":      "Nivel Stock",
    "total_productos":  "Total Productos",
    "con_stock":        "Con Stock",
    "sin_stock":        "Sin Stock",
    "criticos":         "Críticos",
    "en_alerta":        "En Alerta",
}


def _fmt_label(val):
    """Formato separador de miles para etiquetas de barra (ej: 1,234)."""
    if val is None:
        return ""
    return f"{float(val):,.0f}"


def formatear_encabezado(col: str) -> str:
    """Devuelve el nombre legible de una columna."""
    key = col.lower()
    if key in _HEADER_MAP:
        return _HEADER_MAP[key]
    return col.replace("_", " ").title()


def formatear_celda(col: str, val) -> str:
    """
    Aplica el formato correcto a un valor según el nombre de columna.
    Retorna siempre un string listo para mostrar.
    """
    col_l = col.lower()

    # Columnas con signo delta — muestran "—" si son None (en lugar de cadena vacía)
    if col_l in ("diferencia_mes", "variacion_pct"):
        if val is None:
            return "—"
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            return str(val)
        sign = "(+)" if val >= 0 else "(-)"
        if col_l == "diferencia_mes":
            return f"{sign} S/ {abs(val):,.2f}"
        return f"{sign} {abs(val):.1f} %"

    if val is None:
        return ""

    # Texto puro: sin formato numérico
    if any(k in col_l for k in _TEXT_KEYS):
        return str(val)

    # Estados / tipos de comprobante
    if col_l in ("estado", "tipo_documento", "tipo_comprobante", "tipo", "documento"):
        s = str(val).strip().upper()
        return _ESTADO_MAP.get(s, str(val))

    # Fechas (objetos date/datetime)
    if isinstance(val, (date, datetime)):
        return val.strftime("%d/%m/%Y")

    # Fechas (strings ISO "YYYY-MM-DD...")
    if isinstance(val, str):
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", val)
        if m and col_l in _DATE_COLS:
            return f"{m.group(3)}/{m.group(2)}/{m.group(1)}"
        return str(val)

    # A partir de aquí val es numérico
    if not isinstance(val, (int, float)) or isinstance(val, bool):
        return str(val)

    # Porcentajes
    if col_l.startswith("porcentaje_") or col_l == "porcentaje":
        return f"{val:.1f} %"
    if col_l.startswith("variacion_"):   # variacion_* genérico (diferencia_mes/variacion_pct ya capturados arriba)
        sign = "(+)" if val >= 0 else "(-)"
        return f"{sign} {abs(val):.1f} %"

    # Dinero (lista explícita)
    if col_l in _MONEY_COLS:
        return f"S/ {val:,.2f}"

    # Conteos
    if any(k in col_l for k in _COUNT_KEYS):
        return f"{int(val)}" if val == int(val) else f"{val:,.2f}"

    # Numérico genérico: entero si es entero, 2 decimales si no
    if val == int(val):
        return f"{int(val)}"
    return f"{val:,.2f}"
