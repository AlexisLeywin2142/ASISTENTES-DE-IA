"""Alertas de inventario y cobranzas, en Python y con datos reales.

El stock es al día de hoy: NUNCA se pide periodo. Respeta la columna saldo de
la sucursal del usuario (suma de saldos para administradores).
"""
import logging
import os
from datetime import date

from django.db import connection

from .marcas import _saldo_expr

logger = logging.getLogger(__name__)

# Umbral configurable por variable de entorno; solo se usa si el producto no
# tiene stockmin (0 o NULL). Nunca se inventa el mínimo del producto.
_UMBRAL_CONFIG = 5
try:
    _UMBRAL_CONFIG = max(1, int(os.environ.get("SERPICO_STOCK_UMBRAL", "5")))
except (TypeError, ValueError):
    _UMBRAL_CONFIG = 5

_RE_ALERTAS = (
    "sin stock", "stock bajo", "se estan acabando", "se están acabando",
    "acabando", "necesita atencion", "necesita atención", "por reponer",
    "reponer", "alertas", "alerta",
)


def es_alertas(texto: str) -> bool:
    t = str(texto or "").lower()
    return any(k in t for k in _RE_ALERTAS)


def _filtro_sucursal_factura(context: dict, alias: str = "f") -> str:
    if not context.get("is_admin") and context.get("sucursal_id"):
        return f"  AND {alias}.idsucursal = {int(context['sucursal_id'])}"
    return ""


