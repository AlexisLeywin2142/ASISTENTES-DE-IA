"""Funciones y constantes de deteccion y parseo de periodos de tiempo."""
import re as _re
import unicodedata as _unicodedata
from datetime import date

# ── Meses ─────────────────────────────────────────────────────────────────────
_MESES_NOMBRE = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]
_MESES_ESP = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
    "ene": 1, "feb": 2, "mar": 3, "abr": 4,
    "may": 5, "jun": 6, "jul": 7, "ago": 8,
    "sep": 9, "oct": 10, "nov": 11, "dic": 12,
    # Typos comunes
    "nobiembre": 11, "nobmbre": 11, "novembe": 11, "noviembre": 11,
    "setiembre": 9, "setpiembre": 9,
    "febreo": 2, "febrrero": 2,
    "oocubre": 10, "ocutbre": 10, "ocubre": 10,
}
_SEMANA_NUM = {
    "primera": 1, "segunda": 2, "tercera": 3, "cuarta": 4, "quinta": 5,
    "1era": 1, "1ra": 1, "2da": 2, "3ra": 3, "3era": 3, "4ta": 4, "5ta": 5,
}

# Primer dia con datos cargados en la base de prueba. Se usa solo cuando el
# usuario pide explicitamente "todo el historial", para decirlo con honestidad.
_HISTORIAL_DESDE = date(2026, 7, 1)

# ── Opciones numeradas estilo chat ────────────────────────────────────────────
# El frontend pinta un <ol> con el numero en negrita; el backend entrega siempre
# la estructura `opciones` para que la respuesta sea la misma en numero o texto.
_PERIODO_OPCIONES = (
    ("Hoy", "Hoy"),
    ("Esta semana", "Esta semana"),
    ("Este mes", "Este mes"),
    ("Un mes espec\u00edfico (ej.: octubre)", "Un mes espec\u00edfico (ej.: octubre)"),
    ("Todo el a\u00f1o", "Todo el a\u00f1o"),
    ("Un rango de fechas (ej.: del 1 al 15 de noviembre)",
     "Un rango de fechas (ej.: del 1 al 15 de noviembre)"),
)


def _qt(s: str) -> str:
    """Quita tildes y devuelve la cadena normalizada en minusculas."""
    return "".join(
        c for c in _unicodedata.normalize("NFD", s)
        if _unicodedata.category(c) != "Mn"
    )


# Typos frecuentes en palabras de periodo (aplican DESPUÉS de _qt, sin tildes)
_RE_TYPO_PASADO = _re.compile(r"\bpas[da]o\b|\bpsado\b", _re.IGNORECASE)
_RE_TYPO_ANTERIOR = _re.compile(r"\banterio\b", _re.IGNORECASE)
_RE_TYPO_AYER = _re.compile(r"\bayr\b", _re.IGNORECASE)


def _corregir_typos_periodo(t: str) -> str:
    """Corrige faltas de ortografia tipicas en palabras de periodo."""
    t = _RE_TYPO_PASADO.sub("pasado", t)
    t = _RE_TYPO_ANTERIOR.sub("anterior", t)
    t = _RE_TYPO_AYER.sub("ayer", t)
    return t


def _numero_opcion(texto, total):
    """Devuelve el indice (1-based) si el usuario escribio solo un numero valido.

    Acepta las formas que la gente escribe al elegir del menu: ``3``, ``d3``,
    ``3)`` y ``#3``.
    """
    t = _qt(texto or "").lower().strip().rstrip(".!?\xa1\xbf ")
    t = _re.sub(r"^(?:d|#)\s*", "", t).rstrip(")")
    if not t.isdigit():
        return None
    n = int(t)
    return n if 1 <= n <= total else None


def _periodo_desde_opcion(texto):
    """Traduce la respuesta numerada/textual del menu de periodo."""
    t = _qt(texto or "").lower().strip().rstrip(".!?\xa1\xbf ")
    mapa = {
        "1": "hoy", "2": "esta semana", "3": "este mes",
        "4": "mes_especifico", "5": "todo el a\u00f1o", "6": "rango",
    }
    _n_op = _numero_opcion(texto, len(mapa))
    if _n_op is not None:
        return mapa[str(_n_op)]
    if t in mapa:
        return mapa[t]
    for etiqueta, valor in _PERIODO_OPCIONES:
        if t == _qt(etiqueta).lower():
            return valor
    return None


def _es_anio(texto):
    """Reconoce 'todo el ano', 'todos los meses', 'este ano', 'ano/anos'.

    Excluye comparaciones ('ano anterior'), para no pisar el flujo de comparar.
    """
    t = _qt(texto or "").lower()
    if any(k in t for k in ("anterior", "pasado", "compar", " versus ", " vs ")):
        return False
    return bool(_re.search(
        r"\b(?:ano|anio|anos|todo\s+el\s+ano|todos?\s+los\s+meses)\b", t))


def _anio_solicitado(texto):
    t = _qt(texto or "")
    hoy = date.today()
    m = _re.search(r"\b(20\d{2})\b", t)
    if m:
        anio = int(m.group(1))
        if anio <= hoy.year:
            return anio
    return hoy.year


def _cap_periodo_fin(periodo: dict, today=None) -> dict:
    """Corta en hoy los periodos que todavia no han terminado y lo indica en la etiqueta."""
    from datetime import date as _d
    if not periodo:
        return periodo
    if today is None:
        today = _d.today()
    fin = _d.fromisoformat(periodo["fin"])
    if fin <= today:
        return periodo
    periodo = dict(periodo)
    inicio = _d.fromisoformat(periodo["inicio"])
    tipo = {"semana": "semana", "mes": "mes", "a\u00f1o": "a\u00f1o"}.get(
        periodo.get("granularidad"), "periodo"
    )
    periodo["fin"] = str(today)
    periodo["label"] = (
        f"del {inicio.day:02d}/{inicio.month:02d} al "
        f"{today.day:02d}/{today.month:02d} ({tipo} en curso)"
    )
    return periodo


def _d_from_iso(valor: str):
    from datetime import date as _d
    return _d.fromisoformat(str(valor))


