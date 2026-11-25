"""
comun/diseno.py — Diseño de reporte y construcción de vista previa.

El diseño se almacena como JSON en asistente_conversacion.diseno_json.
"""
from __future__ import annotations

from .calculos import calcular_totales_y_kpis

_TITULOS_DEFECTO = {
    "financiero": "Reporte Financiero",
    "inventario":  "Reporte de Inventario",
    "compras":     "Reporte de Compras",
    "conteo":      "Consulta de Conteo",
    "clientes":    "Reporte de Clientes",
}

# Categorías que admiten gráfico de forma predeterminada
_CATEGORIAS_CON_GRAFICO = {"financiero", "inventario", "compras"}

# Secciones reconocidas; al menos una de las de contenido debe quedar activa
_SECCIONES_VALIDAS   = frozenset({"tabla", "resumen", "kpis", "totales", "grafico"})
_SECCIONES_CONTENIDO = frozenset({"tabla", "resumen", "kpis"})


def diseno_por_defecto(categoria: str, columnas: list, explicacion: str) -> dict:
    """
    Devuelve un dict de diseño con valores predeterminados para la categoría dada.

    Estructura:
        titulo        — título legible para el encabezado del reporte
        columnas      — lista de columnas visibles (todas por defecto)
        encabezados   — dict de renombres {col_original: nombre_a_mostrar}
        orden         — None (sin ordenamiento explícito)
        limite        — None (sin límite de filas)
        secciones     — dict con flags booleanos por sección
    """
    _t_raw = (explicacion or _TITULOS_DEFECTO.get(categoria or "", "Reporte")).strip()
    # Normalizar palabras en MAYÚSCULAS a minúsculas (ej. "LA semana PASADA" → "La semana pasada")
    _t_words = " ".join(w.lower() if (w.isupper() and len(w) > 1) else w for w in _t_raw.split())
    titulo = (_t_words[0].upper() + _t_words[1:]) if _t_words else _t_words
    return {
        "titulo":     titulo,
        "columnas":   list(columnas),
        "encabezados": {},
        "orden":      None,
        "limite":     None,
        "secciones":  {
            "resumen": True,
            "kpis":    True,
            "tabla":   True,
            "totales": True,
            "grafico": (categoria or "") in _CATEGORIAS_CON_GRAFICO,
        },
    }


