"""Telas do sistema.

Parte pública (qualquer pessoa):   home, denunciar, acompanhar, privacidade
Parte restrita (só analistas):     painel, detalhe da denúncia
Parte do administrador:            auditoria
"""
from django.conf import settings
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from . import ratelimit, services
from .acesso import analista_required, superusuario_required
from .auditoria import registrar
from .forms import AcompanharForm, AndamentoForm, DenunciaForm
from .models import Denuncia, LogAuditoria

# Campos sensíveis: na lista eles NÃO são nem lidos do banco (menos exposição)
CAMPOS_SENSIVEIS = ("descricao", "nome_denunciante", "contato_denunciante")


# ----------------------------------------------------------------- parte pública
def home(request):
    return render(request, "denuncias/home.html")


def privacidade(request):
    contexto = {"encarregado_email": settings.ENCARREGADO_EMAIL, "retencao_dias": settings.RETENCAO_DIAS}
    return render(request, "denuncias/privacidade.html", contexto)


@never_cache
def nova_denuncia(request):
    if request.method == "POST":
        if ratelimit.excedeu("nova", request, 5):
            messages.error(request, "Muitas denúncias enviadas deste local. Tente novamente mais tarde.")
            return render(request, "denuncias/nova_denuncia.html", {"form": DenunciaForm(request.POST)}, status=429)

        form = DenunciaForm(request.POST)
        if form.is_valid():
            denuncia, senha = services.criar_denuncia(**form.cleaned_data)
            ratelimit.contar("nova", request, 3600)
            # A senha vai pela sessão (e não pela URL) e só é mostrada uma vez
            request.session["recibo"] = {"protocolo": denuncia.protocolo, "senha": senha}
            return redirect("confirmacao")
    else:
        form = DenunciaForm()
    return render(request, "denuncias/nova_denuncia.html", {"form": form})


@never_cache
def confirmacao(request):
    recibo = request.session.pop("recibo", None)  # pop = lê e apaga: só aparece uma vez
    if recibo is None:
        return redirect("home")
    return render(request, "denuncias/confirmacao.html", {"recibo": recibo})


@never_cache
def acompanhar(request):
    form = AcompanharForm(request.POST or None)
    denuncia = None

    if request.method == "POST":
        if ratelimit.excedeu("acompanhar", request, 10):
            messages.error(request, "Muitas tentativas. Aguarde alguns minutos e tente de novo.")
            return render(request, "denuncias/acompanhar.html", {"form": form}, status=429)

        if form.is_valid():
            acao = request.POST.get("acao")
            denuncia = services.buscar_para_acompanhamento(form.cleaned_data["protocolo"], form.cleaned_data["senha"])
            if denuncia is None:
                ratelimit.contar("acompanhar", request, 900)
                form.add_error(None, "Protocolo ou senha incorretos.")
            elif acao == "remover_dados":
                services.remover_identificacao(denuncia)
                messages.success(request, "Seus dados de identificação foram removidos.")

    return render(request, "denuncias/acompanhar.html", {"form": form, "denuncia": denuncia})


# ---------------------------------------------------------------- parte restrita
@never_cache
@analista_required
def painel_lista(request):
    status = request.GET.get("status", "")
    denuncias = Denuncia.objects.defer(*CAMPOS_SENSIVEIS)
    if status in Denuncia.Status.values:
        denuncias = denuncias.filter(status=status)
    else:
        status = ""

    registrar(LogAuditoria.Acao.VER_LISTA, request=request, detalhe=f"filtro={status or 'todos'}")
    contexto = {"denuncias": denuncias, "status_atual": status, "opcoes_status": Denuncia.Status.choices}
    return render(request, "denuncias/painel_lista.html", contexto)


@never_cache
@analista_required
def painel_detalhe(request, protocolo):
    denuncia = get_object_or_404(Denuncia, protocolo=protocolo)

    if request.method == "POST":
        form = AndamentoForm(request.POST)
        if form.is_valid():
            anterior = denuncia.status
            services.registrar_andamento(denuncia, autor=request.user, **form.cleaned_data)
            registrar(
                LogAuditoria.Acao.ALTERAR_STATUS, request=request, protocolo=denuncia.protocolo,
                detalhe=f"{anterior} -> {form.cleaned_data['status']}",
            )
            messages.success(request, "Andamento registrado.")
            return redirect("painel_detalhe", protocolo=denuncia.protocolo)
    else:
        registrar(LogAuditoria.Acao.VER_DENUNCIA, request=request, protocolo=denuncia.protocolo)
        form = AndamentoForm(initial={"status": denuncia.status})

    return render(request, "denuncias/painel_detalhe.html", {
        "denuncia": denuncia, "andamentos": denuncia.andamentos.select_related("autor"), "form": form,
    })


@never_cache
@superusuario_required
def auditoria(request):
    registrar(LogAuditoria.Acao.VER_AUDITORIA, request=request)
    return render(request, "denuncias/auditoria.html", {"logs": LogAuditoria.objects.all()[:200]})