def _detectar_periodo_simple(pregunta: str):
    """Devuelve (inicio, fin, etiqueta, granularidad) para periodos reconocibles.

    Solo acepta formulaciones fijas: hoy, esta semana, este mes, mes pasado y
    meses del ano. Todo lo demas se deja para Gemini.
    """
    from datetime import date as _d, timedelta as _td
    import calendar as _cal

    t = _qt(pregunta or "").lower()
    # Faltas de ortografía frecuentes en el chat.
    t = _re.sub(r"\bestasemana\b", "esta semana", t)
    t = _re.sub(r"\bestemes\b", "este mes", t)
    t = _corregir_typos_periodo(t)
    hoy = _d.today()
    # Una fecha concreta (29/11/2026 o 2026-11-29) es un periodo de un solo día.
    _m_fecha = _re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b", t)
    if _m_fecha:
        try:
            _dia = _d(int(_m_fecha.group(3)), int(_m_fecha.group(2)),
                      int(_m_fecha.group(1)))
        except ValueError:
            _dia = None
        if _dia and _dia <= hoy:
            return _dia, _dia, _dia.strftime("%d/%m/%Y"), "dia"
    _m_iso = _re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", t)
    if _m_iso:
        try:
            _dia = _d(int(_m_iso.group(1)), int(_m_iso.group(2)),
                      int(_m_iso.group(3)))
        except ValueError:
            _dia = None
        if _dia and _dia <= hoy:
            return _dia, _dia, _dia.strftime("%d/%m/%Y"), "dia"
    # Rangos "de enero a marzo" / "de agosto a octubre": todo el rango.
    _m_rango = _re.search(
        r"\b(?:de|desde)\s+([a-z]+)\s+(?:a|hasta|al)\s+([a-z]+)\b", t)
    if _m_rango:
        _n1 = _MESES_ESP.get(_m_rango.group(1))
        _n2 = _MESES_ESP.get(_m_rango.group(2))
        if _n1 and _n2:
            _anio_r = _re.search(r"\b(20\d{2})\b", t)
            _y_r = int(_anio_r.group(1)) if _anio_r else hoy.year
            _ini_r = _d(_y_r, _n1, 1)
            _fin_r = _d(_y_r, _n2, _cal.monthrange(_y_r, _n2)[1])
            if _fin_r > hoy:
                _fin_r = hoy
            _etq_r = (f"{_MESES_NOMBRE[_n1 - 1]} a {_MESES_NOMBRE[_n2 - 1]} {_y_r}")
            return _ini_r, _fin_r, _etq_r, "rango"
    if any(k in t for k in ("todo el historial", "toda la historia", "todo el tiempo",
                            "desde el inicio", "todos los meses", "historial completo")):
        return _HISTORIAL_DESDE, hoy, "Desde el 01/07/2026 hasta hoy", "historial"
    # Un día atrás: el resumen de ayer es un periodo de un solo día y no debe
    # caer en la máquina de reportes pendientes.
    if _re.search(r"\bayer\b", t):
        _ayer = hoy - _td(days=1)
        return _ayer, _ayer, "ayer", "dia"
    if _re.search(r"\b[uú]ltimos?\s+7\s+d[ií]as?\b", t):
        _ini7 = hoy - _td(days=6)
        return (_ini7, hoy,
                f"últimos 7 días ({_ini7.strftime('%d/%m')}–{hoy.strftime('%d/%m')})",
                "semana")
    # Bug5: «últimos N meses» — ventana deslizante exacta desde hoy N meses atrás
    _m_nmeses = _re.search(r"\b[uú]ltimos?\s+(\d+)\s+meses?\b", t)
    if _m_nmeses:
        _n_nm = int(_m_nmeses.group(1))
        if 1 <= _n_nm <= 24:
            _m_i = hoy.month - _n_nm
            _y_i = hoy.year
            while _m_i <= 0:
                _m_i += 12
                _y_i -= 1
            _max_d_nm = _cal.monthrange(_y_i, _m_i)[1]
            _ini_nm = _d(_y_i, _m_i, min(hoy.day, _max_d_nm))
            return (_ini_nm, hoy,
                    f"últimos {_n_nm} meses ({_ini_nm.strftime('%d/%m')}–{hoy.strftime('%d/%m')})",
                    "mes")
    if any(k in t for k in ("semana pasada", "semana anterior")):
        _lunes_ant = hoy - _td(days=hoy.weekday() + 7)
        _domingo_ant = _lunes_ant + _td(days=6)
        return _lunes_ant, _domingo_ant, "semana pasada", "semana"
    if ("hoy" in t or "hoy mismo" in t) and not any(
        k in t for k in ("semana", "mes", "ano", "anio")
    ) and "hasta hoy" not in t and "desde" not in t:
        return hoy, hoy, "hoy", "dia"
    if any(k in t for k in ("esta semana", "semana actual", "semana en curso")):
        _ini = hoy - _td(days=hoy.weekday())
        return _ini, hoy, "esta semana", "semana"
    if any(k in t for k in ("este mes", "mes actual", "mes en curso")):
        return hoy.replace(day=1), hoy, "este mes", "mes"
    if any(k in t for k in ("mes pasado", "mes anterior", "ultimo mes", "\u00faltimo mes")):
        _m = hoy.month - 1 or 12
        _y = hoy.year if hoy.month > 1 else hoy.year - 1
        return (_d(_y, _m, 1), _d(_y, _m, _cal.monthrange(_y, _m)[1]),
                "mes pasado", "mes")
    if any(k in t for k in ("año pasado", "ano pasado", "anio pasado", "el año pasado", "el ano pasado")):
        _y = hoy.year - 1
        # Bug1: «diciembre del año pasado» → mes específico en año anterior
        for _mn1, _mn1_num in _MESES_ESP.items():
            if _re.search(rf"\b{_re.escape(_mn1)}\b", t):
                _fin1 = _cal.monthrange(_y, _mn1_num)[1]
                return (_d(_y, _mn1_num, 1), _d(_y, _mn1_num, _fin1),
                        f"{_mn1} {_y}", "mes")
        return _d(_y, 1, 1), _d(_y, 12, 31), str(_y), "anio"
    # Bug2: "marzo de este año" -> mes gana; "este año" solo sin mes.
    _tiene_mes_b2 = any(mn in t for mn in _MESES_ESP)
    if not _tiene_mes_b2 and any(k in t for k in ("este año", "este ano", "este anio", "año actual", "ano actual",
                            "todo el año", "todo el ano", "todo este año", "todo este ano")):
        return _d(hoy.year, 1, 1), hoy, f"año {hoy.year}", "anio"
    for _mes_txt, _mes_num in _MESES_ESP.items():
        if not _re.search(rf"\b{_re.escape(_mes_txt)}\b", t):
            continue
        _anio_m = _re.search(r"\b(20\d{2})\b", t)
        _y = int(_anio_m.group(1)) if _anio_m else hoy.year
        _fin = _cal.monthrange(_y, _mes_num)[1]
        if _y == hoy.year and _mes_num == hoy.month:
            _fin = hoy.day
        return (_d(_y, _mes_num, 1), _d(_y, _mes_num, _fin),
                f"{_mes_txt} {_y}", "mes")
    # Año suelto: "2025", "en 2025", "del 2025" (sin mes). Solo si parece periodo.
    _m_anio_solo = _re.search(r"\b(20\d{2})\b", t)
    if _m_anio_solo and not _re.search(r"\b\d{1,2}/\d{1,2}/20\d{2}\b", t):
        _y = int(_m_anio_solo.group(1))
        # Evitar capturar años en textos largos no relacionados; aceptar si el texto es corto o tiene pista.
        if len(t) <= 40 or _re.search(r"\b(?:ano|año|anio|del|en|ventas|compras|clientes|reporte|resumen)\b", t):
            _fin_anio = hoy if _y == hoy.year else _d(_y, 12, 31)
            return _d(_y, 1, 1), _fin_anio, str(_y), "anio"
    return None


def _rango_desde_etiqueta(etiqueta):
    """Convierte la etiqueta del menu de periodo a (inicio, fin, etiqueta)."""
    if not etiqueta:
        return None
    # El menu entrega etiquetas con mayuscula ("Este mes"); el detector de
    # periodos trabaja en minusculas y sin tildes.
    t = _qt(str(etiqueta)).lower()
    if t == "todo el ano":
        hoy = date.today()
        return date(hoy.year, 1, 1), hoy, f"a\u00f1o {hoy.year}"
    per = _detectar_periodo_simple(t)
    if per:
        return per[0], per[1], per[2]
    per = _detectar_periodo_simple(f"ventas de {t}")
    if per:
        return per[0], per[1], per[2]
    return None


