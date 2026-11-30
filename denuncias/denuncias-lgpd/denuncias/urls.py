from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("denunciar/", views.nova_denuncia, name="nova_denuncia"),
    path("denunciar/enviada/", views.confirmacao, name="confirmacao"),
    path("acompanhar/", views.acompanhar, name="acompanhar"),
    path("privacidade/", views.privacidade, name="privacidade"),
    # Área dos analistas
    path("entrar/", auth_views.LoginView.as_view(), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    path("painel/", views.painel_lista, name="painel_lista"),
    path("painel/<str:protocolo>/", views.painel_detalhe, name="painel_detalhe"),
    path("auditoria/", views.auditoria, name="auditoria"),
]
