"""Limpieza y formateo del texto de respuesta final.

Funciones puras que depuran el texto que llega de Gemini o del orquestador
antes de enviarlo al frontend.
"""
import re as _re
from django.db import connection

from .periodos import (
    _anotar_periodo_en_curso,
    _detectar_periodo_en_curso, _cap_periodo_fin, _d_from_iso,
)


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
    # Fechas siempre en dd/mm/yyyy, incluso si vienen como ISO de la BD.
    limpio = _re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", r"\3/\2/\1", limpio)
    # Conteos enteros: "11,717.0 unidades" → "11,717 unidades".
    limpio = _re.sub(
        r"(?<![\d,])(\d[\d,]*)\.0(?=\s+(?:unidades|unidad|productos|producto|"
        r"clientes|cliente|comprobantes|comprobante|ventas|venta|filas|fila|"
        r"registros|registro)\b)",
        r"\1", limpio, flags=_re.IGNORECASE,
    )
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


_SUCURSAL_NOTICE_RE = _re.compile(
    r'^Solo tienes acceso a la Sucursal[^.]+\.\s*Se muestran los datos de tu sucursal\.\s*',
    _re.IGNORECASE,
)


def _limpiar_titulo_plantilla(titulo: str) -> str:
    """Elimina el aviso de sucursal del inicio de un título de plantilla."""
    if not titulo:
        return titulo
    return _SUCURSAL_NOTICE_RE.sub('', titulo).strip() or titulo


def _desglose_tipo_doc_semana(context: dict, hoy=None):
    """Desglose de facturas/boletas de la semana en curso hasta hoy.

    SQL fijo, solo SELECT, con filtro de sucursal para no-admin. Devuelve
    (n_fact, tot_fact, n_bol, tot_bol) o None si falla la consulta.
    """
    from datetime import date as _d_ant, timedelta as _td_ant
    hoy = hoy or _d_ant.today()
    _lunes = hoy - _td_ant(days=hoy.weekday())
    _sql = (
        "SELECT f.documen, COUNT(*) AS n, COALESCE(SUM(f.total),0) AS total "
        "FROM factura f "
        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL') "
        "AND f.fecha BETWEEN %s AND %s"
    )
    _p = [str(_lunes), str(hoy)]
    if not context.get("is_admin") and context.get("sucursal_id"):
        _sql += " AND f.idsucursal = %s"
        _p.append(context["sucursal_id"])
    _sql += " GROUP BY f.documen"
    try:
        with connection.cursor() as _cur:
            _cur.execute(_sql, _p)
            _filas = _cur.fetchall()
        _res = {"FAC": (0, 0.0), "BOL": (0, 0.0)}
        for _f in _filas:
            _res[str(_f[0])] = (int(_f[1] or 0), round(float(_f[2] or 0), 2))
        return (*_res["FAC"], *_res["BOL"])
    except Exception:
        return None


