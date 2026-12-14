"""PDF tipo Ventas: comprobantes reales del periodo con el diseño común.

Recibe SOLO datos ya calculados por el orquestador (consulta SELECT con filtro
de sucursal). No ejecuta SQL ni inventa cifras.
"""
from datetime import datetime as _dt, timedelta as _td

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

from . import base

_TIPO = "Ventas"
_AZUL_FACTURA = colors.HexColor("#2f6fb5")


def generar(datos: dict) -> dict:
    """Arma el PDF de ventas: tarjetas, gráfico por día y tabla de comprobantes."""
    ancho = A4[0] - 3 * cm
    bloques = []

    tarjetas = [t for t in (datos.get("tarjetas") or []) if t]
    if tarjetas:
        bloques += base.tarjetas(tarjetas, ancho)

    grafico = dict(datos.get("grafico") or {})
    if (not datos.get("sin_grafico") and grafico.get("etiquetas")
            and grafico.get("valores")):
        etiquetas = list(grafico["etiquetas"])
        valores = list(grafico["valores"])
        # Rellenar con 0 todos los días del periodo que no tengan ventas.
        # _d_fin se extiende hasta el fin real del periodo (p.ej. 31/10)
        # aunque el último día no tenga ventas y no esté en los datos.
        try:
            import re as _re_v
            _fmt = '%d/%m/%Y'
            _map = {_dt.strptime(str(e), _fmt).date(): float(v or 0)
                    for e, v in zip(etiquetas, valores)}
            if _map:
                _d_ini = min(_map)
                _d_fin = max(_map)
                _per = str(datos.get("periodo") or "")
                _mp = _re_v.search(
                    r'(\d{2}/\d{2}/\d{4})\s*[-\u2013]\s*(\d{2}/\d{2}/\d{4})',
                    _per)
                if _mp:
                    try:
                        _d_ini = min(_d_ini, _dt.strptime(_mp.group(1), _fmt).date())
                        _d_fin = max(_d_fin, _dt.strptime(_mp.group(2), _fmt).date())
                    except ValueError:
                        pass
                etiquetas, valores = [], []
                _d = _d_ini
                while _d <= _d_fin:
                    etiquetas.append(_d.strftime(_fmt))
                    valores.append(_map.get(_d, 0.0))
                    _d += _td(days=1)
        except (ValueError, TypeError):
            valores = list(grafico["valores"])
        # Con muchos días, el eje muestra solo dd/mm para no solapar fechas;
        # el texto «Máximo» conserva la fecha completa.
        etiquetas_eje = []
        for etiqueta in etiquetas:
            texto = str(etiqueta)
            partes = texto.split("/")
            etiquetas_eje.append("/".join(partes[:2]) if len(partes) == 3 else texto)
        _tipo_grafico = str(grafico.get("tipo") or datos.get("tipo_grafico") or "barras")
        if _tipo_grafico == "linea":
            bloques += base.grafico_linea(
                grafico.get("titulo") or "Ventas por día",
                etiquetas_eje, valores, ancho,
            )
        elif _tipo_grafico == "torta":
            _torta = dict(datos.get("grafico_torta") or {})
            if _torta.get("etiquetas") and _torta.get("valores"):
                bloques += base.grafico_torta(
                    _torta.get("titulo") or "Ventas por comprobante",
                    _torta["etiquetas"], _torta["valores"], ancho,
                    porcentajes=True)
            else:
                # Estados antiguos sin datos de torta: barras reales por día.
                bloques += base.grafico_barras(
                    grafico.get("titulo") or "Ventas por día",
                    etiquetas, valores, ancho,
                    valores_encima=True, etiquetas_eje=etiquetas_eje,
                    compact=True)
        else:
            bloques += base.grafico_barras(
                grafico.get("titulo") or "Ventas por día",
                etiquetas, valores, ancho,
                valores_encima=True, etiquetas_eje=etiquetas_eje,
                compact=True,
            )

    columnas = list(datos.get("columnas") or [])
    filas = list(datos.get("filas") or [])
    if columnas and filas:
        colores = {}
        col_tipo = None
        for i, c in enumerate(columnas):
            if str(c).strip().lower() in ("comprobante", "tipo"):
                col_tipo = i
                break
        if col_tipo is not None:
            for idx, fila in enumerate(filas, start=1):
                tipo = str(fila[col_tipo] if len(fila) > col_tipo else "").lower()
                if "factura" in tipo:
                    colores[(idx, col_tipo)] = _AZUL_FACTURA
                elif "boleta" in tipo:
                    colores[(idx, col_tipo)] = base.VERDE
        bloques += base.subtitulo("Detalle de comprobantes", compact=True)
        bloques += base.tabla(columnas, filas, ancho, datos.get("total"),
                              colores=colores, compact=True)

    conclusion = str(datos.get("conclusion") or "")
    aviso = str(datos.get("aviso_grafico") or "")
    if aviso and aviso not in conclusion:
        conclusion = f"{conclusion} {aviso}".strip()
    bloques += base.conclusion(conclusion, ancho, compact=True)

    return base.construir(
        _TIPO, datos.get("titulo") or "Reporte de ventas",
        datos.get("pregunta", ""), datos.get("sucursal", ""),
        datos.get("periodo", ""), bloques, datos.get("nombre_archivo", ""),
    )
