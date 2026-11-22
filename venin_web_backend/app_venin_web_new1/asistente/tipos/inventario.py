from .base import ReporteBase


class ReporteInventario(ReporteBase):
    """
    Stock, kardex, catálogo de productos.
    Secciones: Cabecera · Hallazgos · KPIs · Gráfico barras_h · Tabla con colores nivel_stock.
    """
    tipo_grafico_default = "barras_h"

    def secciones(self, datos: dict) -> list:
        return ["cabecera", "metadata", "hallazgos", "kpis", "grafico", "tabla", "nota"]

    def hallazgos(self, columnas: list, filas: list) -> str:
        if not filas:
            return ""
        cols = [c.lower() for c in columnas]
        idx_nivel = next((i for i, c in enumerate(cols) if "nivel" in c), None)
        idx_valor = next((i for i, c in enumerate(cols) if "valor_inv" in c), None)

        total    = len(filas)
        criticos = sum(1 for f in filas if idx_nivel is not None and str(f[idx_nivel]).upper() in ("CRÍTICO", "CRITICO"))
        alerta   = sum(1 for f in filas if idx_nivel is not None and str(f[idx_nivel]).upper() == "ALERTA")
        sin_stk  = sum(1 for f in filas if idx_nivel is not None and str(f[idx_nivel]).upper() == "SIN STOCK")

        valor = 0.0
        if idx_valor is not None:
            valor = sum(float(f[idx_valor]) for f in filas if isinstance(f[idx_valor], (int, float)))

        txt = f"{total} productos: {criticos} críticos, {alerta} en alerta y {sin_stk} sin stock."
        if valor > 0:
            txt += f" Valor en almacén: S/ {valor:,.2f}."
        return txt
