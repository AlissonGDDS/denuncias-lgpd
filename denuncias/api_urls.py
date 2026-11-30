from django.urls import path

from . import api

urlpatterns = [
    path("denuncias/", api.CriarDenunciaView.as_view()),
    path("acompanhar/", api.AcompanharView.as_view()),
    path("acompanhar/remover-dados/", api.RemoverDadosView.as_view()),
    path("token/", api.ObterTokenView.as_view()),
    path("painel/denuncias/", api.ListaDenunciasView.as_view()),
    path("painel/denuncias/<str:protocolo>/", api.DetalheDenunciaView.as_view()),
    path("painel/denuncias/<str:protocolo>/andamentos/", api.NovoAndamentoView.as_view()),
]
