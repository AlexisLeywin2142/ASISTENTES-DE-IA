"""Funciones auxiliares puras: serialización, extracción de pendiente, ranking y tarjetas."""
from __future__ import annotations

import re as _re_h
from datetime import datetime, date
from decimal import Decimal

from .periodos import _qt, _detectar_periodo_simple

# ── Detección de límite pedido por el usuario ─────────────────────────────────
_RE_LIMITE_PEDIDO = _re_h.compile(
    r"\b(?:los?|top|primeros?|dame|mu[eé]strame)\s+(\d{1,2})\b"
    r"|\b(\d{1,2})\s+(?:productos?d?|clientes?|proveedores?|vendedores?|primeros?)\b",
    _re_h.IGNORECASE,
)

# Ranking en singular («el producto más vendido», «el cliente que más compró»)
# pide una sola fila; sin cifra explícita se asumía el límite por defecto (10).
_RE_LIMITE_SINGULAR = _re_h.compile(
    r"\b(?:el|la)\s+(?:producto|art[ií]culo|client[ea]|proveedor|vendedor[a]?)\b"
    r"[^.?!\n]{0,40}\b(?:mas|m[aá]s)\s+(?:vendid\w*|comprad\w*|compr\w*)\b"
    r"|\b(?:producto|art[ií]culo|client[ea]|proveedor|vendedor[a]?)\s+"
    r"(?:mas|m[aá]s)\s+(?:vendid\w*|comprad\w*|compr\w*)\b"
    r"|\b(?:el|la)\s+mejor\s+(?:producto|art[ií]culo|client[ea]|proveedor|vendedor[a]?)\b"
    # Singular sin sustantivo explícito: "el mas vendido", "la mas vendida",
    # "el mejor", "la mejor" — se usan en seguimiento ("y el mas vendido?")
    r"|\b(?:el|la)\s+m[aá]s\s+(?:vendid\w*|comprad\w*|compr\w*)\b"
    r"|\bel\s+mejor\b|\bla\s+mejor\b",
    _re_h.IGNORECASE,
)


def _detectar_limite_pedido(texto: str) -> int | None:
    """Detecta 'los 20', 'top 15', '20 productos' → int (máx 50); None si no hay.

    El singular («el producto más vendido») devuelve 1: el usuario quiere el
    primero, no el top 10 por defecto.
    """
    _t = _qt(texto or "")
    m = _RE_LIMITE_PEDIDO.search(_t)
    if m:
        n = int(m.group(1) or m.group(2))
        return min(n, 50)
    if _RE_LIMITE_SINGULAR.search(_t):
        return 1
    return None


# ── Lista de ranking compacta ─────────────────────────────────────────────────

def _fecha_ddmmaaaa(valor) -> str:
    """Fecha para mostrar siempre como dd/mm/yyyy (sin ISO en la interfaz)."""
    if not valor:
        return ""
    texto = str(valor).strip()
    try:
        return date.fromisoformat(texto[:10]).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return texto


def _construir_lista_ranking(titulo: str, cabecera: list,
                              filas_data: list, total_real: int = 0) -> dict | None:
    """Construye el payload lista_ranking para el frontend.

    filas_data: lista de listas [nombre, val1, val2…] (sin número de orden).
    Retorna {titulo, cabecera (con N.º prepended), filas, nota}.
    """
    if not filas_data:
        return None
    filas = [[str(i + 1)] + [str(v) for v in row] for i, row in enumerate(filas_data)]
    nota = (f"Solo {total_real} disponibles" if total_real and total_real < len(filas_data)
            else "")
    return {
        "titulo": titulo,
        "cabecera": ["N.º"] + list(cabecera),
        "filas": filas,
        "nota": nota,
    }


# ── Tarjetas de resumen ───────────────────────────────────────────────────────

