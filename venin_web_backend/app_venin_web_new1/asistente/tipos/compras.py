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

        def _idx(*claves):
            return next((i for i, c in enumerate(cols) if any(k in c for k in claves)), None)

        def _num(f, idx):
            if idx is None or idx >= len(f):
                return 0.0
            v = f[idx]
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return float(v)
            try:
                return float(str(v).replace(",", ""))
            except (TypeError, ValueError):
                return 0.0

        idx_total = _idx("total")
        idx_igv   = _idx("igv")
        idx_prov  = _idx("proveedor", "razonsocial")

        if idx_total is None:
            return ""

        n            = len(filas)
        total_global = sum(_num(f, idx_total) for f in filas)
        igv_global   = sum(_num(f, idx_igv) for f in filas) if idx_igv is not None else 0.0
        txt = f"{n} compra{'s' if n != 1 else ''} por S/ {total_global:,.2f}"
        if igv_global:
            txt += f", con IGV de S/ {igv_global:,.2f}"

        if idx_prov is not None and total_global > 0:
            from collections import defaultdict
            por_prov = defaultdict(float)
            for f in filas:
                por_prov[str(f[idx_prov]) or "Desconocido"] += _num(f, idx_total)
            top = max(por_prov, key=por_prov.__getitem__)
            pct = round(100 * por_prov[top] / total_global)
            txt += f"; el mayor proveedor es {top} ({pct} %)."
        else:
            txt += "."
        return txt
