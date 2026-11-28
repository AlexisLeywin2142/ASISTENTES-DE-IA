"""Funciones de texto y respuesta para ventas por vendedor."""
from .periodos import _detectar_periodo_en_curso, _detectar_periodo_simple, _MESES_NOMBRE


def _texto_ventas_por_vendedor(pregunta: str, columns: list, rows: list) -> str:
    """Texto natural para ventas agrupadas por vendedor, sin jerga de consulta."""
    if not rows:
        return ""
    _cl = [str(c).lower() for c in columns]
    _idx_vend = next((i for i, c in enumerate(_cl) if "vendedor" in c), None)
    _idx_comp = next((i for i, c in enumerate(_cl) if "comprobante" in c), None)
    _idx_total = next(
        (i for i, c in enumerate(_cl) if c == "total_vendido"), None)
    if _idx_total is None:
        _idx_total = next(
            (i for i, c in enumerate(_cl)
             if any(k in c for k in ("total_ventas", "monto_total", "importe_total"))
             and not any(malo in c for malo in ("facturas", "boletas"))),
            None,
        )
    if _idx_total is None:
        # Evita "total_facturas"/"total_boletas": son parciales por tipo de documento.
        _idx_total = next(
            (i for i, c in enumerate(_cl)
             if any(k in c for k in ("total", "importe", "monto", "subtotal", "vendido"))
             and not any(malo in c for malo in ("facturas", "boletas"))),
            None,
        )
    if _idx_vend is None or _idx_total is None:
        return ""

    def _num(val):
        try:
            return float(val or 0)
        except (TypeError, ValueError):
            return 0.0

    _fmt = lambda n: f"S/ {n:,.2f}"
    _total = sum(_num(r[_idx_total]) for r in rows)
    if _idx_comp is not None:
        _n_comp = int(round(sum(_num(r[_idx_comp]) for r in rows)))
    else:
        _n_comp = len(rows)
    _comp_txt = "comprobante" if _n_comp == 1 else "comprobantes"

    _per = _detectar_periodo_en_curso(pregunta)
    if not _per:
        _per_simple_vend = _detectar_periodo_simple(pregunta)
        if _per_simple_vend:
            _per = {"inicio": _per_simple_vend[0].isoformat(),
                    "fin": _per_simple_vend[1].isoformat(),
                    "granularidad": _per_simple_vend[3]}
    if _per and _per.get("inicio") and _per.get("fin"):
        try:
            from datetime import date as _d_vend
            _iv = _d_vend.fromisoformat(_per["inicio"])
            _fv = _d_vend.fromisoformat(_per["fin"])
            _pref = (f"En {_MESES_NOMBRE[_iv.month - 1].capitalize()} "
                     f"({_iv.day:02d}/{_iv.month:02d} al {_fv.day:02d}/{_fv.month:02d})")
        except Exception:
            _pref = str(_per.get("label") or "En el periodo consultado")
    else:
        _pref = "En el periodo consultado"

    _pag = " ¿Lo quieres en tabla, en gráfico o comparado con el mes anterior?"
    if len(rows) == 1:
        _vend = str(rows[0][_idx_vend] or "").strip() or "el vendedor"
        return (
            f"{_pref}, el vendedor {_vend} registró {_n_comp} {_comp_txt} "
            f"por {_fmt(_total)}." + _pag
        )

    _ordenados = sorted(rows, key=lambda r: _num(r[_idx_total]), reverse=True)
    _partes = []
    for _f in _ordenados[:3]:
        _nom = str(_f[_idx_vend] or "").strip() or "Sin nombre"
        _partes.append(f"{_nom} ({_fmt(_num(_f[_idx_total]))})")
    _enc = ("Los 3 vendedores con más ventas son"
            if len(_ordenados) > 3 else "Los vendedores con ventas son")
    return (
        f"{_pref}, se registraron {_n_comp} {_comp_txt} por {_fmt(_total)}. "
        f"{_enc}: " + ", ".join(_partes) + "." + _pag
    )