def _parsear_periodo_libre(texto: str, today=None) -> "dict | None":
    """
    Parsea referencias de periodo como:
      "primera semana de octubre"  -> granularidad semana
      "octubre" / "octubre 2025"   -> granularidad mes
      "2025" / "ano 2025"          -> granularidad ano
      "mes pasado" / "semana pasada"
    Retorna { inicio, fin, label, granularidad } o None.
    """
    from datetime import date as _d, timedelta as _td
    import calendar as _cal
    if today is None:
        today = _d.today()
    t = _qt(texto.strip().lower())
    # Tolerancia a faltas de ortografia y a preposiciones iniciales ("de octubre").
    t = _re.sub(r"\bsemn[ao]s?\b|\bsmana\b|\bsemanaa\b", "semana", t)
    t = _re.sub(r"^(?:(?:de|del|en|para|por|desde)\s+)+", "", t)
    t = _corregir_typos_periodo(t)

    # "semana pasada" / "semana anterior"
    if "semana pasada" in t or "semana anterior" in t:
        wd = today.weekday()
        lunes = today - _td(days=wd + 7)
        domingo = lunes + _td(days=6)
        return {
            "inicio": str(lunes), "fin": str(domingo),
            "label": f"semana pasada ({lunes.strftime('%d/%m')}\u2013{domingo.strftime('%d/%m')})",
            "label_corto": "Semana anterior",
            "granularidad": "semana",
        }

    # "últimos 7 días" (distinto de "esta semana": ventana deslizante hoy-6)
    if _re.search(r"\b[uú]ltimos?\s+7\s+d[ií]as?\b", t):
        ini7 = today - _td(days=6)
        return {
            "inicio": str(ini7), "fin": str(today),
            "label": f"últimos 7 días ({ini7.strftime('%d/%m')}\u2013{today.strftime('%d/%m')})",
            "label_corto": "Últimos 7 días",
            "granularidad": "semana",
        }

    # Bug5: «últimos N meses» — ventana deslizante exacta desde hoy N meses atrás
    _m_nm_pl = _re.search(r"\b[uú]ltimos?\s+(\d+)\s+meses?\b", t)
    if _m_nm_pl:
        _n_pl = int(_m_nm_pl.group(1))
        if 1 <= _n_pl <= 24:
            _m_pl_i = today.month - _n_pl
            _y_pl_i = today.year
            while _m_pl_i <= 0:
                _m_pl_i += 12
                _y_pl_i -= 1
            _max_pl = _cal.monthrange(_y_pl_i, _m_pl_i)[1]
            _ini_pl = _d(_y_pl_i, _m_pl_i, min(today.day, _max_pl))
            return {
                "inicio": str(_ini_pl), "fin": str(today),
                "label": f"últimos {_n_pl} meses ({_ini_pl.strftime('%d/%m')}\u2013{today.strftime('%d/%m')})",
                "label_corto": f"Últimos {_n_pl} meses",
                "granularidad": "mes",
            }

    # "esta semana"
    if "esta semana" in t or "semana actual" in t:
        wd = today.weekday()
        lunes = today - _td(days=wd)
        domingo = lunes + _td(days=6)
        return _cap_periodo_fin({
            "inicio": str(lunes), "fin": str(domingo),
            "label": f"esta semana ({lunes.strftime('%d/%m')}\u2013{domingo.strftime('%d/%m')})",
            "label_corto": "Semana actual",
            "granularidad": "semana",
        }, today)

    # "mes pasado" / "mes anterior"
    if "mes pasado" in t or "mes anterior" in t:
        m = today.month - 1 or 12
        y = today.year if today.month > 1 else today.year - 1
        ultimo = _cal.monthrange(y, m)[1]
        return {
            "inicio": str(_d(y, m, 1)), "fin": str(_d(y, m, ultimo)),
            "label": f"{_MESES_NOMBRE[m - 1].capitalize()} {y}",
            "granularidad": "mes",
        }

    # "este mes"
    if t in ("este mes", "mes actual", "mes de este mes"):
        m, y = today.month, today.year
        ultimo = _cal.monthrange(y, m)[1]
        return _cap_periodo_fin({
            "inicio": str(_d(y, m, 1)), "fin": str(_d(y, m, ultimo)),
            "label": f"{_MESES_NOMBRE[m - 1].capitalize()} {y}",
            "granularidad": "mes",
        }, today)

    # "primera|segunda|... semana de <mes> [<ano>]"
    for _sn, _snum in _SEMANA_NUM.items():
        _pat = _re.search(
            rf"\b{_re.escape(_sn)}\b\s+semana(?:\s+de)?\s+(\w+)(?:\s+(?:del?\s+)?(\d{{4}}))?",
            t,
        )
        if _pat:
            mes_txt = _qt(_pat.group(1))
            anio = int(_pat.group(2)) if _pat.group(2) else today.year
            mes_num = _MESES_ESP.get(mes_txt)
            if not mes_num:
                continue
            ultimo = _cal.monthrange(anio, mes_num)[1]
            d_ini = (_snum - 1) * 7 + 1
            d_fin = min(_snum * 7, ultimo)
            if d_ini > ultimo:
                continue
            mes_nom = _MESES_NOMBRE[mes_num - 1].capitalize()
            _ORDINAL_LABEL = {1: "Primera", 2: "Segunda", 3: "Tercera", 4: "Cuarta", 5: "Quinta"}
            orig_sn = _ORDINAL_LABEL.get(_snum, _sn.capitalize())
            return _cap_periodo_fin({
                "inicio": str(_d(anio, mes_num, d_ini)),
                "fin":    str(_d(anio, mes_num, d_fin)),
                "label":  f"{orig_sn} semana de {mes_nom} {anio} ({d_ini:02d}/{mes_num:02d}\u2013{d_fin:02d}/{mes_num:02d})",
                "label_corto": f"{orig_sn} semana de {mes_nom} {anio}",
                "granularidad": "semana",
            }, today)

    # "este ano" / "ano actual" / "ano en curso"
    if _re.search(r"\b(?:este|presente|actual|en\s+curso)\s+a[n\u00f1]o\b", t) \
            or t.strip() in ("ano actual", "ano en curso"):
        return _cap_periodo_fin({
            "inicio": str(_d(today.year, 1, 1)),
            "fin": str(_d(today.year, 12, 31)),
            "label": str(today.year), "granularidad": "a\u00f1o",
        }, today)

    # "ano pasado" / "ano anterior"
    if _re.search(r"\ba[n\u00f1]o\s+(?:pasado|anterior)\b", t) \
            or t.strip() in ("pasado", "ano anterior", "ano pasado"):
        _y_ant = today.year - 1
        # Bug1: «diciembre del año pasado» → mes específico en año anterior
        for _mn_ap, _mn_ap_num in _MESES_ESP.items():
            if _re.search(rf"\b{_re.escape(_mn_ap)}\b", t):
                _ult_ap = _cal.monthrange(_y_ant, _mn_ap_num)[1]
                return {
                    "inicio": str(_d(_y_ant, _mn_ap_num, 1)),
                    "fin": str(_d(_y_ant, _mn_ap_num, _ult_ap)),
                    "label": f"{_mn_ap} {_y_ant}",
                    "label_corto": f"{_mn_ap} {_y_ant}",
                    "granularidad": "mes",
                }
        return {
            "inicio": str(_d(_y_ant, 1, 1)), "fin": str(_d(_y_ant, 12, 31)),
            "label": str(_y_ant), "granularidad": "a\u00f1o",
        }

    # Ano: "2025" / "2026" / "ano 2025"
    _pat_anio = _re.match(r"^(?:(?:el\s+)?a[n\u00f1]o\s+)?(\d{4})$", t.strip())
    if _pat_anio:
        anio = int(_pat_anio.group(1))
        if 2000 <= anio <= 2100:
            from datetime import date as _d2
            return _cap_periodo_fin({
                "inicio": str(_d2(anio, 1, 1)), "fin": str(_d2(anio, 12, 31)),
                "label": str(anio), "granularidad": "a\u00f1o",
            }, today)

    # Mes: "<mes>" / "<mes> <ano>" / "<mes> de <ano>"
    _pat_mes = _re.match(r"^(\w+)(?:\s+(?:de(?:l?\s+a[n\u00f1]o)?\s+)?(\d{4}))?$", t.strip())
    if _pat_mes:
        mes_txt = _qt(_pat_mes.group(1))
        anio = int(_pat_mes.group(2)) if _pat_mes.group(2) else today.year
        mes_num = _MESES_ESP.get(mes_txt)
        if mes_num:
            ultimo = _cal.monthrange(anio, mes_num)[1]
            mes_nom = _MESES_NOMBRE[mes_num - 1].capitalize()
            return _cap_periodo_fin({
                "inicio": str(_d(anio, mes_num, 1)),
                "fin":    str(_d(anio, mes_num, ultimo)),
                "label":  f"{mes_nom} {anio} (01/{mes_num:02d}\u2013{ultimo:02d}/{mes_num:02d})",
                "label_corto": f"{mes_nom} {anio}",
                "granularidad": "mes",
            }, today)

    # Fallbacks: "semana" generica (actual) y "mes" generico (actual).
    if _re.search(r"\bsemana\b", t) and not _re.search(r"\b(pasad|anterior|proxim|siguient)\w*\b", t):
        wd = today.weekday()
        lunes = today - _td(days=wd)
        domingo = lunes + _td(days=6)
        return _cap_periodo_fin({
            "inicio": str(lunes), "fin": str(domingo),
            "label": f"esta semana ({lunes.strftime('%d/%m')}\u2013{domingo.strftime('%d/%m')})",
            "label_corto": "Semana actual",
            "granularidad": "semana",
        }, today)
    if _re.search(r"\bmes\b", t) and not _re.search(r"\b(pasad|anterior|proxim|siguient)\w*\b", t):
        m, y = today.month, today.year
        ultimo = _cal.monthrange(y, m)[1]
        return _cap_periodo_fin({
            "inicio": str(_d(y, m, 1)), "fin": str(_d(y, m, ultimo)),
            "label": f"{_MESES_NOMBRE[m - 1].capitalize()} {y}",
            "label_corto": f"{_MESES_NOMBRE[m - 1].capitalize()} {y}",
            "granularidad": "mes",
        }, today)

    return None


def _semanas_del_mes(anio: int, mes: int, today=None):
    """
    Devuelve lista de (label, inicio, fin) con semanas lunes-domingo del mes,
    recortadas al primer y último día del mes.

    Ejemplo para diciembre 2026 (hoy=03/12):
      [("Sem 1 (01–04/12)", date(2026,12,1), date(2026,12,4)),
       ("Sem 2 (05–11/12)", date(2026,12,5), date(2026,12,11)), ...]
    """
    from datetime import date as _d, timedelta as _td
    import calendar as _cal
    if today is None:
        today = _d.today()
    hoy_cap = today  # para etiquetar semanas futuras
    ultimo_dia = _cal.monthrange(anio, mes)[1]
    primer_dia = _d(anio, mes, 1)
    # Lunes de la semana que contiene el día 1 del mes
    lunes = primer_dia - _td(days=primer_dia.weekday())
    semanas = []
    num = 1
    while lunes <= _d(anio, mes, ultimo_dia):
        domingo = lunes + _td(days=6)
        ini_sem = max(lunes, primer_dia)
        fin_sem = min(domingo, _d(anio, mes, ultimo_dia))
        if ini_sem > fin_sem:
            lunes += _td(weeks=1)
            continue
        label = (
            f"Sem {num} "
            f"({ini_sem.day:02d}\u2013{fin_sem.day:02d}/{mes:02d})"
        )
        semanas.append((label, ini_sem, fin_sem))
        num += 1
        lunes += _td(weeks=1)
    return semanas


