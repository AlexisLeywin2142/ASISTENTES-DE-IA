"""Edicion de documentos PDF/Excel por chat, movida desde services.py."""

from __future__ import annotations

import json as _json_global
import re as _re
from datetime import date, datetime
from decimal import Decimal

from .documentos import PREGUNTA_FINAL_DOCUMENTO
from .periodos import _qt


def _es_pedido_nuevo_tras_pdf(texto: str) -> bool:
    normal = _qt(str(texto or "")).lower()
    if _RE_EDICION_PDF_CHAT.search(normal):
        return False
    return bool(_RE_NUEVO_PEDIDO_TRAS_PDF.search(normal))


def _pdf_edit_color_explicito(texto: str) -> bool:
    """Solo un color escrito (o «más oscuro») regenera fuera del menú de color."""
    t = _qt(str(texto or "")).lower()
    if "mas oscur" in t:
        return True
    return any(_re.search(r"\b" + _re.escape(k) + r"\w*\b", t)
               for k in _PDF_TIPOS_TITULO_COLOR)


def _pdf_txt(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, Decimal):
        if valor == valor.to_integral_value():
            return f"{int(valor):,}"
        return f"{float(valor):,.2f}"
    if isinstance(valor, float):
        return f"{valor:,.2f}"
    return str(valor)


def _pdf_num(valor) -> float:
    if isinstance(valor, (int, float, Decimal)):
        return float(valor)
    texto = _pdf_txt(valor).replace("S/", "").replace(",", "").strip()
    encontrado = _re.search(r"-?\d+(?:\.\d+)?", texto)
    return float(encontrado.group()) if encontrado else 0.0


def _pdf_money(valor) -> str:
    return f"S/ {_pdf_num(valor):,.2f}"


def _pdf_es_moneda(clave) -> bool:
    texto = _qt(str(clave or "")).lower()
    return any(k in texto for k in _PDF_MONEDA_CLAVES)


def _pdf_es_cantidad(clave) -> bool:
    texto = _qt(str(clave or "")).lower()
    return any(k in texto for k in _PDF_CANTIDAD_CLAVES)


def _pdf_columnas(respuesta: dict) -> list:
    columnas = []
    for col in (respuesta.get("columnas") or respuesta.get("columnas_completas") or []):
        columnas.append(str(col.get("key") or col.get("label") or col)
                        if isinstance(col, dict) else str(col))
    return columnas


def _pdf_etiqueta_columna(columna: str) -> str:
    nombres = {
        "idfactura": "ID factura", "idcompra": "ID compra",
        "idsucursal": "ID sucursal", "serie": "Serie", "numero": "Número",
        "fecha": "Fecha", "total": "Total", "documen": "Tipo",
        "num_productos": "Productos", "igv_compra": "IGV",
        "Cliente": "Cliente", "Apellidos": "Apellidos",
        "comprobantes": "Comprobantes", "total_comprado": "Total",
        "producto": "Producto", "cantidad_vendida": "Unidades",
        "monto_total": "Total", "Marca": "Marca", "Total vendido": "Total",
        "Unidades": "Unidades",
    }
    return nombres.get(columna, str(columna))


def _pdf_periodo(respuesta: dict) -> str:
    texto = str(respuesta.get("respuesta") or "")
    encontrado = _re.match(r"\s*(Periodo del [^.]+)", texto, _re.IGNORECASE)
    if encontrado:
        return encontrado.group(1)
    return str(respuesta.get("periodo_etiqueta")
               or respuesta.get("periodo") or "")


def _pdf_periodo_desde_pregunta(pregunta: str) -> str:
    texto = _qt(str(pregunta or "")).lower()
    for periodo in ("este mes", "esta semana", "mes pasado", "semana pasada",
                    "hoy", "ayer"):
        if periodo in texto:
            return periodo
    encontrado = _re.search(
        r"\b(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|"
        r"setiembre|octubre|noviembre|diciembre)\b", texto)
    return encontrado.group(1) if encontrado else ""


