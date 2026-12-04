from datetime import date
from django.contrib.auth import get_user_model
from django.test import TestCase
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