def _parsear_con_contexto_a(texto: str, per_a: dict, today=None) -> "dict | None":
    """
    Intenta parsear 'texto' como periodo incompleto usando el contexto de per_a.
    Ej: 'la tercera' + per_a semana de octubre -> 3ra semana de octubre.
    Ej: 'noviembre' + per_a mes de octubre 2026 -> noviembre 2026.
    """
    from datetime import date as _d
    import calendar as _cal
    if today is None:
        today = _d.today()
    t = _qt(texto.strip().lower())
    gran_a = per_a.get("granularidad")

    if gran_a == "semana":
        ini_parts = per_a["inicio"].split("-")
        anio_a, mes_a = int(ini_parts[0]), int(ini_parts[1])
        mes_nom_a = _MESES_NOMBRE[mes_a - 1]
        for _sn, _snum in _SEMANA_NUM.items():
            if _re.search(rf"\b{_re.escape(_sn)}\b", t):
                return _parsear_periodo_libre(f"{_sn} semana de {mes_nom_a} {anio_a}", today)
        _m_num = _re.search(r"\b(\d)\b", t)
        if _m_num:
            n = int(_m_num.group(1))
            if 1 <= n <= 5:
                sn_key = {1: "primera", 2: "segunda", 3: "tercera", 4: "cuarta", 5: "quinta"}[n]
                return _parsear_periodo_libre(f"{sn_key} semana de {mes_nom_a} {anio_a}", today)

    elif gran_a == "mes":
        ini_parts = per_a["inicio"].split("-")
        anio_a = int(ini_parts[0])
        mes_txt = _qt(t.strip())
        mes_num = _MESES_ESP.get(mes_txt)
        if mes_num:
            ultimo = _cal.monthrange(anio_a, mes_num)[1]
            mes_nom = _MESES_NOMBRE[mes_num - 1].capitalize()
            return _cap_periodo_fin({
                "inicio": str(_d(anio_a, mes_num, 1)),
                "fin":    str(_d(anio_a, mes_num, ultimo)),
                "label":  f"{mes_nom} {anio_a} (01/{mes_num:02d}\u2013{ultimo:02d}/{mes_num:02d})",
                "label_corto": f"{mes_nom} {anio_a}",
                "granularidad": "mes",
            }, today)

    elif gran_a == "a\u00f1o":
        ini_parts = per_a["inicio"].split("-")
        anio_a = int(ini_parts[0])
        _m_yr = _re.match(r"^(\d{4})$", t.strip())
        if _m_yr:
            anio_b = int(_m_yr.group(1))
            if 2000 <= anio_b <= 2100:
                return _cap_periodo_fin({
                    "inicio": str(_d(anio_b, 1, 1)), "fin": str(_d(anio_b, 12, 31)),
                    "label": str(anio_b), "label_corto": str(anio_b), "granularidad": "a\u00f1o",
                }, today)

    return None


def _detectar_periodo_en_curso(pregunta: str):
    """Devuelve el periodo que incluye hoy, si la pregunta lo referencia."""
    from datetime import date as _d, timedelta as _td
    import calendar as _cal
    hoy = _d.today()
    t = _qt(pregunta or "")

    if any(k in t for k in ("esta semana", "semana actual", "semana en curso")):
        inicio = hoy - _td(days=hoy.weekday())
        return _cap_periodo_fin({
            "inicio": str(inicio), "fin": str(inicio + _td(days=6)),
            "granularidad": "semana",
        }, hoy)

    if any(k in t for k in ("este mes", "mes actual", "mes en curso")):
        inicio = hoy.replace(day=1)
        return _cap_periodo_fin({
            "inicio": str(inicio),
            "fin": str(inicio.replace(day=_cal.monthrange(hoy.year, hoy.month)[1])),
            "granularidad": "mes",
        }, hoy)

    for _mes_txt, _mes_num in _MESES_ESP.items():
        if _mes_num != hoy.month:
            continue
        if not _re.search(rf"\b{_re.escape(_mes_txt)}\b", t):
            continue
        _anio_m = _re.search(r"\b(20\d{2})\b", t)
        if _anio_m and int(_anio_m.group(1)) != hoy.year:
            continue
        inicio = hoy.replace(day=1)
        return _cap_periodo_fin({
            "inicio": str(inicio),
            "fin": str(inicio.replace(day=_cal.monthrange(hoy.year, hoy.month)[1])),
            "granularidad": "mes",
        }, hoy)

    if any(k in t for k in ("este ano", "ano actual", "ano en curso")) or (
        _re.search(rf"\b{hoy.year}\b", t) and not any(c.isalpha() for c in t)
    ):
        return _cap_periodo_fin({
            "inicio": f"{hoy.year}-01-01", "fin": f"{hoy.year}-12-31",
            "granularidad": "a\u00f1o",
        }, hoy)

    return None


def _sql_toca_periodo_actual(sql: str) -> bool:
    """True si el SQL filtra por el periodo actual (semana/mes/ano en curso)."""
    if not sql:
        return False
    _s = sql.upper()
    return any(k in _s for k in (
        "YEARWEEK(CURDATE()", "MONTH(CURDATE())", "YEAR(CURDATE())",
        "= CURDATE()", "<= CURDATE()", ">= CURDATE()",
    ))


def _limitar_sql_a_hoy(sql: str, pregunta: str = "") -> str:
    """Anade un tope DATE(columna) <= CURDATE() a consultas de periodos en curso."""
    if not sql:
        return sql
    _t_lim = _qt(pregunta or "").lower()
    _es_clientes_o_compras = any(k in _t_lim for k in (
        "cliente", "empresa", "compra", "factura", "ultima compra", "deuda",
    ))
    _es_factura = bool(_re.search(
        r"\b(?:from|join)\s+factura\b", sql, _re.IGNORECASE))
    _es_actual = (bool(_detectar_periodo_en_curso(pregunta))
                  or _sql_toca_periodo_actual(sql)
                  or _es_clientes_o_compras or _es_factura)
    if not _es_actual:
        return sql
    if (_re.search(r"\bLEFT\s+JOIN\s+factura\b", sql, _re.IGNORECASE)
            and _re.search(r"\bBETWEEN\s+'", sql, _re.IGNORECASE)):
        return sql
    _col_m = _re.search(
        r"\b([a-zA-Z][a-zA-Z0-9_]*)\.(fecha|fecemi|feccrea|fecha_crea|fecven|fecha_vencimiento)\b",
        sql, _re.IGNORECASE,
    )
    if not _col_m:
        return sql
    _col = f"{_col_m.group(1)}.{_col_m.group(2)}"
    _guard = f"DATE({_col}) <= CURDATE()"
    if _re.search(rf"DATE\(\s*{_re.escape(_col)}\s*\)\s*<=\s*CURDATE\(\)", sql, _re.IGNORECASE):
        return sql
    _where_m = _re.search(r"\bWHERE\b", sql, _re.IGNORECASE)
    if _where_m:
        return sql[:_where_m.end()] + f" {_guard} AND" + sql[_where_m.end():]
    _fin_m = _re.search(r"\b(GROUP\s+BY|ORDER\s+BY|HAVING|LIMIT)\b", sql, _re.IGNORECASE)
    if _fin_m:
        return sql[:_fin_m.start()] + f"WHERE {_guard} " + sql[_fin_m.start():]
    return f"{sql.rstrip()} WHERE {_guard}"