def _construir_tarjetas(categoria: str, columnas: list,
                         filas: list, totales: dict,
                         context: dict | None = None) -> list:
    """
    Construye tarjetas de resumen para inventario, ventas, clientes, cobranzas.
    Retorna lista de {etiqueta, valor, tono} o [] si no aplica.
    """
    if not filas and not totales:
        return []
    _cl = [str(c).lower() for c in (columnas or [])]

    def _fs(v):
        try:
            return f"S/ {float(v):,.2f}"
        except (TypeError, ValueError):
            return str(v or "—")

    def _fn(v):
        try:
            return f"{int(float(v)):,}"
        except (TypeError, ValueError):
            return str(v or "—")

    def _num(v):
        """Valor numérico tolerante: un texto como «Factura» suma 0, no revienta."""
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0

    tarjetas: list = []

    if categoria in ("inventario", "productos") and any(
            k in c for c in _cl for k in ("vendid", "cantidad")) and not any(
            "stock" in c for c in _cl):
        # Ranking de productos VENDIDOS: nunca se etiqueta como catálogo.
        _idx_cant = next((i for i, c in enumerate(_cl)
                          if "cantidad" in c or "unidad" in c), -1)
        _idx_monto = next((i for i, c in enumerate(_cl)
                           if any(k in c for k in ("monto", "total", "importe"))), -1)
        tarjetas.append({"etiqueta": "Productos vendidos",
                         "valor": _fn(len(filas)), "tono": "naranja"})
        if _idx_cant >= 0:
            _u = sum(float(f[_idx_cant] or 0) for f in filas
                     if len(f) > _idx_cant)
            tarjetas.append({"etiqueta": "Unidades vendidas",
                             "valor": _fn(_u), "tono": "verde"})
        if _idx_monto >= 0:
            _m = sum(float(f[_idx_monto] or 0) for f in filas
                     if len(f) > _idx_monto)
            tarjetas.append({"etiqueta": "Total vendido",
                             "valor": _fs(_m), "tono": "azul"})
        return tarjetas

    if categoria == "inventario":
        _idx_stock = next((i for i, c in enumerate(_cl)
                           if "stock" in c or "saldo" in c), -1)
        _idx_precio = next((i for i, c in enumerate(_cl)
                            if "precio" in c or "valvta" in c), -1)
        _idx_valor = next((i for i, c in enumerate(_cl) if "valor" in c), -1)

        # Valor del inventario
        if _idx_valor >= 0 and columnas:
            _v = totales.get(columnas[_idx_valor]) or sum(
                float(f[_idx_valor] or 0) for f in filas if len(f) > _idx_valor)
            tarjetas.append({"etiqueta": "Valor del inventario", "valor": _fs(_v), "tono": "azul"})
        elif _idx_stock >= 0 and _idx_precio >= 0:
            _v = sum(float(f[_idx_stock] or 0) * float(f[_idx_precio] or 0)
                     for f in filas if len(f) > max(_idx_stock, _idx_precio))
            tarjetas.append({"etiqueta": "Valor del inventario", "valor": _fs(_v), "tono": "azul"})

        if _idx_stock >= 0:
            _u = sum(float(f[_idx_stock] or 0) for f in filas if len(f) > _idx_stock)
            tarjetas.append({"etiqueta": "Unidades en stock", "valor": _fn(_u), "tono": "verde"})

        tarjetas.append({"etiqueta": "Productos registrados", "valor": _fn(len(filas)), "tono": "naranja"})

    elif categoria in ("financiero", "ventas"):
        _idx_total = next((i for i, c in enumerate(_cl)
                           if "total" in c and "vendido" in c), -1)
        if _idx_total < 0:
            _idx_total = next((i for i, c in enumerate(_cl) if "total" in c), -1)
        _idx_comp = next((i for i, c in enumerate(_cl)
                          if "comprobante" in c or "cantidad_comp" in c), -1)
        _idx_dia = next((i for i, c in enumerate(_cl)
                         if "fecha" in c or c in ("dia", "fecha_emision")), -1)

        def _clave_dia(valor):
            texto = str(valor or "").strip()[:10]
            try:
                return date.fromisoformat(texto).isoformat()
            except (TypeError, ValueError):
                pass
            try:
                dia, mes, anio = texto.split("/")
                return date(int(anio), int(mes), int(dia)).isoformat()
            except (TypeError, ValueError):
                return texto

        _dias = {}
        for f in filas:
            if _idx_dia < 0 or len(f) <= _idx_dia:
                continue
            _clave = _clave_dia(f[_idx_dia])
            if not _clave:
                continue
            _monto = (_num(f[_idx_total])
                      if _idx_total >= 0 and len(f) > _idx_total else 0.0)
            _dias[_clave] = _dias.get(_clave, 0.0) + _monto

        # Filas agrupadas por mes ("Dic 2025", columna «periodo»): la tarjeta
        # debe contar MESES con ventas, no confundir 12 filas con 12 días.
        _es_mensual = False
        if filas:
            _primera = str(filas[0][0] if filas[0] else "").strip()
            _es_mensual = bool(
                _re_h.match(r"^[A-Za-zÁÉÍÓÚáéíóúñ]{3,}\s+\d{4}$", _primera)
                or any("periodo" in c for c in _cl))

        if _idx_total >= 0 and columnas:
            _tv = totales.get(columnas[_idx_total]) or sum(
                _num(f[_idx_total]) for f in filas if len(f) > _idx_total)
            tarjetas.append({"etiqueta": "Total vendido", "valor": _fs(_tv), "tono": "azul"})
        if _idx_comp >= 0:
            # La columna puede llamarse «tipo_comprobante» y traer texto
            # («Factura»/«Boleta»): en ese caso cada fila ES un comprobante.
            try:
                _nc = sum(int(_num(f[_idx_comp])) for f in filas if len(f) > _idx_comp)
            except (TypeError, ValueError):
                _nc = len(filas)
        elif any(k in c for c in _cl for k in ("documen", "serie", "numero")):
            # Cada fila es un comprobante (FAC/BOL), no un día.
            _nc = len(filas)
        else:
            _nc = 0
        if _nc:
            tarjetas.append({"etiqueta": "Comprobantes", "valor": _fn(_nc), "tono": "verde"})
        if _es_mensual:
            _meses = {str(f[0]).strip() for f in filas
                      if f and str(f[0]).strip()}
            tarjetas.append({"etiqueta": "Meses con ventas",
                             "valor": _fn(len(_meses)), "tono": "naranja"})
            if len(filas) > 1 and _idx_total >= 0:
                _mejor_mes = max(
                    filas,
                    key=lambda f: _num(f[_idx_total]) if len(f) > _idx_total else 0)
                tarjetas.append({
                    "etiqueta": "Mejor mes",
                    "valor": (f"{str(_mejor_mes[0]).strip()} · "
                              f"{_fs(_num(_mejor_mes[_idx_total]))}"),
                    "tono": "azul",
                })
        else:
            tarjetas.append({
                "etiqueta": "Días con ventas",
                "valor": _fn(len(_dias) if _dias else len(filas)), "tono": "naranja",
            })
            if len(_dias) > 1:
                _mejor = max(_dias.items(), key=lambda kv: kv[1])
                try:
                    _mejor_txt = date.fromisoformat(_mejor[0]).strftime("%d/%m/%Y")
                except (TypeError, ValueError):
                    _mejor_txt = _mejor[0]
                tarjetas.append({"etiqueta": "Mejor día",
                                 "valor": f"{_mejor_txt} · {_fs(_mejor[1])}", "tono": "azul"})

    elif categoria == "clientes_nuevos":
        # "fecha_primera_compra" también contiene "compra": buscar primero el
        # monto explícito para no intentar sumar fechas como si fueran números.
        _idx_monto = next((i for i, c in enumerate(_cl) if "monto" in c), -1)
        if _idx_monto < 0:
            _idx_monto = next((i for i, c in enumerate(_cl)
                               if "total" in c and "periodo" not in c), -1)
        if _idx_monto < 0:
            _idx_monto = next((i for i, c in enumerate(_cl)
                               if "compra" in c and "fecha" not in c), -1)
        tarjetas.append({"etiqueta": "Nuevos clientes", "valor": _fn(len(filas)), "tono": "azul"})
        if _idx_monto >= 0:
            try:
                _m = sum(float(f[_idx_monto] or 0) for f in filas if len(f) > _idx_monto)
            except (TypeError, ValueError):
                _m = 0
            tarjetas.append({"etiqueta": "Monto primera compra", "valor": _fs(_m), "tono": "verde"})

    elif categoria in ("cobranzas", "creditos"):
        _idx_saldo = next((i for i, c in enumerate(_cl)
                           if "saldo" in c or "deuda" in c or "monto" in c), -1)
        tarjetas.append({"etiqueta": "Clientes con deuda", "valor": _fn(len(filas)), "tono": "rojo"})
        if _idx_saldo >= 0:
            _d = sum(float(f[_idx_saldo] or 0) for f in filas if len(f) > _idx_saldo)
            tarjetas.append({"etiqueta": "Total por cobrar", "valor": _fs(_d), "tono": "naranja"})

    elif categoria == "compras":
        # Bug2: detectar correctamente columna de DINERO vs columna de CANTIDAD
        # Buscar columna de cantidad/conteo primero
        _idx_cant_c = next((i for i, c in enumerate(_cl)
                            if any(k in c for k in ("cantidad", "num_", "nro",
                                                    "n_compras", "num_compras"))), -1)
        # Columna de dinero: monto/importe primero, luego total compuesto, luego bare "total"
        _idx_monto_c = next((i for i, c in enumerate(_cl)
                             if any(k in c for k in ("monto", "importe"))), -1)
        if _idx_monto_c < 0:
            _idx_monto_c = next((i for i, c in enumerate(_cl)
                                 if "total" in c and "sub" not in c and c != "total"), -1)
        _idx_tot_bare = next((i for i, c in enumerate(_cl) if c == "total"), -1)
        if _idx_monto_c < 0:
            _idx_monto_c = _idx_tot_bare if _idx_tot_bare >= 0 else next(
                (i for i, c in enumerate(_cl) if "total" in c), -1)
        # Si bare "total" NO es la columna de dinero, puede ser conteo
        if _idx_cant_c < 0 and _idx_monto_c != _idx_tot_bare and _idx_tot_bare >= 0:
            _idx_cant_c = _idx_tot_bare
        if _idx_monto_c >= 0:
            _tc = totales.get(columnas[_idx_monto_c]) if columnas else None
            if _tc is None:
                _tc = sum(_num(f[_idx_monto_c]) for f in filas if len(f) > _idx_monto_c)
            tarjetas.append({"etiqueta": "Total comprado", "valor": _fs(_tc), "tono": "azul"})
        if _idx_cant_c >= 0:
            _nc_c = int(sum(_num(f[_idx_cant_c]) for f in filas if len(f) > _idx_cant_c))
            tarjetas.append({"etiqueta": "N.\u00b0 facturas", "valor": _fn(_nc_c), "tono": "verde"})
        else:
            tarjetas.append({"etiqueta": "N.\u00b0 facturas", "valor": _fn(len(filas)), "tono": "verde"})

    return tarjetas