def calcular(context: dict, pregunta: str) -> dict | None:
    """Devuelve los datos reales de alertas o None si no aplica."""
    if not es_alertas(pregunta):
        return None
    saldo = _saldo_expr(context)
    hoy = date.today()

    sql = "\n".join([
        "SELECT a.codigo, a.nombre,",
        f" {saldo} AS stock,",
        " COALESCE(a.stockmin, 0) AS minimo,",
        " COALESCE(a.stockmini, 0) AS minimo_ini,",
        " a.valvta AS precio",
        "FROM articulos a",
        f"WHERE {saldo} <= {_UMBRAL_CONFIG}"
        f"   OR (COALESCE(a.stockmin, 0) > 0 AND {saldo} <= a.stockmin)",
        "ORDER BY stock ASC, a.nombre ASC",
        "LIMIT 200",
    ])
    try:
        with connection.cursor() as cur:
            cur.execute(sql)
            productos = [list(r) for r in cur.fetchall()]
    except Exception as exc:
        logger.error("alertas: falló la consulta de stock: %s", exc)
        return {"error": "No pude obtener el stock actual en este momento."}

    sin_stock, bajo = [], []
    ue = [f.lower() for f in (context.get("sucursal_nombre") or "").split()]
    for fila in productos:
        codigo, nombre, stock, minimo, minimo_ini, precio = fila
        stock_v = float(stock or 0)
        min_v = float(minimo or 0) or float(minimo_ini or 0)
        umbral_usado = min_v if min_v > 0 else float(_UMBRAL_CONFIG)
        origen = "mínimo registrado" if min_v > 0 else f"umbral configurable ({_UMBRAL_CONFIG})"
        filas_tabla = [
            str(codigo or "").strip(),
            str(nombre or "").strip(),
            f"{stock_v:,.2f}",
            f"{umbral_usado:,.2f}",
            "Reponer de inmediato" if stock_v <= 0 else "Reponer esta semana",
        ]
        if stock_v <= 0:
            sin_stock.append(filas_tabla)
        else:
            bajo.append(filas_tabla)

    # Segunda sección SOLO si el dato real existe: factura.fvcto + saldo.
    sql_venc = "\n".join([
        "SELECT c.nombre, f.serie, f.numero, f.fvcto,",
        "       COALESCE(f.saldo, 0) AS pendiente",
        "FROM factura f",
        "LEFT JOIN clientes c ON c.idcliente = f.idcliente",
        "WHERE f.estado = 'EMI' AND f.clasepago = 'CRE'",
        "  AND COALESCE(f.saldo, 0) > 0",
        "  AND f.fvcto IS NOT NULL AND f.fvcto < CURDATE()",
        _filtro_sucursal_factura(context, "f"),
        "ORDER BY f.fvcto ASC",
        "LIMIT 50",
    ])
    vencidas = {"columnas": [], "filas": []}
    try:
        with connection.cursor() as cur:
            cur.execute(sql_venc)
            filas_v = [list(r) for r in cur.fetchall()]
        if filas_v:
            vencidas = {
                "columnas": ["Cliente", "Comprobante", "Vencimiento", "Por cobrar"],
                "filas": [
                    [str(f[0] or "").strip(),
                     f"{str(f[1] or '').strip()}-{str(f[2] or '').strip()}",
                     f[3].strftime("%d/%m/%Y") if hasattr(f[3], "strftime") else str(f[3] or ""),
                     f"S/ {float(f[4] or 0):,.2f}"]
                    for f in filas_v
                ],
            }
    except Exception as exc:
        logger.error("alertas: falló la consulta de vencidas: %s", exc)

    tarjetas = [
        {"etiqueta": "Sin stock", "valor": f"{len(sin_stock)}", "principal": True},
        {"etiqueta": "Stock bajo", "valor": f"{len(bajo)}"},
    ]
    filas = sin_stock + bajo
    nota = ("Stock al " + hoy.strftime("%d/%m/%Y") + ". El mínimo usado es el de "
            "cada producto cuando está registrado; si no lo está, se usa el umbral "
            f"configurable de {_UMBRAL_CONFIG} unidades (variable SERPICO_STOCK_UMBRAL). "
            "No se proyecta demanda ni se inventan datos.")

    partes = []
    if sin_stock:
        partes.append(f"**{len(sin_stock)} productos sin stock**")
    if bajo:
        partes.append(f"**{len(bajo)} con stock bajo**")
    if not partes:
        respuesta = (f"Al {hoy.strftime('%d/%m/%Y')} no hay productos sin stock ni por debajo "
                     f"del mínimo registrado o del umbral de {_UMBRAL_CONFIG} unidades "
                     "en tu sucursal.")
    else:
        respuesta = ("Al " + hoy.strftime("%d/%m/%Y") + ": " + " y ".join(parts)
                     + ". " + nota)
    if vencidas["filas"]:
        total_v = sum(float(f[3].replace("S/ ", "").replace(",", "")) for f in vencidas["filas"])
        respuesta += (f" Además hay {len(vencidas['filas'])} facturas vencidas por cobrar "
                      f"por S/ {total_v:,.2f}.")
    respuesta += " ¿Quieres verlo en tabla, en PDF o solo los productos más críticos?"

    return {
        "titulo": "Alertas de stock y cobranzas",
        "respuesta": respuesta,
        "pregunta": pregunta,
        "sucursal": context.get("sucursal_nombre") or "General",
        "periodo": f"Al día de hoy ({hoy:%d/%m/%Y})",
        "tarjetas": tarjetas,
        "columnas": ["Código", "Producto", "Stock", "Mínimo / umbral", "Acción sugerida"],
        "filas": filas,
        "vencidas": vencidas,
        "nota": nota,
        "conclusion": (
            f"Al {hoy:%d/%m/%Y}: {len(sin_stock)} productos sin stock y "
            f"{len(bajo)} con stock bajo en la sucursal consultada. "
            + (f"Hay {len(vencidas['filas'])} facturas vencidas por cobrar. "
               if vencidas["filas"] else "No hay facturas vencidas por cobrar. ")
            + "Datos reales, sin proyecciones."
        ),
        "sql": sql,
        "pregunta_final": "¿Quieres verlo en tabla, en PDF o solo los productos más críticos?",
    }
