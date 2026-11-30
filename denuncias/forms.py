"""Formulários: validam o que a pessoa digitou antes de a gente guardar."""
from django import forms
from django.utils import timezone

from .models import Denuncia
from .services import erros_identificacao


class DenunciaForm(forms.Form):
    vinculo = forms.ChoiceField(label="Qual é a sua relação com a empresa?", choices=Denuncia.Vinculo.choices)
    tipo = forms.ChoiceField(label="O que você quer relatar?", choices=Denuncia.Tipo.choices)
    empresa = forms.CharField(label="Empresa ou área envolvida", max_length=200)
    data_ocorrencia = forms.DateField(
        label="Quando aconteceu? (opcional)", required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    descricao = forms.CharField(
        label="O que aconteceu?", min_length=20, max_length=5000,
        widget=forms.Textarea(attrs={"rows": 7}),
        help_text="Conte os fatos. Evite incluir dados pessoais de terceiros além do necessário.",
    )
    anonima = forms.BooleanField(
        label="Quero denunciar de forma anônima", required=False, initial=True,
        help_text="Se marcado, não guardamos nome nem contato.",
    )
    nome = forms.CharField(label="Seu nome (opcional)", required=False, max_length=150)
    contato = forms.CharField(label="E-mail ou telefone para contato", required=False, max_length=150)
    consentimento = forms.BooleanField(
        required=False,
        label="Autorizo o uso do meu nome e contato somente para apurar esta denúncia.",
    )

    def clean_data_ocorrencia(self):
        data = self.cleaned_data.get("data_ocorrencia")
        if data and data > timezone.localdate():
            raise forms.ValidationError("A data não pode estar no futuro.")
        return data

    def clean(self):
        dados = super().clean()
        erros = erros_identificacao(
            dados.get("anonima"), dados.get("nome"), dados.get("contato"), dados.get("consentimento"),
        )
        for campo, mensagem in erros.items():
            self.add_error(campo, mensagem)
        return dados


class AcompanharForm(forms.Form):
    protocolo = forms.CharField(label="Número do protocolo", max_length=20)
    senha = forms.CharField(label="Senha de acompanhamento", max_length=30)


class AndamentoForm(forms.Form):
    status = forms.ChoiceField(label="Novo status", choices=Denuncia.Status.choices)
    mensagem_publica = forms.CharField(
        label="Mensagem para o denunciante (ele vai ler)", required=False, widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Não escreva aqui nada que identifique pessoas ou revele detalhes da investigação.",
    )
    nota_interna = forms.CharField(
        label="Nota interna (só a equipe vê)", required=False, widget=forms.Textarea(attrs={"rows": 3}),
    )