def alinear_tabla(columnas: list, columnas_fuente: list, filas: list,
                  total=None):
    """Proyecta filas al orden EXACTO de las columnas visibles.

    Evita que el PDF reciba celdas de columnas ocultas: si la tabla visible
    tiene 5 columnas, cada fila se recorta/proyecta a esas 5 en el mismo orden.
    Devuelve ``(filas, total)``.
    """
    cols = [str(c) for c in (columnas or [])]
    if not cols:
        return [list(f or []) for f in (filas or [])], (
            list(total) if total is not None else None)

    def _norm(valor) -> str:
        return _qt(str(valor or "")).lower().strip()

    fuente = [str(c) for c in (columnas_fuente or [])]
    if (len(fuente) == len(cols)
            and all(_norm(a) == _norm(b) for a, b in zip(fuente, cols))):
        indices = list(range(len(cols)))
    else:
        mapa: dict = {}
        for i, c in enumerate(fuente):
            mapa.setdefault(_norm(c), i)
        indices = [mapa.get(_norm(c)) for c in cols]
        if any(i is None for i in indices):
            # Sin fuente fiable: recortar por posición (las columnas visibles
            # siempre son un prefijo/orden de la tabla original).
            indices = list(range(len(cols)))

    def _recortar(fila, es_total: bool = False):
        celdas = list(fila or [])
        salida = [
            celdas[i] if i is not None and 0 <= i < len(celdas) else ""
            for i in indices
        ]
        if es_total and salida:
            salida[0] = "TOTAL"
        return salida

    filas_out = [_recortar(f) for f in (filas or [])]
    total_out = _recortar(total, True) if total is not None else None
    return filas_out, total_out


