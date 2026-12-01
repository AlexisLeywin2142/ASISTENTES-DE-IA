"""
Falla si services.py supera su tamaño inicial (11 112 líneas).
Ejecutar con: python -m pytest venin_web_backend/app_venin_web_new1/asistente/test_tamano_services.py
"""
import os
import pathlib
import unittest

_LIMITE = 11_112
_SERVICES = pathlib.Path(__file__).parent / "services.py"


class TestTamanoServices(unittest.TestCase):
    def test_services_no_crece(self):
        lineas = _SERVICES.read_text(encoding="utf-8").count("\n")
        self.assertLessEqual(
            lineas,
            _LIMITE,
            f"services.py tiene {lineas} líneas (límite: {_LIMITE}). "
            "Agrega lógica nueva en temas/*.py, NO en services.py.",
        )


if __name__ == "__main__":
    unittest.main()