def aplicar_operaciones(
    diseno: dict,
    operaciones: list,
    columnas_disponibles: list,
) -> tuple:
    """
    Aplica una lista de operaciones de modificación al diseño.

    Valida cada operación en código (columna debe existir en columnas_disponibles,
    nombre nuevo ≤ 60 caracteres, sección de la lista válida, nunca deja vacío el reporte).

    Retorna:
        (diseno_nuevo: dict,
         cambios_aplicados: list[str],
         cambios_rechazados: list[str])
    """
    import copy
    d = copy.deepcopy(diseno)
    # Garantizar campos nuevos en diseños creados antes de esta versión
    d.setdefault("encabezados", {})
    d.setdefault("limite", None)

    aplicados: list[str] = []
    rechazados: list[str] = []

    for op in operaciones:
        tipo = op.get("tipo", "")

        # ── cambiar_titulo ─────────────────────────────────────────────────
        if tipo == "cambiar_titulo":
            texto = str(op.get("texto", "")).strip()[:120]
            if not texto:
                rechazados.append("cambiar_titulo: el texto no puede estar vacío.")
                continue
            d["titulo"] = texto
            aplicados.append(f"Título cambiado a \"{texto}\".")

        # ── quitar_columna / mostrar_columna ───────────────────────────────
        elif tipo in ("quitar_columna", "mostrar_columna"):
            from .formatos import formatear_encabezado as _fmt_enc
            col = _resolver_columna(
                op.get("columna", ""), columnas_disponibles, d.get("encabezados") or {}
            ) or op.get("columna", "")
            if col not in columnas_disponibles:
                _disp = ", ".join(
                    (_fmt_enc(c) if c == c.lower() else c) for c in columnas_disponibles
                )
                rechazados.append(
                    f"No encontré la columna '{_fmt_enc(col)}'. "
                    f"Columnas disponibles: {_disp}."
                )
                continue
            cols_vis = list(d.get("columnas") or columnas_disponibles)
            if tipo == "quitar_columna":
                nuevas = [c for c in cols_vis if c != col]
                if not nuevas:
                    rechazados.append(
                        f"No se puede ocultar '{_fmt_enc(col)}': sería la única columna visible."
                    )
                    continue
                d["columnas"] = nuevas
                aplicados.append(f"Se ocultó la columna {_fmt_enc(col)}.")
            else:
                if col not in cols_vis:
                    cols_vis.append(col)
                    d["columnas"] = cols_vis
                    aplicados.append(f"Se mostró la columna {_fmt_enc(col)}.")
                else:
                    aplicados.append(f"La columna {_fmt_enc(col)} ya estaba visible.")

        # ── renombrar_columna ──────────────────────────────────────────────
        elif tipo == "renombrar_columna":
            from .formatos import formatear_encabezado as _fmt_enc
            col    = _resolver_columna(
                op.get("columna", ""), columnas_disponibles, d.get("encabezados") or {}
            ) or op.get("columna", "")
            nuevo  = str(op.get("nuevo_nombre", "")).strip()
            if col not in columnas_disponibles:
                _disp = ", ".join(_fmt_enc(c) for c in columnas_disponibles)
                rechazados.append(
                    f"No encontré la columna '{_fmt_enc(col)}'. "
                    f"Columnas disponibles: {_disp}."
                )
                continue
            if not nuevo:
                rechazados.append(
                    f"El nuevo nombre para '{_fmt_enc(col)}' no puede estar vacío."
                )
                continue
            # Capitalizar inicial de cada palabra si el usuario escribió en minúsculas
            nuevo = ' '.join(w[0].upper() + w[1:] if w else w for w in nuevo.split())[:60]
            enc = dict(d.get("encabezados") or {})
            enc[col] = nuevo
            d["encabezados"] = enc
            aplicados.append(f"La columna {_fmt_enc(col)} se mostrará como \"{nuevo}\".")

        # ── ordenar ────────────────────────────────────────────────────────
        elif tipo == "ordenar":
            from .formatos import formatear_encabezado as _fmt_enc
            col  = op.get("columna", "")
            dir_ = str(op.get("direccion", "asc")).lower()
            if col not in columnas_disponibles:
                _disp = ", ".join(_fmt_enc(c) for c in columnas_disponibles)
                rechazados.append(
                    f"No encontré la columna '{_fmt_enc(col)}'. "
                    f"Columnas disponibles: {_disp}."
                )
                continue
            if dir_ not in ("asc", "desc"):
                dir_ = "asc"
            d["orden"] = {"columna": col, "desc": (dir_ == "desc")}
            label = "descendente" if dir_ == "desc" else "ascendente"
            _enc_ord = dict(d.get("encabezados") or {})
            _label_col = _enc_ord.get(col) or _fmt_enc(col)
            aplicados.append(f"Resultado ordenado por {_label_col} {label}.")

        # ── quitar_seccion / mostrar_seccion ───────────────────────────────
        elif tipo in ("quitar_seccion", "mostrar_seccion"):
            sec = op.get("seccion", "")
            if sec not in _SECCIONES_VALIDAS:
                rechazados.append(
                    f"Sección '{sec}' no reconocida. "
                    f"Válidas: {', '.join(sorted(_SECCIONES_VALIDAS))}."
                )
                continue
            secs = dict(d.get("secciones") or {})
            if tipo == "quitar_seccion":
                secs_prueba = {**secs, sec: False}
                activas = [s for s in _SECCIONES_CONTENIDO if secs_prueba.get(s, True)]
                if not activas:
                    rechazados.append(
                        f"No se puede quitar '{sec}': al menos una de "
                        f"'tabla', 'resumen' o 'kpis' debe quedar activa."
                    )
                    continue
                secs[sec] = False
                aplicados.append(f"Se quitó la sección '{sec}'.")
            else:
                secs[sec] = True
                aplicados.append(f"Se activó la sección '{sec}'.")
            d["secciones"] = secs

        # ── limitar_filas ──────────────────────────────────────────────────
        elif tipo == "limitar_filas":
            try:
                n = int(op.get("n"))
            except (TypeError, ValueError):
                rechazados.append("limitar_filas: 'n' debe ser un número entero.")
                continue
            if not (1 <= n <= 500):
                rechazados.append(
                    f"limitar_filas: el límite debe estar entre 1 y 500 (recibido: {n})."
                )
                continue
            d["limite"] = n
            aplicados.append(f"El reporte mostrará solo los primeros {n} registros.")

        else:
            rechazados.append(f"Operación '{tipo}' no reconocida.")

    return d, aplicados, rechazados