def serialize_cell_value(val):
    """
    Serializa tipos Decimal, Date y DateTime para compatibilidad JSON.
    """
    if val is None:
        return ""
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    return val


def _ids_y_rucs_desde_pendiente(pendiente: dict):
    ids, rucs = [], []
    for _v in (pendiente.get("idclientes") or []):
        try:
            ids.append(int(_v))
        except (TypeError, ValueError):
            continue
    _cols = [str(c).lower() for c in (
        pendiente.get("columnas") or pendiente.get("columnas_completas") or [])]
    _filas = pendiente.get("filas_completas") or pendiente.get("filas") or []
    _idx_id = next((i for i, c in enumerate(_cols) if "idcliente" in c), -1)
    _idx_ruc = next((i for i, c in enumerate(_cols)
                     if any(k in c for k in ("ruc", "dni", "documento", "identidad"))), -1)
    for _f in _filas:
        if _idx_id >= 0 and _idx_id < len(_f):
            try:
                ids.append(int(_f[_idx_id]))
            except (TypeError, ValueError):
                pass
        if _idx_ruc >= 0 and _idx_ruc < len(_f):
            _r = str(_f[_idx_ruc] or "").strip()
            if _r and _r.lower() not in ("none", "null"):
                rucs.append(_r)
    return list(dict.fromkeys(ids)), list(dict.fromkeys(rucs))


