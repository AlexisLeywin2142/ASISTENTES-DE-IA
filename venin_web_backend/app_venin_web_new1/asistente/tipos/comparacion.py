from .base import ReporteBase


class ReporteComparacion(ReporteBase):
    """Comparación de dos periodos: resumen verde, gráfico de dos series y tabla."""

    tipo_grafico_default = "comparacion"

    def secciones(self, datos: dict) -> list:
        return ["cabecera", "metadata", "hallazgos", "grafico", "tabla", "nota"]

    def hallazgos(self, columnas: list, filas: list) -> str:
        # El resumen de la comparación ya viene calculado desde los dos periodos.
        return ""

    def tipo_grafico(self, datos: dict) -> str:
        return "comparacion"