def _anotar_periodo_en_curso(texto: str, pregunta: str) -> str:
    """Reemplaza el rango de fechas del texto por el periodo real hasta hoy."""
    if not texto:
        return texto
    from datetime import date as _d
    import calendar as _cal

    _hoy_an = _d.today()
    _t_an = _qt(pregunta or "")
    if any(k in _t_an for k in ("todo el historial", "toda la historia",
                                "todo el tiempo", "desde el inicio",
                                "todos los meses", "historial completo")):
        _rango_hist = (
            r"\(?\s*\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*(?:al|a|-|\u2013|\u2014)\s*"
            r"\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*\)?"
        )
        _frase_hist = (f"del {_HISTORIAL_DESDE.day:02d}/{_HISTORIAL_DESDE.month:02d}/"
                       f"{_HISTORIAL_DESDE.year} al {_hoy_an.day:02d}/"
                       f"{_hoy_an.month:02d}/{_hoy_an.year}")
        _nuevo_hist, _n_hist = _re.subn(_rango_hist, _frase_hist, texto, count=1,
                                        flags=_re.IGNORECASE)
        return (_re.sub(r"\s{2,}", " ", _nuevo_hist).strip() if _n_hist
                else f"Periodo {_frase_hist}. {texto}")
    _m_rango_an = _re.search(
        r"\b(?:de|desde)\s+([a-z]+)\s+(?:a|hasta|al)\s+([a-z]+)\b", _t_an)
    if _m_rango_an:
        _n1_an = _MESES_ESP.get(_m_rango_an.group(1))
        _n2_an = _MESES_ESP.get(_m_rango_an.group(2))
        if _n1_an and _n2_an:
            _anio_r_an = _re.search(r"\b(20\d{2})\b", _t_an)
            _y_an = int(_anio_r_an.group(1)) if _anio_r_an else _hoy_an.year
            _ini_an = _d(_y_an, _n1_an, 1)
            _fin_an = _d(_y_an, _n2_an, _cal.monthrange(_y_an, _n2_an)[1])
            _fin_an = min(_fin_an, _hoy_an)
            _frase_an = (f"del {_ini_an.day:02d}/{_ini_an.month:02d} "
                         f"al {_fin_an.day:02d}/{_fin_an.month:02d}")
            _rango_an = (
                r"\(?\s*\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*(?:al|a|-|\u2013|\u2014)\s*"
                r"\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*\)?"
            )
            _nuevo_an, _n_an = _re.subn(
                _rango_an, _frase_an, texto, count=1, flags=_re.IGNORECASE)
            return (_re.sub(r"\s{2,}", " ", _nuevo_an).strip() if _n_an
                    else f"Periodo {_frase_an}. {texto}")
    _per = _detectar_periodo_en_curso(pregunta)
    _es_actual = bool(_per)
    if not _per:
        # Bug1: "mes pasado" sin nombre de mes -> Python calcula el periodo.
        if any(k in _t_an for k in ("mes pasado", "mes anterior", "ultimo mes")):
            _m_ap = _hoy_an.month - 1 or 12
            _y_ap = _hoy_an.year if _hoy_an.month > 1 else _hoy_an.year - 1
            _per = {
                "inicio": str(_d(_y_ap, _m_ap, 1)),
                "fin": str(_d(_y_ap, _m_ap, _cal.monthrange(_y_ap, _m_ap)[1])),
                "granularidad": "mes",
            }
        elif any(k in _t_an for k in ("semana pasada", "semana anterior")):
            from datetime import timedelta as _td_b1
            _lunes_b1 = _hoy_an - _td_b1(days=_hoy_an.weekday() + 7)
            _per = {
                "inicio": str(_lunes_b1),
                "fin": str(_lunes_b1 + _td_b1(days=6)),
                "granularidad": "semana",
            }
        if not _per:
            for _mes_txt_an, _mes_num_an in _MESES_ESP.items():
                if _mes_num_an == _hoy_an.month:
                    continue
                if not _re.search(rf"{_re.escape(_mes_txt_an)}", _t_an):
                    continue
                _anio_m_an = _re.search(r"(20\d{2})", _t_an)
                _anio_an = int(_anio_m_an.group(1)) if _anio_m_an else _hoy_an.year
                _ult_an = _cal.monthrange(_anio_an, _mes_num_an)[1]
                _per = {
                    "inicio": str(_d(_anio_an, _mes_num_an, 1)),
                    "fin": str(_d(_anio_an, _mes_num_an, _ult_an)),
                    "granularidad": "mes",
                }
                break
        if not _per:
            return texto
    _cap = _cap_periodo_fin(_per)
    _ini = _d_from_iso(_cap["inicio"])
    _fin = _d_from_iso(_cap["fin"])
    _frase = f"del {_ini.day:02d}/{_ini.month:02d} al {_fin.day:02d}/{_fin.month:02d}"
    if _es_actual:
        _frase += (
            " (semana en curso)" if _per["granularidad"] == "semana"
            else " (a\u00f1o en curso)" if _per["granularidad"] == "a\u00f1o"
            else " (mes en curso)"
        )
    _rango = (
        r"\(?\s*\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*(?:al|a|-|\u2013|\u2014)\s*"
        r"\d{1,2}/\d{1,2}(?:/\d{2,4})?\s*\)?"
    )
    _nuevo, _n = _re.subn(_rango, _frase, texto, count=1, flags=_re.IGNORECASE)
    if _n:
        return _re.sub(r"\s{2,}", " ", _nuevo).strip()
    return f"Periodo {_frase}. {texto}"


def _texto_comparando_cronologico(comp: dict) -> str:
    """Presenta los dos periodos en orden cronologico y con fechas exactas."""
    from datetime import date as _d_fc

    def _fmt_fc(iso: str) -> str:
        try:
            f = _d_fc.fromisoformat(str(iso)[:10])
            return f"{f.day:02d}/{f.month:02d}"
        except (TypeError, ValueError):
            return str(iso or "")[:10]

    inicio_a, inicio_b = comp.get("inicio_a", ""), comp.get("inicio_b", "")
    # Los labels largos ya incluyen las fechas; usarlos aqui duplicaba el periodo.
    lbl_a = comp.get("label_corto_a") or comp["label_a"]
    lbl_b = comp.get("label_corto_b") or comp["label_b"]

    def _en_frase_fc(valor: str) -> str:
        _txt = str(valor or "").strip()
        if not _txt:
            return _txt
        _bajo = _txt.lower()
        if _bajo.startswith("semana "):
            return "la " + _bajo
        if _bajo.startswith("mes "):
            return "el " + _bajo
        return _txt[:1].lower() + _txt[1:]

    if str(inicio_a) <= str(inicio_b):
        antes, despues = lbl_a, lbl_b
        ia, fa = inicio_a, comp.get("fin_a", "")
        ib, fb = inicio_b, comp.get("fin_b", "")
    else:
        antes, despues = lbl_b, lbl_a
        ia, fa = inicio_b, comp.get("fin_b", "")
        ib, fb = inicio_a, comp.get("fin_a", "")
    return (f"Comparando {_en_frase_fc(antes)} ({_fmt_fc(ia)}\u2013{_fmt_fc(fa)}) con "
            f"{_en_frase_fc(despues)} ({_fmt_fc(ib)}\u2013{_fmt_fc(fb)}).")


def _respuesta_mes_futuro(pregunta: str) -> str:
    """Mes que aun no llega: respuesta honesta, sin inventar datos."""
    from datetime import date as _d
    hoy = _d.today()
    t = _qt(pregunta or "")
    if any(k in t for k in ("compar", "vs", "versus", "anterior", "pasado")):
        return ""
    if _re.search(r"\b(?:de|desde)\s+[a-z]+\s+(?:a|hasta|al)\s+[a-z]+\b", t):
        return ""
    for _mes_txt, _mes_num in _MESES_ESP.items():
        if not _re.search(rf"\b{_re.escape(_mes_txt)}\b", t):
            continue
        _anio_m = _re.search(r"\b(20\d{2})\b", t)
        _y = int(_anio_m.group(1)) if _anio_m else hoy.year
        if _y > hoy.year or (_y == hoy.year and _mes_num > hoy.month):
            _mes_nombre = _MESES_NOMBRE[_mes_num - 1].capitalize()
            _actual = _MESES_NOMBRE[hoy.month - 1].lower()
            return (f"{_mes_nombre} a\u00fan no llega (hoy es {hoy.day:02d}/{hoy.month:02d}). "
                    f"\u00bfQuieres ver {_actual} hasta hoy?")
    return ""


def _sql_periodo_simple(inicio, fin, context, max_rows):
    """SQL fijo de ventas por dia para un periodo, con filtro de sucursal."""
    _suc = ""
    if not context.get("is_admin") and context.get("sucursal_id"):
        _suc = f" AND f.idsucursal = {int(context['sucursal_id'])}"
    return "\n".join([
        "SELECT DATE_FORMAT(f.fecha, '%d/%m/%Y') AS dia,",
        "       SUM(f.documen='FAC') AS facturas,",
        "       SUM(f.documen='BOL') AS boletas,",
        "       COUNT(*) AS comprobantes,",
        "       ROUND(SUM(f.total),2) AS total_vendido",
        "FROM factura f",
        "WHERE f.estado != 'ANU'",
        "  AND f.documen IN ('FAC', 'BOL')",
        f"  AND f.fecha BETWEEN '{inicio.isoformat()}' AND '{fin.isoformat()}'",
        "  AND DATE(f.fecha) <= CURDATE()" + _suc,
        "GROUP BY f.fecha ORDER BY f.fecha ASC",
        f"LIMIT {int(max_rows)}",
    ])