def _periodo_del_pendiente(pendiente: dict, tema_activo: dict | None = None,
                           pregunta: str = ""):
    _ta = tema_activo or {}
    _ini = str(pendiente.get("fecha_inicio") or _ta.get("fecha_inicio") or "")[:10]
    _fin = str(pendiente.get("fecha_fin") or _ta.get("fecha_fin") or "")[:10]
    _etq = (pendiente.get("periodo_etiqueta") or pendiente.get("periodo")
            or _ta.get("periodo_etiqueta") or _ta.get("periodo") or "")
    if not _ini or not _fin:
        _per = _detectar_periodo_simple(_qt(str(_etq or pregunta or "")).lower())
        if _per:
            _ini, _fin = _per[0].isoformat(), _per[1].isoformat()
            _etq = _etq or _per[2]
    _hoy = date.today().isoformat()
    if not _ini or not _fin:
        _hoy_date = date.today()
        _ini = date(_hoy_date.year, _hoy_date.month, 1).isoformat()
        _fin = _hoy
        _etq = _etq or "este mes"
    if _fin > _hoy:
        _fin = _hoy
    return _ini, _fin, str(_etq)


_OPCIONALES_TABLA = {
    "ventas": {
        "Vendedor":      "Quién realizó la venta",
        "RUC cliente":   "Control tributario del comprador",
        "Forma de pago": "Contado o Crédito",
        "IGV":           "Impuesto de cada comprobante",
    },
    "compras": {
        "IGV":            "Impuesto de cada compra",
        "Serie y número": "Identificador del comprobante",
    },
    "clientes": {
        "RUC":        "identificación tributaria",
        "Dirección":  "ubicación para entregas",
        "Teléfono":   "contacto",
    },
    "inventario": {
        "Stock mínimo":      "Cantidad mínima requerida",
        "Último costo":      "Último precio de compra",
        "Fecha vencimiento": "Fecha de caducidad",
    },
}


_PREGUNTA_PERIODO = "¿De qué periodo quieres consultar las ventas?"


_INTRO_OPCIONES = "Elige una opción escribiendo su número o el texto."


def _opciones_struct(items, intro=_INTRO_OPCIONES, pregunta_final=None):
    """Estructura enviada al frontend para dibujar la lista numerada."""
    return {
        "items": list(items),
        "intro": intro,
        "pregunta_final": pregunta_final or "",
    }


def _tabla_desde_opciones(items, pregunta_final=None, intro=_INTRO_OPCIONES):
    """Compatibilidad con la tarjeta de opciones que ya usaba el frontend."""
    filas = []
    for item in items:
        if isinstance(item, (list, tuple)):
            filas.append([str(item[0]), str(item[1]) if len(item) > 1 else ""])
        else:
            filas.append([str(item), ""])
    tabla = {"columnas": ["OPCIÓN", "QUÉ TE MUESTRO"], "filas": filas}
    if pregunta_final:
        tabla["pregunta_final"] = pregunta_final
    if intro:
        tabla["intro"] = intro
    return tabla


