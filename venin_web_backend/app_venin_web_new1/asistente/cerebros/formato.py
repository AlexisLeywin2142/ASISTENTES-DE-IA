"""Limpieza y formateo del texto de respuesta final.

Funciones puras que depuran el texto que llega de Gemini o del orquestador
antes de enviarlo al frontend.
"""
from __future__ import annotations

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


def _limpiar_titulo_truncado(titulo: str) -> str:
    """Quita preposiciones/artículos colgantes cuando Gemini trunca el título."""
    if not titulo:
        return titulo
    t = str(titulo).strip()
    for _ in range(3):
        nuevo = _re.sub(
            r'\s+(?:por|de|en|a|al|del|con|y|o|e|el|la|los|las|un|una)\s*$',
            '', t, flags=_re.IGNORECASE).strip()
        if nuevo == t:
            break
        t = nuevo
    return t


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
    if r.get("_solo_lista"):
        # Una lista de nombres no se grafica ni se compara: solo el documento.
        if _RE_OFERTA_DOC.search(actual):
            return ""
        return "¿Te lo preparo como documento (PDF/Excel)?"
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


def _label_mes_anio(fecha) -> str:
    from .periodos import _MESES_NOMBRE
    try:
        return f"{_MESES_NOMBRE[fecha.month - 1].capitalize()} {fecha.year}"
    except Exception:
        return str(fecha)


_FMT_TITULO_CAT = {
    "ventas": "Ventas",
    "financiero": "Ventas",
    "compras": "Compras",
    "inventario": "Inventario",
    "clientes": "Clientes",
    "clientes_nuevos": "Clientes nuevos",
    "productos": "Productos",
    "proveedores": "Proveedores",
    "cobranzas": "Cobranzas",
    "conteo": "Conteo",
}


def _fmt_titulo_respuesta(r: dict, pregunta: str) -> str:
    _titulo_dado = str(r.get("titulo") or "").strip()
    if _titulo_dado and _qt(_titulo_dado).lower() != _qt(pregunta or "").lower():
        return _titulo_dado[:70]
    tr = str(r.get("tipo_respuesta") or "")
    if tr == "vista_previa":
        return "Vista previa del reporte"
    if tr == "eleccion_tipo":
        return "Tipo de reporte"
    if tr in ("comparacion", "comparacion_libre"):
        return "Comparación de periodos"
    cat = str(r.get("categoria") or "")
    if cat in _FMT_TITULO_CAT:
        return _FMT_TITULO_CAT[cat]
    _np = _qt(pregunta or "").lower()
    if any(k in _np for k in ("mas vendidos", "top productos", "productos top")):
        return "Productos más vendidos"
    if "semana" in _np:
        return "Ventas de la semana"
    if "mes" in _np:
        return "Ventas del mes"
    if any(k in _np for k in ("debe", "cobranza", "por cobrar")):
        return "Cobranzas"
    if "cliente" in _np:
        return "Clientes"
    if "reporte" in _np or "informe" in _np or "registro" in _np:
        _resto = _np.split(" de ", 1)
        return ("Reporte de " + _resto[1].split()[0]) if len(_resto) > 1 and _resto[1].split() else "Reporte"
    if any(k in _np for k in ("muestras", "muestrame", "muestreme")):
        return "Resultado en tabla"
    # Los títulos se generan por tipo de resultado: nunca se copia la pregunta.
    if r.get("grafico_solicitado") and r.get("tiene_grafico"):
        if (str(r.get("mostrar") or "") == "tabla_grafico"
                or str(r.get("orden_mostrar") or "")):
            return "Gráfico y tabla del resultado"
        return "Gráfico del resultado"
    if str(r.get("mostrar") or "") in ("tabla", "datos"):
        return "Resultado en tabla"
    if str(r.get("tipo_respuesta") or "") == "conversacion":
        return ""
    base = str(r.get("explicacion") or "").strip()
    if not base:
        return "Resultado de tu consulta"
    palabras = base.split()[:5]
    titulo = (" ".join(palabras).strip(".,:;!?") or "Resultado de tu consulta")[:60]
    return _limpiar_titulo_truncado(titulo)


