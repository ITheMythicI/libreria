from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import resolve, reverse

from .forms import FormularioCambioUsuario, FormularioCreacionUsuario
from .views import VistaRegistro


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
        url = reverse("registro")
        self.respuesta = self.client.get(url)

    def test_plantilla_registro(self):
        self.assertEqual(self.respuesta.status_code, 200)
        self.assertTemplateUsed(self.respuesta, "registration/registro.html")
        self.assertContains(self.respuesta, "Registrarse")
        self.assertNotContains(self.respuesta, "Hola, ¿estás perdido?")

    def test_formulario_registro(self):
        formulario = self.respuesta.context.get("form")
        self.assertIsInstance(formulario, FormularioCreacionUsuario)
        self.assertContains(self.respuesta, "csrfmiddlewaretoken")
        self.assertContains(self.respuesta, "form-control")

    def test_url_resuelve_vista_registro(self):
        vista = resolve("/cuentas/registro/")
        self.assertEqual(vista.func.view_class, VistaRegistro)

    def test_registro_crea_usuario(self):
        respuesta = self.client.post(
            reverse("registro"),
            {
                "username": "nuevo_lector",
                "email": "lector@ejemplo.mx",
                "password1": "ClaveSegura2026!",
                "password2": "ClaveSegura2026!",
            },
        )
        self.assertRedirects(respuesta, reverse("login"))
        Usuario = get_user_model()
        self.assertTrue(Usuario.objects.filter(username="nuevo_lector").exists())


class PruebasSesion(TestCase):
    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.usuario = Usuario.objects.create_user(
            username="erick_sesion",
            email="erick.sesion@ejemplo.mx",
            password="ClaveSegura2026!",
        )

    def test_plantilla_login(self):
        respuesta = self.client.get("/cuentas/login/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "registration/login.html")

    def test_inicio_sesion_redirige_a_inicio(self):
        respuesta = self.client.post(
            reverse("login"),
            {
                "username": "erick_sesion",
                "password": "ClaveSegura2026!",
            },
        )
        self.assertRedirects(respuesta, reverse("inicio"))

    def test_logout_requiere_post(self):
        self.client.force_login(self.usuario)
        respuesta_get = self.client.get("/cuentas/logout/")
        self.assertEqual(respuesta_get.status_code, 405)

        respuesta_post = self.client.post("/cuentas/logout/")
        self.assertRedirects(respuesta_post, reverse("inicio"))

    def test_inicio_muestra_saludo_segun_sesion(self):
        respuesta_sin_sesion = self.client.get(reverse("inicio"))
        self.assertNotContains(respuesta_sin_sesion, "Hola")

        self.client.force_login(self.usuario)
        respuesta_con_sesion = self.client.get(reverse("inicio"))
        self.assertContains(respuesta_con_sesion, "Hola")
