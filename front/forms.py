import datetime

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from db.models import Partido, Usuario


class RegistroForm(UserCreationForm):
    class Meta:
        model = Usuario
        fields = ('first_name', 'last_name', 'email')
        widgets = {
            'first_name': forms.TextInput(attrs={'autocomplete': 'given-name'}),
            'last_name': forms.TextInput(attrs={'autocomplete': 'family-name'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
        }

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Ya existe una cuenta con este email.')
        return email


class PartidoForm(forms.ModelForm):
    class Meta:
        model = Partido
        fields = ('fecha', 'hora', 'lugar', 'num_jugadores', 'precio_alquiler')
        labels = {
            'precio_alquiler': 'Precio total del alquiler (€)',
        }
        widgets = {
            'fecha': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'hora': forms.TimeInput(attrs={'type': 'time'}, format='%H:%M'),
            'lugar': forms.TextInput(attrs={'placeholder': 'Ej. Polideportivo Norte, campo 2'}),
            'num_jugadores': forms.NumberInput(attrs={'min': 2, 'inputmode': 'numeric', 'placeholder': '14'}),
            'precio_alquiler': forms.NumberInput(attrs={'min': '0.01', 'step': '0.01', 'inputmode': 'decimal', 'placeholder': '70.00'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['fecha'].widget.attrs['min'] = timezone.localdate().isoformat()

    def clean(self):
        cleaned = super().clean()
        fecha, hora = cleaned.get('fecha'), cleaned.get('hora')
        if fecha and hora:
            inicio = timezone.make_aware(datetime.datetime.combine(fecha, hora))
            if inicio <= timezone.now():
                raise forms.ValidationError('El partido tiene que ser en el futuro.')
        return cleaned