def _fallback_texto_natural(pregunta: str, columns: list, rows: list,
                            totales: dict, categoria: str,
                            resumen_ejecutivo: str = "",
                            context: dict = None) -> str:
    """Texto de respaldo cuando Gemini falla: natural, con total, periodo y pregunta.

    Usa solo filas/totales ya calculados; nunca inventa datos ni columnas.
    """
    _totales = totales or {}
    _tot_val = None
    for _col, _val in _totales.items():
        _cl = str(_col).lower()
        if any(k in _cl for k in ("total", "importe", "monto", "subtotal", "vendido")):
            _tot_val = _val
            break
    if _tot_val is None and not rows:
        _tot_val = 0.0
    if _tot_val is None and columns and rows:
        _cl = [str(c).lower() for c in columns]
        _idx = next(
            (i for i, c in enumerate(_cl)
             if any(k in c for k in ("total", "importe", "monto", "subtotal"))),
            None,
        )
        if _idx is not None:
            try:
                _tot_val = round(sum(float(r[_idx] or 0) for r in rows), 2)
                _tot_col = columns[_idx]
            except (TypeError, ValueError):
                _tot_val = None
    _fmt_sol = lambda n: f"S/ {n:,.2f}"
    _per = _detectar_periodo_en_curso(pregunta)
    _suf = ""
    if _per:
        _cap = _cap_periodo_fin(_per)
        _ini = _d_from_iso(_cap["inicio"])
        _fin = _d_from_iso(_cap["fin"])
        _tipo_per = {
            "semana": "semana", "mes": "mes", "año": "año",
        }.get(_per.get("granularidad"), "periodo")
        _suf = (
            f" del {_ini.day:02d}/{_ini.month:02d} al "
            f"{_fin.day:02d}/{_fin.month:02d} ({_tipo_per} en curso)"
        )
    # Semana en curso: texto determinista, sin comparar (la comparación se pide
    # después). Incluye periodo exacto, total, desglose por tipo y mejor día.
    if (_per and _per.get("granularidad") == "semana" and categoria == "financiero"
            and _tot_val is not None and context):
        _cl_local = [str(c).lower() for c in columns]
        _idx_comp_local = next(
            (i for i, c in enumerate(_cl_local) if "comprobante" in c), None
        )
        _n_comp_local = None
        if _idx_comp_local is not None and rows:
            try:
                _n_comp_local = int(round(sum(float(r[_idx_comp_local] or 0) for r in rows)))
            except (TypeError, ValueError, IndexError):
                _n_comp_local = None
        if _n_comp_local is None:
            _n_comp_local = len(rows)
        _idx_total_local = next(
            (i for i, c in enumerate(_cl_local)
             if any(k in c for k in ("total", "importe", "monto", "subtotal"))), None
        )
        _idx_dia_local = next(
            (i for i, c in enumerate(_cl_local)
             if any(k in c for k in ("fecha", "dia", "periodo"))), None
        )
        _mejor_txt = ""
        if _idx_total_local is not None and _idx_dia_local is not None and rows:
            try:
                _mejor = max(rows, key=lambda r: float(r[_idx_total_local] or 0))
                _dia_corto = str(_mejor[_idx_dia_local])[:5]
                _mejor_txt = (
                    f"; el mejor día fue el {_dia_corto} con "
                    f"{_fmt_sol(float(_mejor[_idx_total_local] or 0))}"
                )
            except (TypeError, ValueError, IndexError):
                pass
        _desg = _desglose_tipo_doc_semana(context)
        _tipos_txt = ""
        if _desg:
            _nf, _tf, _nb, _tb = _desg
            if _nf:
                _tipos_txt += f" {_nf} {'factura' if _nf == 1 else 'facturas'} por {_fmt_sol(_tf)}"
            if _nb:
                _tipos_txt += f" y {_nb} {'boleta' if _nb == 1 else 'boletas'} por {_fmt_sol(_tb)}" if _tipos_txt else f" {_nb} {'boleta' if _nb == 1 else 'boletas'} por {_fmt_sol(_tb)}"
            _tipos_txt = _tipos_txt.strip()
        _txt_sem = (
            f"Esta semana (del {_ini.day:02d}/{_ini.month:02d} al "
            f"{_fin.day:02d}/{_fin.month:02d}, en curso) vendimos {_fmt_sol(_tot_val)} "
            f"en {_n_comp_local} {'comprobante' if _n_comp_local == 1 else 'comprobantes'}."
        )
        if _tipos_txt:
            _txt_sem += f" Tuvimos {_tipos_txt}{_mejor_txt}."
        elif _mejor_txt:
            _txt_sem += f" El mejor día fue el{_mejor_txt.lstrip('; ')}."
        return "\x00SIN_ANOTAR_PERIODO" + _txt_sem + (
            " ¿Lo quieres ver en tabla, en gráfico o comparado con la semana anterior?"
        )

    _sujeto = {
        "financiero": "vendimos", "compras": "compramos",
        "inventario": "tenemos", "clientes": "encontramos",
    }.get(categoria, "encontramos")
    _cl = [str(c).lower() for c in columns]
    _n_comp = None
    if categoria == "financiero":
        _idx_comp = next((i for i, c in enumerate(_cl) if "comprobante" in c), None)
        if _idx_comp is not None:
            try:
                _n_comp = int(round(sum(float(r[_idx_comp] or 0) for r in rows)))
            except (TypeError, ValueError):
                _n_comp = None
    _partes = []
    if _suf and _per:
        _nombre_per = {
            "semana": "Esta semana", "mes": "Este mes", "año": "Este año",
        }.get(_per.get("granularidad"), "Este periodo")
        _partes.append(_nombre_per + _suf + " " + _sujeto)
    else:
        _partes.append(_sujeto[0].upper() + _sujeto[1:])
    if _tot_val is not None:
        _partes.append(_fmt_sol(_tot_val))
    _n = _n_comp if _n_comp is not None else len(rows)
    _partes[-1] += (
        f" en {_n} {'comprobante' if _n == 1 else 'comprobantes'}"
        if categoria == "financiero"
        else f" en {_n} {'registro' if _n == 1 else 'registros'}"
    )
    _idx_total = next(
        (i for i, c in enumerate(_cl)
         if any(k in c for k in ("total", "importe", "monto", "subtotal"))),
        None,
    )
    _idx_dia = next(
        (i for i, c in enumerate(_cl)
         if any(k in c for k in ("fecha", "dia", "periodo", "mes"))),
        None,
    )
    if (_idx_total is not None and _idx_dia is not None
            and _per and _per.get("granularidad") == "semana"):
        try:
            _mejor = max(rows, key=lambda r: float(r[_idx_total] or 0))
            _dia = str(_mejor[_idx_dia])
            _dia_corto = _dia[:5] if "/" in _dia else _dia
            _partes.append(
                f"El mejor día fue el {_dia_corto} con {_fmt_sol(float(_mejor[_idx_total] or 0))}"
            )
        except (TypeError, ValueError, IndexError):
            pass
    _texto = " ".join(_partes[:2]).rstrip(".")
    if len(_partes) > 2:
        _texto += ". " + " ".join(_partes[2:3]).rstrip(".")
    if len(_partes) > 3:
        _texto += ". " + " ".join(_partes[3:]).rstrip(".")
    _texto += "."
    # El rango ya está calculado aquí solo si es periodo en curso; evitar que
    # _anotar_periodo_en_curso lo vuelva a insertar. Para meses pasados se deja
    # que la limpieza final añada el rango exacto.
    return ("\x00SIN_ANOTAR_PERIODO" if _per else "") + _texto + (
        " ¿Lo quieres ver en tabla, en gráfico o comparado con la semana anterior?"
        if _per and _per.get("granularidad") == "semana"
        else " ¿Lo quieres ver en tabla, en gráfico o comparado con el periodo anterior?"
    )


