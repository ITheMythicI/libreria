import re
from datetime import date

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialApp
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import resolve, reverse

from .forms import FormularioCambioUsuario, FormularioCreacionUsuario


class PruebasUsuarioPersonalizado(TestCase):
    def test_crear_usuario(self):
        Usuario = get_user_model()
        usuario = Usuario.objects.create_user(
            username="ana",
            email="ana@ejemplo.mx",
            password="Clave-segura-2026",
        )
        self.assertEqual(usuario.username, "ana")
        self.assertEqual(usuario.email, "ana@ejemplo.mx")
        self.assertIsNone(usuario.fecha_nacimiento)
        self.assertTrue(usuario.is_active)
        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)

    def test_crear_usuario_con_fecha_nacimiento(self):
        Usuario = get_user_model()
        fecha = date(2004, 5, 15)
        usuario = Usuario.objects.create_user(
            username="erick",
            email="erick.gabriel.perez@gmail.com",
            password="Clave-segura-2026",
            fecha_nacimiento=fecha,
        )
        self.assertEqual(usuario.fecha_nacimiento, fecha)

    def test_crear_superusuario(self):
        Usuario = get_user_model()
        admin = Usuario.objects.create_superuser(
            username="jefa",
            email="jefa@ejemplo.mx",
            password="Clave-segura-2026",
        )
        self.assertEqual(admin.username, "jefa")
        self.assertEqual(admin.email, "jefa@ejemplo.mx")
        self.assertTrue(admin.is_active)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_formularios_incluyen_fecha_nacimiento(self):
        self.assertIn("fecha_nacimiento", FormularioCreacionUsuario.Meta.fields)
        self.assertIn("fecha_nacimiento", FormularioCambioUsuario.Meta.fields)


class PruebasRegistro(TestCase):
    def setUp(self):
        cache.clear()
        url = reverse("account_signup")
        self.respuesta = self.client.get(url)

    def test_plantilla_registro(self):
        self.assertEqual(self.respuesta.status_code, 200)
        self.assertTemplateUsed(self.respuesta, "account/signup.html")
        self.assertTemplateUsed(self.respuesta, "_base.html")
        self.assertContains(self.respuesta, "Registrarse")
        self.assertNotContains(self.respuesta, "Hola, ¿estás perdido?")

    def test_formulario_registro(self):
        self.assertContains(self.respuesta, "csrfmiddlewaretoken")
        self.assertContains(self.respuesta, "form-control")
        self.assertContains(self.respuesta, 'name="email"')
        self.assertNotContains(self.respuesta, 'name="username"')

    def test_url_registro(self):
        vista = resolve("/cuentas/signup/")
        self.assertEqual(vista.url_name, "account_signup")

    def test_registro_crea_usuario(self):
        respuesta = self.client.post(
            reverse("account_signup"),
            {
                "email": "lectora@ejemplo.mx",
                "password1": "Clave-segura-2026",
                "password2": "Clave-segura-2026",
            },
        )
        self.assertRedirects(respuesta, reverse("account_email_verification_sent"))
        self.assertFalse(respuesta.wsgi_request.user.is_authenticated)
        Usuario = get_user_model()
        usuario = Usuario.objects.get(email="lectora@ejemplo.mx")
        self.assertEqual(usuario.username, "lectora")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "[Librería] Confirma tu correo electrónico")
        self.assertEqual(mail.outbox[0].from_email, settings.DEFAULT_FROM_EMAIL)
        self.assertEqual(len(mail.outbox[0].alternatives), 1)
        self.assertEqual(mail.outbox[0].alternatives[0][1], "text/html")


