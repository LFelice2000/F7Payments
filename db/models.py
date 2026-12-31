import datetime
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone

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
        nuevo = self._state.adding
        with transaction.atomic():
            super().save(*args, **kwargs)
            if nuevo:
                # El organizador también juega: ocupa una plaza desde el principio. Su parte ya
                # está cubierta porque él paga el alquiler, así que su inscripción va como pagada.
                Inscripcion.objects.get_or_create(
                    partido=self,
                    jugador=self.organizador,
                    defaults={'estado': Inscripcion.Estado.PAGADO},
                )

    @property
    def inicio(self):
        """Fecha y hora de inicio con zona horaria."""
        return timezone.make_aware(datetime.datetime.combine(self.fecha, self.hora))

    @property
    def estado_temporal(self):
        """'hoy', 'futuro' o 'pasado' según la fecha del partido."""
        hoy = timezone.localdate()
        if self.fecha == hoy:
            return 'hoy'
        return 'futuro' if self.fecha > hoy else 'pasado'

    @property
    def ha_empezado(self):
        return self.inicio <= timezone.now()

    @property
    def num_inscritos(self):
        # Si la consulta viene anotada (ver front.views) se usa ese valor y se evita otra consulta.
        if hasattr(self, 'inscritos_count'):
            return self.inscritos_count
        return self.inscripciones.count()

    @property
    def completo(self):
        return self.num_inscritos >= self.num_jugadores


class Inscripcion(models.Model):
    """Un jugador apuntado a un partido."""

    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente de pago'
        PAGADO = 'pagado', 'Pagado'

    partido = models.ForeignKey(Partido, on_delete=models.CASCADE, related_name='inscripciones')
    jugador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='inscripciones',
    )
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'inscripción'
        verbose_name_plural = 'inscripciones'
        ordering = ['creado']
        constraints = [
            models.UniqueConstraint(fields=['partido', 'jugador'], name='inscripcion_unica_por_partido'),
        ]

    def __str__(self):
        return f'{self.jugador} → {self.partido}'

    @property
    def es_organizador(self):
        return self.jugador_id == self.partido.organizador_id
