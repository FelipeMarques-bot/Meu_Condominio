from datetime import timedelta
from decimal import Decimal

from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.usuarios.models import Unidade

from .models import Reserva
from .prazos import alertar_falta_checkin, enviar_lembretes_inicio
from .tests import criar_base, criar_morador, criar_sindico


def criar_reserva_hoje(condominio, local, unidade, solicitante, **kwargs):
    agora = timezone.localtime()
    inicio = agora.replace(hour=12, minute=0, second=0, microsecond=0)
    return Reserva.objects.create(
        condominio=condominio,
        local=local,
        unidade=unidade,
        solicitante=solicitante,
        inicio=inicio,
        fim=inicio + timedelta(hours=2),
        valor=local.valor,
        status=Reserva.Status.CONFIRMADA,
        confirmado_em=agora,
        **kwargs,
    )


class UsoPorQrTests(TestCase):
    def setUp(self):
        self.condominio, self.local, self.unidade = criar_base()
        self.morador = criar_morador(self.unidade)
        self.sindico = criar_sindico(self.condominio, self.unidade)
        self.client.force_login(self.morador)

    def test_morador_confirma_uso_escaneando_qr(self):
        reserva = criar_reserva_hoje(
            self.condominio, self.local, self.unidade, self.morador
        )

        resposta = self.client.get(
            reverse("quiosque", kwargs={"slug": self.condominio.slug})
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, self.local.nome)

        resposta = self.client.post(
            reverse(
                "confirmar_uso_qr",
                kwargs={"slug": self.condominio.slug, "pk": reserva.pk},
            )
        )
        self.assertRedirects(
            resposta,
            reverse("quiosque", kwargs={"slug": self.condominio.slug}),
            fetch_redirect_response=False,
        )
        reserva.refresh_from_db()
        self.assertIsNotNone(reserva.checkin_em)
        self.assertEqual(reserva.checkin_por, self.morador)
        self.assertEqual(reserva.checkin_origem, Reserva.OrigemCheckin.QR)
        self.assertEqual(len(mail.outbox), 1)

    def test_morador_nao_confirma_reserva_de_outra_unidade(self):
        outra_unidade = Unidade.objects.create(
            condominio=self.condominio, bloco="B", numero="202"
        )
        outro_morador = criar_morador(outra_unidade, username="vizinho")
        reserva = criar_reserva_hoje(
            self.condominio, self.local, outra_unidade, outro_morador
        )

        resposta = self.client.post(
            reverse(
                "confirmar_uso_qr",
                kwargs={"slug": self.condominio.slug, "pk": reserva.pk},
            )
        )

        self.assertEqual(resposta.status_code, 403)
        reserva.refresh_from_db()
        self.assertIsNone(reserva.checkin_em)

    def test_sindico_marca_nao_usado_e_libera_credito(self):
        reserva = criar_reserva_hoje(
            self.condominio, self.local, self.unidade, self.morador
        )
        self.client.force_login(self.sindico)

        resposta = self.client.post(
            reverse(
                "marcar_nao_usado",
                kwargs={"slug": self.condominio.slug, "pk": reserva.pk},
            )
        )

        self.assertRedirects(
            resposta,
            reverse("checkin", kwargs={"slug": self.condominio.slug}),
            fetch_redirect_response=False,
        )
        reserva.refresh_from_db()
        self.assertTrue(reserva.nao_usado)
        self.assertIsNotNone(reserva.credito_concedido_em)
        self.assertTrue(reserva.credito_disponivel)

        self.client.force_login(self.morador)
        resposta = self.client.get(
            reverse("minhas_reservas", kwargs={"slug": self.condominio.slug})
        )
        self.assertContains(resposta, "Créditos disponíveis")
        self.assertContains(resposta, "Reservar em outro dia")

    def test_credito_confirma_nova_reserva_sem_pix(self):
        agora = timezone.now()
        antiga = Reserva.objects.create(
            condominio=self.condominio,
            local=self.local,
            unidade=self.unidade,
            solicitante=self.morador,
            inicio=agora - timedelta(days=2),
            fim=agora - timedelta(days=2) + timedelta(hours=2),
            valor=Decimal("180.00"),
            status=Reserva.Status.CONFIRMADA,
            confirmado_em=agora - timedelta(days=3),
            nao_usado=True,
            credito_concedido_em=agora - timedelta(days=1),
        )
        alvo = timezone.localtime(agora) + timedelta(days=3)

        resposta = self.client.post(
            reverse(
                "reservar",
                kwargs={"slug": self.condominio.slug, "local_slug": self.local.slug},
            ),
            {
                "data": alvo.strftime("%Y-%m-%d"),
                "hora_inicio": "10:00",
                "hora_fim": "14:00",
                "unidade": self.unidade.pk,
            },
        )

        nova = Reserva.objects.exclude(pk=antiga.pk).get()
        self.assertRedirects(
            resposta,
            reverse(
                "reserva_detalhe",
                kwargs={"slug": self.condominio.slug, "pk": nova.pk},
            ),
            fetch_redirect_response=False,
        )
        self.assertEqual(nova.status, Reserva.Status.CONFIRMADA)
        self.assertEqual(nova.credito_de_id, antiga.pk)
        antiga.refresh_from_db()
        self.assertIsNotNone(antiga.credito_usado_em)
        self.assertFalse(antiga.credito_disponivel)


class AvisosDeUsoTests(TestCase):
    def setUp(self):
        self.condominio, self.local, self.unidade = criar_base()
        self.morador = criar_morador(self.unidade)
        self.sindico = criar_sindico(self.condominio, self.unidade)

    def test_lembrete_no_inicio_da_reserva(self):
        agora = timezone.now()
        reserva = Reserva.objects.create(
            condominio=self.condominio,
            local=self.local,
            unidade=self.unidade,
            solicitante=self.morador,
            inicio=agora + timedelta(minutes=10),
            fim=agora + timedelta(hours=2),
            valor=self.local.valor,
            status=Reserva.Status.CONFIRMADA,
            confirmado_em=agora,
        )

        total = enviar_lembretes_inicio(agora)

        self.assertEqual(total, 1)
        reserva.refresh_from_db()
        self.assertTrue(reserva.lembrete_inicio_enviado)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Sua reserva começa agora", mail.outbox[0].subject)

    def test_sindico_recebe_aviso_de_qr_nao_escaneado(self):
        agora = timezone.now()
        reserva = Reserva.objects.create(
            condominio=self.condominio,
            local=self.local,
            unidade=self.unidade,
            solicitante=self.morador,
            inicio=agora - timedelta(hours=1),
            fim=agora + timedelta(hours=1),
            valor=self.local.valor,
            status=Reserva.Status.CONFIRMADA,
            confirmado_em=agora - timedelta(days=1),
        )

        total = alertar_falta_checkin(agora)

        self.assertEqual(total, 1)
        reserva.refresh_from_db()
        self.assertIsNotNone(reserva.aviso_falta_checkin_em)
        destinatarios = [email for mensagem in mail.outbox for email in mensagem.to]
        self.assertIn(self.sindico.email, destinatarios)
        self.assertTrue(
            any("QR não escaneado" in mensagem.subject for mensagem in mail.outbox)
        )