def _pdf_rango_fechas(pregunta: str, respuesta: dict):
    """Fechas exactas del resultado ya mostrado (reales, sin inventar)."""
    hoy = date.today()

    def _parse(valor):
        if isinstance(valor, datetime):
            return valor.date()
        if isinstance(valor, date):
            return valor
        try:
            return date.fromisoformat(str(valor)[:10])
        except (TypeError, ValueError):
            return None

    inicio = _parse((respuesta or {}).get("fecha_inicio"))
    fin = _parse((respuesta or {}).get("fecha_fin"))
    if not (inicio and fin):
        texto = str((respuesta or {}).get("respuesta") or "")
        encontrado = _re.search(
            r"Periodo del (\d{1,2})/(\d{1,2})(?:/(\d{4}))?\s+al\s+"
            r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", texto, _re.IGNORECASE)
        if encontrado:
            anio_ini = int(encontrado.group(3) or hoy.year)
            anio_fin = int(encontrado.group(6) or anio_ini)
            try:
                inicio = date(anio_ini, int(encontrado.group(2)),
                              int(encontrado.group(1)))
                fin = date(anio_fin, int(encontrado.group(5)),
                           int(encontrado.group(4)))
            except ValueError:
                inicio = fin = None
    if not (inicio and fin):
        simple = _detectar_periodo_simple(pregunta)
        if simple:
            inicio, fin = simple[0], simple[1]
    if not (inicio and fin):
        etiqueta = _periodo_en_respuesta_vago(pregunta)
        rango = _rango_desde_etiqueta(etiqueta)
        if rango:
            inicio, fin = rango[0], rango[1]
    if inicio and fin and fin < inicio:
        return None, None
    return inicio, fin


def _pdf_periodo_rango(inicio, fin) -> str:
    """Periodo para la cabecera: 01/11/2026 – 29/11/2026."""
    if not inicio or not fin:
        return ""
    return (f"{inicio.day:02d}/{inicio.month:02d}/{inicio.year} – "
            f"{fin.day:02d}/{fin.month:02d}/{fin.year}")


def _pdf_etiqueta_periodo(inicio, fin, pregunta: str = "") -> str:
    """Etiqueta breve del periodo para títulos: 'noviembre 2026'."""
    if not inicio or not fin:
        return _pdf_periodo_desde_pregunta(pregunta)
    if inicio == fin:
        return f"{inicio.day:02d}/{inicio.month:02d}/{inicio.year}"
    if inicio.year == fin.year and inicio.month == fin.month:
        return f"{_MESES_NOMBRE[inicio.month - 1].lower()} {inicio.year}"
    if inicio.year == fin.year:
        return (f"{_MESES_NOMBRE[inicio.month - 1].lower()} – "
                f"{_MESES_NOMBRE[fin.month - 1].lower()} {fin.year}")
    return f"{inicio.year} – {fin.year}"


def _pdf_tipo_comprobante(pregunta: str):
    """(documentos permitidos, título) según lo que pidió el usuario."""
    texto = _qt(str(pregunta or "")).lower()
    tipos = (
        (("nota de credito", "notas de credito", "nota cred", "notas credito"),
         ("NCR", "NC"), "Notas de crédito emitidas"),
        (("factura",), ("FAC",), "Facturas emitidas"),
        (("boleta",), ("BOL",), "Boletas emitidas"),
        (("comprobante", "venta"), ("FAC", "BOL"), "Comprobantes de venta"),
    )
    for palabras, documentos, titulo in tipos:
        if any(p in texto for p in palabras):
            return set(documentos), titulo
    return {"FAC", "BOL"}, "Comprobantes de venta"


def _pdf_fecha_ddmmyyyy(valor) -> str:
    if isinstance(valor, (date, datetime)):
        return f"{valor.day:02d}/{valor.month:02d}/{valor.year}"
    texto = str(valor or "").strip()
    encontrado = _re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", texto)
    if encontrado:
        return (f"{int(encontrado.group(3)):02d}/"
                f"{int(encontrado.group(2)):02d}/{encontrado.group(1)}")
    return texto or "—"


def _pdf_cortar(texto: str, maximo: int = 32) -> str:
    limpio = " ".join(str(texto or "").split())
    return limpio if len(limpio) <= maximo else limpio[:maximo - 1].rstrip() + "…"


def _pdf_enriquecer_comprobantes(respuesta: dict) -> dict:
    """Cliente/RUC/Estado reales por idfactura (SELECT acotado, nunca inventado)."""
    columnas = [str(c) for c in _pdf_columnas(respuesta)]
    filas = list(respuesta.get("filas") or [])
    idx_id = _pdf_indice(columnas, ("idfactura",))
    if idx_id is None:
        return {}
    ids = []
    for fila in filas:
        try:
            valor = int(fila[idx_id])
        except (TypeError, ValueError, IndexError):
            continue
        if valor not in ids:
            ids.append(valor)
    if not ids:
        return {}
    # Los IDs vienen de las filas ya ejecutadas; la SELECT es solo de lectura.
    cerco = ",".join(str(int(v)) for v in ids[:200])
    sql = (
        "SELECT f.idfactura, "
        "  COALESCE(c.nombre,''), COALESCE(c.apellidos,''), "
        "  COALESCE(c.ruc,''), COALESCE(c.documento,''), "
        "  COALESCE(c.tip_iden,''), COALESCE(f.estado,'') "
        "FROM factura f LEFT JOIN clientes c ON c.idcliente = f.idcliente "
        f"WHERE f.idfactura IN ({cerco})"
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql)
            filas_sql = cursor.fetchall()
    except Exception as exc:
        logger.warning("no se pudo enriquecer el listado con clientes: %s", exc)
        return {}
    resultado = {}
    for fila in filas_sql:
        nombre = " ".join(
            parte.strip() for parte in (fila[1], fila[2]) if str(parte or "").strip()
        ).strip() or "—"
        ruc = str(fila[3] or "").strip() or str(fila[4] or "").strip()
        tipo_doc = str(fila[5] or "").strip()
        if ruc and tipo_doc == "1" and len(ruc) == 8:
            ruc = f"DNI {ruc}"
        elif ruc:
            ruc = f"RUC {ruc}" if not ruc.upper().startswith(("RUC", "DNI")) else ruc
        resultado[int(fila[0])] = {
            "cliente": nombre,
            "ruc": ruc or "—",
            "estado": str(fila[6] or "").strip(),
        }
    return resultado


def _pdf_indice(columnas: list, palabras: tuple):
    for idx, col in enumerate(columnas):
        texto = _qt(str(col)).lower()
        if any(palabra in texto for palabra in palabras):
            return idx
    return None


_PDF_EDIT_BACKUP: dict[int, dict] = {}


def _pdf_edit_backup_path(user_id: int) -> str:
    import os as _os
    base = _os.path.join(_os.path.dirname(__file__), ".cache_pdf_edit")
    _os.makedirs(base, exist_ok=True)
    return _os.path.join(base, f"u{int(user_id)}.json")


def _pdf_edit_backup_save(user_id: int, estado: dict) -> None:
    _PDF_EDIT_BACKUP[int(user_id)] = dict(estado)
    try:
        with open(_pdf_edit_backup_path(user_id), "w", encoding="utf-8") as fh:
            _json_global.dump(estado, fh, ensure_ascii=False, default=str)
    except Exception:
        pass


def _pdf_edit_backup_load(user_id: int) -> dict | None:
    est = _PDF_EDIT_BACKUP.get(int(user_id))
    if isinstance(est, dict) and est:
        return dict(est)
    try:
        with open(_pdf_edit_backup_path(user_id), "r", encoding="utf-8") as fh:
            est = _json_global.load(fh)
        if isinstance(est, dict) and est:
            _PDF_EDIT_BACKUP[int(user_id)] = dict(est)
            return dict(est)
    except Exception:
        pass
    return None


def _pdf_edit_backup_clear(user_id: int) -> None:
    _PDF_EDIT_BACKUP.pop(int(user_id), None)
    try:
        import os as _os
        p = _pdf_edit_backup_path(user_id)
        if _os.path.exists(p):
            _os.remove(p)
    except Exception:
        pass


def _pdf_edit_leer_estado(contexto: dict, user_id: int | None = None) -> dict | None:
    """Lee el estado de edición del último PDF generado en el chat."""
    raw = (contexto or {}).get("tema_activo") or {}
    estado = raw.get("pdf_edit") if isinstance(raw, dict) else None
    if isinstance(estado, str):
        try:
            estado = _json_global.loads(estado)
        except (TypeError, ValueError):
            estado = None
    if isinstance(estado, dict) and estado:
        return dict(estado)
    # Fallback: la consulta intermedia pudo pisar tema_activo y borrar pdf_edit.
    uid = user_id or (contexto or {}).get("user_id")
    if uid:
        return _pdf_edit_backup_load(int(uid))
    return None


def _pdf_edit_guardar_estado(user: User, estado: dict) -> None:
    ctx = get_contexto_activo(user.id) or {}
    tema = dict(ctx.get("tema_activo") or {})
    tema["pdf_edit"] = _json_global.dumps(estado, ensure_ascii=False, default=str)
    upsert_contexto(user.id, None, tema, _PDF_EDIT_PENDIENTE)
    _pdf_edit_backup_save(user.id, estado)


def _pdf_edit_iniciar_estado(tema: dict, tipo: str, datos: dict,
                             formatos: str = "ambos", user_id: int | None = None) -> dict:
    """Prepara el estado para editar el documento recién generado por chat.

    Los flujos históricos que no informan el formato siguen regenerando
    PDF y Excel; el flujo de documentos guarda el formato elegido.
    """
    salida = dict(tema or {})
    _titulo = str((datos or {}).get("titulo") or "")
    _nombre = str((datos or {}).get("nombre") or _titulo or "tu reporte")
    estado = {
        "tipo": str(tipo or ""),
        "datos": dict(datos or {}),
        "titulo": _titulo or _nombre,
        "nombre": _nombre,
        "color": "azul",
        "esperando": "",
        "formatos": str(formatos or "ambos"),
    }
    salida["pdf_edit"] = _json_global.dumps(estado, ensure_ascii=False, default=str)
    if user_id:
        _pdf_edit_backup_save(int(user_id), estado)
    return salida


def _pdf_edit_resolver_color(texto: str, actual: str = "azul") -> tuple:
    """Devuelve (valor_para_base, nombre_para_el_texto) o (None, None)."""
    t = _qt(str(texto or "")).lower()
    if _re.search(r"\bmas\s+oscur", t):
        from reportlab.lib import colors as _rl_colors
        clave = str(actual or "azul").lower().split()[0]
        if clave not in _COLORES_HEX_PDF:
            clave = "azul"
        c = _rl_colors.HexColor(_COLORES_HEX_PDF[clave])
        oscuro = "#%02x%02x%02x" % (
            max(0, int(c.red * 255 * 0.72)),
            max(0, int(c.green * 255 * 0.72)),
            max(0, int(c.blue * 255 * 0.72)),
        )
        return oscuro, f"{clave} oscuro"
    opcion = _re.fullmatch(
        r"\s*(?:el\s+|la\s+|opcion\s+|numero\s+|color\s+)?"
        r"(?:d|#)?\s*([1-5])\s*\)?\s*[.]?\s*", t)
    if opcion:
        idx = int(opcion.group(1)) - 1
        clave, nombre = _PDF_OPCIONES_COLOR[idx]
        return clave, nombre
    for typo, clave in _PDF_TIPOS_TITULO_COLOR.items():
        if _re.search(r"\b" + _re.escape(typo) + r"\w*\b", t):
            nombre = dict(_PDF_OPCIONES_COLOR).get(clave, clave.title())
            return clave, nombre
    return None, None


_COLORES_HEX_PDF = {
    "azul": "#1f3b57", "verde": "#276749", "rojo": "#c53030",
    "naranja": "#f39c12", "gris": "#718096",
}


_RE_COLOR_SOLO_GRAFICO = _re.compile(
    r"\b(?:solo\s+(?:el\s+)?gr[aá]fic"
    r"|(?:el\s+)?gr[aá]fic\w*\s+(?:de\s+color|en\b|a\s+(?:color\s+)?"
    r"(?:azul|rojo|verde|naranja|gris|celeste|amarillo|morado|negro|rosado|rosa))"
    r"|(?:las?\s+)?barras?\s+(?:de\s+color|en\b|a\s+)"
    r"|(?:la\s+)?l[ií]neas?\s+(?:de\s+color|en\b|a\s+)"
    r"|color\s+(?:del|de\s+el|de\s+la)\s+gr[aá]fic"
    r"|gr[aá]fic\w*\s+de\s+color)\b",
    _re.IGNORECASE)


def _pdf_edit_es_color_solo_grafico(texto: str) -> bool:
    """¿El pedido de color menciona el gráfico (barras/líneas)?"""
    t = _qt(str(texto or "")).lower()
    if _RE_COLOR_SOLO_GRAFICO.search(t):
        return True
    if ("solo" in t and "color" in t
            and ("grafi" in t or "barra" in t or "linea" in t or "línea" in t)):
        return True
    return False


def _pdf_edit_extraer_colores(texto: str):
    """Extrae uno o dos colores mencionados para el gráfico (también en plural)."""
    t = _qt(str(texto or "")).lower()
    base_colores = {
        "azul": "azul", "azules": "azul",
        "verde": "verde", "verdes": "verde",
        "rojo": "rojo", "roja": "rojo", "rojas": "rojo", "rojos": "rojo",
        "naranja": "naranja", "naranjas": "naranja",
        "gris": "gris", "grises": "gris",
        "celeste": "celeste", "celestes": "celeste",
        "amarillo": "amarillo", "amarilla": "amarillo",
        "amarillos": "amarillo", "amarillas": "amarillo",
        "morado": "morado", "morada": "morado", "morados": "morado",
        "moradas": "morado",
        "negro": "negro", "negra": "negro", "negros": "negro", "negras": "negro",
        "rosado": "rosado", "rosada": "rosado", "rosados": "rosado",
        "rosadas": "rosado", "rosa": "rosado", "rosas": "rosado",
    }
    patron = r"\b(" + "|".join(sorted(base_colores, key=len, reverse=True)) + r")\b"
    encontrados = []
    for m in _re.finditer(patron, t):
        nombre = base_colores[m.group(1)]
        if nombre not in encontrados:
            encontrados.append(nombre)
    return encontrados


_RE_RENOMBRAR_DOC = _re.compile(
    r"^\s*(?:cambia(?:r|me|le)?|pon(?:le|er)?|renombra(?:r)?|modifica(?:r)?)\s+"
    r"(?:el\s+)?(?:t[ií]tulo|nombre)\s+"
    r"(?:(?:del|de\s+el|de\s+la)\s+(?:documento|reporte|pdf|archivo)\s+)?"
    r"(?:(?:a|por|como|:|=)\s*)?(?P<titulo>.+?)\s*$",
    _re.IGNORECASE,
)


def _pdf_edit_extraer_titulo(texto: str):
    """Devuelve el título escrito, '' si pidió cambio sin decir cuál, None si no habló de título/nombre."""
    original = str(texto or "").strip()
    normal = _qt(original).lower()
    # Comando explícito de renombrado: TODO lo que sigue es el título literal
    # (no detectar marca/cliente/periodo dentro del título).
    m_ren = _RE_RENOMBRAR_DOC.match(original)
    if m_ren:
        titulo = (m_ren.group("titulo") or "").strip().strip('"').strip("'").strip()
        if not titulo or _qt(titulo).lower() in ("actual", "el actual", "igual"):
            return ""
        return titulo[:160]
    if "titulo" not in normal and "nombre" not in normal:
        return None
    # Acepta "título" o "nombre del documento/reporte/pdf"
    idx = normal.rfind("titulo")
    palabra = "titulo"
    if idx < 0:
        idx = normal.rfind("nombre")
        palabra = "nombre"
    if idx < 0:
        return None
    resto = original[idx + len(palabra):].strip()
    resto = _re.sub(r"^(?:(?:del|de\s+el|de\s+la)\s+)?(?:documento|reporte|pdf|archivo)\s+",
                    "", resto, flags=_re.IGNORECASE).strip()
    resto = _re.sub(r"^(?:a|por|de|como|el|la|:|=)\s+", "", resto,
                    flags=_re.IGNORECASE).strip()
    resto = resto.strip('"').strip("'").strip()
    if not resto or _qt(resto).lower() in ("actual", "el actual", "igual"):
        return ""
    return resto[:160]


def _pdf_edit_menu_color(estado: dict) -> str:
    actual = str(estado.get("color") or "azul").split()[0]
    lineas = []
    for idx, (clave, nombre) in enumerate(_PDF_OPCIONES_COLOR, 1):
        sufijo = " (actual)" if clave == actual else ""
        lineas.append(f"{idx}. {nombre}{sufijo}")
    return "\n".join(lineas) + " (acepta número, texto o typo)"


def _slug_documento(nombre: str) -> str:
    """Nombre de archivo seguro a partir del título elegido por el usuario."""
    base = _unicodedata.normalize("NFKD", str(nombre or ""))
    base = "".join(c for c in base if not _unicodedata.combining(c))
    base = _re.sub(r"[^A-Za-z0-9]+", "_", base).strip("_").lower()
    return base[:60] or "reporte"


def _pdf_edit_regenerar(user: User, estado: dict, titulo: str = None,
                        color: str = None, color_grafico=None,
                        color_grafico_2=None) -> dict:
    """Regenera solo los formatos con los que se generó el documento.

    Los estados históricos sin «formatos» siguen generando PDF y Excel.
    """
    from .. import reportes_pdf as _reportes_pdf
    from ..reportes_pdf import base as _base
    from ..excel_generator import generar_excel_reporte
    from ..excel_ventas import generar_excel_ventas

    formatos = str(estado.get("formatos") or "ambos")
    if formatos not in ("pdf", "excel", "ambos"):
        formatos = "ambos"

    datos = dict(estado.get("datos") or {})
    tipo = str(estado.get("tipo") or "")
    if tipo not in _PDF_TIPOS_TIPADOS:
        tipo = "listado"
    titulo_final = str(titulo or estado.get("titulo") or datos.get("titulo") or "Reporte")
    color_final = str(color or estado.get("color") or "azul")
    datos["titulo"] = titulo_final
    # Tras una edición la frase original ya no describe el archivo: quitar la
    # línea «Pregunta: ...» del PDF/Excel para no mostrar filtros obsoletos.
    datos["pregunta"] = ""
    # Color(es) exclusivos del gráfico: no tocan cabecera, tabla ni tarjetas.
    if color_grafico is not None:
        g = dict(datos.get("grafico") or {})
        g["color"] = color_grafico
        if color_grafico_2 is not None:
            g["color_secundario"] = color_grafico_2
            g["colores"] = [color_grafico, color_grafico_2]
        else:
            g.pop("color_secundario", None)
            g["colores"] = [color_grafico]
        datos["grafico"] = g
    elif estado.get("color_grafico"):
        g = dict(datos.get("grafico") or {})
        if not g.get("color"):
            g["color"] = estado.get("color_grafico")
            if estado.get("color_grafico_2"):
                g["color_secundario"] = estado.get("color_grafico_2")
                g["colores"] = [estado.get("color_grafico"),
                                estado.get("color_grafico_2")]
            datos["grafico"] = g

    # La tabla del PDF usa EXACTAMENTE las columnas visibles actuales y en su
    # orden: se proyectan las filas de la fuente ancha (columnas_todas) para no
    # colar celdas sin encabezado, y se recortan al número de columnas visibles.
    cols_visibles = [str(c) for c in (datos.get("columnas") or [])]
    if cols_visibles:
        if datos.get("columnas_todas"):
            datos = _pdf_edit_datos_por_columnas(datos, cols_visibles)
        datos["filas"], datos["total"] = alinear_tabla(
            cols_visibles, cols_visibles, datos.get("filas"), datos.get("total"))
        datos["filas_excel"], datos["total_excel"] = alinear_tabla(
            cols_visibles, cols_visibles,
            datos.get("filas_excel"), datos.get("total_excel"))

    slug = _slug_documento(titulo_final)
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"

    archivo = None
    if formatos in ("pdf", "ambos"):
        datos["nombre_archivo"] = f"reporte_{slug}_{stamp}.pdf"
        _g_pdf = datos.get("grafico") or {}
        with _base.color_tema(color_final), _base.color_grafico(
                _g_pdf.get("color"), _g_pdf.get("color_secundario")):
            archivo = _reportes_pdf.generar_pdf(tipo, datos)
    else:
        datos.pop("nombre_archivo", None)

    # El Excel se guarda con el MISMO título y color, solo si se pidió Excel.
    tabla = datos.get("tabla") or {}
    columnas = datos.get("columnas") or tabla.get("columnas") or []
    filas = datos.get("filas") or tabla.get("filas") or []
    excel = None
    if formatos in ("excel", "ambos") and columnas and filas:
        try:
            ctx_user = get_user_context(user) or {}
            nombre_excel = f"reporte_{slug}_{stamp}.xlsx"
            if tipo == "ventas":
                # Mismo generador que en la creación, ahora con las columnas
                # resultantes de la edición (Número sigue siendo texto).
                excel = generar_excel_ventas(
                    pregunta=str(datos.get("pregunta") or ""),
                    titulo=titulo_final,
                    sucursal=str(datos.get("sucursal")
                                 or ctx_user.get("sucursal_nombre") or ""),
                    periodo=str(datos.get("periodo") or ""),
                    filas=datos.get("filas_excel") or filas,
                    total=datos.get("total_excel"),
                    tarjetas=datos.get("tarjetas") or [],
                    grafico=datos.get("grafico") or {},
                    grafico_torta=datos.get("grafico_torta"),
                    username=str(ctx_user.get("username") or ""),
                    columnas=[str(c) for c in columnas],
                    nombre_archivo=nombre_excel,
                    color=color_final,
                )
            else:
                excel = generar_excel_reporte(
                    pregunta=str(datos.get("pregunta") or ""),
                    explicacion=titulo_final,
                    columnas=columnas,
                    filas=datos.get("filas_excel") or filas,
                    username=str(ctx_user.get("username") or ""),
                    sucursal=str(datos.get("sucursal")
                                 or ctx_user.get("sucursal_nombre") or ""),
                    nombre_archivo=nombre_excel,
                    color=color_final,
                )
        except Exception:
            logger.exception("edición: falló el Excel con el mismo título")

    # Versión persistente en «Mis reportes» (auditoría, sin tocar datos de negocio).
    log_id = None
    try:
        ctx_user = get_user_context(user) or {}
        log_id = log_query(
            user_id=user.id,
            username=str(ctx_user.get("username") or ""),
            sucursal_id=int(ctx_user.get("sucursal_id") or 0),
            pregunta=str(datos.get("pregunta") or "")[:500],
            sql_generado="",
            estado="OK",
            filas_devueltas=len(filas),
            tiempo_ejecucion_ms=0.0,
            excel_filename=(excel or {}).get("filename"),
            pdf_filename=(archivo or {}).get("filename"),
            categoria=tipo,
            explicacion=titulo_final[:200],
            resumen=f"Documento editado por chat: {titulo_final}"[:300],
        )
        if log_id and log_id > 0:
            crear_conversacion(user.id, log_id)
    except Exception:
        logger.exception("edición: no se pudo guardar en Mis reportes")

    estado["datos"] = datos
    estado["titulo"] = titulo_final
    estado["nombre"] = titulo_final
    estado["color"] = color_final
    estado["esperando"] = ""
    _pdf_edit_guardar_estado(user, estado)
    return {
        "archivo": archivo or {},
        "excel": excel or {},
        "log_id": log_id,
        "titulo": titulo_final,
        "color": color_final,
        "formatos": formatos,
    }


_COL_EDIT_ALIAS = {
    "fecha": "Fecha", "fechas": "Fecha",
    "comprobante": "Comprobante", "comprobantes": "Comprobante",
    "tipo": "Comprobante",
    "serie": "Serie", "series": "Serie",
    "numero": "Número", "número": "Número", "numeros": "Número",
    "números": "Número", "codigo": "Número", "código": "Número",
    "total": "Total", "totales": "Total", "monto": "Total", "importe": "Total",
    "cliente": "Cliente", "clientes": "Cliente",
    "proveedor": "Proveedor", "proveedores": "Proveedor",
    "ruc": "RUC/DNI", "dni": "RUC/DNI", "ruc/dni": "RUC/DNI",
    "rucdni": "RUC/DNI", "documento": "RUC/DNI",
    "forma de pago": "Forma de pago", "formapago": "Forma de pago",
    "pago": "Forma de pago",
    "igv": "IGV", "iva": "IGV",
    "subtotal": "Subtotal", "sub total": "Subtotal",
    "estado": "Estado",
}


_COL_EDIT_SUGERIDAS = [
    "Cliente", "RUC/DNI", "Forma de pago", "IGV", "Subtotal", "Estado",
]


def _cols_disponibles_msg(cols_reales: list[str]) -> str:
    disponibles = [c for c in _COL_EDIT_SUGERIDAS
                   if any(_col_norm(c) == _col_norm(r) for r in cols_reales)]
    if not disponibles:
        return ""
    if len(disponibles) == 1:
        return disponibles[0]
    return ", ".join(disponibles[:-1]) + " o " + disponibles[-1]


def _col_norm(nombre: str) -> str:
    return _qt(str(nombre or "")).lower().replace("  ", " ").strip()


def _col_canon(nombre: str) -> str | None:
    n = _col_norm(nombre)
    if n in _COL_EDIT_ALIAS:
        return _COL_EDIT_ALIAS[n]
    for k, v in _COL_EDIT_ALIAS.items():
        if k in n or n in k:
            return v
    return None


def _pdf_edit_cols_reales(datos: dict) -> list[str]:
    """Columnas reales disponibles en los datos (para no inventar)."""
    todas = datos.get("columnas_todas") or datos.get("columnas") or []
    return [str(c) for c in todas]


def _pdf_edit_datos_por_columnas(datos: dict, columnas_nuevas: list[str]) -> dict:
    """Reconstruye filas/pdf/excel/totales para un subconjunto/orden de columnas reales."""
    cols_todas = _pdf_edit_cols_reales(datos)
    cols_pdf_todas = datos.get("columnas_todas") or cols_todas
    filas_pdf_todas = datos.get("filas_pdf_todas") or datos.get("filas") or []
    filas_excel_todas = datos.get("filas_excel_todas") or datos.get("filas_excel") or datos.get("filas") or []
    total_pdf_todas = (datos.get("total_todas_pdf") or datos.get("total_todas")
                       or datos.get("total") or [])
    total_excel_todas = (datos.get("total_todas_excel") or datos.get("total_todas")
                         or datos.get("total_excel") or datos.get("total") or [])

    # Mapa por nombre normalizado a índice en la fuente "todas"
    def _idx(cols_src):
        m = {}
        for i, c in enumerate(cols_src):
            m[_col_norm(c)] = i
        return m

    idx_pdf = _idx(cols_pdf_todas)
    idx_xls = _idx(datos.get("columnas_todas") or datos.get("columnas") or [])
    # si no hay todas, usar columnas actuales
    if not datos.get("columnas_todas"):
        idx_pdf = _idx(datos.get("columnas") or [])
        idx_xls = _idx(datos.get("columnas") or [])
        filas_pdf_todas = datos.get("filas") or []
        filas_excel_todas = datos.get("filas_excel") or datos.get("filas") or []
        total_pdf_todas = datos.get("total") or []
        total_excel_todas = datos.get("total_excel") or datos.get("total") or []

    def _pick(fila, idx_map, cols_out, total=False):
        fila = list(fila or [])
        out = []
        for c in cols_out:
            k = _col_norm(c)
            i = idx_map.get(k)
            if i is None:
                # intentar alias
                canon = _col_canon(c)
                i = idx_map.get(_col_norm(canon)) if canon else None
            if i is None:
                out.append("TOTAL" if total and not out else ("" if not total else ""))
            else:
                out.append(fila[i] if i < len(fila) else ("" if not total else ""))
        if total and out:
            out[0] = "TOTAL"
        return out

    nuevas = [str(c) for c in columnas_nuevas]
    filas_pdf = [_pick(f, idx_pdf, nuevas) for f in filas_pdf_todas]
    filas_xls = [_pick(f, idx_xls, nuevas) for f in filas_excel_todas]
    total_pdf = _pick(total_pdf_todas, idx_pdf, nuevas, total=True) if total_pdf_todas else None
    total_xls = _pick(total_excel_todas, idx_xls, nuevas, total=True) if total_excel_todas else None

    # Recalcular totales numéricos para columnas numéricas conocidas
    def _es_num_col(c):
        k = _col_norm(c)
        return any(x in k for x in ("total", "igv", "subtotal", "monto", "importe"))
    for j, c in enumerate(nuevas):
        if not _es_num_col(c):
            continue
        suma = 0.0
        tiene = False
        for f in filas_xls:
            v = f[j] if j < len(f) else 0
            try:
                suma += float(v or 0)
                tiene = True
            except Exception:
                pass
        if tiene:
            if total_xls:
                total_xls[j] = round(suma, 2)
            if total_pdf:
                if total_pdf:
                    if any(x in _col_norm(c) for x in ("total", "igv", "subtotal", "monto", "importe", "precio")):
                        total_pdf[j] = f"S/ {float(suma):,.2f}"
                    else:
                        total_pdf[j] = f"{suma:,.2f}"

    d = dict(datos)
    d["columnas"] = nuevas
    d["filas"] = filas_pdf
    d["filas_excel"] = filas_xls
    if total_pdf is not None:
        d["total"] = total_pdf
    if total_xls is not None:
        d["total_excel"] = total_xls
    return d


def _pdf_edit_ordenar(datos: dict, por: str, descendente: bool) -> dict:
    """Ordena filas por una columna real existente."""
    col_obj = _col_canon(por) or por
    cols = [str(c) for c in (datos.get("columnas") or [])]
    idx = None
    for i, c in enumerate(cols):
        if _col_norm(c) == _col_norm(col_obj) or _col_norm(_col_canon(c) or c) == _col_norm(col_obj):
            idx = i
            break
    if idx is None:
        return datos
    filas_pdf = list(datos.get("filas") or [])
    filas_xls = list(datos.get("filas_excel") or datos.get("filas") or [])
    n = min(len(filas_pdf), len(filas_xls)) if filas_xls else len(filas_pdf)
    pares = list(zip(filas_pdf[:n], filas_xls[:n] if filas_xls else filas_pdf[:n]))

    def _key(par):
        v = par[1][idx] if idx < len(par[1]) else par[0][idx] if idx < len(par[0]) else ""
        if hasattr(v, "isoformat"):
            return (0, v.isoformat())
        try:
            return (0, float(v))
        except Exception:
            s = str(v or "")
            # dd/mm/yyyy
            m = _re.match(r"(\d{2})/(\d{2})/(\d{4})", s)
            if m:
                return (0, f"{m.group(3)}-{m.group(2)}-{m.group(1)}")
            return (1, s.lower())

    orden = sorted(range(len(pares)), key=lambda i: _key(pares[i]),
                   reverse=descendente)
    d = dict(datos)
    d["filas"] = [pares[i][0] for i in orden]
    d["filas_excel"] = [pares[i][1] for i in orden]

    # El orden también debe viajar en las fuentes anchas: al regenerar se
    # reconstruyen las filas visibles desde «filas_pdf_todas», y si no se
    # reordenan se perdía el «ordena por total».
    for clave, actual in (("filas_pdf_todas", len(filas_pdf)),
                          ("filas_excel_todas", len(filas_xls))):
        fuente = d.get(clave)
        if isinstance(fuente, list) and len(fuente) == actual:
            d[clave] = [fuente[i] for i in orden]
    return d


def _pdf_edit_detectar_cambio_columnas(texto: str, estado: dict):
    """Devuelve (accion, detalle) o None. Acciones: agregar, quitar, ordenar,
    separar_comprobante y configurar_comprobante_numero."""
    t = _qt(str(texto or "")).lower()
    # ordenar
    m_ord = _re.search(
        r"\bordena(?:r|me|lo)?\s+(?:por\s+)?(total|fecha|monto|importe|comprobante|serie|numero|n[uú]mero)"
        r"(?:\s+(?:de\s+)?)?(mayor\s+a\s+menor|menor\s+a\s+mayor|descendente|ascendente|reciente|antigua)?",
        t)
    if m_ord:
        por = m_ord.group(1)
        dir_txt = (m_ord.group(2) or "").lower()
        desc = True
        if any(x in dir_txt for x in ("menor a mayor", "ascendente", "antigua")):
            desc = False
        if "fecha" in por and not dir_txt:
            desc = True
        return ("ordenar", {"por": por, "desc": desc})

    # separar comprobante en serie y numero
    if ("comprobante" in t and "serie" in t and ("numero" in t or "número" in t)
            and any(x in t for x in ("separa", "separar", "divide", "dividir", "parte", "partir"))):
        return ("separar_comprobante", {})

    # «comprobante solo muestre boletas y facturas, y agregar columna numero
    # donde solo muestre su codigo»: ya son columnas reales del reporte.
    if ("comprobante" in t
            and any(x in t for x in ("boleta", "factura", "solo muestre"))
            and ("numero" in t or "número" in t)
            and any(x in t for x in ("codigo", "código", "su codigo"))):
        return ("configurar_comprobante_numero", {})

    # agregar / quitar / ocultar
    es_agregar = bool(_re.search(r"\b(agrega|agregar|a[nñ]ade|anadir|incluye|incluir|muestra|mostrar|pon|poner)\b", t))
    es_quitar = bool(_re.search(r"\b(quita|quitar|oculta|ocultar|saca|sacar|elimina|eliminar|borra|borrar)\b", t))
    if not es_agregar and not es_quitar:
        return None
    if not _re.search(r"\bcolumna|comprobante|serie|numero|n[uú]mero|cliente|ruc|dni|igv|subtotal|estado|forma\s+de\s+pago|proveedor|total\b", t):
        return None

    # detectar columnas mencionadas
    cols = []
    for k, canon in _COL_EDIT_ALIAS.items():
        if _re.search(r"\b" + _re.escape(k) + r"\b", t):
            if canon not in cols:
                cols.append(canon)
    # caso frase larga: "comprobante solo muestre boletas y facturas, y agregar columna numero..."
    if "comprobante" in t and any(x in t for x in ("boleta", "factura", "solo muestre")):
        # el usuario quiere que Comprobante muestre tipo; en nuestro modelo ya lo hace.
        if "Comprobante" not in cols and not es_quitar:
            cols.insert(0, "Comprobante")
    if not cols:
        return None
    return ("agregar" if es_agregar and not es_quitar else "quitar", {"columnas": cols})


def _pdf_edit_aplicar_cambio_columnas(user: User, estado: dict, texto: str) -> dict | None:
    cambio = _pdf_edit_detectar_cambio_columnas(texto, estado)
    if not cambio:
        return None
    accion, det = cambio
    datos = dict(estado.get("datos") or {})
    cols_actuales = [str(c) for c in (datos.get("columnas") or [])]
    cols_reales = _pdf_edit_cols_reales(datos)
    nombre_doc = str(estado.get("nombre") or estado.get("titulo") or "el reporte")

    if accion == "ordenar":
        por = det["por"]
        canon = _col_canon(por) or por
        if not any(_col_norm(c) == _col_norm(canon) for c in cols_actuales):
            return _resp_edicion_texto(
                f"No puedo ordenar por **{canon}** porque esa columna no está en el reporte. "
                f"Columnas actuales: {', '.join(cols_actuales)}.")
        datos2 = _pdf_edit_ordenar(datos, canon, det["desc"])
        dir_txt = "de mayor a menor" if det["desc"] else "de menor a mayor"
        if "fecha" in _col_norm(canon):
            dir_txt = "de más reciente a más antigua" if det["desc"] else "de más antigua a más reciente"
        estado["datos"] = datos2
        msg = f"Listo, ordené **{nombre_doc}** por **{canon}** {dir_txt}."
        return _responder_edicion_pdf(user, estado, mensaje=msg)

    if accion == "separar_comprobante":
        nuevas = []
        for c in cols_actuales:
            if _col_norm(c) == "comprobante":
                for x in ["Comprobante", "Serie", "Número"]:
                    if x not in nuevas:
                        nuevas.append(x)
            else:
                nuevas.append(c)
        for x in ["Serie", "Número"]:
            if x not in nuevas and any(_col_norm(r) == _col_norm(x) for r in cols_reales):
                # insert after Comprobante
                try:
                    i = nuevas.index("Comprobante") + 1
                    nuevas.insert(i, x)
                    if x == "Serie" and "Número" in nuevas and nuevas.index("Número") < nuevas.index("Serie"):
                        pass
                except ValueError:
                    nuevas.append(x)
        # dedupe preserve order
        seen = set()
        nuevas2 = []
        for c in nuevas:
            k = _col_norm(c)
            if k in seen:
                continue
            seen.add(k)
            nuevas2.append(c)
        datos2 = _pdf_edit_datos_por_columnas(datos, nuevas2)
        estado["datos"] = datos2
        return _responder_edicion_pdf(user, estado, mensaje=f"Listo, separé el comprobante en **Serie** y **Número** en **{nombre_doc}**.")

    if accion == "configurar_comprobante_numero":
        nuevas = list(cols_actuales)
        if not any(_col_norm(c) == "comprobante" for c in nuevas) and any(
                _col_norm(c) == "comprobante" for c in cols_reales):
            nuevas.append("Comprobante")
        if not any(_col_norm(c) == "numero" for c in nuevas) and any(
                _col_norm(c) == "numero" for c in cols_reales):
            idx = 0
            for i, c in enumerate(nuevas):
                if _col_norm(c) == "comprobante":
                    idx = i + 1
                    break
            nuevas.insert(idx, "Número")
        datos2 = _pdf_edit_datos_por_columnas(datos, nuevas)
        estado["datos"] = datos2
        return _responder_edicion_pdf(
            user, estado,
            mensaje=(f"Listo, dejé **Comprobante** mostrando solo Factura y "
                     f"Boleta y **Número** con su código en **{nombre_doc}**."))

    cols_pedidas = det.get("columnas") or []
    if accion == "agregar":
        nuevas = list(cols_actuales)
        agregadas = []
        faltantes = []
        for c in cols_pedidas:
            canon = _col_canon(c) or c
            if any(_col_norm(x) == _col_norm(canon) for x in nuevas):
                continue
            if any(_col_norm(x) == _col_norm(canon) for x in cols_reales):
                # La columna nueva se coloca antes del TOTAL, que se mantiene
                # como última columna del reporte.
                idx_total = next((i for i, c in enumerate(nuevas)
                                  if _col_norm(c) == "total"), None)
                if idx_total is None:
                    nuevas.append(canon)
                else:
                    nuevas.insert(idx_total, canon)
                agregadas.append(canon)
            else:
                faltantes.append(canon)
        if faltantes and not agregadas:
            disponibles = _cols_disponibles_msg(cols_reales)
            return _resp_edicion_texto(
                "Esa columna no existe en los datos. Puedo agregar: "
                + (disponibles + "." if disponibles else "ninguna otra columna."))
        if not agregadas:
            ya = ", ".join(cols_pedidas)
            return _resp_edicion_texto(
                f"**{nombre_doc}** ya tiene {ya}. Columnas actuales: {', '.join(cols_actuales)}.")
        datos2 = _pdf_edit_datos_por_columnas(datos, nuevas)
        estado["datos"] = datos2
        msg = f"Listo, agregué la columna **{agregadas[0]}** a **{nombre_doc}**."
        if len(agregadas) > 1:
            msg = f"Listo, agregué las columnas **{', '.join(agregadas)}** a **{nombre_doc}**."
        if faltantes:
            msg += f" No pude agregar {', '.join(faltantes)} porque no existe en los datos."
        return _responder_edicion_pdf(user, estado, mensaje=msg)

    # quitar
    quitar_norm = {_col_norm(_col_canon(c) or c) for c in cols_pedidas}
    nuevas = [c for c in cols_actuales if _col_norm(c) not in quitar_norm]
    quitadas = [c for c in cols_actuales if _col_norm(c) in quitar_norm]
    if not quitadas:
        return _resp_edicion_texto(
            f"Esa columna no está en **{nombre_doc}**. Columnas actuales: {', '.join(cols_actuales)}.")
    if not nuevas:
        return _resp_edicion_texto(
            "No puedo quitar todas las columnas. Déjame al menos una columna visible.")
    datos2 = _pdf_edit_datos_por_columnas(datos, nuevas)
    estado["datos"] = datos2
    msg = f"Listo, quité la columna **{quitadas[0]}** de **{nombre_doc}**."
    if len(quitadas) > 1:
        msg = f"Listo, quité las columnas **{', '.join(quitadas)}** de **{nombre_doc}**."
    return _responder_edicion_pdf(user, estado, mensaje=msg)


def _resp_edicion_texto(texto: str, pregunta: str = None) -> dict:
    """Respuesta conversacional de la edición con su pregunta final explícita."""
    r = _resp_vaga(texto)
    r["_pdf_edit_respuesta"] = True
    r["pregunta"] = _PDF_PREGUNTA_EDITAR if pregunta is None else pregunta
    return r


_RE_EDIT_CMD_DOC = _re.compile(
    r"\b(?:cambia(?:r|me|le)?|pon(?:le|er)?|renombra(?:r)?|modifica(?:r)?|quita(?:r)?|agrega(?:r)?|a[nñ]ade|anade)\b"
    r".*\b(?:t[ií]tulo|nombre|color|gr[aá]fic[oa]|columna|columnas|orden|documento|reporte|pdf)\b"
    r"|^\s*(?:editar|quiero\s+editar)\b",
    _re.IGNORECASE,
)


def _pdf_edit_detectar_tipo_grafico(texto: str):
    t = _qt(str(texto or "")).lower()
    if any(k in t for k in ("torta", "pastel", "pie", "circular", "dona", "donut")):
        return "torta"
    if _re.search(r"\blinea\w*\b|\blineal\b", t):
        return "linea"
    if _re.search(r"\bbarras?\b", t):
        return "barras"
    return ""


def _pdf_edit_detectar_filtro_docs(texto: str):
    t = _qt(str(texto or "")).lower()
    pide_fac = bool(_re.search(r"\b(?:factura|facturas|fac)\b", t))
    pide_bol = bool(_re.search(r"\b(?:boleta|boletas|bol)\b", t))
    if not (pide_fac or pide_bol):
        return None
    ambos = bool(_re.search(r"\b(?:ambos|ambas|los dos|las dos|facturas y boletas|boletas y facturas|agrega(?:r)?\s+(?:las\s+)?boletas?|agrega(?:r)?\s+(?:las\s+)?facturas?|incluye(?:\s+las\s+)?boletas?|incluye(?:\s+las\s+)?facturas?)\b", t))
    solo_fac = bool(_re.search(r"\b(?:solo|solamente|unicamente|unica|exclusivamente)\s+factur", t)
                    or _re.search(r"\bsin\s+bolet", t)
                    or _re.search(r"\bdeja\s+(?:solo\s+)?(?:las\s+)?factur", t)
                    or _re.search(r"\bquita\s+(?:las\s+)?bolet", t))
    solo_bol = bool(_re.search(r"\b(?:solo|solamente|unicamente|unica|exclusivamente)\s+bolet", t)
                    or _re.search(r"\bsin\s+factur", t)
                    or _re.search(r"\bdeja\s+(?:solo\s+)?(?:las\s+)?bolet", t)
                    or _re.search(r"\bquita\s+(?:las\s+)?factur", t))
    if ambos and not (solo_fac or solo_bol):
        return ("FAC", "BOL")
    if solo_fac and not solo_bol:
        return ("FAC",)
    if solo_bol and not solo_fac:
        return ("BOL",)
    # "facturas y boletas" explícito
    if pide_fac and pide_bol:
        return ("FAC", "BOL")
    if pide_fac:
        return ("FAC",)
    if pide_bol:
        return ("BOL",)
    return None


def _pdf_edit_aplicar_cambio_reporte(user: User, estado: dict, texto: str):
    """Cambia tipo de gráfico o filtro de comprobante del reporte ya generado."""
    t = _qt(str(texto or "")).lower()
    datos = dict(estado.get("datos") or {})
    meta = dict(datos.get("meta_reporte") or {})
    clave = str(meta.get("clave") or estado.get("tipo") or "")

    # detectar tipo gráfico pedido
    pide_tipo = _pdf_edit_detectar_tipo_grafico(texto)
    # Colores en la MISMA frase: «barras rojas», «líneas verdes». Se aplican
    # junto con el tipo, no se descartan por venir juntos.
    colores_editar = _pdf_edit_extraer_colores(texto)
    _mapa_colores = {
        "azul": "azul", "verde": "verde", "rojo": "rojo",
        "naranja": "naranja", "gris": "gris", "celeste": "#3b82c4",
        "amarillo": "#d4a017", "morado": "#7c5cbf", "negro": "#374151",
        "rosado": "#d96c9a",
    }
    color_grafico = _mapa_colores.get(colores_editar[0], colores_editar[0]) if colores_editar else None
    color_grafico_2 = (_mapa_colores.get(colores_editar[1], colores_editar[1])
                       if len(colores_editar) > 1 else None)
    # Solo aceptar cambio de tipo cuando el mensaje realmente habla de gráfico/tipo
    # o usa verbo de cambio + tipo. Evita falsos positivos.
    menciona_graf = bool(_re.search(r"\bgrafi\w*|chart\b|barras?\b|linea\w*|torta|pastel|pie\b", t))
    accion_cambio = bool(_re.search(r"\b(?:pon|ponlo|poner|cambia|cambiar|cambialo|déjalo|dejalo|en)\b", t))
    cambio_tipo = bool(pide_tipo and (menciona_graf or accion_cambio))

    # detectar filtro docs
    cambio_docs = _pdf_edit_detectar_filtro_docs(texto)
    # Solo aplicar filtro docs si el reporte es de ventas y el mensaje pide filtro
    es_cambio_docs = bool(cambio_docs is not None and clave in ("ventas", "listado")
                          and (("factur" in t) or ("bolet" in t))
                          and (_re.search(r"\b(?:solo|solamente|unicamente|unica|exclusivamente|sin|quita|deja|agrega|incluye|ambos|ambas|facturas y boletas|boletas y facturas)\b", t)
                               or (clave == "ventas" and _re.search(r"\b(?:factur|bolet)\b", t) and _re.search(r"\b(?:reporte|documento|pdf|excel|muestra|dame|hazme|quiero)\b", t) is False and len(t.split()) <= 8)))

    # Evitar capturar "pon el grafico en rojo" (color) como tipo.
    if cambio_tipo:
        # si el color es explícito y NO hay palabra de tipo de gráfico, no tocar.
        if colores_editar and not _re.search(r"\b(?:linea\w*|lineal|barras?|torta|pastel|pie|circular|dona|donut)\b", t):
            cambio_tipo = False
            pide_tipo = ""

    if not cambio_tipo and not es_cambio_docs:
        return None

    # Solo soportamos regeneración completa para reportes de ventas con meta.
    if clave != "ventas" or not meta.get("inicio") or not meta.get("fin"):
        # Para otros tipos, al menos soportar cambio de tipo de gráfico en el payload.
        if cambio_tipo and datos.get("grafico"):
            g = dict(datos.get("grafico") or {})
            g["tipo"] = pide_tipo
            datos["grafico"] = g
            datos["tipo_grafico"] = pide_tipo
            estado["datos"] = datos
            estado["esperando"] = ""
            if colores_editar:
                estado["color_grafico"] = color_grafico
                estado["color_grafico_2"] = color_grafico_2
            _pdf_edit_guardar_estado(user, estado)
            _nombre = str(estado.get("nombre") or estado.get("titulo") or "tu reporte").strip()
            etiqueta = _etiqueta_tipo_grafico(pide_tipo)
            if colores_editar:
                etiqueta += f" ({', '.join(colores_editar)})"
            return _responder_edicion_pdf(
                user, estado,
                mensaje=f"Listo, cambié el gráfico de **{_nombre}** a {etiqueta}.",
                color_grafico=color_grafico, color_grafico_2=color_grafico_2)
        return None

    # Re-generar reporte de ventas con filtros reales desde DB.
    from datetime import date as _date
    from .documentos import _cfg_reporte
    context = {
        "sucursal_id": meta.get("sucursal_id"),
        "sucursal_nombre": meta.get("sucursal_nombre") or datos.get("sucursal") or "",
        "is_admin": bool(meta.get("is_admin")),
        "user_id": getattr(user, "id", None),
    }
    # Si no hay sucursal_id guardada, intentar obtener contexto real.
    if not context.get("sucursal_id") and not context.get("is_admin"):
        try:
            from ..services import get_user_context as _get_user_context
            _ctx_real = _get_user_context(user) or {}
            context.update({k: _ctx_real.get(k) for k in ("sucursal_id", "sucursal_nombre", "is_admin", "user_id") if _ctx_real.get(k) is not None})
        except Exception:
            pass
    try:
        inicio = _date.fromisoformat(str(meta.get("inicio"))[:10])
        fin = _date.fromisoformat(str(meta.get("fin"))[:10])
    except Exception:
        return None

    docs_actual = tuple(meta.get("docs") or ("FAC", "BOL"))
    docs_nuevo = tuple(cambio_docs) if es_cambio_docs else docs_actual
    tipo_actual = str(meta.get("tipo_grafico") or datos.get("tipo_grafico") or "barras")
    tipo_nuevo = pide_tipo if cambio_tipo else tipo_actual
    etiqueta = str(meta.get("etiqueta") or "")

    try:
        cfg = _cfg_reporte("ventas", context, inicio, fin, etiqueta, 500,
                           tipo_nuevo, pregunta=str(datos.get("pregunta") or ""), docs=docs_nuevo)
    except Exception:
        logger.exception("edición: no se pudo regenerar reporte de ventas")
        return _resp_edicion_texto("No pude aplicar ese cambio al reporte. ¿Lo intentamos de nuevo?", "¿Lo intentamos de nuevo?")

    datos_nuevos = dict(cfg.get("datos_pdf") or {})
    # conservar color actual, o aplicar el que vino en la misma frase
    estado["datos"] = datos_nuevos
    estado["titulo"] = str(cfg.get("nombre") or estado.get("titulo") or "Reporte")
    estado["nombre"] = str(cfg.get("nombre") or estado.get("nombre") or "Reporte")
    estado["esperando"] = ""
    if colores_editar:
        estado["color_grafico"] = color_grafico
        estado["color_grafico_2"] = color_grafico_2
    _pdf_edit_guardar_estado(user, estado)

    tipo_final = str(cfg.get("tipo_grafico") or tipo_nuevo or "barras")
    partes = []
    if es_cambio_docs:
        partes.append(_etiqueta_docs(docs_nuevo))
    if cambio_tipo:
        etiqueta_tipo = _etiqueta_tipo_grafico(tipo_final)
        if colores_editar:
            etiqueta_tipo += f" ({', '.join(colores_editar)})"
        partes.append(f"gráfico en {etiqueta_tipo}")
    detalle = " y ".join(partes) if partes else "el reporte"
    msg = f"Listo, actualicé **{estado['nombre']}**: {detalle}."
    aviso = str(cfg.get("aviso_grafico") or "")
    if aviso:
        msg += f" {aviso}"
    return _responder_edicion_pdf(
        user, estado, mensaje=msg,
        color_grafico=color_grafico, color_grafico_2=color_grafico_2)


def _etiqueta_docs(docs: tuple) -> str:
    docs = tuple(docs or ("FAC", "BOL"))
    if docs == ("FAC",):
        return "solo facturas"
    if docs == ("BOL",):
        return "solo boletas"
    return "facturas y boletas"


def _etiqueta_tipo_grafico(tipo: str) -> str:
    if tipo == "linea":
        return "líneas"
    if tipo == "torta":
        return "torta"
    return "barras"


def _procesar_edicion_pdf_chat(user: User, pregunta: str,
                               contexto: dict) -> dict | None:
    """Edita título/color del último PDF generado. Devuelve None si no aplica."""
    texto = str(pregunta or "").strip()
    normal = _qt(texto).lower()
    pendiente = str((contexto or {}).get("pregunta_pendiente") or "")
    estado = _pdf_edit_leer_estado(contexto, getattr(user, "id", None))
    if not estado:
        return None
    # Caso normal: estamos en modo edición.
    # Caso issue 3: hubo una consulta intermedia y se perdió el pendiente,
    # pero el documento generado sigue en contexto; si el mensaje es un comando
    # explícito de edición de ese documento, lo aplicamos igual.
    _rename_explicito = bool(_RE_RENOMBRAR_DOC.match(texto))
    if pendiente != _PDF_EDIT_PENDIENTE:
        if not (_rename_explicito or _RE_EDIT_CMD_DOC.search(normal)):
            return None
        # Un renombrado explícito tiene prioridad sobre pendientes ajenos
        # (resultado_ofrecido, doc_confirmar, etc.) porque el usuario pide
        # renombrar el último documento generado; no debemos abrir el menú.
        if (not _rename_explicito) and pendiente and pendiente not in ("", "pdf_editar"):
            return None
        # Reactivar modo edición para este documento existente.
        _pdf_edit_guardar_estado(user, estado)
    esperando = str(estado.get("esperando") or "")

    # Un tema/periodo nuevo se responde como consulta nueva: se sale del modo
    # edición antes de interpretar el mensaje como cambio de título o color.
    # Si estamos esperando el TÍTULO, el texto es el nombre y puede incluir un
    # mes («Reporte final de noviembre»): no debe descartarse como consulta.
    if esperando != "titulo" and _es_pedido_nuevo_tras_pdf(texto):
        tema = dict((contexto or {}).get("tema_activo") or {})
        tema.pop("pdf_edit", None)
        upsert_contexto(user.id, None, tema, None)
        # No borrar backup: permite renombrar el documento generado luego (issue 3).
        return None

    # Justo después de generar el PDF, «editar» es la edición del PDF (sin
    # Gemini). Fuera de ese estado sigue abriendo el wizard como antes.
    if normal in ("editar", "quiero editar"):
        estado["esperando"] = "opcion"
        _pdf_edit_guardar_estado(user, estado)
        return _resp_edicion_texto(_PDF_MENU_EDITAR, pregunta="")

    if esperando == "opcion":
        elegida = _re.fullmatch(
            r"\s*(?:el\s+|la\s+|opcion\s+|numero\s+|d\s*|#\s*)?([12])\s*\)?\s*[.]?\s*",
            normal)
        if elegida:
            cual = elegida.group(1)
        elif "titulo" in normal:
            cual = "1"
        elif "color" in normal:
            cual = "2"
        elif normal in _AFIRMATIVAS_RESULTADO or _re.fullmatch(
                r"\s*(?:d\s*|#\s*)?[3-9]\s*\)?\s*[.]?\s*", normal):
            return _resp_edicion_texto(_PDF_MENU_EDITAR, pregunta="")
        else:
            cual = ""
        if cual == "1":
            estado["esperando"] = "titulo"
            _pdf_edit_guardar_estado(user, estado)
            return _resp_edicion_texto("¿Qué título quieres?")
        if cual == "2":
            estado["esperando"] = "color"
            _pdf_edit_guardar_estado(user, estado)
            return _resp_edicion_texto(_pdf_edit_menu_color(estado),
                                       "¿Cuál quieres?")

    if esperando == "titulo":
        return _responder_edicion_pdf(
            user, estado, titulo=texto,
            mensaje="Listo, cambié el título.")

    if esperando == "color":
        valor, nombre = _pdf_edit_resolver_color(texto, estado.get("color"))
        if valor is None:
            return _resp_edicion_texto(_pdf_edit_menu_color(estado),
                                       "¿Cuál quieres?")
        return _responder_edicion_pdf(
            user, estado, color=valor,
            mensaje=f"Listo, cambié el color a {nombre.lower()}.")

    if esperando == "color_grafico":
        colores = _pdf_edit_extraer_colores(texto)
        if not colores:
            return _resp_edicion_texto(
                "¿Qué color quieres para el gráfico? Puedes decir uno "
                "(ej. azul) o dos (ej. rojo y verde).")
        return _responder_edicion_pdf_grafico(user, estado, colores)

    if esperando == "menu_general":
        elegida = _re.fullmatch(r"\s*(?:d\s*|#\s*)?([1-4])\s*\)?\s*[.]?\s*", normal)
        if elegida:
            cual = elegida.group(1)
            if cual == "1":
                estado["esperando"] = "titulo"
                _pdf_edit_guardar_estado(user, estado)
                return _resp_edicion_texto("¿Qué título quieres?")
            if cual == "2":
                estado["esperando"] = "color"
                _pdf_edit_guardar_estado(user, estado)
                return _resp_edicion_texto(_pdf_edit_menu_color(estado),
                                           "¿Cuál quieres?")
            _cols = _pdf_edit_cols_reales(estado.get("datos") or {})
            _disponibles = _cols_disponibles_msg(_cols)
            if cual == "3":
                return _resp_edicion_texto(
                    "Puedo agregar o quitar columnas que existan en los datos"
                    + (f": {_disponibles}." if _disponibles else "."),
                    pregunta="")
            return _resp_edicion_texto(
                "Puedo ordenar por una columna del reporte, por ejemplo "
                "«ordena por total de mayor a menor» o «ordena por fecha».",
                pregunta="")

    # El «1» suelto tras «Listo. Generé…» abre el menú de edición. Otros
    # números siguen su flujo anterior (p. ej. la opción 2 del menú de
    # documentos) para no romper las secuencias ya existentes.
    if not esperando and _re.fullmatch(r"\s*(?:d\s*|#\s*)?1\s*\)?\s*[.]?\s*",
                                       normal):
        estado["esperando"] = "menu_general"
        _pdf_edit_guardar_estado(user, estado)
        return _resp_edicion_texto(_PDF_MENU_GENERAL, pregunta="")

    # Edición de columnas/orden por chat (mismos datos reales).
    resp_cols = _pdf_edit_aplicar_cambio_columnas(user, estado, texto)
    if resp_cols is not None:
        return resp_cols

    titulo = _pdf_edit_extraer_titulo(texto)
    if titulo == "":
        estado["esperando"] = "titulo"
        _pdf_edit_guardar_estado(user, estado)
        return _resp_edicion_texto("¿Qué título quieres?")

    if titulo is not None:
        return _responder_edicion_pdf(
            user, estado, titulo=titulo,
            mensaje="Listo, cambié el título.")

    # Cambio de tipo de gráfico (líneas/barras/torta) o filtro de comprobante
    # sobre el reporte ya generado. Se aplica antes de interpretar como color.
    resp_tipo = _pdf_edit_aplicar_cambio_reporte(user, estado, texto)
    if resp_tipo is not None:
        return resp_tipo

    # Color SOLO del gráfico: «el gráfico en verde», «solo las barras en rojo».
    # No toca cabecera, tarjetas ni tabla.
    if _pdf_edit_es_color_solo_grafico(texto):
        colores = _pdf_edit_extraer_colores(texto)
        if colores:
            return _responder_edicion_pdf_grafico(user, estado, colores)
        estado["esperando"] = "color_grafico"
        _pdf_edit_guardar_estado(user, estado)
        return _resp_edicion_texto(
            "¿Qué color quieres para el gráfico? Puedes decir uno (ej. azul) "
            "o dos (ej. rojo y verde).")

    # Un número suelto NO cambia el color: solo se acepta dentro del menú de
    # color (esperando == "color") o con un color escrito explícitamente.
    if _pdf_edit_color_explicito(texto):
        valor, nombre = _pdf_edit_resolver_color(texto, estado.get("color"))
        if valor is not None:
            return _responder_edicion_pdf(
                user, estado, color=valor,
                mensaje=f"Listo, cambié el color a {nombre.lower()}.")

    if "color" in normal:
        estado["esperando"] = "color"
        _pdf_edit_guardar_estado(user, estado)
        return _resp_edicion_texto(_pdf_edit_menu_color(estado), "¿Cuál quieres?")

    # Lo que no se puede cambiar: responder antes de cualquier regeneración.
    if _re.search(
            r"\b(numeros?|cifras?|valores?|montos?|filas?|"
            r"fechas?|grafic\w*|datos?)\b", normal):
        return _resp_edicion_texto(_PDF_SOLO_TITULO_COLOR, _PDF_PREGUNTA_EDITAR)

    if _re.search(r"\b(cambia|cambiar|pon|ponle|agrega|quita|modifica)\b", normal):
        return _resp_edicion_texto(_PDF_SOLO_TITULO_COLOR, _PDF_PREGUNTA_EDITAR)
    if normal in _AFIRMATIVAS_RESULTADO:
        return _resp_edicion_texto(_PDF_PREGUNTA_EDITAR)

    # Nueva consulta: se libera el estado y continúa el flujo normal.
    tema = dict((contexto or {}).get("tema_activo") or {})
    tema.pop("pdf_edit", None)
    upsert_contexto(user.id, None, tema, None)
    _pdf_edit_backup_clear(user.id)
    return None


def _responder_edicion_pdf_grafico(user: User, estado: dict,
                                   colores: list) -> dict:
    """Cambia solo el color del gráfico, sin tocar el resto del documento."""
    mapa = {
        "azul": "azul", "verde": "verde", "rojo": "rojo",
        "naranja": "naranja", "gris": "gris", "celeste": "#3b82c4",
        "amarillo": "#d4a017", "morado": "#7c5cbf", "negro": "#374151",
        "rosado": "#d96c9a",
    }
    c1 = mapa.get(colores[0], colores[0])
    c2 = mapa.get(colores[1], colores[1]) if len(colores) > 1 else None
    estado["color_grafico"] = c1
    estado["color_grafico_2"] = c2
    estado["esperando"] = ""
    _pdf_edit_guardar_estado(user, estado)
    if c2:
        mensaje = (f"Listo, cambié el color del gráfico a "
                   f"{colores[0]} y {colores[1]}.")
    else:
        mensaje = f"Listo, cambié el color del gráfico a {colores[0]}."
    return _responder_edicion_pdf(
        user, estado, mensaje, color_grafico=c1, color_grafico_2=c2)


def _responder_edicion_pdf(user: User, estado: dict, mensaje: str,
                           titulo: str = None, color: str = None,
                           color_grafico=None, color_grafico_2=None) -> dict:
    # El nombre del documento es el que vio el usuario al generarlo; se usa
    # también en los PDF creados por los flujos anteriores.
    _nombre = str(estado.get("nombre") or estado.get("titulo") or "").strip()
    _nombre_final = str(titulo or _nombre).strip()
    if _nombre_final and "**" not in mensaje:
        if mensaje.startswith("Listo, cambié el color a"):
            _valor = mensaje.rsplit(" a ", 1)[-1]
            mensaje = f"Listo, cambié el color de **{_nombre_final}** a {_valor}"
        elif mensaje.startswith("Listo, cambié el título."):
            mensaje = f"Listo, cambié el título a **{_nombre_final}**."
    try:
        generado = _pdf_edit_regenerar(
            user, estado, titulo, color,
            color_grafico=color_grafico,
            color_grafico_2=color_grafico_2)
    except Exception:
        logger.exception("edición: falló la regeneración")
        return _resp_edicion_texto(
            "No pude regenerar el documento con ese cambio. ¿Lo intentamos de nuevo?",
            "¿Lo intentamos de nuevo?")
    return {
        "success": True,
        "tipo_respuesta": "reporte_generado",
        "_pdf_edit_respuesta": True,
        "respuesta": mensaje,
        "pregunta": _PDF_PREGUNTA_EDITAR,
        "mostrar": "texto",
        "mostrar_tabla": False,
        "puede_generar_reporte": False,
        "columnas": [], "filas": [], "total_filas": 0,
        "totales": {}, "tiene_grafico": False,
        "titulo": generado["titulo"],
        "pdf_url": (generado["archivo"] or {}).get("url") or "",
        "pdf_nombre": (generado["archivo"] or {}).get("filename") or "",
        "excel_url": (generado["excel"] or {}).get("url") or "",
        "excel_nombre": (generado["excel"] or {}).get("filename") or "",
        "log_id": generado.get("log_id"),
    }


_RE_COMO_EDITAR_DOC = _re.compile(
    r"\b(?:como|c[oó]mo)\s+(?:puedo|podr[ií]a|podria)\s+editar\b|"
    r"\beditar\s+(?:el\s+)?(?:documento|reporte|pdf)\b",
    _re.IGNORECASE,
)


def _respuesta_como_editar_documento(contexto: dict) -> dict:
    """Guía al usuario para editar; distingue si ya generó un documento."""
    estado = _pdf_edit_leer_estado(contexto)
    nombre = str((estado or {}).get("nombre")
                 or (estado or {}).get("titulo") or "").strip()
    if nombre:
        cuerpo = (
            f"Puedes editar **{nombre}** escribiendo, por ejemplo:\n"
            " • «cambia el título a Ventas de noviembre»\n"
            " • «cambia el color a verde»\n"
            "También puedo agregar o quitar el gráfico si me lo pides.\n"
            "¿Qué quieres cambiar?"
        )
    else:
        cuerpo = (
            "Todavía no has generado ningún documento. Cuando me pidas uno, "
            "por ejemplo «un reporte de ventas de octubre en PDF», podré "
            "cambiarle el título y el color.\n"
            "¿Quieres que generemos uno?"
        )
    resp = _resp_vaga(cuerpo)
    resp.update({
        "success": True, "tipo_respuesta": "ayuda_edicion",
        "respuesta": cuerpo, "titulo": "Cómo editar el documento",
        "pregunta": ("¿Qué quieres cambiar?" if nombre
                     else "¿Quieres que generemos uno?"),
        "mostrar": "texto", "_texto_literal": True,
        "columnas": [], "filas": [], "total_filas": 0, "totales": {},
        "puede_generar_reporte": False,
    })
    return resp


_PDF_EDIT_PENDIENTE = "pdf_editar"


_PDF_PREGUNTA_EDITAR = PREGUNTA_FINAL_DOCUMENTO


_PDF_MENU_GENERAL = (
    "¿Qué quieres cambiar del documento? 1. Título 2. Color 3. Columnas 4. Orden")


_PDF_SOLO_TITULO_COLOR = (
    "Por ahora solo puedo cambiar el título y el color principal del PDF.")


_PDF_MENU_EDITAR = (
    "¿Qué quieres cambiar del PDF? 1. Título  2. Color "
    "(acepta número, texto o typo)")


_PDF_OPCIONES_COLOR = (
    ("azul", "Azul"), ("verde", "Verde"), ("rojo", "Rojo"),
    ("naranja", "Naranja"), ("gris", "Gris"))


_PDF_TIPOS_TITULO_COLOR = {
    "azul": "azul", "azult": "azul", "asul": "azul",
    "verde": "verde", "berde": "verde", "verd": "verde",
    "rojo": "rojo", "rrojo": "rojo", "royo": "rojo",
    "naranja": "naranja", "narnaja": "naranja", "naranj": "naranja",
    "gris": "gris", "griss": "gris", "gray": "gris",
}


_PDF_MONEDA_CLAVES = (
    "total", "monto", "importe", "igv", "precio", "subtotal", "comprado",
    "vendido", "pagar",
)


_PDF_CANTIDAD_CLAVES = (
    "cantidad", "unidades", "comprobantes", "compras", "ventas", "productos",
)


_RE_NUEVO_PEDIDO_TRAS_PDF = _re.compile(
    r"\b(?:ventas?|vend\w*|compras?|clientes?|inventario|productos?|"
    r"cobran\w*|cobra\w*|credito|cr[eé]dito|facturas?|boletas?|"
    r"hoy|ayer|esta\s+semana|semana\s+pasada|este\s+mes|mes\s+pasado|"
    r"este\s+a[nñ]o|anio\s+pasado|ene\w*|feb\w*|mar\w*|abr\w*|may\w*|"
    r"jun\w*|jul\w*|ago\w*|sep\w*|set\w*|oct\w*|nov\w*|dic\w*)\b",
    _re.IGNORECASE,
)


_RE_EDICION_PDF_CHAT = _re.compile(
    r"\b(?:editar|cambia|cambiar|ponle|poner|pon|agrega|agregar|quita|"
    r"quitar|modifica|modificar|titulo|color|ordena|ordenar|orden|"
    r"columna|columnas|comprobante|serie|numero|n[uú]mero|codigo|c[oó]digo|"
    r"cliente|ruc|dni|estado|igv|subtotal|facturas?|boletas?|"
    r"solo\s+muestre|muestre)\b",
    _re.IGNORECASE,
)