_RE_OFERTA_DOC = _re.compile(
    r"\b(?:documento|reporte|pdf|excel)\b", _re.IGNORECASE)
_TIPOS_SIN_OFERTA_DOC = {
    "confirmacion_reporte", "reporte_generado", "menu_documentos",
    "ayuda_edicion", "error_generacion", "lista_plantillas", "verificacion",
    "vista_previa",
}


def _pregunta_final_con_documento(r: dict) -> str:
    """Añade la opción de documento a la pregunta final de respuestas con datos."""
    if not isinstance(r, dict):
        return ""
    tipo = str(r.get("tipo_respuesta") or "")
    if tipo in _TIPOS_SIN_OFERTA_DOC:
        return ""
    # Solo datos reales: ni la lista de ejemplos de una ayuda ni un menú
    # numerado deben ofrecer documento. `_datos_tabla` lo marcan los handlers
    # que sí muestran registros reales dentro de `tabla_opciones`.
    tiene_datos = bool(
        r.get("filas") or r.get("tarjetas") or r.get("totales")
        or r.get("lista_ranking") or r.get("_datos_tabla")
        or tipo in ("comparacion", "comparacion_libre")
    )
    if not tiene_datos:
        return ""
    actual = str(r.get("pregunta") or "").strip()
    if not actual:
        return ("¿Lo quieres en tabla, en gráfico o te lo preparo como "
                "documento (PDF/Excel)?")
    if _RE_OFERTA_DOC.search(actual):
        return ""
    if "?" not in actual and "¿" not in actual:
        return ""
    base = actual[:-1].rstrip() if actual.endswith("?") else actual.rstrip()
    base = base.rstrip(" ,.;")
    return f"{base}, o te lo preparo como documento (PDF/Excel)?"
