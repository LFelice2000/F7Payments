from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from db.models import Partido

from .forms import PartidoForm, RegistroForm


def partidos_list(request):
    """Pantalla inicial: lista de partidos disponibles (de hoy en adelante)."""
    hoy = timezone.localdate()
    partidos = Partido.objects.filter(fecha__gte=hoy).select_related('organizador')
    return render(request, 'front/partidos_list.html', {'partidos': partidos})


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
