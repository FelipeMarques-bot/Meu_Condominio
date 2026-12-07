from django.urls import path

from . import views

urlpatterns = [
    path("c/<slug:slug>/reservar/<slug:local_slug>/", views.reservar, name="reservar"),
    path(
        "c/<slug:slug>/reservar/<slug:local_slug>/espera/",
        views.entrar_na_espera,
        name="entrar_na_espera",
    ),
    path(
        "c/<slug:slug>/esperas/<int:pk>/cancelar/",
        views.cancelar_espera,
        name="cancelar_espera",
    ),
    path("c/<slug:slug>/quiosque/", views.quiosque, name="quiosque"),
    path("c/<slug:slug>/quiosque/qr/", views.quiosque_qr, name="quiosque_qr"),
    path(
        "c/<slug:slug>/quiosque/<slug:local_slug>/",
        views.quiosque,
        name="quiosque_local",
    ),
    path(
        "c/<slug:slug>/quiosque/<slug:local_slug>/qr/",
        views.quiosque_qr,
        name="quiosque_local_qr",
    ),
    path("c/<slug:slug>/checkin/", views.checkin, name="checkin"),
    path("c/<slug:slug>/relatorios/", views.relatorios, name="relatorios"),
    path("c/<slug:slug>/reservas/", views.minhas_reservas, name="minhas_reservas"),
    path(
        "c/<slug:slug>/reservas/resultados/visto/",
        views.marcar_resultados_vistos,
        name="marcar_resultados_vistos",
    ),
    path(
        "c/<slug:slug>/reservas/esperas/visto/",
        views.marcar_esperas_vistas,
        name="marcar_esperas_vistas",
    ),
    path("c/<slug:slug>/reservas/<int:pk>/", views.reserva_detalhe, name="reserva_detalhe"),
    path("c/<slug:slug>/reservas/<int:pk>/qr/", views.reserva_qr, name="reserva_qr"),
    path(
        "c/<slug:slug>/reservas/<int:pk>/checkin/",
        views.confirmar_uso,
        name="confirmar_uso",
    ),
    path(
        "c/<slug:slug>/reservas/<int:pk>/uso/",
        views.confirmar_uso_qr,
        name="confirmar_uso_qr",
    ),
    path("c/<slug:slug>/reservas/<int:pk>/pagamento/", views.pagamento, name="pagamento"),
    path(
        "c/<slug:slug>/reservas/<int:pk>/comprovante/",
        views.enviar_comprovante,
        name="enviar_comprovante",
    ),
    path(
        "c/<slug:slug>/reservas/<int:pk>/comprovante/arquivo/",
        views.baixar_comprovante,
        name="baixar_comprovante",
    ),
    path(
        "c/<slug:slug>/reservas/<int:pk>/cancelar/",
        views.cancelar_reserva,
        name="cancelar_reserva",
    ),
    path("c/<slug:slug>/painel/", views.painel, name="painel"),
    path(
        "c/<slug:slug>/painel/reservas/<int:pk>/",
        views.analise_reserva,
        name="analise_reserva",
    ),
    path(
        "c/<slug:slug>/painel/reservas/<int:pk>/confirmar/",
        views.confirmar_reserva,
        name="confirmar_reserva",
    ),
    path(
        "c/<slug:slug>/painel/reservas/<int:pk>/rejeitar/",
        views.rejeitar_reserva,
        name="rejeitar_reserva",
    ),
    path(
        "c/<slug:slug>/painel/reservas/<int:pk>/uso/",
        views.marcar_uso,
        name="marcar_uso",
    ),
    path(
        "c/<slug:slug>/painel/reservas/<int:pk>/nao-usado/",
        views.marcar_nao_usado,
        name="marcar_nao_usado",
    ),
]
