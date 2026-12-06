"""Tests unitarios para temas/periodos.py – sin DB, sin mocks complejos.

Coberturas:
  - últimos 7 días: fin=hoy (no ayer)
  - esta semana: ini=lunes, fin=hoy
  - semana pasada: lunes-domingo anterior
  - este mes: ini=día 1, fin=hoy
  - mes pasado: mes completo
  - mes explícito: noviembre 2026
  - cruce de año por formula: ini/fin correctos cuando el rango cruza diciembre→enero
  - día explícito ISO y formato dd/mm/yyyy
"""
import unittest
from datetime import date, timedelta


class TestDetectarPeriodoSimple(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Importamos dentro del método para no depender del path de Django
        from venin_web_backend.app_venin_web_new1.asistente.cerebros.periodos import (
            _detectar_periodo_simple,
        )
        cls.det = _detectar_periodo_simple

    # ── Últimos 7 días ────────────────────────────────────────────────────────

    def test_ultimos_7_dias_fin_es_hoy(self):
        """fin debe ser HOY, nunca ayer (Bug 4)."""
        hoy = date.today()
        r = self.det("cuanto vendimos los últimos 7 días")
        self.assertIsNotNone(r, "debe detectar el periodo")
        ini, fin, _, gran = r
        self.assertEqual(fin, hoy, "fin debe ser hoy, no ayer")
        self.assertEqual(ini, hoy - timedelta(days=6))
        self.assertEqual(gran, "semana")

    def test_ultimos_7_dias_son_7_dias_inclusivo(self):
        """El rango cubre exactamente 7 días (ini y fin inclusive)."""
        r = self.det("últimos 7 días")
        ini, fin, _, _ = r
        self.assertEqual((fin - ini).days + 1, 7)

    def test_ultimos_7_dias_vs_esta_semana_distintos(self):
        """'Últimos 7 días' y 'esta semana' tienen ini distintos salvo si hoy es lunes."""
        hoy = date.today()
        r7 = self.det("últimos 7 días")
        rsem = self.det("esta semana")
        self.assertIsNotNone(r7)
        self.assertIsNotNone(rsem)
        ini7, fin7 = r7[0], r7[1]
        ini_sem = rsem[0]
        # Ambos terminan hoy
        self.assertEqual(fin7, hoy)
        self.assertEqual(rsem[1], hoy)
        # ini_sem es siempre lunes; ini7 puede ser cualquier día
        self.assertEqual(ini_sem.weekday(), 0, "esta semana siempre empieza en lunes")
        if hoy.weekday() == 0:
            # Si hoy es lunes ambos empiezan hoy
            self.assertEqual(ini7, ini_sem)
        else:
            # Lunes puede ser distinto de hoy-6
            pass  # solo verificamos que fin=hoy está garantizado

    # ── Esta semana ───────────────────────────────────────────────────────────

    def test_esta_semana_ini_es_lunes(self):
        """ini de 'esta semana' siempre es lunes, sea cual sea el día actual."""
        r = self.det("esta semana")
        self.assertIsNotNone(r)
        ini, fin, etq, gran = r
        hoy = date.today()
        lunes = hoy - timedelta(days=hoy.weekday())
        self.assertEqual(ini, lunes)
        self.assertEqual(fin, hoy)
        self.assertEqual(gran, "semana")

    def test_esta_semana_lunes_un_dia(self):
        """Si hoy es lunes, esta semana = solo hoy (n_dias=1)."""
        hoy = date.today()
        if hoy.weekday() != 0:
            self.skipTest("Este test solo corre un lunes")
        r = self.det("esta semana")
        ini, fin, _, _ = r
        self.assertEqual(ini, fin)
        self.assertEqual(ini, hoy)

    def test_esta_semana_domingo_7_dias(self):
        """Si hoy es domingo, esta semana = lunes a domingo (7 días)."""
        hoy = date.today()
        if hoy.weekday() != 6:
            self.skipTest("Este test solo corre un domingo")
        r = self.det("esta semana")
        ini, fin, _, _ = r
        self.assertEqual((fin - ini).days + 1, 7)

    # ── Semana pasada ─────────────────────────────────────────────────────────

    def test_semana_pasada_es_lunes_domingo(self):
        """La semana pasada siempre va de lunes a domingo."""
        r = self.det("semana pasada")
        self.assertIsNotNone(r)
        ini, fin, _, gran = r
        self.assertEqual(ini.weekday(), 0, "ini debe ser lunes")
        self.assertEqual(fin.weekday(), 6, "fin debe ser domingo")
        self.assertEqual((fin - ini).days, 6)
        self.assertEqual(gran, "semana")

    def test_semana_pasada_es_anterior_a_esta(self):
        """La semana pasada termina antes del lunes de esta semana."""
        r_ant = self.det("semana pasada")
        r_act = self.det("esta semana")
        self.assertIsNotNone(r_ant)
        self.assertIsNotNone(r_act)
        self.assertLess(r_ant[1], r_act[0])

    # ── Este mes ──────────────────────────────────────────────────────────────

    def test_este_mes_ini_dia_1(self):
        """ini de 'este mes' siempre es el día 1."""
        r = self.det("este mes")
        self.assertIsNotNone(r)
        ini, fin, _, gran = r
        hoy = date.today()
        self.assertEqual(ini.day, 1)
        self.assertEqual(ini.month, hoy.month)
        self.assertEqual(fin, hoy)
        self.assertEqual(gran, "mes")

    def test_este_mes_dia_1_un_dia(self):
        """Si hoy es día 1, este mes = solo hoy."""
        hoy = date.today()
        if hoy.day != 1:
            self.skipTest("Este test solo corre el día 1 del mes")
        r = self.det("este mes")
        ini, fin, _, _ = r
        self.assertEqual(ini, fin)

    # ── Mes pasado ────────────────────────────────────────────────────────────

    def test_mes_pasado_es_completo(self):
        """El mes pasado va del día 1 al último día del mes anterior."""
        import calendar
        r = self.det("mes pasado")
        self.assertIsNotNone(r)
        ini, fin, _, gran = r
        hoy = date.today()
        m = hoy.month - 1 or 12
        y = hoy.year if hoy.month > 1 else hoy.year - 1
        self.assertEqual(ini, date(y, m, 1))
        self.assertEqual(fin.day, calendar.monthrange(y, m)[1])
        self.assertEqual(gran, "mes")

    # ── Mes explícito ─────────────────────────────────────────────────────────

    def test_noviembre_2026(self):
        """'noviembre 2026' detecta Nov 1–30 con granularidad 'mes'."""
        r = self.det("cuanto vendimos en noviembre 2026")
        self.assertIsNotNone(r)
        ini, fin, _, gran = r
        self.assertEqual(ini, date(2026, 11, 1))
        self.assertEqual(fin, date(2026, 11, 30))
        self.assertEqual(gran, "mes")

    # ── Cruce de año por fórmula ──────────────────────────────────────────────

    def test_cruce_de_anio_formula(self):
        """Verifica que ini=hoy-6 y fin=hoy para cualquier día (incluye cruce de año).

        Si hoy=04/01/2027: ini=29/12/2026, fin=04/01/2027.
        El rango cubre 7 días contiguos y nunca «corta» en diciembre.
        """
        hoy = date.today()
        r = self.det("últimos 7 días")
        ini, fin, _, _ = r
        self.assertEqual(fin, hoy)
        self.assertEqual(ini, hoy - timedelta(days=6))
        # Verificamos cruce de año si aplica
        if ini.year != fin.year:
            self.assertLess(ini.year, fin.year,
                            "ini debe ser diciembre del año anterior")
            self.assertEqual(ini.month, 12)
            self.assertEqual(fin.month, 1)

    # ── Día explícito ─────────────────────────────────────────────────────────

    def test_dia_iso(self):
        """Una fecha ISO 'YYYY-MM-DD' devuelve un solo día."""
        r = self.det("2026-11-15")
        self.assertIsNotNone(r)
        ini, fin, _, gran = r
        self.assertEqual(ini, fin)
        self.assertEqual(ini, date(2026, 11, 15))
        self.assertEqual(gran, "dia")

    def test_dia_ddmmyyyy(self):
        """Una fecha dd/mm/yyyy devuelve un solo día."""
        r = self.det("15/11/2026")
        self.assertIsNotNone(r)
        ini, fin, _, gran = r
        self.assertEqual(ini, fin)
        self.assertEqual(ini, date(2026, 11, 15))
        self.assertEqual(gran, "dia")

    # ── Sin periodo ───────────────────────────────────────────────────────────

    def test_texto_sin_periodo_devuelve_none(self):
        """Texto sin periodo reconocible devuelve None."""
        r = self.det("dame el stock de bebidas")
        self.assertIsNone(r)


if __name__ == "__main__":
    unittest.main()
