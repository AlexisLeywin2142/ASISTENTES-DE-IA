class ReporteBase:
    """
    Clase base para reportes especializados.
    Subclases sobrescriben secciones() y tipo_grafico() para definir su estructura.
    """
    tipo_grafico_default = ""  # Vacío = elegir_grafico() decide automáticamente

    def secciones(self, datos: dict) -> list:
        """
        Retorna la lista de secciones que el reporte soporta.
        Secciones posibles: "cabecera", "metadata", "hallazgos",
                            "kpis", "grafico", "tabla", "nota"
        """
        return ["cabecera", "metadata", "hallazgos", "kpis", "grafico", "tabla", "nota"]

    def tipo_grafico(self, datos: dict) -> str:
        """Tipo de gráfico por defecto para este reporte."""
        return self.tipo_grafico_default

    def hallazgos(self, columnas: list, filas: list) -> str:
        """Hallazgos calculados con datos reales post-SQL. Vacío por defecto."""
        return ""