_FMT_PREGUNTA_RE = _re.compile(r"¿[^\n?]*\?|[^\n.?!]*\?(?=\s|$)")


_FMT_NUM_RE = _re.compile(
    r"(?<![\w*/])((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?!\d|,\d|\.\d|/)"
)


def _fmt_sin_markdown(texto) -> str:
    """Títulos y preguntas van como texto plano: sin marcas **."""
    return str(texto or "").replace("**", "").strip()


def _fmt_negritas(texto: str) -> str:
    if not texto or "**" in texto:
        return texto or ""
    return _FMT_NUM_RE.sub(r"**\1**", texto).strip()


def _fmt_separar_pregunta(texto: str) -> tuple:
    """Devuelve (cuerpo, última pregunta) sin alterar el texto original."""
    valor = str(texto or "").strip()
    if not valor:
        return "", ""
    encontradas = [m.group(0).strip() for m in _FMT_PREGUNTA_RE.finditer(valor)]
    if not encontradas:
        return valor, ""
    cuerpo = valor
    for p in encontradas:
        cuerpo = cuerpo.replace(p, " ")
    cuerpo = _re.sub(r"\s+", " ", cuerpo).strip(" .;:")
    return cuerpo, encontradas[-1]


def _fmt_pregunta_por_tipo(r: dict) -> str:
    tr = str(r.get("tipo_respuesta") or "")
    if tr == "vista_previa":
        return "Puedes descargarlo en PDF o Excel desde la vista previa."
    if tr == "eleccion_tipo":
        return "¿Qué tipo de reporte quieres?"
    if tr in ("comparacion", "comparacion_libre"):
        return "¿Quieres comparar con otro periodo?"
    return "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?"


def _fmt_lista_respuesta(r: dict) -> list:
    lista = r.get("lista")
    if isinstance(lista, list) and lista:
        return [str(x) for x in lista]
    lr = r.get("lista_ranking")
    if isinstance(lr, dict):
        return [
            " · ".join(str(c) for c in fila)
            for fila in (lr.get("filas") or [])
        ]
    return []


