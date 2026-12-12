import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.http import urlencode

from libros.models import Libro

from .models import Orden

SECRETO_DE_PRUEBA = "whsec_prueba"


def firmar(cuerpo, secreto=SECRETO_DE_PRUEBA):
    marca = int(time.time())
    firma = hmac.new(
        secreto.encode(), f"{marca}.{cuerpo}".encode(), hashlib.sha256
    ).hexdigest()
    return f"t={marca},v1={firma}"


@override_settings(
    STRIPE_SECRET_KEY="sk_test_prueba", STRIPE_WEBHOOK_SECRET=SECRETO_DE_PRUEBA
)
class PruebasOrdenes(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.lectora = get_user_model().objects.create_user(
            username="lectora", email="lectora@ejemplo.mx", password="Clave-segura-2026"
        )
        cls.libro = Libro.objects.create(
            titulo="Aura", autor="Carlos Fuentes", precio="159.00"
        )
        cls.url = reverse("comprar_libro", args=[cls.libro.pk])

    def test_comprar_requiere_sesion(self):
        respuesta = self.client.post(self.url)
        url_login = f"{reverse('account_login')}?{urlencode({'next': self.url})}"
        self.assertRedirects(respuesta, url_login)
        self.assertFalse(Orden.objects.exists())

    @patch("ordenes.views.cliente_stripe")
    def test_comprar_crea_orden_y_redirige_a_stripe(self, cliente_stripe):
        crear = cliente_stripe.return_value.v1.checkout.sessions.create
        crear.return_value = SimpleNamespace(
            id="cs_test_123", url="https://checkout.stripe.com/c/pay/cs_test_123"
        )
        self.client.force_login(self.lectora)
        respuesta = self.client.post(self.url)
        self.assertRedirects(
            respuesta,
            "https://checkout.stripe.com/c/pay/cs_test_123",
            fetch_redirect_response=False,
        )
        orden = Orden.objects.get()
        self.assertEqual(orden.estado, Orden.Estado.PENDIENTE)
        self.assertEqual(orden.sesion_stripe, "cs_test_123")
        parametros = crear.call_args.kwargs["params"]
        self.assertEqual(
            parametros["line_items"][0]["price_data"]["unit_amount"], 15900
        )
        self.assertEqual(parametros["client_reference_id"], str(orden.id))

    def crear_orden(self):
        return Orden.objects.create(
            comprador=self.lectora,
            libro=self.libro,
            precio="159.00",
            sesion_stripe="cs_test_123",
        )

    def enviar_evento(self, cuerpo, firma):
        return self.client.post(
            reverse("webhook_stripe"),
            cuerpo,
            content_type="application/json",
            headers={"Stripe-Signature": firma},
        )

    def evento_pagado(self):
        return json.dumps(
            {
                "id": "evt_prueba",
                "object": "event",
                "type": "checkout.session.completed",
                "data": {
                    "object": {
                        "object": "checkout.session",
                        "id": "cs_test_123",
                        "payment_status": "paid",
                    }
                },
            }
        )

    def test_webhook_marca_la_orden_como_pagada_y_envia_correo(self):
        orden = self.crear_orden()
        cuerpo = self.evento_pagado()
        respuesta = self.enviar_evento(cuerpo, firmar(cuerpo))
        self.assertEqual(respuesta.status_code, 200)
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PAGADA)
        self.assertIsNotNone(orden.fecha_pago)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Confirmación de compra", mail.outbox[0].subject)
        self.assertEqual(mail.outbox[0].to, ["lectora@ejemplo.mx"])

    def test_webhook_rechaza_firma_falsa(self):
        orden = self.crear_orden()
        cuerpo = self.evento_pagado()
        respuesta = self.enviar_evento(cuerpo, firmar(cuerpo, "whsec_otro"))
        self.assertEqual(respuesta.status_code, 400)
        orden.refresh_from_db()
        self.assertEqual(orden.estado, Orden.Estado.PENDIENTE)
        self.assertEqual(len(mail.outbox), 0)

    def test_webhook_repetido_no_cambia_la_fecha_ni_repite_correo(self):
        orden = self.crear_orden()
        cuerpo = self.evento_pagado()
        self.enviar_evento(cuerpo, firmar(cuerpo))
        orden.refresh_from_db()
        primera_fecha = orden.fecha_pago
        self.enviar_evento(cuerpo, firmar(cuerpo))
        orden.refresh_from_db()
        self.assertEqual(orden.fecha_pago, primera_fecha)
        self.assertEqual(len(mail.outbox), 1)

    def test_detalle_muestra_ya_lo_compraste_si_esta_pagada(self):
        self.client.force_login(self.lectora)
        antes = self.client.get(self.libro.get_absolute_url())
        self.assertContains(antes, "Comprar")
        self.assertNotContains(antes, "Ya lo compraste")

        Orden.objects.create(
            comprador=self.lectora,
            libro=self.libro,
            precio="159.00",
            estado=Orden.Estado.PAGADA,
        )
        despues = self.client.get(self.libro.get_absolute_url())
        self.assertContains(despues, "Ya lo compraste")
        self.assertNotContains(despues, reverse("comprar_libro", args=[self.libro.pk]))

    def test_mis_compras_solo_muestra_las_propias(self):
        self.crear_orden()
        otro = get_user_model().objects.create_user(
            username="otro", email="otro@ejemplo.mx", password="Clave-segura-2026"
        )
        self.client.force_login(otro)
        respuesta = self.client.get(reverse("mis_ordenes"))
        self.assertContains(respuesta, "Todavía no has comprado ningún libro.")
        self.client.force_login(self.lectora)
        respuesta = self.client.get(reverse("mis_ordenes"))
        self.assertContains(respuesta, "Aura")

    def test_mis_compras_requiere_sesion(self):
        respuesta = self.client.get(reverse("mis_ordenes"))
        url_login = f"{reverse('account_login')}?{urlencode({'next': reverse('mis_ordenes')})}"
        self.assertRedirects(respuesta, url_login)

    def test_orden_exito_no_expone_orden_ajena(self):
        Orden.objects.create(
            comprador=self.lectora,
            libro=self.libro,
            precio="159.00",
            estado=Orden.Estado.PAGADA,
            sesion_stripe="cs_privada_999",
        )
        otro = get_user_model().objects.create_user(
            username="curioso", email="curioso@ejemplo.mx", password="Clave-segura-2026"
        )
        self.client.force_login(otro)
        respuesta = self.client.get(reverse("orden_exito"), {"session_id": "cs_privada_999"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(respuesta.context["orden"])
        self.assertNotContains(respuesta, "Aura")

    @patch("ordenes.views.cliente_stripe")
    def test_comprar_libro_ya_comprado_no_crea_nueva_orden(self, cliente_stripe):
        Orden.objects.create(
            comprador=self.lectora,
            libro=self.libro,
            precio="159.00",
            estado=Orden.Estado.PAGADA,
        )
        self.client.force_login(self.lectora)
        respuesta = self.client.post(self.url, follow=True)
        self.assertRedirects(respuesta, self.libro.get_absolute_url())
        self.assertContains(respuesta, "Ya compraste este libro.")
        self.assertEqual(Orden.objects.count(), 1)
        cliente_stripe.assert_not_called()
