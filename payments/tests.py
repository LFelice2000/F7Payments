from decimal import Decimal

from django.test import SimpleTestCase, override_settings

from .fees import precio_por_jugador


@override_settings(MOLLIE_FEE_PERCENT='2.90', MOLLIE_FEE_FIXED='0.35')
class PrecioPorJugadorTests(SimpleTestCase):
    def test_cubre_alquiler_y_comision(self):
        precio = precio_por_jugador(Decimal('70.00'), 14)
        # 5.00 € de alquiler por jugador + comisión → (5 + 0.35) / 0.971 = 5.5098… → 5.51
        self.assertEqual(precio, Decimal('5.51'))
        # Lo que queda tras la comisión de Mollie cubre la parte del alquiler.
        neto = precio - (precio * Decimal('0.029') + Decimal('0.35'))
        self.assertGreaterEqual(neto, Decimal('5.00'))

    def test_redondea_hacia_arriba(self):
        # 100 / 3 = 33.333… → nunca se redondea hacia abajo.
        precio = precio_por_jugador(Decimal('100'), 3)
        neto = precio - (precio * Decimal('0.029') + Decimal('0.35'))
        self.assertGreaterEqual(neto * 3, Decimal('100'))

    @override_settings(MOLLIE_FEE_PERCENT='0', MOLLIE_FEE_FIXED='0')
    def test_sin_comision(self):
        self.assertEqual(precio_por_jugador(Decimal('70'), 14), Decimal('5.00'))

    def test_jugadores_cero(self):
        with self.assertRaises(ValueError):
            precio_por_jugador(Decimal('70'), 0)