_OPTIONAL_COLS: dict = {
    "inventario": [
        {
            "key": "linea",
            "clave_fila": ["idproduct", "codigo"],
            "sql": (
                "SELECT a.idproduct, l.nombre "
                "FROM articulos a LEFT JOIN lineas l ON l.idlinea = a.idclase "
                "WHERE a.idproduct IN ({ph})"
            ),
        },
        {
            "key": "subclase",
            "clave_fila": ["idproduct", "codigo"],
            "sql": (
                "SELECT a.idproduct, s.nombre "
                "FROM articulos a LEFT JOIN subclase s ON s.idsubcla = a.idsubcla "
                "WHERE a.idproduct IN ({ph})"
            ),
        },
        {
            "key": "marca",
            "clave_fila": ["idproduct", "codigo"],
            "sql": "SELECT idproduct, marca FROM articulos WHERE idproduct IN ({ph})",
        },
        {
            "key": "precio_venta",
            "clave_fila": ["idproduct", "codigo"],
            "sql": "SELECT idproduct, valvta FROM articulos WHERE idproduct IN ({ph})",
        },
    ],
    "financiero": [
        {
            "key": "igv",
            "clave_fila": ["idfactura"],
            "sql": "SELECT idfactura, igvt FROM factura WHERE idfactura IN ({ph})",
        },
        {
            "key": "vendedor",
            "clave_fila": ["idfactura"],
            "sql": (
                "SELECT f.idfactura, p.nombre "
                "FROM factura f LEFT JOIN personal p ON p.idpersonal = f.idvende "
                "WHERE f.idfactura IN ({ph})"
            ),
        },
        {
            "key": "tipo_doc",
            "clave_fila": ["idfactura"],
            "sql": "SELECT idfactura, documen FROM factura WHERE idfactura IN ({ph})",
        },
    ],
    "compras": [
        {
            "key": "ruc_proveedor",
            "clave_fila": ["idprovee", "idproveedor"],
            "sql": "SELECT idprovee, ruc FROM proveedor WHERE idprovee IN ({ph})",
        },
        {
            "key": "telefono_proveedor",
            "clave_fila": ["idprovee", "idproveedor"],
            "sql": "SELECT idprovee, telefono FROM proveedor WHERE idprovee IN ({ph})",
        },
        {
            "key": "num_productos",
            "clave_fila": ["idcompra"],
            "sql": (
                "SELECT idcompra, COUNT(*) "
                "FROM detcompra WHERE idcompra IN ({ph}) GROUP BY idcompra"
            ),
        },
        {
            "key": "igv_compra",
            "clave_fila": ["idcompra"],
            "sql": "SELECT idcompra, igv FROM compras WHERE idcompra IN ({ph})",
        },
    ],
    "clientes": [
        {
            "key": "telefono_cliente",
            "clave_fila": ["idcliente"],
            "sql": "SELECT idcliente, telefono FROM clientes WHERE idcliente IN ({ph})",
        },
        {
            "key": "direccion_cliente",
            "clave_fila": ["idcliente"],
            "sql": "SELECT idcliente, direccion FROM clientes WHERE idcliente IN ({ph})",
        },
        {
            "key": "email_cliente",
            "clave_fila": ["idcliente"],
            "sql": "SELECT idcliente, email FROM clientes WHERE idcliente IN ({ph})",
        },
        {
            "key": "ultima_compra",
            "clave_fila": ["idcliente"],
            "sql": (
                "SELECT idcliente, MAX(fecha) "
                "FROM factura WHERE idcliente IN ({ph}) GROUP BY idcliente"
            ),
        },
        {
            "key": "num_comprobantes",
            "clave_fila": ["idcliente"],
            "sql": (
                "SELECT idcliente, COUNT(*) "
                "FROM factura WHERE idcliente IN ({ph}) GROUP BY idcliente"
            ),
        },
        {
            "key": "total_comprado",
            "clave_fila": ["idcliente"],
            "sql": (
                "SELECT idcliente, SUM(total) "
                "FROM factura WHERE idcliente IN ({ph}) GROUP BY idcliente"
            ),
        },
    ],
}
