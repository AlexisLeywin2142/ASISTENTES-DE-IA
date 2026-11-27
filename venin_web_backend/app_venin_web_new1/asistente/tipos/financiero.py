import re as _re

from .base import ReporteBase


class ReporteFinanciero(ReporteBase):
    """
    Ventas, ganancias, IGV, facturación.
    Secciones: Cabecera · Hallazgos · KPIs · Gráfico (tiempo/barras) · Tabla con TOTALES.
    """
    tipo_grafico_default = ""  # elegir_grafico() elige barras_tiempo o lineas según los datos

    def secciones(self, datos: dict) -> list:
        return ["cabecera", "metadata", "hallazgos", "kpis", "grafico", "tabla", "nota"]

    def hallazgos(self, columnas: list, filas: list) -> str:
        if not filas:
            return ""
        cols = [c.lower() for c in columnas]

        # [10] Si es listado de comprobantes individuales → resumen sin variación
        if any(c in cols for c in ("numero_comprobante", "serie")):
            idx_t = next((i for i, c in enumerate(cols) if "total" in c), None)
            idx_d = next((i for i, c in enumerate(cols)
                          if "tipo_comprobante" in c or c == "documen"), None)
            n = len(filas)
            def _sf(v):
                try: return float(v)
                except: return 0.0
            monto = sum(
                _sf(f[idx_t]) for f in filas
                if idx_t is not None and f[idx_t] is not None
            )
            _pl = lambda x, s, p: f"{x} {s if x == 1 else p}"
            if idx_d is not None:
                fac = sum(1 for f in filas if str(f[idx_d]).upper() in ("FAC", "FACTURA"))
                bol = sum(1 for f in filas if str(f[idx_d]).upper() in ("BOL", "BOLETA"))
                if fac or bol:
                    return (f"{_pl(n, 'comprobante', 'comprobantes')} por S/ {monto:,.2f} "
                            f"({_pl(fac, 'factura', 'facturas')}, {_pl(bol, 'boleta', 'boletas')}).")
            return f"{_pl(n, 'comprobante', 'comprobantes')} por S/ {monto:,.2f}."

        # Reporte agrupado por período → variación vs mes anterior
        idx_total   = next((i for i, c in enumerate(cols)
                            if c == "total_vendido" or (c == "total" and "boleta" not in c and "factura" not in c)), None)
        idx_periodo = next((i for i, c in enumerate(cols) if "periodo" in c or c == "dia"), None)
        idx_bol     = next((i for i, c in enumerate(cols) if "total_boleta" in c), None)

        if idx_total is None:
            return ""

        def _num(f, idx):
            v = f[idx]
            return float(v) if isinstance(v, (int, float)) else 0.0

        ult_periodo = (filas[0][idx_periodo] if idx_periodo is not None else "")
        total_periodo = sum(_num(f, idx_total) for f in filas)

        # El hallazgo del reporte es el total del periodo, nunca una comparación
        # entre filas consecutivas ni un porcentaje de boletas inventado.
        if _re.search(r"\d{1,2}/\d{1,2}", str(ult_periodo)):
            return f"Total del periodo: S/ {total_periodo:,.2f}."
        etiqueta = str(ult_periodo or "").strip()
        if etiqueta:
            return f"Total de {etiqueta}: S/ {total_periodo:,.2f}."
        return f"Total del periodo: S/ {total_periodo:,.2f}."