def construir_vista_previa(
    diseno: dict,
    columnas: list,
    filas: list,
    totales: dict,
    hallazgos: str,
) -> dict:
    """
    Construye el payload de vista previa que se devuelve al frontend.

    - Filtra columnas a las visibles según diseno['columnas'].
    - Aplica ordenamiento si diseno['orden'] está definido.
    - Aplica límite si diseno['limite'] está definido.
    - Devuelve solo las primeras 5 filas para la tarjeta.
    - Recalcula totales para las columnas visibles.
    - Incluye encabezados renombrados (diseno['encabezados']).

    Retorna:
        titulo            — str
        resumen           — str (hallazgos)
        columnas_visibles — list[str]  (nombres originales, para formateo)
        encabezados       — dict {col_original: nombre_a_mostrar}
        primeras_filas    — list[list]  (máximo 5)
        totales           — dict con totales de columnas visibles
        total_filas       — int (total real antes de límite)
        total_con_limite  — int (total tras aplicar límite, si hay)
        secciones         — dict
    """
    # 1. Columnas visibles — solo las que existen en el resultado real
    cols_diseno = diseno.get("columnas") or list(columnas)
    columnas_visibles = [c for c in cols_diseno if c in columnas]
    if not columnas_visibles:
        columnas_visibles = list(columnas)

    indices = [columnas.index(c) for c in columnas_visibles]

    # 2. Proyectar filas a columnas visibles
    filas_proj = [[fila[i] for i in indices] for fila in filas]

    # 3. Ordenamiento opcional
    orden = diseno.get("orden")
    if orden and isinstance(orden, dict):
        col_ord = orden.get("columna")
        desc    = orden.get("desc", False)
        if col_ord in columnas_visibles:
            idx_ord = columnas_visibles.index(col_ord)
            try:
                filas_proj = sorted(
                    filas_proj,
                    key=lambda r: (r[idx_ord] is None, r[idx_ord]),
                    reverse=desc,
                )
            except TypeError:
                pass

    # 4. Aplicar límite
    total_real  = len(filas)
    limite      = diseno.get("limite")
    if limite and isinstance(limite, int) and 1 <= limite <= 500:
        filas_proj = filas_proj[:limite]
    total_con_limite = len(filas_proj)

    # 5. Primeras 5 filas para la tarjeta
    primeras_filas = filas_proj[:5]

    # 6. Totales solo para columnas visibles y solo de importe/cantidad.
    #    Recalcular evita que columnas como RUC o número de comprobante
    #    lleguen a la fila TOTAL aunque el dict entrante las trajera.
    totales_visibles = calcular_totales_y_kpis(columnas_visibles, filas_proj,
                                               requerir_todos=True)

    return {
        "titulo":                diseno.get("titulo", "Vista previa"),
        "resumen":               hallazgos or "",
        "columnas_visibles":     columnas_visibles,
        "columnas_seleccionadas": diseno.get("columnas_seleccionadas", []),
        "encabezados":           dict(diseno.get("encabezados") or {}),
        "primeras_filas":   primeras_filas,
        "totales":          totales_visibles,
        "total_filas":      total_real,
        "total_con_limite": total_con_limite,
        "secciones":        diseno.get("secciones", {}),
    }


