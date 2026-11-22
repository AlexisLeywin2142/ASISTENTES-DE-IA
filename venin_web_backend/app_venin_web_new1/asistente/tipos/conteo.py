from .base import ReporteBase


class ReporteConteo(ReporteBase):
    """
    Conteos simples, resultados escalares.
    Secciones: Cabecera · Hallazgos · Tabla.  Sin KPIs ni gráfico.
    """
    tipo_grafico_default = "ninguno"

    def secciones(self, datos: dict) -> list:
        return ["cabecera", "metadata", "hallazgos", "tabla", "nota"]