class PruebasIngreso(TestCase):
    def setUp(self):
        cache.clear()
        Usuario = get_user_model()
        self.usuario = Usuario.objects.create_user(
            username="ana",
            email="ana@ejemplo.mx",
            password="Clave-segura-2026",
        )
        EmailAddress.objects.create(
            user=self.usuario,
            email=self.usuario.email,
            verified=True,
            primary=True,
        )

    def test_ingreso_con_email(self):
        respuesta = self.client.post(
            reverse("account_login"),
            {
                "login": "ana@ejemplo.mx",
                "password": "Clave-segura-2026",
            },
        )
        self.assertRedirects(respuesta, reverse("inicio"))
        inicio = self.client.get(reverse("inicio"))
        self.assertContains(inicio, "ana@ejemplo.mx")

    def test_ingreso_con_usuario_no_funciona(self):
        respuesta = self.client.post(
            reverse("account_login"),
            {
                "login": "ana",
                "password": "Clave-segura-2026",
            },
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.wsgi_request.user.is_authenticated)

    def test_ingreso_sin_confirmar_no_entra(self):
        Usuario = get_user_model()
        pendiente = Usuario.objects.create_user(
            username="pendiente",
            email="pendiente@ejemplo.mx",
            password="Clave-segura-2026",
        )
        EmailAddress.objects.create(
            user=pendiente,
            email=pendiente.email,
            verified=False,
            primary=True,
        )
        respuesta = self.client.post(
            reverse("account_login"),
            {
                "login": "pendiente@ejemplo.mx",
                "password": "Clave-segura-2026",
            },
        )
        self.assertRedirects(respuesta, reverse("account_email_verification_sent"))
        self.assertFalse(respuesta.wsgi_request.user.is_authenticated)

    def test_pagina_salida_personalizada(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse("account_logout"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "account/logout.html")
        self.assertContains(respuesta, "Sí, cerrar sesión")
        self.assertContains(respuesta, "Cancelar")

    def test_cierre_sesion_por_post(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.post(reverse("account_logout"))
        self.assertRedirects(respuesta, reverse("inicio"))
        inicio = self.client.get(reverse("inicio"))
        self.assertFalse(inicio.wsgi_request.user.is_authenticated)

    def test_bloqueo_tras_cinco_intentos_fallidos(self):
        url = reverse("account_login")
        for _ in range(5):
            self.client.post(url, {"login": "ana@ejemplo.mx", "password": "otra-clave"})
        respuesta = self.client.post(
            url, {"login": "ana@ejemplo.mx", "password": "Clave-segura-2026"}
        )
        self.assertContains(respuesta, "Demasiados intentos fallidos")
        self.assertFalse(respuesta.wsgi_request.user.is_authenticated)


@override_settings(SOCIALACCOUNT_PROVIDERS={})
class PruebasRedesSociales(TestCase):
    proveedores = ["discord", "github", "gitlab", "google"]

    def test_sin_aplicaciones_no_hay_botones(self):
        respuesta = self.client.get(reverse("account_login"))
        self.assertNotContains(respuesta, "Continuar con")

    def test_botones_de_proveedores(self):
        for proveedor in self.proveedores:
            SocialApp.objects.create(
                provider=proveedor,
                name=proveedor.capitalize(),
                client_id="id-de-prueba",
                secret="secreto-de-prueba",
            )
        respuesta = self.client.get(reverse("account_login"))
        self.assertContains(respuesta, "Continuar con Discord")
        self.assertContains(respuesta, "Continuar con GitHub")
        self.assertContains(respuesta, "Continuar con GitLab")
        self.assertContains(respuesta, "Continuar con Google")

    def test_github_redirige_al_proveedor(self):
        SocialApp.objects.create(
            provider="github",
            name="GitHub",
            client_id="id-de-prueba",
            secret="secreto-de-prueba",
        )
        respuesta = self.client.post(reverse("github_login"))
        self.assertEqual(respuesta.status_code, 302)
        ubicacion = respuesta["Location"]
        self.assertTrue(ubicacion.startswith("https://github.com/login/oauth/authorize"))
        self.assertIn("client_id=id-de-prueba", ubicacion)
        self.assertIn("github%2Flogin%2Fcallback", ubicacion)

    @override_settings(
        SOCIALACCOUNT_PROVIDERS={
            "google": {
                "APPS": [
                    {
                        "client_id": "id-google-prueba",
                        "secret": "secreto-google-prueba",
                    }
                ],
                "AUTH_PARAMS": {"prompt": "select_account"},
            }
        }
    )
    def test_google_incluye_prompt_select_account(self):
        respuesta = self.client.post(reverse("google_login"))
        self.assertEqual(respuesta.status_code, 302)
        ubicacion = respuesta["Location"]
        self.assertIn("prompt=select_account", ubicacion)
        self.assertIn("client_id=id-google-prueba", ubicacion)


class PruebasCorreo(TestCase):
    def setUp(self):
        cache.clear()

    def enlace_del_correo(self):
        coincidencia = re.search(r"http://testserver(\S+)", mail.outbox[-1].body)
        self.assertIsNotNone(coincidencia)
        return coincidencia.group(1)

    def test_confirmar_correo(self):
        self.client.post(
            reverse("account_signup"),
            {
                "email": "confirmar@ejemplo.mx",
                "password1": "Clave-segura-2026",
                "password2": "Clave-segura-2026",
            },
        )
        enlace = self.enlace_del_correo()
        vista_confirmacion = self.client.get(enlace)
        self.assertContains(vista_confirmacion, "¿Confirmas que")

        respuesta = self.client.post(enlace)
        self.assertRedirects(respuesta, reverse("inicio"))
        inicio = self.client.get(reverse("inicio"))
        self.assertTrue(inicio.wsgi_request.user.is_authenticated)
        correo = EmailAddress.objects.get(email="confirmar@ejemplo.mx")
        self.assertTrue(correo.verified)

    def test_enlace_invalido(self):
        respuesta = self.client.get(reverse("account_confirm_email", args=["xyz"]))
        self.assertContains(respuesta, "no es válido")

    def test_pagina_revisa_tu_correo_reinicio(self):
        respuesta = self.client.get(reverse("account_reset_password_done"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "account/password_reset_done.html")
        self.assertContains(respuesta, "Revisa tu correo")

    def test_reiniciar_contrasena(self):
        Usuario = get_user_model()
        usuario = Usuario.objects.create_user(
            username="carlos",
            email="carlos@ejemplo.mx",
            password="Clave-inicial-2026",
        )
        EmailAddress.objects.create(
            user=usuario,
            email=usuario.email,
            verified=True,
            primary=True,
        )
        respuesta = self.client.post(
            reverse("account_reset_password"),
            {"email": "carlos@ejemplo.mx"},
        )
        self.assertRedirects(respuesta, reverse("account_reset_password_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "[Librería] Restablece tu contraseña")
        self.assertEqual(len(mail.outbox[0].alternatives), 1)
        self.assertEqual(mail.outbox[0].alternatives[0][1], "text/html")

        enlace = self.enlace_del_correo()
        respuesta_enlace = self.client.get(enlace, follow=True)
        url_cambio = respuesta_enlace.redirect_chain[-1][0]
        respuesta_cambio = self.client.post(
            url_cambio,
            {
                "password1": "Clave-nueva-2026",
                "password2": "Clave-nueva-2026",
            },
        )
        self.assertRedirects(
            respuesta_cambio, reverse("account_reset_password_from_key_done")
        )
        usuario.refresh_from_db()
        self.assertTrue(usuario.check_password("Clave-nueva-2026"))

    def test_reinicio_correo_desconocido(self):
        respuesta = self.client.post(
            reverse("account_reset_password"),
            {"email": "no-existe@ejemplo.mx"},
        )
        self.assertRedirects(respuesta, reverse("account_reset_password_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "[Librería] Cuenta desconocida")
