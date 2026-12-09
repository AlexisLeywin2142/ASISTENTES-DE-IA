"""Deteccion de acciones sobre graficos existentes (Python-first).

Constantes y funciones que deciden si el usuario quiere cambiar el tipo de
grafico, agregar/quitar comparacion, mostrar tabla, filtrar por tipo de
documento o comparar con otro periodo, todo SIN nueva consulta a BD.
"""
from __future__ import annotations

import re as _re
import json as _json
import json as _json_global
import time
import logging
from datetime import datetime, date as _date

from ..audit_logger import (
    log_query, crear_conversacion, upsert_contexto, get_conversacion_activa,
)
from ..comun.calculos import calcular_totales_y_kpis
from ..comun.deteccion import _TIME_KEYS
from ..comun.utilidades import _revalidar_y_ejecutar
from .periodos import _qt, _es_anio
from .vagos import (
    _GRAFICO_NOMBRES, _GRAFICO_SUBOPCIONES, _GRAFICO_OPCION_DEFAULT,
    _GRAFICO_SIN_PERIODO, _detectar_tema_vago, _detectar_tipo_grafico,
    _periodo_en_respuesta_vago, _opcion_submenu_grafico, _es_pedir_opciones,
    _tema_grafico_desde_texto, _pregunta_concreta_vaga, _resp_vaga,
)

logger = logging.getLogger(__name__)

# ── Python-first: cambio de tipo de gráfico sin nueva consulta ───────────────
_CAMBIO_GRAFICO_RE = _re.compile(
    r'(en\s+|a\s+|de\s+|gr[áa]fico\s+de\s+|pasalo?\s+(?:a|en)\s+|ponlo?\s+(?:en|a)\s+'
    r'|grafic[aá]lo?\s+(?:en\s+)?|ahora\s+(?:en\s+)?|lo\s+puedes?\s+graficar\s+(?:en\s+)?)'
    r'(barras?(?:_h)?|l[íi]nea[ls]?|lineal?|apilad[ao]s?)',
    _re.IGNORECASE,
)
_TIPO_GRAFICO_MAP = {
    'barra': 'barras', 'barras': 'barras', 'barras_h': 'barras_h',
    'linea': 'lineas', 'lineas': 'lineas', 'línea': 'lineas', 'líneas': 'lineas',
    'lineal': 'lineas', 'linear': 'lineas',
    'apilada': 'apiladas', 'apiladas': 'apiladas', 'apilado': 'apiladas',
}
# "hazme un gráfico" INICIA un tema nuevo; "hazme el gráfico" actúa sobre el
# resultado ya mostrado. Por eso la forma con «un» NO entra en esta expresión.
_PIDE_GRAFICO_RE = _re.compile(
    r'^\s*(?:hazme?\s+el\s+gr[áa]fico|mu[eé]strame?\s+(?:el\s+)?gr[áa]fico'
    r'|grafic[aá](?:lo|me)|en\s+gr[áa]fico|con\s+(?:el\s+)?gr[áa]fico'
    r'|lo\s+quiero\s+(?:con|en)\s+gr[áa]fico'
    r'|quiero\s+(?:ver(?:lo)?\s+)?(?:con|en)\s+gr[áa]fico'
    r'|si\s+pero\s+en\s+gr[áa]fico'
    r'|(?:puedes?|podr[ií]as?)\s+(?:poner(?:le)?|agregar(?:le)?|a[ñn]adir(?:le)?)\s+(?:el\s+)?gr[áa]fico)\s*$',
    _re.IGNORECASE,
)
# Un pedido nuevo de gráfico lleva «un/otro gráfico» y NO lleva pronombre
# (lo/la/los/le/eso). Con pronombre o «agrégale/ponle» es una acción sobre lo
# que ya está en pantalla.
_PRONOMBRE_RESULTADO_RE = _re.compile(
    r'\b(?:lo|la|los|las|le|eso|este|esta|estos|estas|ese|esa|su|sus)\b',
    _re.IGNORECASE,
)
_VERBO_CREAR_GRAFICO_RE = _re.compile(
    r'\b(?:hazme|haz|hacer|crea|crear|genera|generar|arma|armar|quiero|necesito|dame)\b',
    _re.IGNORECASE,
)


def _es_pedido_nuevo_grafico(texto: str) -> bool:
    """Detecta «quiero hacer un gráfico» / «otro gráfico», sin pronombre."""
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s]+|[¿?¡!.\s]+$", "", t)
    if not t or not _re.search(r"\bgrafic\w*\b", t):
        return False
    if _PRONOMBRE_RESULTADO_RE.search(t):
        return False
    if _re.search(r"\b(?:agrega(?:le|me)?|agregarle|ponle|ponerle|a[ñn]adele)\b", t):
        return False
    if _re.match(r"^(?:un|otro)\s+gr[áa]fic\w*\b", t):
        return True
    return bool(
        _VERBO_CREAR_GRAFICO_RE.search(t)
        and _re.search(r"\b(?:un|otro)\s+gr[áa]fic\w*\b", t)
    )


