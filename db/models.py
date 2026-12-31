from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MinValueValidator
from django.db import models

from payments.fees import precio_por_jugador


class UsuarioManager(BaseUserManager):
    """Gestor de usuarios que usan el email como identificador."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError('El email es obligatorio.')
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if not extra_fields['is_staff'] or not extra_fields['is_superuser']:
            raise ValueError('Un superusuario necesita is_staff=True e is_superuser=True.')
        return self._create_user(email, password, **extra_fields)


class Usuario(AbstractUser):
    """Usuario de la app: se identifica con email; guarda nombre y apellidos."""

    username = None
    email = models.EmailField('email', unique=True)
    first_name = models.CharField('nombre', max_length=150)
    last_name = models.CharField('apellidos', max_length=150)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    objects = UsuarioManager()

    class Meta:
        verbose_name = 'usuario'
        verbose_name_plural = 'usuarios'

    def __str__(self):
        return self.get_full_name() or self.email


class Partido(models.Model):
    fecha = models.DateField()
    hora = models.TimeField()
    lugar = models.CharField(max_length=200)
    organizador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='partidos_organizados',
    )
    num_jugadores = models.PositiveSmallIntegerField(
        'número de jugadores',
        validators=[MinValueValidator(2)],
    )
    precio_alquiler = models.DecimalField(
        'precio total del alquiler',
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    # Calculado automáticamente en save(): alquiler / jugadores + comisión de Mollie.
    precio_por_jugador = models.DecimalField(
        'precio por jugador',
        max_digits=8,
        decimal_places=2,
        editable=False,
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['fecha', 'hora']

    def __str__(self):
        return f'{self.lugar} · {self.fecha:%d/%m/%Y} {self.hora:%H:%M}'

    def save(self, *args, **kwargs):
        self.precio_por_jugador = precio_por_jugador(self.precio_alquiler, self.num_jugadores)
        super().save(*args, **kwargs)
