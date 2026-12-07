from datetime import datetime, time, timedelta

from django.utils import timezone

from apps.core.models import ConfiguracaoCondominio
from apps.core.notifications import (
    notificar_falta_checkin,
    notificar_lembrete_inicio,
    notificar_lembrete_reserva,
    notificar_prazo_vencido,
    notificar_reserva_expirada,
    notificar_vaga_liberada,
)

from .models import ListaEspera, Reserva

TOLERANCIA_CHECKIN_MINUTOS = 30


def _base():
    return Reserva.all_objects.select_related(
        "local", "unidade", "solicitante", "condominio"
    )


def expirar_sem_comprovante(agora=None) -> int:
    agora = agora or timezone.now()
    total = 0
    reservas = _base().filter(
        status=Reserva.Status.AGUARDANDO_COMPROVANTE,
        expira_em__lt=agora,
    )
    for reserva in reservas:
        reserva.status = Reserva.Status.EXPIRADA
        reserva.save(update_fields=["status", "atualizado_em"])
        notificar_reserva_expirada(reserva, "prazo para envio do comprovante")
        liberar_lista_espera(reserva)
        total += 1
    return total


def alertar_prazos(agora=None) -> int:
    agora = agora or timezone.now()
    total = 0
    reservas = _base().filter(
        status=Reserva.Status.EM_ANALISE,
        prazo_analise_em__lt=agora,
        prazo_alertado=False,
    )
    politicas = dict(
        ConfiguracaoCondominio.objects.values_list(
            "condominio_id", "politica_prazo_analise"
        )
    )
    for reserva in reservas:
        politica = politicas.get(
            reserva.condominio_id,
            ConfiguracaoCondominio.PoliticaPrazo.MANTER,
        )
        reserva.prazo_alertado = True
        if politica == ConfiguracaoCondominio.PoliticaPrazo.CANCELAR:
            reserva.status = Reserva.Status.EXPIRADA
            reserva.save(
                update_fields=["status", "prazo_alertado", "atualizado_em"]
            )
            notificar_reserva_expirada(reserva, "prazo de análise vencido")
            liberar_lista_espera(reserva)
        else:
            reserva.save(update_fields=["prazo_alertado", "atualizado_em"])
            notificar_prazo_vencido(reserva)
        total += 1
    return total


def enviar_lembretes(dias: int = 1, agora=None) -> int:
    if dias < 0:
        return 0
    agora = agora or timezone.now()
    dia = timezone.localtime(agora + timedelta(days=dias)).date()
    inicio = timezone.make_aware(datetime.combine(dia, time.min))
    fim = inicio + timedelta(days=1)

    total = 0
    reservas = _base().filter(
        status=Reserva.Status.CONFIRMADA,
        inicio__gte=inicio,
        inicio__lt=fim,
        lembrete_enviado=False,
    )
    for reserva in reservas:
        reserva.lembrete_enviado = True
        reserva.save(update_fields=["lembrete_enviado", "atualizado_em"])
        notificar_lembrete_reserva(reserva)
        total += 1
    return total


def enviar_lembretes_inicio(agora=None) -> int:
    """Avisa o morador quando a reserva começa, pedindo o QR do quiosque."""
    agora = agora or timezone.now()
    limite = agora + timedelta(minutes=15)
    total = 0
    reservas = _base().filter(
        status=Reserva.Status.CONFIRMADA,
        checkin_em__isnull=True,
        nao_usado=False,
        lembrete_inicio_enviado=False,
        inicio__lte=limite,
        fim__gte=agora,
    ).exclude(local__qr_code="")
    for reserva in reservas:
        reserva.lembrete_inicio_enviado = True
        reserva.save(update_fields=["lembrete_inicio_enviado", "atualizado_em"])
        notificar_lembrete_inicio(reserva)
        total += 1
    return total


def alertar_falta_checkin(agora=None) -> int:
    """Avisa o síndico quando o QR do quiosque não foi escaneado."""
    agora = agora or timezone.now()
    limite = agora - timedelta(minutes=TOLERANCIA_CHECKIN_MINUTOS)
    total = 0
    reservas = _base().filter(
        status=Reserva.Status.CONFIRMADA,
        checkin_em__isnull=True,
        nao_usado=False,
        aviso_falta_checkin_em__isnull=True,
        inicio__lte=limite,
        inicio__gte=agora - timedelta(days=1),
        fim__gte=agora - timedelta(hours=6),
    ).exclude(local__qr_code="")
    for reserva in reservas:
        reserva.aviso_falta_checkin_em = agora
        reserva.save(update_fields=["aviso_falta_checkin_em", "atualizado_em"])
        notificar_falta_checkin(reserva)
        total += 1
    return total


def processar_prazos(dias_lembrete: int = 1) -> dict:
    from apps.core.vencimentos import enviar_avisos_vencimento

    agora = timezone.now()
    return {
        "expiradas": expirar_sem_comprovante(agora),
        "prazos_vencidos": alertar_prazos(agora),
        "lembretes": enviar_lembretes(dias_lembrete, agora),
        "lembretes_inicio": enviar_lembretes_inicio(agora),
        "falta_checkin": alertar_falta_checkin(agora),
        "avisos_vencimento": enviar_avisos_vencimento(),
    }


def liberar_lista_espera(reserva) -> int:
    dia = timezone.localtime(reserva.inicio).date()
    entradas = ListaEspera.all_objects.filter(
        local=reserva.local,
        data=dia,
        status=ListaEspera.Status.AGUARDANDO,
    ).select_related("solicitante", "local")
    total = 0
    for entrada in entradas:
        entrada.status = ListaEspera.Status.AVISADO
        entrada.avisado_em = timezone.now()
        entrada.save(update_fields=["status", "avisado_em"])
        notificar_vaga_liberada(entrada)
        total += 1
    return total