# Cambios de gráfico que no llevan tipo explícito, sobre un reporte activo.
_SIN_GRAFICO_RE = _re.compile(
    r'^\s*(?:sin|quita|quitar|elimina|saca|sin\s+el|quita\s+el)\s+(?:el\s+)?gr[áa]fico(?:s)?\s*$',
    _re.IGNORECASE,
)
_CON_COMPARACION_RE = _re.compile(
    r'^\s*(?:con|agrega|agregar|a[ñn]ade|pon|poner|muestra|mostrar|quiero)\s+'
    r'(?:el\s+|la\s+|un\s+)?comparaci[oó]n\s*$',
    _re.IGNORECASE,
)
_QUITAR_COMPARACION_RE = _re.compile(
    r'^\s*(?:sin|quita|quitar|elimina|saca)\s+(?:la\s+)?comparaci[oó]n\s*$',
    _re.IGNORECASE,
)
# Python-first: "muéstrame esos" / "en tabla" / "el listado" → re-ejecutar última consulta
_MOSTRAR_ESOS_RE = _re.compile(
    r'^\s*(?:'
    # "me muestras", "muéstramelo", "muéstrame" sueltos sobre el resultado activo
    # => tabla en el chat. No acepta "reporte/informe/descargar" porque la
    # expresión está anclada al final de la frase.
    r'me\s+muestras?(?:\s+(?:lo|la|los|las|eso|esos|esas|el\s+listado|la\s+tabla|los\s+datos?))?'
    r'|mu[eé]strame(?:lo|la|los|las)?'
    r'|mu[eé]strame?\s+(?:esos?|eso|la\s+tabla|los\s+datos?|las?\s+facturas?|las?\s+boletas?|los?\s+comprobantes?)'
    r'|esos?\s*'
    r'|en\s+tabla|la\s+tabla|el\s+listado|el\s+detalle'
    r'|dame\s+la\s+lista|p[áa]samelo?\s+en\s+(?:un\s+)?registro'
    r'|mu[eé]strame?\s+(?:la\s+)?lista|mu[eé]strame?\s+el\s+detalle'
    r'|(?:le\s+)?(?:puedes?\s+)?agr[eé]g(?:ale|ale|ar(?:le)?)\s+(?:con\s+)?(?:la\s+)?tabla'
    r'|agr[eé]gale?\s+tabla'
    r'|(?:pon(?:le|er)?|a[ñn]ad(?:e|ir(?:le)?))\s+(?:la\s+)?tabla'
    r'|con\s+(?:la\s+)?tabla'
    r'|(?:y\s+)?(?:en\s+)?tabla\??'
    r'|(?:mu[eé]strame?\s+)?tambi[eé]n\s+(?:la\s+)?tabla'
    r'|quiero\s+ver\s+(?:la\s+)?tabla'
    # Tolerancia a faltas de ortografía del usuario
    r'|(?:me\s+(?:lo\s+)?)?(?:p[áa]sa(?:me|r|lo|rlo|s)?(?:lo)?)\s+(?:sen|en|un)\s+tablas?'
    r'|(?:ponlo|ponerlo|pon|mu[eé]strame)\s+(?:sen|en)\s+tablas?'
    r'|(?:en|sen)\s+tablas?'
    r'|tablas?\s+por\s+favor'
    r'|por\s+d[ií]as'
    r')\s*$',
    _re.IGNORECASE,
)
# Python-first: "solo facturas" / "solo boletas" → reemplazar filtro documen sin romper GROUP BY
_RE_SOLO_TIPO_DOC = _re.compile(
    r'^\s*(?:solo\s+(?:las?\s+)?|s[oó]lo\s+(?:las?\s+)?)(facturas?|boletas?)\s*$',
    _re.IGNORECASE,
)
# Palabras temporales que indican pregunta nueva (no cambio de gráfico puro)
_TEMPORAL_KEYS = (
    "mes", "semana", "ayer", "hoy", "año", "anio", "enero", "febrero", "marzo", "abril",
    "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    "ene", "feb", "mar", "abr", "jun", "jul", "ago", "sep", "oct", "nov", "dic",
    "pasado", "anterior", "actual", "último", "ultimo", "esta", "este",
)
# Python-first: "compáralo con X" / "comparado con X" / "vs X" → usa contexto activo
_RE_COMPARAR_CON = _re.compile(
    r'^\s*(?:'
    r'comp[áa]ral[ao]s?\s+con|comparad[ao]s?\s+con'
    # tolerancia a faltas: coparnacion / conparacion
    r'|coparnaci[oó]n\s+con|conparaci[oó]n\s+con'
    r'|(?:ahora\s+)?(?:lo\s+)?puedes?\s+hacer\s+una\s+(?:coparnaci[oó]n|comparaci[oó]n)\s+con'
    r'|(?:haz|hacer|hazme|hacerme)\s+una\s+(?:coparnaci[oó]n|comparaci[oó]n)\s+con'
    # "y ahora los puedes comparar con el mes anterior" / "ahora compáralo con..."
    r'|(?:y\s+)?ahora\s+(?:los|lo|las|la)?\s*puedes?\s+comparar\s+con'
    r'|(?:los|lo|las|la)\s+puedes?\s+comparar\s+con'
    r'|puedes?\s+comparar(?:los|lo|las|la)?\s+con'
    r'|(?:y\s+)?ahora\s+compar[áa]l[ao]s?\s+con'
    r'|(?:ahora\s+)?compar[áa]l[ao]s?\s+con'
    # "con el mes anterior" / "con el mes pasado" como frase suelta
    r'|con\s+(?=el\s+(?:mes|semana|a[ñn]o)\s+(?:anterior|pasad[ao]))'
    r'|vs\.?\s+|versus\s+|contra\s+'
    r')'
    r'(?:el\s+|la\s+|los\s+|las\s+|la\s+el\s+|el\s+la\s+)?(.+)$',
    _re.IGNORECASE,
)


def _tipo_cambio_grafico(texto):
    """Detecta 'en barras', 'lo puede hacer en barras', 'cámbialo a línea'."""
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if not _re.search(r"\b(?:barras?|lineas?|lineal)\b", t):
        return None
    if "compar" in t or "anterior" in t or "pasado" in t:
        return None
    tipo = "lineas" if any(k in t for k in ("linea", "lineas", "lineal")) else "barras"
    # «y en barras», «ahora en línea» también cambian el gráfico actual.
    if _re.match(r"^(?:(?:y|ahora)\s+)?(?:en|con|sen)\s+"
                 r"(?:barras?|lineas?|lineal)\b", t):
        return tipo
    if _re.search(
            r"\b(?:cambia|cambialo|cambiar|hacer|hacelo|hazlo|pon|ponlo"
            r"|puede|puedes|quiero|ver|deja|dejalo|convertir"
            r"|agrega|agregale|agregar|agrégale)\b"
            r".{0,35}?\b(?:en|a|de)\s+(?:barras?|lineas?|lineal)\b", t):
        return tipo
    return None


def _pide_agregar_grafico(texto):
    """«agrégale un gráfico», «lo quiero en gráfico», sobre el resultado actual.

    Nunca confunde un pedido nuevo («hacer un gráfico») con esta acción.
    """
    t = _qt(texto or "").lower().strip().rstrip(".!?¡¿ ")
    if not t or not _re.search(r"\bgrafic\w*\b", t):
        return False
    if any(k in t for k in ("compar", "anterior", "pasado")):
        return False
    if _es_pedido_nuevo_grafico(texto):
        return False
    if _re.match(r"^(?:en|con)\s+(?:el\s+)?gr[áa]fic\w*\b", t):
        return True
    _agregar = _re.search(
        r"\b(?:agrega|agregale|agregar|agregarle|anade|anadele|pon|ponle"
        r"|ponerle|muestra|muestreme|muestralo|verlo|dame|ver)\b", t)
    _pronombre = (_PRONOMBRE_RESULTADO_RE.search(t)
                  or _re.search(r"\b(?:agregale|agregarle|ponle|ponerle|anadele|muestralo|verlo)\b", t))
    if _agregar and _pronombre:
        return True
    return bool(
        _pronombre
        and _re.search(r"\b(?:quiero|haz|hacer|genera|generar|necesito)\b", t)
        and _re.search(r"\b(?:en|con)\s+gr[áa]fic\w*\b", t)
    )