def _detectar_comparacion_libre(pregunta: str, today=None) -> "dict | None":
    """
    Detecta "compara X con Y" / "X vs Y" / "cuadro comparativo entre X e Y".
    Soporta elipsis: si el per\u00edodo B est\u00e1 incompleto, hereda contexto de A.
    Retorna { inicio_a, fin_a, label_a, inicio_b, fin_b, label_b, granularidad } o None.
    """
    import re as _re2
    from datetime import date as _d
    if today is None:
        today = _d.today()
    t = _qt(pregunta.strip().lower())
    # \u00ab\u2026 en caso de las ventas\u00bb es solo contexto, no un periodo.
    t = _re2.sub(r"\s+en\s+caso\s+de\s+las?\s+\w+\s*$", "", t)
    partes = None

    # \u00abquiero que compares con el mes de setiembre y octubre\u2026\u00bb: el verbo lleva
    # \u00abcon el mes de\u00bb, as\u00ed que el gen\u00e9rico \u00abcompara X con Y\u00bb no encontrar\u00eda A.
    _m_meses = _re2.search(
        r"compar\w*\s+con\s+(?:el\s+)?mes\s+de\s+(.+?)\s+y\s+(.+)$", t)
    if _m_meses:
        partes = (_m_meses.group(1).strip(), _m_meses.group(2).strip())

    # «quiero comparar el mes de setiembre con noviembre en ventas».
    if not partes:
        _m_mes_con = _re2.search(
            r"compar\w*\s+(?:el\s+)?mes\s+de\s+(.+?)\s+con\s+(.+)$", t)
        if _m_mes_con:
            partes = (_m_mes_con.group(1).strip(), _m_mes_con.group(2).strip())

    if not partes:
        _m = _re2.search(
            r"(?:cuadro\s+comparativ\w+|comparativ\w+|diferencia)\s+(?:entre|de)\s+(.+?)\s+(?:y|e|con|vs\.?)\s+(.+)",
            t,
        )
        if _m:
            partes = (_m.group(1).strip(), _m.group(2).strip())

    if not partes:
        _m = _re2.search(
            r"comparacion\s+(?:entre|de)\s+(.+?)\s+(?:y|e|con|vs\.?)\s+(.+)",
            t,
        )
        if _m:
            partes = (_m.group(1).strip(), _m.group(2).strip())

    if not partes:
        _m = _re2.search(r"(?:compar[ae]\w*|conpara)\s+(.+?)\s+(?:con|y)\s+(?:la\s+|el\s+|los\s+)?(.+)", t)
        if _m:
            partes = (_m.group(1).strip(), _m.group(2).strip())

    # «cuanto vendimos en 2025 comparado con 2026» / «2025 comparado con 2026»
    if not partes:
        _m = _re2.search(r"(.+?)\s+comparad[ao]\s+con\s+(.+)$", t)
        if _m:
            partes = (_m.group(1).strip(), _m.group(2).strip())

    if not partes:
        _m = _re2.search(r"(.+?)\s+(?:vs\.?|versus)\s+(.+)", t)
        if _m:
            partes = (_m.group(1).strip(), _m.group(2).strip())

    if not partes:
        return None

    def _limpiar_parte_comp(txt: str) -> str:
        """Quita artículos, «mes de» y el tema final («en ventas»)."""
        x = str(txt or "").strip()
        x = _re2.sub(
            r"\s+en\s+(?:ventas?|compras?|clientes?|productos?|inventario|"
            r"cobranzas?|creditos?|pagos?)\b.*$", "", x, flags=_re2.IGNORECASE)
        x = _re2.sub(r"^(?:el|la|los|las)\s+", "", x)
        # «compara las ventas de noviembre con octubre»: el tema va delante
        # del periodo, no detrás. Quitar «ventas de» deja «noviembre», que sí
        # es un periodo reconocible (antes solo se limpiaba «en ventas»).
        x = _re2.sub(
            r"^(?:ventas?|compras?|clientes?|productos?|inventario|"
            r"cobranzas?|creditos?|pagos?)\s+(?:de\s+|del\s+)"
            r"(?=(?:ene|feb|mar|abr|may|jun|jul|ago|sep|set|oct|nov|dic|\d{4}))",
            "", x, flags=_re2.IGNORECASE)
        x = _re2.sub(
            r"^(?:mes|semana)\s+de\s+(?=(?:ene|feb|mar|abr|may|jun|jul|ago|"
            r"sep|set|oct|nov|dic))", "", x)
        return x.strip()

    partes = (_limpiar_parte_comp(partes[0]), _limpiar_parte_comp(partes[1]))

    _per_a = _parsear_periodo_libre(partes[0], today)
    if not _per_a:
        return None

    _per_b = _parsear_periodo_libre(partes[1], today)
    if not _per_b:
        _per_b = _parsear_con_contexto_a(partes[1], _per_a, today)
    if not _per_b:
        return None

    # Comparación entre años: si uno es el año en curso, comparar los MISMOS
    # días transcurridos (01/01 al día de hoy) en ambos años. Etiquetas "2025"
    # y "2026" (nunca "del 01/01 al 05/12 (año en curso)").
    _mismos_dias = ""
    if (_per_a.get("granularidad") == "año"
            and _per_b.get("granularidad") == "año"):
        import calendar as _cal_cmp
        _y_a = int(_per_a["inicio"][:4])
        _y_b = int(_per_b["inicio"][:4])
        if today.year in (_y_a, _y_b):
            for _per in (_per_a, _per_b):
                _anio = int(_per["inicio"][:4])
                _ult = _cal_cmp.monthrange(_anio, today.month)[1]
                _per["fin"] = str(
                    _d(_anio, today.month, min(today.day, _ult)))
                _per["label"] = str(_anio)
                _per["label_corto"] = str(_anio)
            _mismos_dias = f"01/01\u2013{today.day:02d}/{today.month:02d}"

    _lbl_a = _per_a.get("label_corto") or _per_a["label"]
    _lbl_b = _per_b.get("label_corto") or _per_b["label"]
    _texto_comparando = ""
    if _mismos_dias:
        _texto_comparando = (
            f"Comparando {_lbl_a} con {_lbl_b} "
            f"({_mismos_dias} de cada año).")
    return {
        "inicio_a": _per_a["inicio"], "fin_a": _per_a["fin"],
        "label_a": _per_a["label"], "label_corto_a": _lbl_a,
        "inicio_b": _per_b["inicio"], "fin_b": _per_b["fin"],
        "label_b": _per_b["label"], "label_corto_b": _lbl_b,
        "granularidad": _per_a["granularidad"],
        "mismos_dias": bool(_mismos_dias),
        "texto_comparando": _texto_comparando,
    }


# ── Rango real de datos por sucursal ──────────────────────────────────────────
_DOMINIO_RANGO = {
    "ventas":    ("factura", "fecha", "f.estado != 'ANU' AND f.documen IN ('FAC','BOL')"),
    "compras":   ("compras", "fecemi", "1=1"),
    "cobranzas": ("ingreso", "fecha", "i.estado = 'EMI'"),
    "nc":        ("factura", "fecha", "f.clasepago = 'CRE' AND f.estado = 'EMI' AND f.documen IN ('FAC','BOL')"),
    "clientes":  ("clientes", "fecha_crea", "1=1"),
}


def rango_datos_reales(context: dict, dominio: str = "ventas") -> dict | None:
    """MIN/MAX de fecha con datos reales para la sucursal. Solo SELECT."""
    from django.db import connection as _conn
    dom = str(dominio or "ventas").lower()
    tabla, campo, where_extra = _DOMINIO_RANGO.get(dom, _DOMINIO_RANGO["ventas"])
    alias = "i" if tabla == "ingreso" else ("c" if tabla in ("compras", "clientes") else "f")
    where = [where_extra]
    params = []
    sid = context.get("sucursal_id")
    is_admin = bool(context.get("is_admin"))
    # Filtro de sucursal
    if tabla == "clientes":
        # clientes no tiene idsucursal directo; usar clientes con compras en sucursal si no admin
        if not is_admin and sid:
            where.append(
                f"EXISTS (SELECT 1 FROM factura fx WHERE fx.idcliente = c.idcliente "
                f"AND fx.estado != 'ANU' AND fx.idsucursal = %s)"
            )
            params.append(int(sid))
    else:
        if not is_admin and sid:
            where.append(f"{alias}.idsucursal = %s")
            params.append(int(sid))
    where_sql = " AND ".join(w for w in where if w and w != "1=1") or "1=1"
    sql = f"SELECT MIN({alias}.{campo}), MAX({alias}.{campo}) FROM {tabla} {alias} WHERE {where_sql}"
    try:
        with _conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
    except Exception:
        return None
    if not row or not row[0] or not row[1]:
        # Fallback: para clientes sin fecha_crea, usar rango de facturas de la sucursal
        if tabla == "clientes":
            return rango_datos_reales(context, "ventas")
        return None
    dmin, dmax = row[0], row[1]
    if hasattr(dmin, "date") and not isinstance(dmin, date):
        dmin = dmin.date()
    if hasattr(dmax, "date") and not isinstance(dmax, date):
        dmax = dmax.date()
    if not isinstance(dmin, date) or not isinstance(dmax, date):
        try:
            dmin = date.fromisoformat(str(dmin)[:10])
            dmax = date.fromisoformat(str(dmax)[:10])
        except Exception:
            return None
    hoy = date.today()
    if dmax > hoy:
        dmax = hoy
    meses = (dmax.year - dmin.year) * 12 + (dmax.month - dmin.month) + 1
    meses = max(1, meses)
    return {"min": dmin, "max": dmax, "meses": meses}


