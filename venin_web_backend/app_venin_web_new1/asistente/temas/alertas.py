"""Alertas de inventario y cobranzas, en Python y con datos reales.

El stock es al día de hoy: NUNCA se pide periodo. Respeta la columna saldo de
la sucursal del usuario (suma de saldos para administradores).
"""
import logging
import re as _re
from datetime import date

from django.db import connection

from .productos import _build_stock_bajo_sql

logger = logging.getLogger(__name__)

# CRITERIO ÚNICO de stock: la misma función que usa «productos con stock bajo».
# Así «alertas» y esa consulta siempre coinciden. Además se incluye stock 0.
_CRITERIO_TEXTO = (
    "Criterio único: stock menor o igual al mínimo registrado del producto "
    "(stockmin; si es 0 o NULL se usa 11) y como máximo 1.5 veces ese mínimo; "
    "se incluyen productos con stock 0."
)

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
    hoy = date.today()

    # Mismo SQL y mismo umbral que «qué productos tienen stock bajo». La única
    # adaptación es incluir también el stock 0 (el SQL base exige stock > 0).
    sql = _build_stock_bajo_sql(
        context.get("sucursal_id"), bool(context.get("is_admin")),
        context.get("sucursales"))
    sql = _re.sub(r"(\bWHERE\s+.+?)\s>\s0(\s+AND\b)", r"\1 >= 0\2", sql, count=1)
    try:
        with connection.cursor() as cur:
            cur.execute(sql)
            productos = [list(r) for r in cur.fetchall()]
    except Exception as exc:
        logger.error("alertas: falló la consulta de stock: %s", exc)
        return {"error": "No pude obtener el stock actual en este momento."}

    sin_stock, bajo = [], []
    for fila in productos:
        codigo, nombre, _unidad, stock, minimo, _faltan, nivel = fila[:7]
        stock_v = float(stock or 0)
        umbral_usado = float(minimo or 0)
        critico = str(nivel or "").strip().upper() == "CRITICO"
        filas_tabla = [
            str(codigo or "").strip(),
            str(nombre or "").strip(),
            f"{stock_v:,.2f}",
            f"{umbral_usado:,.2f}",
            "Reponer de inmediato" if stock_v <= 0 or critico
            else "Reponer esta semana",
        ]
        if stock_v <= 0:
            sin_stock.append(filas_tabla)
        else:
            bajo.append(filas_tabla)

    # Segunda sección SOLO si el dato real existe: factura.fvcto + saldo.
    sql_venc = "\n".join([
        "SELECT COALESCE(NULLIF(TRIM(c.nombre), ''),"
        "                NULLIF(TRIM(c.apellidos), ''),"
        "                NULLIF(TRIM(c.ruc), ''),"
        "                CONCAT('Cliente ', f.idcliente)) AS cliente,",
        "       f.serie, f.numero, f.fvcto,",
        "       COALESCE(f.saldo, 0) AS pendiente,",
        "       DATEDIFF(CURDATE(), f.fvcto) AS dias_vencida",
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
                "columnas": ["Cliente", "Comprobante", "Vencimiento",
                             "Días vencida", "Por cobrar"],
                "filas": [
                    [str(f[0] or "").strip(),
                     f"{str(f[1] or '').strip()}-{str(f[2] or '').strip()}",
                     f[3].strftime("%d/%m/%Y") if hasattr(f[3], "strftime") else str(f[3] or ""),
                     str(int(f[5] or 0)),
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
    dia = hoy.strftime("%d/%m/%Y")
    nota = (f"Stock al {dia}. {_CRITERIO_TEXTO} Datos reales de la sucursal "
            "consultada; no se proyecta demanda ni se inventan datos.")

    partes = []
    if sin_stock:
        partes.append(f"**{len(sin_stock)} producto{'s' if len(sin_stock) != 1 else ''} sin stock**")
    if bajo:
        partes.append(f"**{len(bajo)} con stock bajo**")
    if not partes:
        respuesta = (f"Al {dia} no hay productos sin stock ni con stock bajo "
                     "según el criterio único. " + _CRITERIO_TEXTO)
    else:
        respuesta = f"Al {dia}: " + " y ".join(partes) + ". " + _CRITERIO_TEXTO
    if vencidas["filas"]:
        total_v = sum(float(f[4].replace("S/ ", "").replace(",", "")) for f in vencidas["filas"])
        respuesta += (f" Además hay {len(vencidas['filas'])} facturas vencidas por cobrar "
                      f"por S/ {total_v:,.2f}.")
    respuesta += f" Stock al {dia}, sin proyecciones. ¿Quieres verlo en tabla, en PDF o solo los productos más críticos?"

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
            f"Al {dia}: {len(sin_stock)} productos sin stock y "
            f"{len(bajo)} con stock bajo en la sucursal consultada. "
            + _CRITERIO_TEXTO + " "
            + (f"Hay {len(vencidas['filas'])} facturas vencidas por cobrar. "
               if vencidas["filas"] else "No hay facturas vencidas por cobrar. ")
            + "Datos reales, sin proyecciones."
        ),
        "sql": sql,
        "pregunta_final": "¿Quieres verlo en tabla, en PDF o solo los productos más críticos?",
    }
