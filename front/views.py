from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from db.models import Inscripcion, Partido

from .forms import PartidoForm, RegistroForm

# Cuántos partidos ya jugados se muestran en la lista, debajo de los próximos.
MAX_PARTIDOS_PASADOS = 20


def partidos_list(request):
    """Pantalla inicial: próximos partidos (incluido hoy) y, debajo, los últimos ya jugados."""
    hoy = timezone.localdate()
    base = Partido.objects.select_related('organizador').annotate(inscritos_count=Count('inscripciones'))
    proximos = list(base.filter(fecha__gte=hoy).order_by('fecha', 'hora'))
    pasados = list(base.filter(fecha__lt=hoy).order_by('-fecha', '-hora')[:MAX_PARTIDOS_PASADOS])
    partidos = proximos + pasados

    apuntado_ids = set()
    if request.user.is_authenticated:
        apuntado_ids = set(
            Inscripcion.objects
            .filter(jugador=request.user, partido__in=partidos)
            .values_list('partido_id', flat=True)
        )
    for partido in partidos:
        partido.es_organizador = partido.organizador_id == request.user.pk
        partido.apuntado = partido.pk in apuntado_ids

    return render(request, 'front/partidos_list.html', {'partidos': partidos})


@login_required
def partido_detalle(request, pk):
    """Lista de apuntados de un partido. La ven su organizador y los jugadores apuntados."""
    partido = get_object_or_404(Partido.objects.select_related('organizador'), pk=pk)
    es_organizador = partido.organizador_id == request.user.pk
    if not es_organizador and not partido.inscripciones.filter(jugador=request.user).exists():
        return redirect('front:partidos_list')

    # El organizador siempre el primero; el resto por orden de inscripción.
    inscripciones = sorted(
        partido.inscripciones.select_related('jugador', 'partido'),
        key=lambda i: (i.jugador_id != partido.organizador_id, i.creado),
    )
    return render(request, 'front/partido_detalle.html', {
        'partido': partido,
        'inscripciones': inscripciones,
    })


@login_required
def partido_apuntarse(request, pk):
    """Apunta al usuario conectado a un partido (queda pendiente de pago)."""
    if request.method != 'POST':
        return redirect('front:partidos_list')

    with transaction.atomic():
        # Bloquea la fila del partido para que dos personas no ocupen la última plaza a la vez.
        partido = get_object_or_404(Partido.objects.select_for_update(), pk=pk)

        if partido.organizador_id == request.user.pk:
            messages.error(request, 'No puedes apuntarte a un partido que organizas.')
        elif partido.ha_empezado:
            messages.error(request, 'Este partido ya ha empezado.')
        elif partido.completo:
            messages.error(request, 'El partido está completo.')
        else:
            try:
                with transaction.atomic():
                    Inscripcion.objects.create(partido=partido, jugador=request.user)
            except IntegrityError:
                messages.info(request, 'Ya estabas apuntado a este partido.')
            else:
                messages.success(request, f'Te has apuntado al partido de {partido.lugar}.')

    return redirect('front:partidos_list')


@login_required
def partido_create(request):
    """Crear un partido; el organizador es el usuario conectado."""
    if request.method == 'POST':
        form = PartidoForm(request.POST)
        if form.is_valid():
            partido = form.save(commit=False)
            partido.organizador = request.user
            partido.save()
            messages.success(request, f'Partido creado: {partido.precio_por_jugador} € por jugador.')
            return redirect('front:partidos_list')
    else:
        form = PartidoForm()

    return render(request, 'front/partido_create.html', {
        'form': form,
        'mollie_fee_percent': settings.MOLLIE_FEE_PERCENT,
        'mollie_fee_fixed': settings.MOLLIE_FEE_FIXED,
    })


def registro(request):
    """Alta de usuario con nombre, apellidos, email y contraseña."""
    if request.user.is_authenticated:
        return redirect('front:partidos_list')

    siguiente = request.POST.get('next') or request.GET.get('next') or ''
    if request.method == 'POST':
        form = RegistroForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            login(request, usuario, backend='django.contrib.auth.backends.ModelBackend')
            if url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
                return redirect(siguiente)
            return redirect('front:partidos_list')
    else:
        form = RegistroForm()

    return render(request, 'front/registro.html', {'form': form, 'next': siguiente})
