import datetime
from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from db.models import Inscripcion, Partido, Usuario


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

        # El organizador queda apuntado como jugador (ocupa plaza) y con su parte cubierta.
        inscripcion = Inscripcion.objects.get()
        self.assertEqual((inscripcion.partido, inscripcion.jugador, inscripcion.estado), (partido, self.usuario, 'pagado'))
        self.assertContains(respuesta, '1/14 jugadores')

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


class TarjetasYApuntarseTests(TestCase):
    def setUp(self):
        self.organizador = Usuario.objects.create_user(email='org@example.com', password='x', first_name='Olga', last_name='Ruiz')
        self.jugador = Usuario.objects.create_user(email='jug@example.com', password='x', first_name='Juan', last_name='Sanz')
        hoy = timezone.localdate()
        ahora = timezone.localtime()

        def crear(fecha, hora, lugar, jugadores=14):
            return Partido.objects.create(
                fecha=fecha, hora=hora, lugar=lugar, organizador=self.organizador,
                num_jugadores=jugadores, precio_alquiler=Decimal('70'),
            )

        self.futuro = crear(hoy + datetime.timedelta(days=2), datetime.time(20), 'Campo Futuro')
        self.pasado = crear(hoy - datetime.timedelta(days=2), datetime.time(20), 'Campo Pasado')
        self.hoy = crear(hoy, datetime.time(23, 59), 'Campo Hoy')

    def apuntar(self, partido):
        return self.client.post(reverse('front:partido_apuntarse', args=[partido.pk]), follow=True)

    # --- Etiquetas de estado ---
    def test_etiquetas_hoy_proximo_finalizado(self):
        respuesta = self.client.get(reverse('front:partidos_list'))
        contenido = respuesta.content.decode()
        self.assertIn('etiqueta--hoy">Hoy<', contenido)
        self.assertIn('etiqueta--futuro">Próximo<', contenido)
        self.assertIn('etiqueta--pasado">Finalizado<', contenido)
        # Primero los próximos (hoy y futuro), después los pasados.
        self.assertLess(contenido.index('Campo Hoy'), contenido.index('Campo Futuro'))
        self.assertLess(contenido.index('Campo Futuro'), contenido.index('Campo Pasado'))

    def test_estado_temporal(self):
        self.assertEqual(self.hoy.estado_temporal, 'hoy')
        self.assertEqual(self.futuro.estado_temporal, 'futuro')
        self.assertEqual(self.pasado.estado_temporal, 'pasado')

    # --- Tarjetas: organizador vs participante ---
    def test_organizador_ve_enlace_a_apuntados(self):
        self.client.force_login(self.organizador)
        respuesta = self.client.get(reverse('front:partidos_list'))
        self.assertContains(respuesta, reverse('front:partido_detalle', args=[self.futuro.pk]))
        self.assertNotContains(respuesta, f'dialogo-{self.futuro.pk}"')

    def test_participante_ve_ventana_para_apuntarse(self):
        self.client.force_login(self.jugador)
        respuesta = self.client.get(reverse('front:partidos_list'))
        self.assertContains(respuesta, f'data-dialogo="dialogo-{self.futuro.pk}"')
        self.assertContains(respuesta, '¿Quieres apuntarte?')
        self.assertContains(respuesta, reverse('front:partido_apuntarse', args=[self.futuro.pk]))
        self.assertNotContains(respuesta, f'href="{reverse("front:partido_detalle", args=[self.futuro.pk])}"')

    def test_anonimo_ve_iniciar_sesion_en_la_ventana(self):
        respuesta = self.client.get(reverse('front:partidos_list'))
        self.assertContains(respuesta, f'data-dialogo="dialogo-{self.futuro.pk}"')
        self.assertNotContains(respuesta, reverse('front:partido_apuntarse', args=[self.futuro.pk]))

    # --- Lista de apuntados ---
    def test_detalle_muestra_apuntados_al_organizador(self):
        Inscripcion.objects.create(partido=self.futuro, jugador=self.jugador)
        self.client.force_login(self.organizador)
        respuesta = self.client.get(reverse('front:partido_detalle', args=[self.futuro.pk]))
        self.assertContains(respuesta, 'Juan Sanz')
        self.assertContains(respuesta, '2/14')
        # El organizador aparece el primero, marcado como organizador.
        contenido = respuesta.content.decode()
        self.assertLess(contenido.index('Olga Ruiz'), contenido.index('Juan Sanz'))
        self.assertIn('etiqueta--organizas">Organizador<', contenido)

    def test_detalle_no_accesible_para_otros(self):
        self.client.force_login(self.jugador)
        respuesta = self.client.get(reverse('front:partido_detalle', args=[self.futuro.pk]))
        self.assertRedirects(respuesta, reverse('front:partidos_list'))

    # --- Apuntarse ---
    def test_apuntarse(self):
        self.client.force_login(self.jugador)
        respuesta = self.apuntar(self.futuro)
        self.assertContains(respuesta, 'Te has apuntado al partido de Campo Futuro.')
        inscripcion = Inscripcion.objects.get(jugador=self.jugador)
        self.assertEqual((inscripcion.partido, inscripcion.estado), (self.futuro, 'pendiente'))
        self.assertEqual(self.futuro.inscripciones.count(), 2)  # organizador + jugador
        # La tarjeta pasa a mostrar "Apuntado" y ahora lleva a la lista de participantes, sin ventana.
        self.assertContains(respuesta, 'etiqueta--apuntado">Apuntado<')
        self.assertContains(respuesta, f'href="{reverse("front:partido_detalle", args=[self.futuro.pk])}"')
        self.assertNotContains(respuesta, f'data-dialogo="dialogo-{self.futuro.pk}"')

    def test_jugador_apuntado_ve_participantes(self):
        Inscripcion.objects.create(partido=self.futuro, jugador=self.jugador)
        self.client.force_login(self.jugador)
        respuesta = self.client.get(reverse('front:partido_detalle', args=[self.futuro.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Olga Ruiz')
        self.assertContains(respuesta, 'Juan Sanz')

    def test_no_se_duplica(self):
        self.client.force_login(self.jugador)
        self.apuntar(self.futuro)
        respuesta = self.apuntar(self.futuro)
        self.assertContains(respuesta, 'Ya estabas apuntado')
        self.assertEqual(Inscripcion.objects.filter(jugador=self.jugador).count(), 1)

    def test_no_en_partido_pasado(self):
        self.client.force_login(self.jugador)
        respuesta = self.apuntar(self.pasado)
        self.assertContains(respuesta, 'Este partido ya ha empezado.')
        self.assertFalse(Inscripcion.objects.filter(jugador=self.jugador).exists())

    def test_no_si_esta_completo(self):
        lleno = Partido.objects.create(
            fecha=timezone.localdate() + datetime.timedelta(days=1), hora=datetime.time(20), lugar='Lleno',
            organizador=self.organizador, num_jugadores=2, precio_alquiler=Decimal('20'),
        )
        # 2 plazas: el organizador ocupa una y otro jugador la otra.
        otro = Usuario.objects.create_user(email='o@example.com', password='x', first_name='O', last_name='P')
        Inscripcion.objects.create(partido=lleno, jugador=otro)
        self.client.force_login(self.jugador)
        respuesta = self.apuntar(lleno)
        self.assertContains(respuesta, 'El partido está completo.')
        self.assertEqual(lleno.inscripciones.count(), 2)

    def test_organizador_no_puede_apuntarse(self):
        self.client.force_login(self.organizador)
        respuesta = self.apuntar(self.futuro)
        self.assertContains(respuesta, 'No puedes apuntarte a un partido que organizas.')
        self.assertEqual(self.futuro.inscripciones.count(), 1)  # solo la automática del organizador

    def test_apuntarse_requiere_login_y_post(self):
        url = reverse('front:partido_apuntarse', args=[self.futuro.pk])
        self.assertRedirects(self.client.post(url), f"{reverse('front:login')}?next={url}", fetch_redirect_response=False)
        self.client.force_login(self.jugador)
        self.assertRedirects(self.client.get(url), reverse('front:partidos_list'))
        self.assertFalse(Inscripcion.objects.filter(jugador=self.jugador).exists())
