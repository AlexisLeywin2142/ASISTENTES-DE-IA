from .base import ReporteBase

# Columnas que indican "ranking" en lugar de listado directo
_RANKING_KEYS = ("total_compras", "monto_total_comprado", "cantidad_compras",
                 "monto_total", "total_comprado")


class ReporteClientes(ReporteBase):
    """
    Directorio o ranking de clientes.

    Listado  → Cabecera · Hallazgos · Tabla.                              (sin KPIs ni gráfico)
    Ranking  → Cabecera · Hallazgos · KPIs · Gráfico barras_h · Tabla.
    """

    def _es_ranking(self, datos: dict) -> bool:
        columnas = [c.lower() for c in datos.get("columnas", [])]
        return any(k in col for col in columnas for k in _RANKING_KEYS)

    def secciones(self, datos: dict) -> list:
        if self._es_ranking(datos):
            return ["cabecera", "metadata", "hallazgos", "kpis", "grafico", "tabla", "nota"]
        return ["cabecera", "metadata", "hallazgos", "tabla", "nota"]

    def tipo_grafico(self, datos: dict) -> str:
        return "barras_h" if self._es_ranking(datos) else "ninguno"

    def hallazgos(self, columnas: list, filas: list) -> str:
        if not filas or not self._es_ranking({"columnas": columnas}):
            return ""
        cols = [c.lower() for c in columnas]
        idx_nombre = next((i for i, c in enumerate(cols) if "cliente" in c or "nombre" in c), None)
        idx_monto  = next((i for i, c in enumerate(cols)
                           if any(k in c for k in ("monto_total", "total_compra", "monto", "total"))), None)
        if idx_nombre is None or idx_monto is None:
            return ""

        def _val(f):
            v = f[idx_monto]
            return float(v) if isinstance(v, (int, float)) else 0.0

        sorted_f     = sorted(filas, key=_val, reverse=True)
        total_ventas = sum(_val(f) for f in filas)
        top3         = sum(_val(f) for f in sorted_f[:3])
        pct          = round(100 * top3 / total_ventas, 1) if total_ventas else 0

        top    = sorted_f[0]
        nombre = top[idx_nombre]
        monto  = _val(top)
        return f"{nombre} lidera con S/ {monto:,.2f}. Los 3 primeros concentran el {pct} % de las ventas."
