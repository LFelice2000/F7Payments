import datetime
from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from db.models import Partido, Usuario


@override_settings(MOLLIE_FEE_PERCENT='2.90', MOLLIE_FEE_FIXED='0.35')
class CrearPartidoTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            email='ana@example.com', password='clave-segura-123', first_name='Ana', last_name='García',
        )
        self.manana = timezone.localdate() + datetime.timedelta(days=1)

    def datos(self, **extra):
        datos = {
            'fecha': self.manana.isoformat(),
            'hora': '20:00',
            'lugar': 'Polideportivo Norte',
            'num_jugadores': '14',
            'precio_alquiler': '70.00',
        }
        datos.update(extra)
        return datos

    def test_requiere_login(self):
        url = reverse('front:partido_create')
        respuesta = self.client.get(url)
        self.assertRedirects(respuesta, f"{reverse('front:login')}?next={url}")

    def test_crea_partido_con_organizador_y_precio(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.post(reverse('front:partido_create'), self.datos(), follow=True)
        self.assertRedirects(respuesta, reverse('front:partidos_list'))

        partido = Partido.objects.get()
        self.assertEqual(partido.organizador, self.usuario)
        self.assertEqual(partido.precio_por_jugador, Decimal('5.51'))
        self.assertContains(respuesta, 'Polideportivo Norte')
        self.assertContains(respuesta, 'Organiza Ana García')

    def test_rechaza_fecha_pasada(self):
        self.client.force_login(self.usuario)
        ayer = (timezone.localdate() - datetime.timedelta(days=1)).isoformat()
        respuesta = self.client.post(reverse('front:partido_create'), self.datos(fecha=ayer))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'El partido tiene que ser en el futuro.')
        self.assertFalse(Partido.objects.exists())

    def test_rechaza_menos_de_dos_jugadores(self):
        self.client.force_login(self.usuario)
        self.client.post(reverse('front:partido_create'), self.datos(num_jugadores='1'))
        self.assertFalse(Partido.objects.exists())


class RegistroLoginTests(TestCase):
    def test_registro_inicia_sesion_y_guarda_datos(self):
        respuesta = self.client.post(reverse('front:registro'), {
            'first_name': 'Luis',
            'last_name': 'Pérez',
            'email': 'Luis@Example.com',
            'password1': 'clave-segura-123',
            'password2': 'clave-segura-123',
        })
        self.assertRedirects(respuesta, reverse('front:partidos_list'))
        usuario = Usuario.objects.get()
        self.assertEqual(usuario.email, 'luis@example.com')
        self.assertEqual(usuario.get_full_name(), 'Luis Pérez')
        self.assertEqual(int(self.client.session['_auth_user_id']), usuario.pk)

    def test_email_duplicado(self):
        Usuario.objects.create_user(email='luis@example.com', password='x', first_name='L', last_name='P')
        respuesta = self.client.post(reverse('front:registro'), {
            'first_name': 'Luis', 'last_name': 'Pérez', 'email': 'LUIS@example.com',
            'password1': 'clave-segura-123', 'password2': 'clave-segura-123',
        })
        self.assertContains(respuesta, 'Ya existe una cuenta con este email.')

    def test_login_con_email(self):
        Usuario.objects.create_user(email='ana@example.com', password='clave-segura-123', first_name='Ana', last_name='G')
        respuesta = self.client.post(reverse('front:login'), {'username': 'ana@example.com', 'password': 'clave-segura-123'})
        self.assertRedirects(respuesta, reverse('front:partidos_list'))

    def test_contrasena_guardada_con_argon2(self):
        usuario = Usuario.objects.create_user(email='ana@example.com', password='clave-segura-123', first_name='Ana', last_name='G')
        self.assertTrue(usuario.password.startswith('argon2$'))
        self.assertNotIn('clave-segura-123', usuario.password)

    def test_bloqueo_tras_5_intentos_fallidos(self):
        Usuario.objects.create_user(email='ana@example.com', password='clave-segura-123', first_name='Ana', last_name='G')
        url = reverse('front:login')
        for _ in range(5):
            self.client.post(url, {'username': 'ana@example.com', 'password': 'incorrecta'})
        # Ni siquiera con la contraseña correcta se puede entrar mientras dura el bloqueo.
        respuesta = self.client.post(url, {'username': 'ana@example.com', 'password': 'clave-segura-123'})
        self.assertEqual(respuesta.status_code, 429)
        self.assertContains(respuesta, 'Demasiados intentos', status_code=429)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_correcto_reinicia_contador(self):
        Usuario.objects.create_user(email='ana@example.com', password='clave-segura-123', first_name='Ana', last_name='G')
        url = reverse('front:login')
        for _ in range(4):
            self.client.post(url, {'username': 'ana@example.com', 'password': 'incorrecta'})
        respuesta = self.client.post(url, {'username': 'ana@example.com', 'password': 'clave-segura-123'})
        self.assertRedirects(respuesta, reverse('front:partidos_list'))

    def test_logout(self):
        usuario = Usuario.objects.create_user(email='ana@example.com', password='x', first_name='Ana', last_name='G')
        self.client.force_login(usuario)
        respuesta = self.client.post(reverse('front:logout'))
        self.assertRedirects(respuesta, reverse('front:partidos_list'))
        self.assertNotIn('_auth_user_id', self.client.session)
