"""Generacion de preguntas de seguimiento sugeridas al usuario."""
import re as _re


def _generar_preguntas_relacionadas(pregunta: str, columnas: list, categoria: str,
                                    context: dict = None) -> list:
    """Genera hasta 3 preguntas de seguimiento seg\u00fan categor\u00eda.
    Para no-admin filtra menciones de sucursales ajenas del texto sugerido."""
    p = pregunta.lower()
    _VENTA_KEYS = ("vendido", "vendidos", "mas vendido", "m\u00e1s vendido", "ventas de", "ventas del")
    if any(k in p for k in _VENTA_KEYS):
        categoria = "financiero"

    MES_ANTERIOR = {
        "enero": "diciembre", "febrero": "enero", "marzo": "febrero",
        "abril": "marzo", "mayo": "abril", "junio": "mayo",
        "julio": "junio", "agosto": "julio", "septiembre": "agosto",
        "octubre": "septiembre", "noviembre": "octubre", "diciembre": "noviembre",
    }
    MESES = list(MES_ANTERIOR.keys())
    mes_actual = next((m for m in MESES if m in p), None)
    sufijo_mes = f" de {mes_actual}" if mes_actual else ""

    def _base(texto):
        b = _re.sub(r"\b(por dia|por semana|por mes|diario|semanal|mensual)\b", "", texto).strip()
        return _re.sub(r"\s{2,}", " ", b)

    sugerencias = []

    if categoria == "inventario":
        sugerencias = [
            "Stock bajo",
            "Stock por marca",
            f"Top 5 productos con m\u00e1s stock{sufijo_mes}".capitalize(),
        ]
    elif categoria == "financiero":
        es_semana = any(w in p for w in ("semana", " dia", "diario", "semanales", "semanal"))
        if mes_actual:
            mes_ant = MES_ANTERIOR[mes_actual]
            sugerencias = [
                f"Ventas de {mes_ant}",
                f"Ventas de {mes_actual} por cliente",
                f"Top 5 productos de {mes_actual}",
            ]
        elif es_semana:
            sugerencias = [
                "Ventas de la semana pasada",
                "Ventas de esta semana por cliente",
                "Top 5 productos de esta semana",
            ]
        else:
            sugerencias = [
                "Ventas del mes anterior",
                "Ventas de este mes por cliente",
                "Top 5 productos",
            ]
    elif categoria == "compras":
        if mes_actual:
            mes_ant = MES_ANTERIOR[mes_actual]
            sugerencias = [
                f"Compras de {mes_ant}",
                f"Compras de {mes_actual} por proveedor",
            ]
        else:
            sugerencias = [
                "Compras del mes anterior",
                "Compras de este mes por proveedor",
            ]
    else:
        if mes_actual:
            mes_ant = MES_ANTERIOR[mes_actual]
            sugerencias = [
                f"Ventas de {mes_ant}",
                f"Ventas de {mes_actual} por cliente",
                f"Top 5 productos de {mes_actual}",
            ]
        else:
            es_semana = any(w in p for w in ("semana", " dia", "diario", "semanales"))
            if es_semana:
                sugerencias = [
                    "Ventas de la semana pasada",
                    "Ventas de esta semana por cliente",
                    "Top 5 productos de esta semana",
                ]
            else:
                sugerencias = [
                    "Ventas del mes anterior",
                    "Ventas de este mes por cliente",
                    "Top 5 productos",
                ]

    # Para no-admin: eliminar menci\u00f3n de sucursal ajena del texto de cada sugerencia
    if context and not context.get("is_admin") and context.get("sucursal_nombre"):
        _mi_suc = context["sucursal_nombre"].lower()
        limpias = []
        for s in sugerencias:
            limpio = _re.sub(
                r'(?:de|en|para|la)?\s*sucursal\s+\w+(?:\s+\w+)?',
                lambda m: m.group(0) if _mi_suc in m.group(0).lower() else '',
                s, flags=_re.IGNORECASE,
            )
            limpio = _re.sub(r'\s{2,}', ' ', limpio).strip()
            limpias.append(limpio or s)
        sugerencias = limpias

    seen, result = set(), []
    for s in sugerencias:
        s = s.strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            result.append(s)
        if len(result) >= 3:
            break
    return result