def etiqueta_rango_datos(rango: dict | None) -> str:
    """'julio de 2026 (5 meses: julio a noviembre)'"""
    if not rango:
        return ""
    dmin, dmax = rango["min"], rango["max"]
    meses = rango.get("meses") or 1
    desde = f"{_MESES_NOMBRE[dmin.month - 1]} de {dmin.year}"
    hasta = f"{_MESES_NOMBRE[dmax.month - 1]} de {dmax.year}"
    if dmin.year == dmax.year and dmin.month == dmax.month:
        detalle = desde
    else:
        detalle = f"{_MESES_NOMBRE[dmin.month - 1]} a {_MESES_NOMBRE[dmax.month - 1]}"
        if dmin.year != dmax.year:
            detalle = f"{_MESES_NOMBRE[dmin.month - 1]} {dmin.year} a {_MESES_NOMBRE[dmax.month - 1]} {dmax.year}"
    plural = "mes" if meses == 1 else "meses"
    return f"**{desde}** ({meses} {plural}: {detalle})"


def msg_periodo_sin_datos(context: dict, dominio: str = "ventas",
                          inicio: date | None = None, fin: date | None = None) -> str | None:
    """Si el periodo pedido no tiene datos reales, devuelve mensaje honesto; si no, None."""
    rango = rango_datos_reales(context, dominio)
    if not rango:
        return None
    dmin, dmax = rango["min"], rango["max"]
    # Si no hay periodo solicitado, no bloquear
    if inicio is None or fin is None:
        return None
    # Hay solapamiento con datos reales?
    if fin >= dmin and inicio <= dmax:
        return None
    etq = etiqueta_rango_datos(rango)
    # Años disponibles
    anios = sorted({dmin.year, dmax.year})
    if dmin.year != dmax.year:
        anios = list(range(dmin.year, dmax.year + 1))
    anios_txt = ", ".join(str(a) for a in anios)
    # ¿Pidió "otro año"? lo maneja el caller; aquí damos mensaje genérico sin datos.
    return (
        f"Solo tengo información desde {etq}. "
        f"¿Quieres ver {anios_txt} o algún mes en particular?"
    )


def anios_disponibles(context: dict, dominio: str = "ventas") -> list[int]:
    rango = rango_datos_reales(context, dominio)
    if not rango:
        return []
    dmin, dmax = rango["min"], rango["max"]
    return list(range(dmin.year, dmax.year + 1))


def msg_de_que_anio(context: dict, dominio: str = "ventas") -> str:
    anios = anios_disponibles(context, dominio)
    if not anios:
        return "¿De qué año quieres consultarlo? Ahora mismo no encuentro datos disponibles."
    if len(anios) == 1:
        return f"¿De qué año? Tengo datos de: {anios[0]}."
    return f"¿De qué año? Tengo datos de: {', '.join(str(a) for a in anios)}."


# ── Constantes para detección Python-first de periodos simples ───────────────
_RE_PERIODO_SIMPLE = _re.compile(
    r"^(?:c[oó]mo\s+(?:nos\s+)?fue|ventas?\s+(?:de|del)|cu[aá]nto\s+(?:vendimos|se\s+vendi[oó]))"
    r"\s+(?:la\s+)?(.*)$",
    _re.IGNORECASE,
)
# «cuantas venta hicimos esta semana», «cuantos comprobantes tuvimo este mes».
_RE_CONTEO_VENTAS = _re.compile(
    r"^(?:ahora\s+)?(?:dime\s+|pasame\s+|muestreme\s+)?"
    r"(?:cu[aá]ntas?\s+(?:ventas?|comprobantes?|facturas?|boletas?)|"
    r"cu[aá]nto\s+(?:vendimos|se\s+vendi[oó]))\b",
    _re.IGNORECASE,
)
# «cuánto vendimos los últimos 7 días», «últimos 3 días», etc.
_RE_PERIODO_SIMPLE_ULTIMOS = _re.compile(
    r"\b[uú]ltimos?\s+\d+\s+(?:d[ií]as?|meses?)\b", _re.IGNORECASE,
)


def _mes_anterior_al_visto(contexto_activo, pregunta):
    """«ahora lo quiero del mes anterior»: mes anterior al ÚLTIMO mes visto.

    Si el resultado en pantalla es un mes concreto (p. ej. noviembre 2026), el
    «mes anterior» pedido es octubre 2026, no el anterior a la fecha de hoy.
    Devuelve (inicio, fin, etiqueta) o None para seguir el flujo normal.
    """
    t = _qt(str(pregunta or "").lower())
    if "compar" in t or " vs " in t or "versus" in t:
        return None
    if not _re.search(r"\bmes\s+(?:anterior|pasado)\b", t):
        return None
    ta = (contexto_activo or {}).get("tema_activo") or {}
    ini = str(ta.get("fecha_inicio") or "")[:10]
    fin = str(ta.get("fecha_fin") or "")[:10]
    if not ini or not fin:
        return None
    try:
        d_ini = date.fromisoformat(ini)
        d_fin = date.fromisoformat(fin)
    except ValueError:
        return None
    # Solo si el periodo visto es exactamente un mes (día 1 y mismo mes/año).
    if d_ini.day != 1 or d_ini.year != d_fin.year or d_ini.month != d_fin.month:
        return None
    import calendar as _cal_ma
    _m = d_ini.month - 1 or 12
    _y = d_ini.year if d_ini.month > 1 else d_ini.year - 1
    _ult = _cal_ma.monthrange(_y, _m)[1]
    return (date(_y, _m, 1), date(_y, _m, _ult),
            f"{_MESES_NOMBRE[_m - 1]} {_y}")


