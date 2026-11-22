from .base import ReporteBase


class ReporteCompras(ReporteBase):
    """
    Compras a proveedores.
    Secciones: Cabecera · Hallazgos · KPIs · Gráfico barras · Tabla con TOTALES.
    """
    tipo_grafico_default = "barras"

    def secciones(self, datos: dict) -> list:
        return ["cabecera", "metadata", "hallazgos", "kpis", "grafico", "tabla", "nota"]

    def hallazgos(self, columnas: list, filas: list) -> str:
        if not filas:
            return ""
        cols = [c.lower() for c in columnas]
        idx_total = next((i for i, c in enumerate(cols) if c == "total" or "total" in c), None)
        idx_prov  = next((i for i, c in enumerate(cols) if "proveedor" in c or "razonsocial" in c), None)

        if idx_total is None:
            return ""

        def _num(f):
            v = f[idx_total]
            return float(v) if isinstance(v, (int, float)) else 0.0

        n            = len(filas)
        total_global = sum(_num(f) for f in filas)
        txt = f"{n} compra{'s' if n != 1 else ''} por S/ {total_global:,.2f}"

        if idx_prov is not None and total_global > 0:
            from collections import defaultdict
            por_prov = defaultdict(float)
            for f in filas:
                por_prov[str(f[idx_prov]) or "Desconocido"] += _num(f)
            top  = max(por_prov, key=por_prov.__getitem__)
            pct  = round(100 * por_prov[top] / total_global)
            txt += f"; el mayor proveedor es {top} ({pct} %)."
        else:
            txt += "."
        return txt
