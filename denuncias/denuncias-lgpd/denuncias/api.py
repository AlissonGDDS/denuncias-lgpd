"""API (JSON) para um front-end consumir.

Pública:   POST /api/denuncias/            registrar denúncia
           POST /api/acompanhar/           ver andamento (protocolo + senha)
           POST /api/acompanhar/remover-dados/   titular apaga os próprios dados
Restrita:  POST /api/token/                analista obtém token de acesso
           GET  /api/painel/denuncias/                lista
           GET  /api/painel/denuncias/<protocolo>/    detalhe
           POST /api/painel/denuncias/<protocolo>/andamentos/   muda status
"""
from rest_framework import serializers, status
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.generics import ListAPIView, RetrieveAPIView, get_object_or_404
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import services
from .acesso import eh_analista
from .auditoria import registrar
from .models import Andamento, Denuncia, LogAuditoria
from .views import CAMPOS_SENSIVEIS


# ------------------------------------------------------------------ permissão
class IsAnalista(BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if eh_analista(request.user):
            return True
        registrar(LogAuditoria.Acao.ACESSO_NEGADO, request=request, detalhe=request.path)
        return False


# ---------------------------------------------------------------- serializers
class DenunciaCriarSerializer(serializers.Serializer):
    vinculo = serializers.ChoiceField(choices=Denuncia.Vinculo.choices)
    tipo = serializers.ChoiceField(choices=Denuncia.Tipo.choices)
    empresa = serializers.CharField(max_length=200)
    data_ocorrencia = serializers.DateField(required=False, allow_null=True)
    descricao = serializers.CharField(min_length=20, max_length=5000)
    anonima = serializers.BooleanField(default=True)
    nome = serializers.CharField(required=False, allow_blank=True, max_length=150, default="")
    contato = serializers.CharField(required=False, allow_blank=True, max_length=150, default="")
    consentimento = serializers.BooleanField(default=False)

    def validate(self, dados):
        erros = services.erros_identificacao(
            dados["anonima"], dados["nome"], dados["contato"], dados["consentimento"],
        )
        if erros:
            raise serializers.ValidationError(erros)
        return dados


class AcompanharSerializer(serializers.Serializer):
    protocolo = serializers.CharField(max_length=20)
    senha = serializers.CharField(max_length=30)


class AndamentoPublicoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Andamento
        fields = ["status", "mensagem_publica", "criado_em"]


class AndamentoInternoSerializer(serializers.ModelSerializer):
    autor = serializers.CharField(source="autor.username", default=None, read_only=True)

    class Meta:
        model = Andamento
        fields = ["status", "mensagem_publica", "nota_interna", "autor", "criado_em"]


class AndamentoCriarSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Denuncia.Status.choices)
    mensagem_publica = serializers.CharField(required=False, allow_blank=True, default="")
    nota_interna = serializers.CharField(required=False, allow_blank=True, default="")


class DenunciaResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Denuncia
        fields = ["protocolo", "tipo", "vinculo", "empresa", "status", "anonima", "criado_em"]


class DenunciaDetalheSerializer(serializers.ModelSerializer):
    andamentos = AndamentoInternoSerializer(many=True, read_only=True)

    class Meta:
        model = Denuncia
        fields = [
            "protocolo", "tipo", "vinculo", "empresa", "data_ocorrencia", "status", "descricao",
            "anonima", "nome_denunciante", "contato_denunciante", "consentimento_em",
            "criado_em", "atualizado_em", "andamentos",
        ]


def _acompanhamento_ou_none(request):
    entrada = AcompanharSerializer(data=request.data)
    entrada.is_valid(raise_exception=True)
    return services.buscar_para_acompanhamento(entrada.validated_data["protocolo"], entrada.validated_data["senha"])


# ------------------------------------------------------------------- públicas
class CriarDenunciaView(APIView):
    authentication_classes = []  # público: não exige login
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "denuncia"

    def post(self, request):
        entrada = DenunciaCriarSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        denuncia, senha = services.criar_denuncia(**entrada.validated_data)
        return Response(
            {"protocolo": denuncia.protocolo, "senha_acompanhamento": senha,
             "aviso": "Guarde a senha: ela não será mostrada novamente."},
            status=status.HTTP_201_CREATED,
        )


class AcompanharView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "acompanhar"

    def post(self, request):
        denuncia = _acompanhamento_ou_none(request)
        if denuncia is None:
            return Response({"detalhe": "Protocolo ou senha incorretos."}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            "protocolo": denuncia.protocolo,
            "status": denuncia.status,
            "andamentos": AndamentoPublicoSerializer(denuncia.andamentos.all(), many=True).data,
        })


class RemoverDadosView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "acompanhar"

    def post(self, request):
        denuncia = _acompanhamento_ou_none(request)
        if denuncia is None:
            return Response({"detalhe": "Protocolo ou senha incorretos."}, status=status.HTTP_404_NOT_FOUND)
        services.remover_identificacao(denuncia)
        return Response({"detalhe": "Dados de identificação removidos."})


# ------------------------------------------------------------------- restritas
class ObterTokenView(ObtainAuthToken):
    """Login do analista pela API: devolve um token para usar nas outras chamadas."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        resposta = super().post(request, *args, **kwargs)
        usuario = Token.objects.get(key=resposta.data["token"]).user
        if not eh_analista(usuario):
            return Response({"detalhe": "Este usuário não tem permissão de analista."}, status=status.HTTP_403_FORBIDDEN)
        registrar(LogAuditoria.Acao.LOGIN, request=request, usuario=usuario, detalhe="via API")
        return resposta


class ListaDenunciasView(ListAPIView):
    permission_classes = [IsAnalista]
    serializer_class = DenunciaResumoSerializer

    def get_queryset(self):
        return Denuncia.objects.defer(*CAMPOS_SENSIVEIS)

    def list(self, request, *args, **kwargs):
        registrar(LogAuditoria.Acao.VER_LISTA, request=request, detalhe="via API")
        return super().list(request, *args, **kwargs)


class DetalheDenunciaView(RetrieveAPIView):
    permission_classes = [IsAnalista]
    serializer_class = DenunciaDetalheSerializer
    queryset = Denuncia.objects.all()
    lookup_field = "protocolo"

    def retrieve(self, request, *args, **kwargs):
        resposta = super().retrieve(request, *args, **kwargs)
        registrar(LogAuditoria.Acao.VER_DENUNCIA, request=request, protocolo=kwargs["protocolo"], detalhe="via API")
        return resposta


class NovoAndamentoView(APIView):
    permission_classes = [IsAnalista]

    def post(self, request, protocolo):
        denuncia = get_object_or_404(Denuncia, protocolo=protocolo)
        entrada = AndamentoCriarSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        anterior = denuncia.status
        services.registrar_andamento(denuncia, autor=request.user, **entrada.validated_data)
        registrar(
            LogAuditoria.Acao.ALTERAR_STATUS, request=request, protocolo=protocolo,
            detalhe=f"{anterior} -> {entrada.validated_data['status']} (via API)",
        )
        return Response({"protocolo": protocolo, "status": denuncia.status}, status=status.HTTP_201_CREATED)