# ── Utilidades para preparar series de gráfico ───────────────────────────────
_GRAFICO_FECHA_RE = _re.compile(
    r"^\s*(?:\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2})\s*$")
_GRAFICO_ETIQUETA_CLAVES = (
    "fecha", "dia", "semana", "mes", "periodo", "cliente", "apellidos",
    "razon", "nombre", "producto", "articulo", "proveedor", "vendedor",
    "descripcion", "linea", "sucursal", "categoria",
)
_GRAFICO_MONEY_CLAVES = (
    "total_vendido", "total_comprado", "total_cobrado", "monto_total",
    "total", "monto", "importe", "venta", "compra", "saldo",
)
_GRAFICO_CANT_CLAVES = (
    "stock", "cantidad", "unidades", "facturas", "boletas",
    "comprobantes", "pedidos", "ordenes",
)


def _numero_para_grafico(valor) -> float | None:
    """Convierte un valor a número; None si no es numérico."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return round(float(valor), 2)
    s = str(valor).strip()
    if not s:
        return None
    s = s.replace("S/", "").replace("s/", "").replace(" ", "")
    if s.count(",") and s.count("."):
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif s.count(","):
        s = s.replace(",", ".")
    try:
        return round(float(s), 2)
    except (TypeError, ValueError):
        return None


def _preparar_serie_grafico(columnas, filas, tipo_pedido="", categoria=""):
    """Devuelve (columnas, filas, tipo, etiqueta, valor, aviso) dibujables.

    Las listas de nombres van en barras horizontales; las series de fechas, en
    línea. Si no hay etiqueta o valor numérico devuelve None: el asistente no
    debe afirmar que agregó un gráfico que el frontend no puede dibujar.
    """
    cols = [str(c) for c in (columnas or [])]
    rows = [list(f) for f in (filas or [])
            if isinstance(f, (list, tuple)) and len(f) == len(cols)]
    if not cols or len(rows) < 2:
        return None
    low = [_qt(c).lower() for c in cols]

    def _indice(claves):
        for key in claves:
            for i, c in enumerate(low):
                if key in c:
                    return i
        return -1

    fecha_idx = _indice(("fecha", "dia", "semana", "mes", "periodo"))
    if fecha_idx >= 0 and not any(_GRAFICO_FECHA_RE.match(str(f[fecha_idx]))
                                  for f in rows):
        fecha_idx = -1
    if fecha_idx < 0:
        for i, c in enumerate(cols):
            if any(_GRAFICO_FECHA_RE.match(str(f[i])) for f in rows[:5]):
                fecha_idx = i
                break

    if fecha_idx >= 0:
        etiqueta_idx = fecha_idx
        es_tiempo = True
    else:
        etiqueta_idx = -1
        # Preferir la columna de nombre con valores no vacíos (Cliente suele
        # estar vacío y el nombre está en Apellidos).
        for key in _GRAFICO_ETIQUETA_CLAVES:
            for i, c in enumerate(low):
                if key in c and any(str(f[i]).strip() for f in rows):
                    etiqueta_idx = i
                    break
            if etiqueta_idx >= 0:
                break
        if etiqueta_idx < 0:
            for i in range(len(cols)):
                if any(str(f[i]).strip() for f in rows):
                    etiqueta_idx = i
                    break
        if etiqueta_idx < 0:
            return None
        es_tiempo = False

    valor_idx = -1
    for claves in (_GRAFICO_MONEY_CLAVES, _GRAFICO_CANT_CLAVES):
        for key in claves:
            for i, c in enumerate(low):
                if i == etiqueta_idx:
                    continue
                if key in c and any(_numero_para_grafico(f[i]) is not None
                                    for f in rows):
                    valor_idx = i
                    break
            if valor_idx >= 0:
                break
        if valor_idx >= 0:
            break
    if valor_idx < 0:
        return None

    apell_idx = next((i for i, c in enumerate(low)
                      if "apellido" in c and i != etiqueta_idx), -1)
    agrupado = {}
    for f in rows:
        etiqueta = str(f[etiqueta_idx]).strip()
        if apell_idx >= 0 and not es_tiempo:
            _ape = str(f[apell_idx]).strip()
            if _ape:
                etiqueta = f"{etiqueta} {_ape}".strip() if etiqueta else _ape
        if not etiqueta or etiqueta.lower().startswith("total"):
            continue
        numero = _numero_para_grafico(f[valor_idx])
        if numero is None:
            continue
        agrupado[etiqueta] = agrupado.get(etiqueta, 0.0) + numero

    if len(agrupado) < 2:
        return None
    items = list(agrupado.items())
    if es_tiempo:
        def _clave(item):
            s = item[0]
            m = _re.match(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$", s)
            if m:
                return (int(m.group(3)), int(m.group(2)), int(m.group(1)))
            m = _re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
            if m:
                return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return (9999, 99, 99)
        items.sort(key=_clave)
        # En series de tiempo la línea es el default, pero el usuario puede
        # pedir barras explícitamente («lo puede hacer en barras»).
        tipo = ("barras" if str(tipo_pedido).lower().startswith("bar")
                else "lineas")
        aviso = ""
    else:
        items.sort(key=lambda it: it[1], reverse=True)
        items = items[:10]
        tipo = "barras_h"
        aviso = ("Como son nombres, lo muestro en barras horizontales "
                 "para compararlos mejor. ")

    if es_tiempo:
        etiqueta = next((k for k in ("dia", "semana", "mes", "periodo")
                         if k in low[etiqueta_idx]), "fecha")
    else:
        etiqueta = ("cliente" if "cliente" in str(categoria).lower()
                    or "cliente" in low[etiqueta_idx]
                    else low[etiqueta_idx].replace(" ", "_"))
    valor = "total" if "total" in low[valor_idx] else low[valor_idx].replace(" ", "_")
    return ([etiqueta, valor],
            [[k, v] for k, v in items], tipo, etiqueta, valor, aviso)


# ── Python-first: cambio de gráfico (F9 + F10) ───────────────────────────────
def _responder_cambio_grafico(context, pregunta, start_time, conv, contexto_activo,
                               max_rows, m_grafico_a, m_grafico_b, tiene_temporal):
    """F9+F10: cambio de tipo de gráfico (reporte activo, comparación libre, SQL anterior)."""
    from .. import services as _svc
    from ..comun.diseno import construir_vista_previa as _cvp
    from ..audit_logger import actualizar_conversacion as _act_conv
    from ..tipos.financiero import ReporteFinanciero as _RFin

    # ── F9 parte 1: reporte activo con diseño JSON ────────────────────────────
    _diseno_rc = None
    if conv and isinstance(conv.get("diseno_json"), dict):
        _diseno_rc = conv["diseno_json"]
    elif conv and conv.get("diseno_json"):
        try:
            _diseno_rc = _json.loads(conv["diseno_json"])
        except (TypeError, ValueError):
            _diseno_rc = None
    _es_reporte_activo = bool(
        conv
        and conv.get("estado") in ("vista_previa", "generado", "respondido")
        and isinstance(_diseno_rc, dict)
        and (_diseno_rc.get("tipo_grafico") or _diseno_rc.get("periodo"))
        and conv.get("sql_generado")
    )
    _cmd_grafico_rc = bool(
        m_grafico_a or m_grafico_b
        or _SIN_GRAFICO_RE.match(pregunta)
        or _CON_COMPARACION_RE.match(pregunta)
        or _QUITAR_COMPARACION_RE.match(pregunta)
    )
    _es_comparacion_activa = bool(
        ((contexto_activo or {}).get("tema_activo") or {}).get("es_comparacion")
    )
    if (_es_reporte_activo and _cmd_grafico_rc and not tiene_temporal
            and not _es_comparacion_activa):
        _tipo_actual_rc = str(_diseno_rc.get("tipo_grafico") or "ninguno").lower()
        if m_grafico_a:
            _nuevo_tipo_rc = _TIPO_GRAFICO_MAP.get(
                m_grafico_a.group(2).lower().strip(), "barras"
            )
        elif _SIN_GRAFICO_RE.match(pregunta):
            _nuevo_tipo_rc = "ninguno"
        elif _CON_COMPARACION_RE.match(pregunta):
            _nuevo_tipo_rc = "comparacion"
        elif _QUITAR_COMPARACION_RE.match(pregunta):
            _nuevo_tipo_rc = ("barras" if _tipo_actual_rc == "comparacion"
                              else (_tipo_actual_rc or "barras"))
        else:
            _nuevo_tipo_rc = "lineas" if _tipo_actual_rc in ("", "ninguno") else _tipo_actual_rc
        try:
            _cols_rc, _filas_rc = _svc._revalidar_y_ejecutar(
                conv["sql_generado"], context, max_rows
            )
            _per_rc = _diseno_rc.get("periodo") or {}
            _fi_rc, _ff_rc = _per_rc.get("inicio"), _per_rc.get("fin")
            try:
                _dias_rc = (
                    _date.fromisoformat(str(_ff_rc)) - _date.fromisoformat(str(_fi_rc))
                ).days + 1
            except Exception:
                _dias_rc = 0
            _per_tipo_rc = "mes" if _dias_rc >= 28 else "semana"
            _diseno_nuevo_rc = dict(_diseno_rc)
            _diseno_nuevo_rc["tipo_grafico"] = _nuevo_tipo_rc
            _secs_rc = dict(_diseno_nuevo_rc.get("secciones") or {})
            _secs_rc["grafico"] = _nuevo_tipo_rc != "ninguno"
            _diseno_nuevo_rc["secciones"] = _secs_rc
            _totales_rc = calcular_totales_y_kpis(_cols_rc, _filas_rc)
            _cls_rc = _svc._TIPOS_REPORTE.get(conv.get("categoria") or "", _RFin)
            _hall_rc = _cls_rc().hallazgos(_cols_rc, _filas_rc) if _filas_rc else ""
            _vista_rc = _cvp(
                _diseno_nuevo_rc, _cols_rc, _filas_rc, _totales_rc, _hall_rc
            )
            _vista_rc["tipo_grafico"] = _nuevo_tipo_rc
            _vista_rc["periodo_inicio"] = str(_fi_rc) if _fi_rc else None
            _vista_rc["periodo_fin"] = str(_ff_rc) if _ff_rc else None
            _vista_rc["periodo_tipo"] = _per_tipo_rc
            if _nuevo_tipo_rc != "ninguno":
                _tipo_reporte_rc = str(
                    _diseno_nuevo_rc.get("tipo_reporte") or ""
                ).lower()
                if not _tipo_reporte_rc:
                    _titulo_rc_l = str(_diseno_nuevo_rc.get("titulo") or "").lower()
                    _cat_rc_l = str(conv.get("categoria") or "").lower()
                    _tipo_reporte_rc = (
                        "ventas" if "venta" in _titulo_rc_l or "venta" in _cat_rc_l
                        else _cat_rc_l
                    )
                from .comparaciones import _construir_serie_grafico as _csg_rc
                _serie_rc = _csg_rc(
                    _cols_rc, _filas_rc, context, _tipo_reporte_rc,
                    _fi_rc, _ff_rc, _per_tipo_rc,
                )
                if _serie_rc:
                    if _QUITAR_COMPARACION_RE.match(pregunta):
                        _serie_rc.pop("comparacion", None)
                    _vista_rc["serie_grafico"] = _serie_rc
            _act_conv(conv["id"], estado="vista_previa", diseno=_diseno_nuevo_rc)
            if _nuevo_tipo_rc == "ninguno":
                _resp_rc = ("Listo, quité el gráfico del reporte."
                            " ¿Lo vuelvo a poner en barras o en líneas?")
            elif _nuevo_tipo_rc == "comparacion":
                _resp_rc = ("Listo, el gráfico del reporte ahora compara este periodo"
                            " con el anterior. ¿Lo quieres en barras o en líneas?")
            else:
                _tipo_txt_rc = {
                    "barras": "barras", "barras_h": "barras horizontales",
                    "lineas": "líneas", "apiladas": "barras apiladas",
                }.get(_nuevo_tipo_rc, _nuevo_tipo_rc)
                _resp_rc = (f"Listo, el gráfico del reporte ahora está en {_tipo_txt_rc}."
                            " ¿Lo quieres también comparado con el periodo anterior?")
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_rc[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=(contexto_activo or {}).get("tema_activo"),
                pregunta_pendiente=None,
            )
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": _resp_rc,
                "vista_previa": _vista_rc,
                "puede_generar_reporte": False,
                "sugerencia": None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": len(_filas_rc),
                "totales": {},
                "tiene_grafico": _nuevo_tipo_rc != "ninguno",
                "log_id": conv["log_id"],
                "columnas_opcionales": [],
            }
        except Exception as _e_rc:
            logger.warning("Cambio de gráfico del reporte falló, siguiendo flujo normal: %s", _e_rc)

    # ── F10: cambio de gráfico en comparación libre activa ───────────────────
    _pide_grafico_cmp = bool(
        m_grafico_a or m_grafico_b
        or _re.search(r"\b(?:en|con|ver(?:lo)?|mu[eé]str(?:ame|alo)?|pon(?:lo)?|haz(?:lo|me)?|quiero)\b.{0,30}\bgr[aá]fic", pregunta, _re.IGNORECASE)
        or _re.search(r"\bgr[aá]fic[oa]\b", pregunta, _re.IGNORECASE)
    )
    if _pide_grafico_cmp and not tiene_temporal:
        _ta_cg = (contexto_activo or {}).get("tema_activo") or {}
        if _ta_cg.get("es_comparacion"):
            if m_grafico_a:
                _tipo_raw_cg = m_grafico_a.group(2).lower().strip()
                _new_tipo_cg = _TIPO_GRAFICO_MAP.get(_tipo_raw_cg, "barras")
            else:
                _new_tipo_cg = "lineas"
            _lbl_a_cg = _ta_cg.get("label_a") or "Período A"
            _lbl_b_cg = _ta_cg.get("label_b") or "Período B"
            _tipo_txt_cg = {
                "barras": "barras", "barras_h": "barras horizontales",
                "lineas": "líneas", "apiladas": "barras apiladas",
            }.get(_new_tipo_cg, _new_tipo_cg)
            _solo_dias_cg = bool(_ta_cg.get("solo_dias"))
            _mes_en_curso_cg = bool(_ta_cg.get("mes_en_curso"))
            if _mes_en_curso_cg and not _solo_dias_cg:
                _corte_cg = None
                try:
                    _corte_cg = int(str(_ta_cg.get("fin_b_comparado") or _ta_cg.get("fecha_fin") or "")[8:10]) or None
                except Exception:
                    _corte_cg = None
                _preg_cg = (f"¿Quieres ver solo los días comparados (1 al {_corte_cg}) o lo prefieres en barras, en tabla o como reporte?"
                            if _corte_cg else "¿Lo prefieres en barras, en tabla o como reporte?")
            else:
                _preg_cg = "¿Lo prefieres en barras, en tabla o como reporte?"
            _resp_cg = f"Aquí tienes la comparación en {_tipo_txt_cg}. {_preg_cg}"
            log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                estado="OK",
                categoria="comparacion_libre",
                sql_generado="",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )
            _ta_keep = dict(_ta_cg)
            _ta_keep["grafico_tipo"] = _new_tipo_cg
            _ta_keep["grafico_activo"] = True
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _resp_cg[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=_ta_keep,
                pregunta_pendiente=None,
            )
            return {
                "success": True,
                "tipo_respuesta": "comparacion_libre",
                "respuesta": _resp_cg,
                "texto": f"Aquí tienes la comparación en {_tipo_txt_cg}.",
                "pregunta": _preg_cg,
                "grafico_tipo":   _new_tipo_cg,
                "inicio_a":      _ta_cg.get("fecha_inicio"),
                "fin_a":         _ta_cg.get("fecha_fin"),
                "label_a":       _lbl_a_cg,
                "label_largo_a": _ta_cg.get("label_largo_a") or _lbl_a_cg,
                "inicio_b":      _ta_cg.get("inicio_b"),
                "fin_b":         _ta_cg.get("fin_b"),
                "fin_b_comparado": _ta_cg.get("fin_b_comparado"),
                "label_b":       _lbl_b_cg,
                "label_largo_b": _ta_cg.get("label_largo_b") or _lbl_b_cg,
                "granularidad":  _ta_cg.get("granularidad") or "mes",
                "solo_dias": _solo_dias_cg,
                "mes_en_curso": _mes_en_curso_cg,
                "puede_generar_reporte": False,
                "sugerencia":    None,
                "plantilla_disponible": None,
                "columnas": [], "filas": [], "total_filas": 0,
                "totales": {}, "tiene_grafico": True,
                "log_id": None,
            }

    # ── F9 parte 2: cambio de gráfico sobre SQL anterior ─────────────────────
    if (m_grafico_a or m_grafico_b) and not tiene_temporal and conv and conv.get("sql_generado"):
        if m_grafico_a:
            _tipo_raw = m_grafico_a.group(2).lower().strip()
            _new_grafico = _TIPO_GRAFICO_MAP.get(_tipo_raw, "barras")
        else:
            _ta_cols = ((contexto_activo or {}).get("tema_activo") or {}).get("columnas") or []
            _ta_cols_l = [c.lower() for c in _ta_cols]
            if any(k in c for c in _ta_cols_l for k in _TIME_KEYS):
                _new_grafico = "lineas"
            elif 2 <= len(_ta_cols) <= 5:
                _new_grafico = "barras"
            else:
                _new_grafico = "barras_h"
        try:
            _pf_cols, _pf_rows = _svc._revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
            _pf_rc = len(_pf_rows)
            _pf_elapsed = round((time.time() - start_time) * 1000, 2)
            _pf_log_id = log_query(
                user_id=context["user_id"],
                username=context["username"],
                sucursal_id=context["sucursal_id"],
                pregunta=pregunta,
                sql_generado=conv["sql_generado"],
                estado="OK",
                filas_devueltas=_pf_rc,
                tiempo_ejecucion_ms=_pf_elapsed,
                categoria=conv.get("categoria") or "",
                explicacion=conv.get("explicacion") or "",
                resumen=conv.get("resumen") or "",
            )
            if _pf_rc > 0 and _pf_log_id and _pf_log_id > 0:
                crear_conversacion(context["user_id"], _pf_log_id)
            _pf_totales = calcular_totales_y_kpis(_pf_cols, _pf_rows)
            _pf_tipo_txt = {"barras": "barras", "barras_h": "barras horizontales",
                            "lineas": "líneas", "apiladas": "barras apiladas"}.get(_new_grafico, _new_grafico)
            _pf_respuesta = f"Aquí tienes los datos en gráfico de {_pf_tipo_txt}."
            if _new_grafico in ("barras", "barras_h", "apiladas"):
                _pf_respuesta += " ¿Lo quieres en línea, en tabla o comparado con el mes anterior?"
            else:
                _pf_respuesta += " ¿Lo quieres en barras, en tabla o comparado con el periodo anterior?"
            upsert_contexto(
                context["user_id"],
                nuevo_turno={"pregunta": pregunta[:300], "resumen": _pf_respuesta[:300],
                             "ts": datetime.now().isoformat()},
                tema_activo=None,
                pregunta_pendiente=None,
            )
            return {
                "success": True,
                "tipo_respuesta": "consulta",
                "pregunta": pregunta,
                "explicacion": conv.get("explicacion") or "",
                "respuesta": _pf_respuesta,
                "mostrar": "grafico" if _new_grafico not in ("", "ninguno") else "texto",
                "mostrar_tabla": False,
                "ofrecer_reporte": False,
                "sugerencia": None,
                "puede_generar_reporte": _pf_rc > 0,
                "plantilla_disponible": None,
                "sql": conv["sql_generado"] if context["is_admin"] else None,
                "columnas": _pf_cols,
                "filas": _pf_rows,
                "total_filas": _pf_rc,
                "tiene_grafico": _new_grafico not in ("", "ninguno"),
                "grafico_tipo": _new_grafico,
                "log_id": _pf_log_id,
                "tiempo_ms": _pf_elapsed,
                "sucursal": context["sucursal_nombre"],
                "max_rows_alcanzado": _pf_rc >= max_rows,
                "totales": _pf_totales,
                "columnas_opcionales": [],
                "preguntas_relacionadas": [],
            }
        except Exception as _e_pf:
            logger.warning("Python-first cambio_grafico falló, siguiendo flujo normal: %s", _e_pf)

    return None


def _es_solo_intencion_grafico(texto: str) -> bool:
    """Detecta 'quiero/generame un gráfico' sin tema ni periodo todavía.

    Tolera faltas: 'quierp', 'generamente', 'grafico' sin tilde, etc.
    """
    t = _qt(texto or "").lower().strip()
    t = _re.sub(r"^[¿?¡!\s]+|[¿?¡!.\s]+$", "", t)
    if not t:
        return False
    if not any(k in t for k in ("grafic", "barras", "lineas", "lineal")):
        return False
    # Si ya llegó un tema o un periodo, ya no es una intención suelta.
    if _detectar_tema_vago(texto) or _detectar_periodo_simple(texto):
        return False
    if any(k in t for k in ("reporte", "informe", "documento", "cuadro", "resena", "resumen")):
        return False
    if any(k in t for k in ("tabla", "listado", "detalle", "registro")):
        return False
    # Solo abre el menú un pedido NUEVO: «hazme un gráfico», «otro gráfico».
    # «agrégale un gráfico» / «lo quiero en gráfico» actúan sobre el resultado
    # actual y se resuelven antes, en _responder_pendiente_resultado().
    return _es_pedido_nuevo_grafico(texto) or t in ("grafic", "graficos", "grafico")


def _respuesta_opciones_grafico(mensaje: str | None = None):
    """Pregunta + estructura `opciones` con los temas del gráfico.

    Una sola instrucción: va en `intro` y no se repite en `pregunta_final`.
    """
    texto = mensaje or "¿De qué tema quieres el gráfico?"
    items = [label for _, label in _GRAFICO_TEMAS]
    tabla = _tabla_desde_opciones(items)
    opciones = _opciones_struct(items)
    return texto, tabla, opciones


def _respuesta_subopciones_grafico(tema: str):
    """Lista numerada de qué quiere ver del tema elegido."""
    items = [label for _, label in _GRAFICO_SUBOPCIONES.get(tema, ())]
    tabla = _tabla_desde_opciones(items)
    opciones = _opciones_struct(items)
    titulo = _GRAFICO_SUB_TITULOS.get(tema, f"¿Qué quieres ver de {tema}?")
    return titulo, tabla, opciones


def _respuesta_periodo_grafico(tema: str):
    """Lista numerada de periodo, con el texto del tema elegido."""
    items = [etiqueta for etiqueta, _ in _PERIODO_OPCIONES]
    tabla = _tabla_desde_opciones(items)
    opciones = _opciones_struct(items)
    titulo = _GRAFICO_PERIODO_TITULOS.get(tema, _PREGUNTA_PERIODO)
    return titulo, tabla, opciones


# ══════════════════════════════════════════════════════════════════════════
# Parte 2 · Área 2: gráficos (cambio de tipo, intención y flujo completo)
# Bloques movidos tal cual desde flujo_principal.py, sin cambios de lógica.
# ══════════════════════════════════════════════════════════════════════════


def responder_cambio_grafico(context: dict, pregunta: str, contexto_activo,
                             accion, max_rows: int, start_time: float,
                             _pend_intencion):
    """Cambio de tipo del gráfico ya mostrado, sin volver al menú."""
    from .clientes import _es_clientes_nuevos
    _tipo_cambio = _tipo_cambio_grafico(pregunta)
    _agregar_grafico_sin_tipo = bool(
        not _tipo_cambio and _pide_agregar_grafico(pregunta))
    if _agregar_grafico_sin_tipo:
        _tipo_cambio = "lineas"
    _ta_cmp_act = ((contexto_activo or {}).get("tema_activo") or {})
    if (_tipo_cambio and not accion and not _pend_intencion
            and not _es_anio(pregunta) and not _es_clientes_nuevos(pregunta)
            and not _ta_cmp_act.get("es_comparacion")):
        _conv_cg = get_conversacion_activa(context["user_id"])
        if _conv_cg and _conv_cg.get("sql_generado"):
            try:
                _cg_cols, _cg_rows = _revalidar_y_ejecutar(
                    _conv_cg["sql_generado"], context, max_rows, pregunta)
                if _cg_rows:
                    _cg_elapsed = round((time.time() - start_time) * 1000, 2)
                    _cg_tot = calcular_totales_y_kpis(_cg_cols, _cg_rows)
                    _cg_log = log_query(
                        user_id=context["user_id"], username=context["username"],
                        sucursal_id=context["sucursal_id"], pregunta=pregunta,
                        sql_generado=_conv_cg["sql_generado"], estado="OK",
                        filas_devueltas=len(_cg_rows),
                        tiempo_ejecucion_ms=_cg_elapsed,
                        categoria=_conv_cg.get("categoria") or "",
                        explicacion=_conv_cg.get("explicacion") or "",
                        resumen=_conv_cg.get("resumen") or "",
                    )
                    if _cg_log and _cg_log > 0:
                        crear_conversacion(context["user_id"], _cg_log)
                    _serie_cg = _preparar_serie_grafico(
                        _cg_cols, _cg_rows, _tipo_cambio,
                        _conv_cg.get("categoria") or "")
                    if _serie_cg is None:
                        # Sin serie dibujable no se dice «agregué el gráfico».
                        _cg_cols_out, _cg_rows_out = _cg_cols, _cg_rows
                        _cg_tipo_out, _cg_etq, _cg_val = "ninguno", None, None
                        _cg_aviso = ""
                        _cg_tiene = False
                        _cg_mostrar = "texto"
                        _cg_resp = (
                            "Esta lista no tiene montos ni cantidades para "
                            "graficar. Dime qué columna quieres comparar o "
                            "pide el total por cliente. ¿Lo dejamos en tabla?"
                        )
                    else:
                        (_cg_cols_out, _cg_rows_out, _cg_tipo_out,
                         _cg_etq, _cg_val, _cg_aviso) = _serie_cg
                        _cg_tiene = True
                        _cg_mostrar = "grafico"
                        _cg_txt_tipo = ("barras horizontales"
                                        if _cg_tipo_out == "barras_h" else "líneas")
                        if _agregar_grafico_sin_tipo:
                            _cg_resp = (
                                f"Listo, agregué el gráfico de {_cg_txt_tipo}. "
                                f"{_cg_aviso}¿Lo comparo con el periodo anterior "
                                "o lo dejo en tabla?"
                            )
                        else:
                            _cg_resp = (
                                f"Listo, el gráfico ahora está en {_cg_txt_tipo}. "
                                f"{_cg_aviso}¿Lo comparo con el periodo anterior "
                                "o lo dejo en tabla?"
                            )
                    _ta_cg = {k: v for k, v in (
                        (contexto_activo or {}).get("tema_activo") or {}).items()
                        if k != "reporte_conv"}
                    upsert_contexto(
                        context["user_id"],
                        nuevo_turno={"pregunta": pregunta[:300],
                                     "resumen": _cg_resp[:300],
                                     "ts": datetime.now().isoformat()},
                        tema_activo=_ta_cg, pregunta_pendiente=None,
                    )
                    return {
                        "success": True, "tipo_respuesta": "consulta",
                        "pregunta": pregunta,
                        "respuesta": _cg_resp,
                        "explicacion": _conv_cg.get("explicacion") or "",
                        "mostrar": _cg_mostrar, "mostrar_tabla": not _cg_tiene,
                        "ofrecer_reporte": False, "sugerencia": None,
                        "puede_generar_reporte": False,
                        "plantilla_disponible": None,
                        "columnas": _cg_cols_out, "filas": _cg_rows_out,
                        "total_filas": len(_cg_rows_out), "totales": _cg_tot,
                        "tiene_grafico": _cg_tiene, "grafico_tipo": _cg_tipo_out,
                        "grafico_etiqueta": _cg_etq, "grafico_valor": _cg_val,
                        "grafico_solicitado": _cg_tiene, "log_id": _cg_log,
                        "tiempo_ms": _cg_elapsed,
                        "sucursal": context.get("sucursal_nombre") or "",
                        "max_rows_alcanzado": len(_cg_rows) >= max_rows,
                        "columnas_opcionales": [],
                        "preguntas_relacionadas": [], "opciones": None,
                    }
            except Exception as _e_cg:
                logger.warning("Cambio de gráfico early falló: %s", _e_cg)

def atender_intencion_grafico(context: dict, pregunta: str, contexto_activo,
                              start_time: float, _pend_intencion,
                              _pend_vago, _ta_int: dict, state: dict):
    """Flujo completo del menú de intención de gráfico.

    Escribe en ``state`` la ``pregunta`` y el ``_pend_vago`` resueltos cuando
    el bloque continúa (sin devolver respuesta), igual que el original.
    """
    if not _pend_intencion:
        return None
    from ..comun.estado import _PENDIENTE_INTENCION_GRAFICO_HANDLER
    _fi = _pend_intencion.get("fase") or "tema"
    _tema_i = _pend_intencion.get("tema")
    _opcion_i = _pend_intencion.get("opcion")
    _tipo_i = str(_pend_intencion.get("tipo_grafico") or "").strip()

    def _grabar_i(fase, texto_resp, tema=None, opcion=None, tipo=None):
        _pend_i = {
            "handler": _PENDIENTE_INTENCION_GRAFICO_HANDLER,
            "fase": fase, "tema": tema, "opcion": opcion,
            "tipo_grafico": tipo or _tipo_i or "",
        }
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300],
                         "respuesta": (texto_resp or "")[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_int,
            pregunta_pendiente=_json_global.dumps(_pend_i, ensure_ascii=False),
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _pend_i

    def _tipo_default_i(tema):
        return "barras_h" if tema in _GRAFICO_NOMBRES else "lineas"

    def _iniciar_tema_i(tema, tipo, aviso=None):
        _tipo_final = tipo or _tipo_default_i(tema)
        _sub = _GRAFICO_SUBOPCIONES.get(tema) or ()
        if _sub:
            _txt, _tbl, _ops = _respuesta_subopciones_grafico(tema)
            if aviso:
                _txt = f"{aviso} {_txt}"
            _grabar_i("subopcion", _txt, tema=tema, tipo=_tipo_final)
            return _resp_vaga(_txt, _tbl, _ops)
        _opcion = _GRAFICO_OPCION_DEFAULT.get(tema) or "resumen"
        _txt, _tbl, _ops = _respuesta_periodo_grafico(tema)
        if aviso:
            _txt = f"{aviso} {_txt}"
        _grabar_i("periodo", _txt, tema=tema, opcion=_opcion, tipo=_tipo_final)
        return _resp_vaga(_txt, _tbl, _ops)

    def _resolver_i(tema, opcion, periodo, tipo):
        _tipo_final = tipo or _tipo_default_i(tema)
        _pregunta_concreta = _pregunta_concreta_vaga(tema, opcion, periodo or "")
        _pend_resolver = {
            "handler": "tema_vago", "tema": tema, "opcion": opcion,
            "grafico": True, "tipo_grafico": _tipo_final,
        }
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "respuesta": "",
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_int,
            pregunta_pendiente=_json_global.dumps(_pend_resolver, ensure_ascii=False),
        )
        return _pregunta_concreta, _pend_resolver

    # El usuario pidió ver el menú otra vez.
    if _es_pedir_opciones(pregunta):
        _txt, _tbl, _ops = _respuesta_opciones_grafico()
        _grabar_i("tema", _txt)
        return _resp_vaga(_txt, _tbl, _ops)

    # Todavía espera elegir el tema (1..7).
    if _fi == "tema":
        _tema_elegido = (_tema_grafico_desde_texto(pregunta)
                         or _detectar_tema_vago(pregunta))
        if not _tema_elegido:
            _txt, _tbl, _ops = _respuesta_opciones_grafico(
                "No entendí, elige un número del 1 al 7")
            _grabar_i("tema", _txt)
            return _resp_vaga(_txt, _tbl, _ops)
        _tipo_elegido = (_detectar_tipo_grafico(pregunta) or _tipo_i
                         or _tipo_default_i(_tema_elegido))
        return _iniciar_tema_i(_tema_elegido, _tipo_elegido)

    # Ya hay tema: puede elegir subopción, dar el periodo o cambiar de tema.
    _tipo_actual = (_detectar_tipo_grafico(pregunta) or _tipo_i
                    or _tipo_default_i(_tema_i))
    _periodo_i = _periodo_en_respuesta_vago(pregunta)
    _opcion_sub = _opcion_submenu_grafico(_tema_i, pregunta)
    _tema_nombrado = (_tema_grafico_desde_texto(pregunta)
                      or _detectar_tema_vago(pregunta))
    _num_periodo = _periodo_desde_opcion(pregunta)
    if (_tema_nombrado and _tema_nombrado != _tema_i
            and not _opcion_sub and not _num_periodo):
        _nombre = _tema_nombrado.replace("_", " ")
        return _iniciar_tema_i(
            _tema_nombrado, _tipo_actual,
            aviso=f"Listo, cambiamos a {_nombre}.")

    if _fi == "subopcion":
        if not _opcion_sub:
            # Nombrar el mismo tema toma su opción principal; no se repite
            # la pregunta anterior ni se vuelve a ventas.
            if _tema_nombrado == _tema_i:
                _opcion_sub = _GRAFICO_OPCION_DEFAULT.get(_tema_i)
            else:
                _txt, _tbl, _ops = _respuesta_subopciones_grafico(_tema_i)
                _aviso = ("No entendí, elige un número del 1 al "
                          + str(len(_GRAFICO_SUBOPCIONES[_tema_i])) + ".")
                _grabar_i("subopcion", _aviso, tema=_tema_i, tipo=_tipo_actual)
                return _resp_vaga(_aviso + " " + _txt, _tbl, _ops)
        if _opcion_sub in _GRAFICO_SIN_PERIODO:
            pregunta, _pend_vago = _resolver_i(
                _tema_i, _opcion_sub, "", _tipo_actual)
        else:
            _txt, _tbl, _ops = _respuesta_periodo_grafico(_tema_i)
            _grabar_i("periodo", _txt, tema=_tema_i,
                      opcion=_opcion_sub, tipo=_tipo_actual)
            return _resp_vaga(_txt, _tbl, _ops)
    else:
        if not _periodo_i and not _num_periodo:
            _txt, _tbl, _ops = _respuesta_periodo_grafico(_tema_i)
            if _detectar_tipo_grafico(pregunta):
                _aviso = ("Listo, el gráfico será en "
                          + ("barras horizontales" if _tipo_actual == "barras_h"
                             else "líneas") + ".")
            else:
                _aviso = "No entendí, elige una opción."
            _grabar_i("periodo", _aviso, tema=_tema_i,
                      opcion=_opcion_i, tipo=_tipo_actual)
            return _resp_vaga(_aviso + " " + _txt, _tbl, _ops)
        pregunta, _pend_vago = _resolver_i(
            _tema_i, _opcion_i or _GRAFICO_OPCION_DEFAULT.get(_tema_i),
            _periodo_i, _tipo_actual)

    _pend_intencion = None
    state["pregunta"] = pregunta
    state["pend_vago"] = _pend_vago
    state["pend_intencion"] = None
    return None


def responder_intencion_suelta(context: dict, pregunta: str, contexto_activo,
                               _ta_int: dict, _pedido_nuevo_detectado,
                               _pend_intencion, start_time: float):
    """Intención suelta de gráfico antes de preguntar el tema."""
    from ..comun.estado import _PENDIENTE_INTENCION_GRAFICO_HANDLER
    _conv_activa_ig = get_conversacion_activa(context["user_id"])
    if (not _pend_intencion and _es_solo_intencion_grafico(pregunta)
            and (_pedido_nuevo_detectado
                 or not (_conv_activa_ig and _conv_activa_ig.get("sql_generado")))):
        _txt_int, _tbl_int, _ops_int = _respuesta_opciones_grafico()
        upsert_contexto(
            context["user_id"],
            nuevo_turno={"pregunta": pregunta[:300], "respuesta": _txt_int[:300],
                         "ts": datetime.now().isoformat()},
            tema_activo=_ta_int,
            pregunta_pendiente=_json_global.dumps({
                "handler": _PENDIENTE_INTENCION_GRAFICO_HANDLER,
                "tipo_grafico": _detectar_tipo_grafico(pregunta),
            }, ensure_ascii=False),
        )
        log_query(
            user_id=context["user_id"], username=context["username"],
            sucursal_id=context["sucursal_id"], pregunta=pregunta,
            sql_generado="", estado="OK", categoria="conversacion",
            tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
        )
        return _resp_vaga(_txt_int, _tbl_int, _ops_int)