"""Limpieza y formateo del texto de respuesta final.

Funciones puras que depuran el texto que llega de Gemini o del orquestador
antes de enviarlo al frontend: sin acceso a BD.
"""
import re as _re

from .periodos import _anotar_periodo_en_curso


def _resumen_claro_o_total(texto: str, totales: dict = None) -> str:
    """Descarta resúmenes de Gemini que solo repiten filas con '% vs' y devuelve el total."""
    if not texto:
        return texto
    _s = str(texto)
    _ruido = (
        _re.search(r"\d{1,2}/\d{1,2}/\d{4}[^.]{0,120}\bvendi[oó]\b", _s, _re.IGNORECASE)
        and _re.search(r"\bvs\b", _s, _re.IGNORECASE)
        and _re.search(r"\d+(?:\.\d+)?\s*%", _s)
    )
    if not _ruido:
        return _s
    _tot = None
    for _col, _val in (totales or {}).items():
        if any(k in str(_col).lower() for k in ("total", "vendido", "importe")):
            _tot = _val
            break
    if _tot is None:
        return ""
    return f"Total del per\u00edodo: S/ {float(_tot):,.2f}."


def _limpiar_texto_respuesta(texto: str, pregunta: str = "", filas: int = 0) -> str:
    """Deja el texto final listo para mostrar: sin dobles espacios/puntos y con singular coherente."""
    if not texto:
        return texto
    _ya_anotado = str(texto).startswith("\x00SIN_ANOTAR_PERIODO")
    if _ya_anotado:
        texto = str(texto)[len("\x00SIN_ANOTAR_PERIODO"):]
    limpio = _re.sub(r"[ \t]{2,}", " ", str(texto)).strip()
    limpio = _re.sub(r"\s+([.,;:])", r"\1", limpio)
    limpio = _re.sub(r"\.{2,}", ".", limpio)
    limpio = _re.sub(r"\b1\s+registros\b", "1 registro", limpio, flags=_re.IGNORECASE)
    limpio = _re.sub(r"\bun\s+registros\b", "un registro", limpio, flags=_re.IGNORECASE)
    limpio = _re.sub(r"\b1\s+filas\b", "1 fila", limpio, flags=_re.IGNORECASE)
    # No capitalizar nombres de mes/día a mitad de frase ("ventas Diarias").
    _nombres_ctx = ("enero", "febrero", "marzo", "abril", "mayo", "junio",
                    "julio", "agosto", "septiembre", "octubre", "noviembre",
                    "diciembre", "lunes", "martes", "miercoles", "mi\u00e9rcoles",
                    "jueves", "viernes", "sabado", "s\u00e1bado", "domingo",
                    "ventas", "compras", "registros", "diarias", "diario")
    for _nombre in _nombres_ctx:
        limpio = _re.sub(
            rf"(?<=[^\s.!?;:])\s+{_nombre.capitalize()}\b",
            " " + _nombre, limpio,
        )
    # Unificar porcentajes con 1 decimal y espacio antes del símbolo.
    def _pct_txt(m):
        return f"{round(float(m.group(1)), 1)} %"
    limpio = _re.sub(r"(?<![\w])([+-]?\d+(?:\.\d+)?)\s*%", _pct_txt, limpio)
    if not _ya_anotado:
        limpio = _anotar_periodo_en_curso(limpio, pregunta)
    # Tope global: ninguna fecha explícita (incluido texto de Gemini) puede ser
    # posterior a hoy. Cubre respuestas tipo "(01/10 al 30/11/2026)".
    from datetime import date as _d_fecha
    _hoy_txt = _d_fecha.today()
    def _tope_fecha(m):
        try:
            if _d_fecha(int(m.group(3)), int(m.group(2)), int(m.group(1))) > _hoy_txt:
                return f"{_hoy_txt.day:02d}/{_hoy_txt.month:02d}/{_hoy_txt.year}"
        except ValueError:
            pass
        return m.group(0)
    limpio = _re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", _tope_fecha, limpio)
    limpio = _re.sub(r"[ \t]{2,}", " ", limpio).strip()
    return (limpio[0].upper() + limpio[1:]) if limpio else limpio