def _responder_periodo_simple(context, pregunta, pregunta_original, contexto_activo,
                               accion, max_rows, start_time, _grafico_vago_resuelto):
    """Python-first periodos simples (hoy/semana/mes/mes pasado/meses concretos).
    Devuelve la respuesta o None si no aplica.
    """
    import json as _json_global
    import time as _time
    from datetime import datetime, timedelta as _td_b7
    import calendar as _cal_b7
    from django.db import connection
    from ..audit_logger import log_query, crear_conversacion, upsert_contexto
    from ..comun.calculos import calcular_totales_y_kpis
    from ..comun.estado import _armar_pendiente_resultado
    from .vagos import _resp_vaga
    from .formato import _fallback_texto_natural, _limpiar_texto_respuesta
    from .ventas import _texto_conteo_ventas
    from .helpers import _construir_tarjetas
    from .. import services as _svc
    _revalidar_y_ejecutar = _svc._revalidar_y_ejecutar

    _per_simple = _detectar_periodo_simple(pregunta)
    # «ahora lo quiero del mes anterior» se resuelve contra el último mes visto.
    _per_mes_visto = _mes_anterior_al_visto(contexto_activo, pregunta)
    if _per_mes_visto:
        pregunta = f"ventas de {_per_mes_visto[2]}"
        _per_simple = _detectar_periodo_simple(pregunta)
    _ps_conteo = bool(_RE_CONTEO_VENTAS.match(_qt(pregunta.strip())))
    if not (_per_simple and not accion
            and (_RE_PERIODO_SIMPLE.match(_qt(pregunta.strip())) or _ps_conteo
                 or _RE_PERIODO_SIMPLE_ULTIMOS.search(pregunta))):
        return None

    _ps_ini, _ps_fin, _ps_etq, _ps_gran = _per_simple
    _ps_sin = msg_periodo_sin_datos(context, "ventas", _ps_ini, _ps_fin)
    if _ps_sin:
        return {
            "success": True, "tipo_respuesta": "conversacion",
            "respuesta": _ps_sin, "mostrar": "texto",
            "mostrar_tabla": False, "puede_generar_reporte": False,
            "columnas": [], "filas": [], "total_filas": 0,
            "pregunta": "", "tarjetas": [], "tiene_grafico": False,
        }
    _ps_sql = _sql_periodo_simple(_ps_ini, _ps_fin, context, max_rows)
    try:
        _ps_cols, _ps_rows = _revalidar_y_ejecutar(_ps_sql, context, max_rows, pregunta)
        # B.7 – Periodo que recién empieza (hoy=lunes o hoy=día 1)
        if not _ps_rows and _ps_gran in ("semana", "mes") and _ps_ini == date.today():
            _hoy_b7 = date.today()
            if _ps_gran == "semana":
                _prev_ini = _hoy_b7 - _td_b7(days=7)
                _prev_fin = _hoy_b7 - _td_b7(days=1)
                _prev_etq = "la semana pasada"
                _per_nombre = "La semana"
            else:
                _m_b7 = _hoy_b7.month - 1 or 12
                _y_b7 = _hoy_b7.year if _hoy_b7.month > 1 else _hoy_b7.year - 1
                _prev_ini = date(_y_b7, _m_b7, 1)
                _prev_fin = date(_y_b7, _m_b7, _cal_b7.monthrange(_y_b7, _m_b7)[1])
                _prev_etq = "el mes pasado"
                _per_nombre = "El mes"
            try:
                _sql_prev = _sql_periodo_simple(_prev_ini, _prev_fin, context, 1)
                with connection.cursor() as _cur_b7:
                    _cur_b7.execute(
                        "SELECT ROUND(COALESCE(SUM(f.total),0),2) FROM factura f "
                        "WHERE f.estado != 'ANU' AND f.documen IN ('FAC','BOL') "
                        f"AND f.fecha BETWEEN %s AND %s AND DATE(f.fecha) <= CURDATE()"
                        + (f" AND f.idsucursal = {int(context['sucursal_id'])}"
                           if not context.get('is_admin') and context.get('sucursal_id') else ""),
                        [_prev_ini.isoformat(), _prev_fin.isoformat()]
                    )
                    _prev_total = float((_cur_b7.fetchone() or (0,))[0] or 0)
                if _prev_total > 0:
                    _hoy_b7_txt = (f"lunes {_hoy_b7:%d/%m}" if _ps_gran == "semana"
                                   else f"{_hoy_b7:%d/%m}")
                    _prev_dates_b7 = f"{_prev_ini:%d/%m}–{_prev_fin:%d/%m}"
                    _msg_b7 = (
                        f"{_per_nombre} recién empieza ({_hoy_b7_txt}), "
                        f"aún no hay ventas registradas. "
                        f"{_prev_etq.capitalize()} ({_prev_dates_b7}) "
                        f"vendimos **S/ {_prev_total:,.2f}**. "
                        "¿Quieres verlo en tabla o comparar con periodos anteriores?"
                    )
                else:
                    _hoy_b7_txt = (f"lunes {_hoy_b7:%d/%m}" if _ps_gran == "semana"
                                   else f"{_hoy_b7:%d/%m}")
                    _msg_b7 = (
                        f"{_per_nombre} recién empieza ({_hoy_b7_txt}), "
                        f"aún no hay ventas registradas. "
                        "¿Quieres consultar otro periodo?"
                    )
            except Exception:
                _msg_b7 = (
                    f"{_per_nombre} recién empieza, aún no hay ventas registradas. "
                    "¿Quieres consultar otro periodo?"
                )
            return _resp_vaga(_msg_b7)
        _ps_tot = calcular_totales_y_kpis(_ps_cols, _ps_rows)
        _ps_cat = "financiero"
        _ps_resp = _fallback_texto_natural(
            pregunta, _ps_cols, _ps_rows, _ps_tot, _ps_cat, "", context=context
        )
        # Bug A: _fallback_texto_natural re-detecta el periodo desde la pregunta
        # cruda (p.ej. "marzo de este año" → "año en curso"). Usar la etiqueta ya
        # calculada para garantizar que el texto diga el periodo correcto.
        _ps_total_v = float(_ps_tot.get("total_vendido") or 0)
        _ps_n_comp = int(_ps_tot.get("comprobantes") or 0)
        if _ps_total_v:
            _ps_etq_l = _ps_etq.lower()
            if _ps_etq_l in ("hoy",):
                _ps_per_txt = f"Hoy ({_ps_ini:%d/%m})"
            elif _ps_etq_l in ("ayer",):
                _ps_per_txt = f"Ayer ({_ps_ini:%d/%m})"
            elif "esta semana" in _ps_etq_l:
                _ps_per_txt = f"Esta semana ({_ps_ini:%d/%m} al {_ps_fin:%d/%m})"
            elif "semana pasada" in _ps_etq_l:
                _ps_per_txt = f"La semana pasada ({_ps_ini:%d/%m} al {_ps_fin:%d/%m})"
            elif "este mes" in _ps_etq_l:
                _ps_per_txt = f"Este mes ({_ps_ini:%d/%m} al {_ps_fin:%d/%m})"
            elif "mes pasado" in _ps_etq_l:
                _ps_per_txt = f"El mes pasado ({_ps_ini:%d/%m} al {_ps_fin:%d/%m})"
            elif "año en curso" in _ps_etq_l or "este año" in _ps_etq_l:
                _ps_per_txt = f"Este año ({_ps_ini:%d/%m} al {_ps_fin:%d/%m})"
            else:
                _ps_per_txt = f"En {_ps_etq} ({_ps_ini:%d/%m} al {_ps_fin:%d/%m})"
            # El prefijo centinela evita que _limpiar_texto_respuesta vuelva a
            # llamar a _anotar_periodo_en_curso y sobreescriba el rango correcto.
            _ps_resp = (
                "\x00SIN_ANOTAR_PERIODO"
                + f"{_ps_per_txt} vendimos **S/ {_ps_total_v:,.2f}** "
                + f"en {_ps_n_comp} comprobante{'s' if _ps_n_comp != 1 else ''}. "
                + "¿Lo quieres en tabla, en gráfico o comparado con el periodo anterior?"
            )
        _ps_resp = _limpiar_texto_respuesta(_ps_resp, pregunta, len(_ps_rows))
        if _ps_conteo:
            _ps_resp = _texto_conteo_ventas(
                _ps_cols, _ps_rows, _ps_ini, _ps_fin, _ps_etq)
        _ps_tarjetas = _construir_tarjetas("ventas", _ps_cols, _ps_rows, _ps_tot)
        _ps_grafico = bool(
            _grafico_vago_resuelto
            or any(k in _qt(pregunta_original).lower() for k in (
                "grafic", "barras", "linea", "lineas", "lineal", "diagrama"))
        )
        _ps_tipo_grafico = (_grafico_vago_resuelto
                            or ("lineas" if "linea" in _qt(pregunta_original).lower()
                                else "barras"))
        _ps_elapsed = round((_time.time() - start_time) * 1000, 2)
        _ps_log = log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado=_ps_sql, estado="OK", filas_devueltas=len(_ps_rows),
            tiempo_ejecucion_ms=_ps_elapsed, categoria=_ps_cat,
            explicacion=f"ventas de {_ps_etq} por día en la sucursal",
            resumen=_ps_resp,
        )
        if _ps_rows and _ps_log and _ps_log > 0:
            crear_conversacion(context["user_id"], _ps_log)
        _ta_ps = {k: v for k, v in ((contexto_activo or {}).get("tema_activo") or {}).items()
                  if k not in ("reporte_conv", "marca", "es_marca", "marca_detectada",
                               "cliente", "producto", "ranking_marcas", "ranking_clientes",
                               "idclientes", "vendedor", "ranking_productos")}
        _pend_ps = _armar_pendiente_resultado(
            {"respuesta": _ps_resp, "columnas": _ps_cols, "filas": _ps_rows,
             "total_filas": len(_ps_rows), "totales": _ps_tot, "log_id": _ps_log},
            ["tabla", "grafico", "comparacion"],
            sujeto=f"las ventas de {_ps_etq}", categoria=_ps_cat)
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "resumen": _ps_resp[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo={**_ta_ps, "categoria": _ps_cat, "sql": _ps_sql,
                         "fecha_inicio": str(_ps_ini), "fecha_fin": str(_ps_fin),
                         "periodo_etiqueta": _ps_etq, "granularidad": _ps_gran,
                         "columnas": _ps_cols, "filas_devueltas": len(_ps_rows),
                         "grafico_tipo": _ps_tipo_grafico if _ps_grafico else "ninguno",
                         "grafico_activo": bool(_ps_grafico and _ps_rows)},
            pregunta_pendiente=(_json_global.dumps(_pend_ps, ensure_ascii=False)
                                if _pend_ps else None),
        )
        return {
            "success": True, "tipo_respuesta": "consulta", "pregunta": pregunta,
            "pendiente_resultado": _pend_ps,
            "titulo": f"Ventas de {_ps_etq}",
            "explicacion": f"Ventas de {_ps_etq} por día", "respuesta": _ps_resp,
            "mostrar": "grafico" if _ps_grafico else "texto",
            "mostrar_tabla": _ps_grafico, "ofrecer_reporte": False,
            "sugerencia": None, "puede_generar_reporte": bool(_ps_rows),
            "plantilla_disponible": None,
            "sql": _ps_sql if context["is_admin"] else None,
            "columnas": _ps_cols, "filas": _ps_rows, "total_filas": len(_ps_rows),
            "tiempo_ms": _ps_elapsed, "sucursal": context["sucursal_nombre"],
            "max_rows_alcanzado": len(_ps_rows) >= max_rows,
            "totales": _ps_tot, "tiene_grafico": _ps_grafico,
            "grafico_tipo": _ps_tipo_grafico if _ps_grafico else "ninguno",
            "grafico_solicitado": _ps_grafico, "opciones": None,
            "log_id": _ps_log,
            "columnas_opcionales": [], "preguntas_relacionadas": [],
            "tarjetas": _ps_tarjetas,
        }
    except Exception as _e_ps:
        import logging as _log_ps
        _log_ps.getLogger(__name__).warning(
            "Python-first periodo simple falló, siguiendo a Gemini: %s", _e_ps)
        return None



def responder_periodo_simple(context, pregunta, pregunta_original,
                             contexto_activo, accion, max_rows, start_time,
                             grafico_vago_resuelto):
    """Periodo simple pedido sin Gemini."""
    return _responder_periodo_simple(
        context, pregunta, pregunta_original, contexto_activo,
        accion, max_rows, start_time, grafico_vago_resuelto)