def resumen_diseno(diseno: dict, columnas: list) -> str:
    """
    Describe en una frase los cambios del diseño respecto al estándar.
    Ej.: "sin la columna Precio Venta, ordenado por Stock de menor a mayor, sin gráfico"
    Si no hay cambios: "con el diseño estándar".
    """
    from .formatos import formatear_encabezado

    partes: list[str] = []
    enc = diseno.get("encabezados") or {}

    # Columnas ocultas
    cols_diseno = diseno.get("columnas")
    if cols_diseno is not None:
        ocultas = [c for c in columnas if c not in cols_diseno]
        if ocultas:
            nombres = [enc.get(c) or formatear_encabezado(c) for c in ocultas]
            if len(nombres) == 1:
                partes.append(f"sin la columna {nombres[0]}")
            else:
                partes.append("sin " + ", ".join(nombres))

    # Columnas renombradas
    if enc:
        items = [f'"{enc[k]}"' for k in list(enc.keys())[:3]]
        partes.append("columnas renombradas: " + ", ".join(items))

    # Ordenamiento
    orden = diseno.get("orden")
    if orden and isinstance(orden, dict):
        col_ord = orden.get("columna", "")
        dir_ = "de mayor a menor" if orden.get("desc") else "de menor a mayor"
        label = enc.get(col_ord) or formatear_encabezado(col_ord)
        partes.append(f"ordenado por {label} {dir_}")

    # Límite de filas
    limite = diseno.get("limite")
    if limite and isinstance(limite, int):
        partes.append(f"limitado a {limite} filas")

    # Secciones quitadas
    _NOMBRES_SEC = {
        "tabla": "tabla", "resumen": "resumen",
        "kpis": "KPIs", "totales": "totales", "grafico": "gráfico",
    }
    secs = diseno.get("secciones") or {}
    quitadas = [_NOMBRES_SEC.get(s, s) for s, v in secs.items() if not v]
    if quitadas:
        partes.append("sin " + "/".join(quitadas))

    return ", ".join(partes) if partes else "con el diseño estándar"


# ── [PARTE 4] Parser Python-first para edición de diseño ─────────────────────

import re as _re
import unicodedata as _unicodedata

_ART_RE = _re.compile(r'\b(el|la|los|las|de|del|un|una|unos|unas)\b\s*', _re.I)
_NRO_RE = _re.compile(r'\bn[°º]\.?\b|\bnro\.?\b|\bnumero\b|\bnúmero\b', _re.I)
_WS_RE  = _re.compile(r'\s+')


def _normalizar(text: str) -> str:
    """Normaliza texto para comparación flexible (sin tildes, minúsculas, sin artículos)."""
    t = _unicodedata.normalize('NFD', text)
    t = ''.join(c for c in t if _unicodedata.category(c) != 'Mn')
    t = t.lower()
    t = _NRO_RE.sub('numero', t)
    t = _ART_RE.sub(' ', t)
    t = t.replace('_', ' ')
    t = _WS_RE.sub(' ', t).strip()
    return t


def _stem(s: str) -> str:
    """Quita sufijos de plural comunes."""
    for suf in ('entes', 'iones', 'ales', 'ores', 'eses', 'ces', 'tes',
                'es', 'as', 'os', 's'):
        if s.endswith(suf) and len(s) > len(suf) + 2:
            return s[:-len(suf)]
    return s


# Sinónimos habituales del usuario → nombre real de la columna. Se aplican
# tanto al parsear en Python como al validar operaciones venidas de Gemini.
_SINONIMOS_COL = {
    "serie": "numero comprobante",
    "numero": "numero comprobante",
    "número": "numero comprobante",
    "serie y numero": "numero comprobante",
    "serie y número": "numero comprobante",
    "serie numero": "numero comprobante",
    "serie número": "numero comprobante",
    "numero de comprobante": "numero comprobante",
    "número de comprobante": "numero comprobante",
    "comprobante": "numero comprobante",
    "ruc": "ruc cliente",
    "forma de pago": "forma pago",
    "pago": "forma pago",
    "vendedor": "vendedor",
}


def _resolver_columna(col: str, columnas: list, encabezados: dict) -> "str | None":
    """Mapea un sinónimo del usuario a una columna real disponible."""
    if col in columnas:
        return col
    _col_n = _normalizar(col)
    for _syn, _real in _SINONIMOS_COL.items():
        if _normalizar(_syn) == _col_n:
            for _c in columnas:
                if _normalizar(_c) == _normalizar(_real):
                    return _c
                if _normalizar(encabezados.get(_c) or "") == _normalizar(_real):
                    return _c
    return None