def _corregir_fechas_respuesta(r: dict, pregunta: str = "") -> None:
    """Corrige etiquetas/fechas inventadas en la respuesta (fechas reales = Python)."""
    if not isinstance(r, dict):
        return
    texto = str(r.get("respuesta") or "")
    if not texto:
        return
    from datetime import date as _date_hoy
    hoy_str = _date_hoy.today().strftime("%d/%m/%Y")

    try:
        _pq = _normalizar_pregunta(pregunta)
    except Exception:
        _pq = (pregunta or "").lower()

    # Issue 6: "La semana pasada ..." pero el periodo es la semana en curso.
    if "(semana en curso)" in texto.lower() or "(esta semana" in texto.lower():
        texto = _re.sub(r"(?i)\bla\s+semana\s+pasada\b", "Esta semana", texto)

    # Si la pregunta pide "esta semana" y la respuesta no dice "Esta semana"
    # pero sí marca semana en curso, normaliza etiqueta visible.
    if "esta semana" in _pq and "semana en curso" in texto.lower():
        texto = _re.sub(r"(?i)\bla\s+semana\s+pasada\b", "Esta semana", texto)

        def _repl_semana(m):
            pref = m.group(1) or ""
            # No repetir «esta semana esta semana» si el texto ya lo dice.
            _previo = texto[:m.start()].lower().rstrip()
            if _previo.endswith("esta semana") or "esta semana" in _previo[-40:]:
                return m.group(0)
            # Evita "Periodo Esta semana..." cuando ya hay prefijo.
            if pref.strip().lower().endswith("periodo"):
                return pref + f"de esta semana (del {m.group(2)} al {m.group(3)}, en curso)"
            inicio = (m.start() + len(pref)) == 0
            etiqueta = "Esta semana" if inicio else "esta semana"
            return pref + f"{etiqueta} (del {m.group(2)} al {m.group(3)}, en curso)"
        texto = _re.sub(
            r"(?i)(\b(?:Periodo|periodo)\s+)?\bdel\s+(\d{2}/\d{2}(?:/\d{4})?)\s+al\s+(\d{2}/\d{2}(?:/\d{4})?)\s*\(semana\s+en\s+curso\)",
            _repl_semana,
            texto,
            count=1,
        )

    # Issue 5: "Hoy (DD/MM/YYYY)" con fecha distinta a hoy -> usar fecha real.
    if "hoy" in _pq:
        def _fix_hoy(_m):
            return f"Hoy ({hoy_str})"
        texto = _re.sub(r"(?i)\bhoy\s*\(\s*\d{2}/\d{2}/\d{4}\s*\)", _fix_hoy, texto)

    # El «mejor día» del texto debe salir del mismo dato que la tarjeta
    # (calculado en Python), no de una fecha inventada por Gemini.
    _mejor_card = ""
    for _tar in (r.get("tarjetas") or []):
        if isinstance(_tar, dict) and "mejor" in str(_tar.get("etiqueta") or "").lower():
            _mejor_card = str(_tar.get("valor") or "").strip()
            break
    _m_card = _re.match(
        r"(\d{1,2}/\d{1,2}/\d{2,4})\s*[·\-–—]\s*(.+)", _mejor_card)
    if _m_card and "mejor d" in texto.lower():
        _f_card = _m_card.group(1)
        _v_card = _m_card.group(2).strip()
        _m_txt = _re.search(r"(?i)\b(?:el\s+)?mejor\s+d[ií]a\b", texto)
        if _m_txt:
            _ini_vent = _m_txt.start()
            _fin_vent = min(len(texto), _m_txt.end() + 120)
            _ventana = texto[_ini_vent:_fin_vent]
            # Primera fecha y primer monto después de «mejor día».
            _ventana = _re.sub(
                r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", _f_card, _ventana, count=1)
            _ventana = _re.sub(
                r"(?i)S/\s*[\d.,]+", _v_card, _ventana, count=1)
            if "S/" not in _ventana:
                _ventana = _re.sub(
                    r"(?i)(\bcon\s+)([\d.,]+)", r"\1" + _v_card,
                    _ventana, count=1)
            texto = texto[:_ini_vent] + _ventana + texto[_fin_vent:]

    # Dedupe "El mejor día..." repetido.
    _pat_mejor = r"(El mejor d[ií]a fue\s+(?:(?!\.(?:\s|$)).)*\.)"
    _matches = list(_re.finditer(_pat_mejor, texto, _re.IGNORECASE))
    if len(_matches) > 1:
        for _mdup in reversed(_matches[1:]):
            texto = texto[:_mdup.start()] + texto[_mdup.end():]
        texto = _re.sub(r"\s{2,}", " ", texto).strip()

    # Deduplicar etiquetas repetidas («esta semana esta semana»).
    texto = _re.sub(
        r"(?i)\b(esta\s+semana|este\s+mes|este\s+a[nñ]o|hoy)\b"
        r"(?:\s+|,\s*)\1\b",
        lambda _m: _m.group(1), texto)

    if texto != str(r.get("respuesta") or ""):
        r["respuesta"] = texto


def _formatear_respuesta_estandar(r: dict, pregunta: str = "") -> dict:
    """Añade el formato estándar sin borrar ningún campo existente."""
    if not isinstance(r, dict):
        return r
    if r.get("success") is False:
        base = str(r.get("error") or "No pude completar la consulta.")
        cuerpo, preg = _fmt_separar_pregunta(base)
        r.setdefault("titulo", "No pude completar la consulta")
        r["titulo"] = _fmt_sin_markdown(r["titulo"])
        r.setdefault("texto", _fmt_negritas(cuerpo or base))
        r.setdefault("tarjetas", [])
        r.setdefault("lista", [])
        r.setdefault("conclusion", "")
        _preg_err = str(r.get("pregunta") or "").strip()
        if "?" not in _preg_err and "¿" not in _preg_err:
            _preg_err = ""
        r["pregunta"] = _fmt_sin_markdown(preg or _preg_err or "¿Lo intentamos de nuevo?")
        return r

    _corregir_fechas_respuesta(r, pregunta)

    _titulo_raw = (_fmt_sin_markdown(r.get("titulo"))[:70]
                    or _fmt_sin_markdown(_fmt_titulo_respuesta(r, pregunta))[:70])
    r["titulo"] = _limpiar_titulo_truncado(_titulo_raw) or _titulo_raw
    r["tarjetas"] = r.get("tarjetas") or []
    r["lista"] = r.get("lista") or _fmt_lista_respuesta(r)

    # Confirmaciones guiadas y mensajes de ayuda: el texto ya viene armado en
    # varias líneas y con su propia pregunta final; no debe aplanarse.
    if r.get("_texto_literal"):
        r["texto"] = _fmt_negritas(str(r.get("respuesta") or ""))
        r["conclusion"] = str(r.get("conclusion") or "").strip()
        r["pregunta"] = _fmt_sin_markdown(r.get("pregunta") or "")
        return r

    # La edición del PDF trae su propia pregunta (con texto después del «?»).
    # El separador genérico cortaría en el primer signo, así que se conserva.
    if r.get("_pdf_edit_respuesta"):
        crudo_edit = str(r.get("respuesta") or "").strip()
        cuerpo_edit, _ = _fmt_separar_pregunta(crudo_edit)
        r["texto"] = _fmt_negritas(cuerpo_edit or crudo_edit)
        r["conclusion"] = ""
        r["pregunta"] = _fmt_sin_markdown(r.get("pregunta") or "")
        return r

    # El botón «Comparación» solo aparece si el USUARIO pidió comparar (no cuando
    # el asistente ofrece la comparación al final de una respuesta).
    if r.get("comparacion_solicitada") is None:
        _pn_comp = _normalizar_pregunta(pregunta)
        r["comparacion_solicitada"] = bool(
            str(r.get("tipo_respuesta") or "") in ("comparacion", "comparacion_libre")
            or _re.search(r"\bcompar\w*\b", _pn_comp))
    if r["comparacion_solicitada"] and r.get("tiene_grafico"):
        r["grafico_solicitado"] = True

    es_conversacion = (str(r.get("tipo_respuesta") or "") == "conversacion"
                       and bool(r.get("_saludo_conversacion")))
    crudo = str(r.get("respuesta") or r.get("explicacion") or "").strip()
    cuerpo, preg = _fmt_separar_pregunta(crudo)
    if es_conversacion:
        # Saludo/gracias/despedida: todo el texto va en una sola línea y la
        # pregunta final NO se separa en su propio campo.
        cuerpo, preg = crudo, ""
    if not cuerpo and crudo:
        cuerpo, preg = crudo, ""
    frases = [f.strip() for f in _re.split(r"(?<=[.!])\s+", cuerpo) if f.strip()]
    if es_conversacion:
        r["texto"] = _fmt_negritas(cuerpo)
        r["conclusion"] = ""
        r["pregunta"] = ""
        return r
    r["texto"] = _fmt_negritas(" ".join(frases[:2]) or cuerpo)
    _conclusion_detectada = " ".join(frases[2:])
    # Las listas con viñetas ya las dibuja la interfaz (tablaOpciones/lista);
    # no deben aplanarse dentro de la conclusión.
    if "•" in _conclusion_detectada or "\n" in _conclusion_detectada:
        _conclusion_detectada = ""
    r["conclusion"] = _fmt_negritas(_conclusion_detectada) or str(
        r.get("conclusion") or "").strip()
    # No repetir en conclusión lo que ya quedó en el texto.
    _txt_plain = _fmt_sin_markdown(str(r.get("texto") or "")).lower()
    _conc_plain = _fmt_sin_markdown(str(r.get("conclusion") or "")).strip()
    if _conc_plain:
        _conc_low = _conc_plain.lower()
        if _conc_low in _txt_plain:
            r["conclusion"] = ""
        elif "mejor d" in _conc_low and "mejor d" in _txt_plain:
            r["conclusion"] = ""
    _pregunta_gem = str(r.get("pregunta") or "").strip()
    if "?" not in _pregunta_gem and "¿" not in _pregunta_gem:
        _pregunta_gem = ""
    r["pregunta"] = _fmt_sin_markdown(preg or _pregunta_gem or _fmt_pregunta_por_tipo(r))
    _preg_doc = _pregunta_final_con_documento(r)
    if _preg_doc:
        r["pregunta"] = _fmt_sin_markdown(_preg_doc)
    return r
