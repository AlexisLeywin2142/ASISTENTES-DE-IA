"""Compras: detección en el reporte conversado y SQL de la vista previa.

El resto de la consulta de compras (respuesta natural, PDF, comparaciones) vive
en ``documentos.py`` y ``tipos/compras.py``. Aquí solo se concentra lo que el
flujo principal tenía escrito para compras dentro de la máquina B0–B5.
"""


def detectar_tipo_compras_b0(texto: str) -> bool:
    """Tipo «compras» en el paso B0 (confirmar reuso del tema activo)."""
    return any(w in texto for w in ("compra", "compras", "proveedor"))


def detectar_tipo_compras_b1(texto: str) -> bool:
    """Tipo «compras» en el paso B1 (elegir tipo de reporte)."""
    return any(w in texto for w in
               ("compra", "compras", "proveedor", "proveedores"))


def sql_reporte_compras(fecha_inicio, fecha_fin, cols_adicionales,
                        is_admin, sucursal_id):
    """SQL de compras para la vista previa del reporte conversado (B5).

    Devuelve ``(sql, parametros, opcionales)``. ``opcionales`` son las columnas
    que se traen aunque no se hayan elegido, para que el editor pueda mostrarlas
    después sin volver a consultar la base.
    """
    _rc_sel = [
        "DATE_FORMAT(cp.fecemi, '%%d/%%m/%%Y') AS fecha",
        "pr.razonsocial AS proveedor",
        "cp.total",
        "cp.igv AS igv",
        "CONCAT(cp.serie, '-', LPAD(cp.numero, 8, '0')) AS numero_comprobante",
    ]
    _rc_frm = ["FROM compras cp",
               "LEFT JOIN proveedor pr ON pr.idprovee = cp.idprovee"]
    _rc_whe = ["WHERE cp.estado != 'ANU'"]
    _rc_par = []
    _rc_opcionales = []
    if "igv_compra" not in cols_adicionales:
        _rc_opcionales.append("igv")
    if "serie_numero" not in cols_adicionales:
        _rc_opcionales.append("numero_comprobante")
    if fecha_inicio and fecha_fin:
        _rc_whe.append("  AND cp.fecemi BETWEEN %s AND %s")
        _rc_par += [fecha_inicio, fecha_fin]
    if not is_admin and sucursal_id:
        _rc_whe.append("  AND cp.idsucursal = %s")
        _rc_par.append(sucursal_id)
    _sql = ("SELECT " + ",\n       ".join(_rc_sel) + "\n"
            + "\n".join(_rc_frm) + "\n" + "\n".join(_rc_whe)
            + "\nORDER BY cp.fecemi ASC LIMIT 500")
    return _sql, _rc_par, _rc_opcionales