def _match_cols_group(token: str, columnas: list, encabezados: dict,
                      include_partial: bool = False) -> list:
    """
    Devuelve TODAS las columnas internas que coinciden con el token.
    Prioridad: exacta > singular/plural > substring (mín. 3 chars).
    Si include_partial=True devuelve exactas + parciales; útil para quitar
    grupos relacionados (ej. "facturas" elimina también "total_facturas").
    """
    tok_n = _normalizar(token)
    if len(tok_n) < 2:
        return []
    _resuelto = _resolver_columna(token, columnas, encabezados)
    if _resuelto:
        return [_resuelto]
    tok_s = _stem(tok_n)

    exact, partial = [], []
    for col in columnas:
        n_int = _normalizar(col)
        enc   = encabezados.get(col) or ''
        n_vis = _normalizar(enc) if enc else ''
        n_int_s = _stem(n_int)
        n_vis_s = _stem(n_vis) if n_vis else ''

        if tok_n in (n_int, n_vis) or tok_s in (n_int_s, n_vis_s):
            exact.append(col)
        elif len(tok_s) >= 3 and (tok_s in n_int or tok_s in n_vis):
            partial.append(col)

    if include_partial:
        return exact + [p for p in partial if p not in exact]
    return exact if exact else partial


def _match_col(token: str, columnas: list, encabezados: dict):
    """Devuelve la primera columna interna que coincide, o None."""
    m = _match_cols_group(token, columnas, encabezados)
    return m[0] if m else None


