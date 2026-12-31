"""Cálculo de precios incluyendo la comisión de Mollie."""
from decimal import ROUND_CEILING, Decimal

from django.conf import settings

CENTIMO = Decimal('0.01')


def precio_por_jugador(precio_alquiler, num_jugadores):
    """Precio que paga cada jugador para cubrir su parte del alquiler y la comisión de Mollie.

    Mollie cobra `porcentaje × importe + fijo` sobre lo que paga el jugador, así que
    para que al organizador le llegue íntegra su parte hay que despejar:

        cobro = (parte + fijo) / (1 - porcentaje)

    Se redondea hacia arriba al céntimo para no perder nunca dinero.
    """
    if num_jugadores <= 0:
        raise ValueError('El número de jugadores debe ser mayor que 0.')

    parte = Decimal(precio_alquiler) / Decimal(num_jugadores)
    porcentaje = Decimal(settings.MOLLIE_FEE_PERCENT) / 100
    fijo = Decimal(settings.MOLLIE_FEE_FIXED)

    cobro = (parte + fijo) / (1 - porcentaje)
    return cobro.quantize(CENTIMO, rounding=ROUND_CEILING)