def parsear_operaciones_python(
    pregunta: str,
    columnas: list,
    encabezados: dict,
) -> tuple:
    """
    Intenta parsear operaciones de diseño con reglas Python (sin Gemini).
    Retorna (ops: list, necesita_gemini: bool, es_deshacer: bool).
    """
    ops: list = []
    p = pregunta

    # ── Deshacer ──────────────────────────────────────────────────────────────
    _p_strip = p.strip().rstrip('.,!?').strip()
    if _re.search(
        r'\b(deshaz|deshacer|deshace|undo|como\s+estaba(\s+antes)?|restaura[rn]?)\b', p, _re.I
    ) or _re.fullmatch(r'dev[uú][eé]lvela|dev[uú][eé]lveme|como\s+estaba', _p_strip, _re.I):
        return [], False, True

    # ── Título ────────────────────────────────────────────────────────────────
    m_titulo = _re.search(
        r'(?:ponle\s+(?:de\s+)?t[ií]tulo|cambia\s+el\s+t[ií]tulo\s+(?:a|por)|'
        r't[ií]tulo\s*[=:])\s+(.+)',
        p, _re.I,
    )
    if m_titulo:
        ops.append({"tipo": "cambiar_titulo", "texto": m_titulo.group(1).strip()})

    # ── Renombrar: "cambia [de nombre] X por/a Y" ────────────────────────────
    for m_ren in _re.finditer(
        r'(?:cambia\s+(?:de\s+nombre\s+(?:la\s+columna\s+)?|(?:el\s+nombre\s+de\s+)?)?|'
        r'renombra\s+(?:la\s+columna\s+)?)([^\s,;]+(?:\s+[^\s,;(]+)*?)\s+(?:por|a)\s+([^,;]+)',
        p, _re.I,
    ):
        src_tok = m_ren.group(1).strip()
        nuevo   = m_ren.group(2).strip()
        if not nuevo:
            continue
        col_src = _match_col(src_tok, columnas, encabezados)
        if col_src:
            ops.append({"tipo": "renombrar_columna", "columna": col_src, "nuevo_nombre": nuevo})

    # ── Deja solo X [y Z] → quitar las demás ─────────────────────────────────
    m_deja = _re.search(
        r'\bdeja\s+(?:solo\s+)?(?!.*(?:cambia|renombra|ordena|ponle))(.+?)(?:\s+y\s+(?:cambia|renombra|ordena|ponle)|\s*$)',
        p, _re.I,
    )
    if m_deja and not _re.search(r'\bquita[rn]?\b', p, _re.I):
        tokens_cons = _re.split(r'\s*[,y]\s*|\s+y\s+', m_deja.group(1))
        conservar = []
        for t in tokens_cons:
            t = t.strip()
            if t:
                conservar.extend(_match_cols_group(t, columnas, encabezados))
        if conservar:
            for col in columnas:
                if col not in conservar:
                    ops.append({"tipo": "quitar_columna", "columna": col})

    # ── Quitar columnas ───────────────────────────────────────────────────────
    if _re.search(
        r'\b(?:quita[rn]?|saca[rn]?|oculta[rn]?|esconde[rn]?|'
        r'borra[rn]?\s+(?:la\s+)?columna|elimina[rn]?\s+(?:la\s+)?columna)\b',
        p, _re.I,
    ):
        m_quita = _re.search(
            r'(?:quita[rn]?|saca[rn]?|oculta[rn]?|esconde[rn]?|'
            r'borra[rn]?\s+(?:la\s+)?columna|elimina[rn]?\s+(?:la\s+)?columna)\s+'
            r'(?:la\s+)?(?:columna\s+)?(.+?)(?:\s+deja\b|\s+y\s+deja\b|$)',
            p, _re.I,
        )
        if m_quita:
            tokens_q = _re.split(r'\s*\by\b\s*|\s*,\s*', m_quita.group(1))
            for tok_q in tokens_q:
                tok_q = tok_q.strip().rstrip('.')
                if not tok_q:
                    continue
                for col_q in _match_cols_group(tok_q, columnas, encabezados, include_partial=True):
                    if not any(
                        o["tipo"] == "quitar_columna" and o.get("columna") == col_q
                        for o in ops
                    ):
                        ops.append({"tipo": "quitar_columna", "columna": col_q})

    # ── Devolver/mostrar columna ──────────────────────────────────────────────
    m_dev = _re.search(
        r'\b(?:devuélveme|devuelveme|devuélvela|devuelvela|devuelve|'
        r'vuelve\s+a\s+mostrar|agrega\s+(?:de\s+nuevo\s+)?(?:la\s+)?(?:columna\s+)?|'
        r'muestra\s+(?:de\s+nuevo\s+)?(?:la\s+)?(?:columna\s+)?)\s*'
        r'(?:la\s+)?(?:columna\s+)?(.+)',
        p, _re.I,
    )
    if m_dev:
        tok_d = m_dev.group(1).strip().rstrip('.')
        col_d = _match_col(tok_d, columnas, encabezados)
        if col_d:
            ops.append({"tipo": "mostrar_columna", "columna": col_d})

    # ── Ordenar ───────────────────────────────────────────────────────────────
    m_ord = _re.search(
        r'\b(?:ordena[rn]?|organiza[rn]?)\b\s+(?:por\s+)?(.+?)(?:\s*$)',
        p, _re.I,
    )
    if m_ord:
        raw_ord = m_ord.group(1).strip()
        desc = bool(_re.search(r'\b(mayor|desc(endente)?|inverso)\b', raw_ord, _re.I))
        col_tok = _re.sub(
            r'\s*\b(de\s+)?(mayor|menor|asc|desc(endente)?|inverso)\b.*$', '',
            raw_ord, flags=_re.I,
        ).strip()
        col_o = _match_col(col_tok, columnas, encabezados)
        if col_o:
            ops.append({"tipo": "ordenar", "columna": col_o, "direccion": "desc" if desc else "asc"})

    # ── Decidir si necesita Gemini ────────────────────────────────────────────
    _verbos_re = _re.compile(
        r'\b(?:quita[rn]?|saca[rn]?|oculta[rn]?|esconde[rn]?|'
        r'borra[rn]?\s+(?:la\s+)?columna|elimina[rn]?\s+(?:la\s+)?columna|'
        r'cambia|renombra|ponle|ordena[rn]?|organiza[rn]?|'
        r'devuélveme|devuelveme|devuélvela|devuelvela|devuelve|agrega|'
        r'deja\s+solo|t[ií]tulo)\b',
        _re.I,
    )
    if not _verbos_re.search(p) or not ops:
        return [], True, False

    return ops, False, False
