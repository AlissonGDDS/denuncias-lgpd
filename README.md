# Canal Seguro: sistema de denúncias de vazamento de dados

Sistema web em **Django (Python)** onde colaboradores, parceiros e terceiros relatam, de forma
segura e confidencial, vazamentos de dados, práticas inadequadas de segurança ou atividades
suspeitas. O próprio sistema trata dados sensíveis e foi construído seguindo a **LGPD**
(Lei nº 13.709/2018). Projeto Integrador VI-B (2026.2).

## Funcionalidades

- **Denúncia anônima ou identificada**, com consentimento registrado para quem se identifica.
- **Protocolo e senha de acompanhamento**: o denunciante acompanha o andamento sem precisar se identificar.
- **Painel da equipe** (analistas): lista, detalhe, mudança de status, mensagem pública e nota interna.
- **Criptografia em repouso** do texto da denúncia, do nome, do contato e das notas internas.
- **Trilha de auditoria** de acessos, que não pode ser editada nem apagada pelo sistema.
- **Direitos do titular**: o denunciante apaga os próprios dados de identificação quando quiser.
- **Retenção limitada**: comando que elimina denúncias encerradas após o prazo definido.
- **Página LGPD** com Termos de Uso e Política de Privacidade.
- **API em JSON** para consumo por um front-end.
- **Tema claro e escuro** e layout adaptado para celular.

---

## 1. Instalação e execução

Requisito: **Python 3.10 ou mais novo** (`python --version` mostra a versão instalada).

**1. Entre na pasta do projeto** (a que contém o `manage.py`):
```
cd denuncias-lgpd
```

**2. Crie e ative um ambiente virtual** (isola as bibliotecas deste projeto):
```
python -m venv .venv
```
- Windows: `.venv\Scripts\activate`
- Linux ou Mac: `source .venv/bin/activate`

**3. Instale as bibliotecas:**
```
pip install -r requirements.txt
```

**4. Crie as tabelas do banco de dados:**
```
python manage.py migrate
```
Na primeira execução de qualquer comando, o sistema cria sozinho o arquivo `.env` com chaves
secretas únicas (veja a seção 2).

**5. Crie um usuário analista** (quem pode ler e tratar denúncias):
```
python manage.py criar_analista maria
```
A senha é pedida no terminal (não aparece enquanto você digita) e precisa ter pelo menos 10 caracteres.

Opcionalmente, para ter **dados de exemplo** (um analista de demonstração e 4 denúncias), rode
`python manage.py popular_demo`. A senha do analista de demonstração é exibida na tela.
Esse usuário deve ser apagado antes de qualquer uso real.

**6. Ligue o servidor:**
```
python manage.py runserver
```
Acesse **http://127.0.0.1:8000**. Para desligar, use `Ctrl + C`.

---

## 2. Configuração (arquivo `.env`)

O arquivo `.env` fica na mesma pasta do `manage.py`, é criado automaticamente e **não deve ser
enviado ao GitHub** (já está no `.gitignore`). O arquivo `.env.example` é só um modelo.

| Variável | O que faz |
|---|---|
| `DJANGO_SECRET_KEY` | Chave interna do Django. Gerada automaticamente. |
| `FIELD_ENCRYPTION_KEY` | Chave que criptografa os dados sensíveis. Gerada automaticamente. **Se for perdida, os dados já gravados não podem mais ser lidos.** |
| `DJANGO_DEBUG` | `1` para desenvolvimento, `0` para produção (ativa HTTPS obrigatório e cookies seguros). |
| `DJANGO_ALLOWED_HOSTS` | Endereços em que o site pode ser acessado (separados por vírgula). |
| `ENCARREGADO_EMAIL` | E-mail do Encarregado (DPO), exibido no topo, no rodapé e na página LGPD. |
| `NOME_SITE` | Nome do site, exibido no topo, no rodapé e na aba do navegador. |

Para mudar uma variável, edite o `.env`, salve e reinicie o servidor.

---

## 3. Como usar

| Quem | Onde | O que faz |
|------|------|-----------|
| Qualquer pessoa | `/denunciar/` | Envia uma denúncia (anônima ou identificada) e recebe **protocolo + senha**. |
| Qualquer pessoa | `/acompanhar/` | Informa protocolo e senha, vê o andamento e pode apagar os próprios dados. |
| Qualquer pessoa | `/privacidade/` | Lê os Termos de Uso e a Política de Privacidade (LGPD). |
| Analista | `/entrar/` → `/painel/` | Vê a lista, abre denúncias, muda o status e escreve mensagens. |
| Administrador | `/auditoria/` | Consulta a trilha de auditoria (quem acessou o quê e quando). |

Para criar um **administrador** (que também enxerga a auditoria): `python manage.py createsuperuser`.

---

## 4. Organização do código

```
denuncias-lgpd/
├── manage.py                 ← ponto de entrada dos comandos (runserver, migrate, test...)
├── config/
│   ├── settings.py           ← configurações (segurança, banco, limites)
│   └── env.py                ← lê/cria o arquivo .env
└── denuncias/                ← aplicativo principal
    ├── models.py             ← tabelas: Denuncia, Andamento, LogAuditoria
    ├── fields.py             ← campo que criptografa antes de gravar no banco
    ├── services.py           ← regras de negócio (criar denúncia, validar senha...)
    ├── acesso.py             ← controle de acesso (analista, administrador)
    ├── auditoria.py          ← registro da trilha de auditoria
    ├── ratelimit.py          ← limite de tentativas (contra spam e adivinhação de senha)
    ├── forms.py              ← validação dos formulários
    ├── views.py + urls.py    ← telas HTML
    ├── api.py + api_urls.py  ← API em JSON
    ├── signals.py            ← registro automático de login/logout
    ├── contexto.py           ← nome do site e e-mail do Encarregado em todas as páginas
    ├── templates/ e static/  ← páginas e estilos
    ├── management/commands/  ← comandos extras
    └── tests.py              ← testes automáticos
```

As telas e a API usam as mesmas funções de `services.py`, então cada regra de negócio existe em um
único lugar.

Comandos extras: `criar_analista`, `popular_demo` e `purgar_denuncias_antigas`
(use `--simular` para ver o que seria eliminado, sem apagar).

---

## 5. LGPD no sistema

| O que a LGPD pede | Princípio / artigo | Como o sistema cumpre | Onde no código |
|---|---|---|---|
| Coletar só o necessário | Necessidade (art. 6º, III) | Denúncia anônima **descarta** nome e contato. Só pede o essencial. Não guarda IP do denunciante. | `services.criar_denuncia`, `ratelimit.py` |
| Usar só para o fim informado | Finalidade (art. 6º, I) | Dados de identificação servem só para apurar a denúncia. | `privacidade.html`, `forms.py` |
| Proteger contra acesso indevido | Segurança (art. 6º, VII) | Texto, nome, contato e notas internas são **criptografados (AES/Fernet)** no banco. | `fields.py`, `models.py` |
| Proteção em trânsito | Segurança | Em produção: só HTTPS, cookies seguros, HSTS. | `settings.py` (bloco `if not DEBUG`) |
| Sigilo da identidade | Segurança / ética | Anonimato real e senha de acompanhamento guardada só como **hash**. | `models.Denuncia.definir_senha` |
| Acesso restrito | Segurança | Só o grupo **Analistas** lê denúncias; os demais recebem 403. A lista não carrega campos sensíveis. | `acesso.py`, `views.painel_lista` |
| Trilha de auditoria | Responsabilização (art. 6º, X) | Login, logout, tentativas falhas, acessos negados, abertura e mudança de denúncias. Registro **não pode ser editado nem apagado** pelo sistema. | `models.LogAuditoria`, `auditoria.py`, `signals.py` |
| Transparência | Transparência (art. 6º, VI) | Termos de Uso e Política de Privacidade em linguagem clara, com contato do Encarregado (DPO). | `/privacidade/` |
| Consentimento | Base legal (art. 7º, I) | Quem se identifica precisa marcar o consentimento; a data fica registrada. | `forms.py`, `services.py` |
| Direitos do titular | Art. 18 | O titular **apaga seus dados** e revoga o consentimento em `/acompanhar/`. | `services.remover_identificacao` |
| Eliminar quando acabar a finalidade | Art. 16 | Comando que elimina denúncias encerradas após 730 dias e registra isso. | `purgar_denuncias_antigas.py` |
| Proteger o denunciante contra retaliação | Ética | O admin do Django **não** exibe denúncias (não contorna a auditoria). O painel lembra a equipe do sigilo. | `admin.py`, `painel_detalhe.html` |

---

## 6. API

**Pública**
```bash
# Registrar denúncia (devolve protocolo e senha; a senha só é exibida nesta resposta)
curl -X POST http://127.0.0.1:8000/api/denuncias/ -H "Content-Type: application/json" \
  -d '{"vinculo":"colaborador","tipo":"vazamento","empresa":"Minha Empresa","descricao":"Descrição com pelo menos 20 caracteres.","anonima":true}'

# Acompanhar
curl -X POST http://127.0.0.1:8000/api/acompanhar/ -H "Content-Type: application/json" \
  -d '{"protocolo":"DEN-XXXXXXXXXX","senha":"XXXX-XXXX-XXXX"}'

# Apagar os próprios dados de identificação
curl -X POST http://127.0.0.1:8000/api/acompanhar/remover-dados/ -H "Content-Type: application/json" \
  -d '{"protocolo":"DEN-XXXXXXXXXX","senha":"XXXX-XXXX-XXXX"}'
```

**Restrita (analistas)**
```bash
# 1) Obter o token
curl -X POST http://127.0.0.1:8000/api/token/ -H "Content-Type: application/json" \
  -d '{"username":"maria","password":"SUA-SENHA"}'

# 2) Usar o token
curl http://127.0.0.1:8000/api/painel/denuncias/ -H "Authorization: Token SEU_TOKEN"
curl http://127.0.0.1:8000/api/painel/denuncias/DEN-XXXXXXXXXX/ -H "Authorization: Token SEU_TOKEN"
curl -X POST http://127.0.0.1:8000/api/painel/denuncias/DEN-XXXXXXXXXX/andamentos/ \
  -H "Authorization: Token SEU_TOKEN" -H "Content-Type: application/json" \
  -d '{"status":"em_analise","mensagem_publica":"Estamos analisando."}'
```

Valores aceitos: `vinculo` = colaborador, parceiro, terceiro · `tipo` = vazamento, pratica, suspeita ·
`status` = recebida, em_analise, em_tratamento, concluida, arquivada.

---

## 7. Testes automáticos

```
python manage.py test
```
São 28 testes, que verificam, entre outros pontos, que:
- o texto da denúncia **não aparece** quando se lê o banco diretamente (criptografia funcionando);
- denúncia anônima **não guarda** nome nem contato;
- a senha de acompanhamento **não fica em texto puro**;
- usuário sem permissão recebe **403** e a tentativa fica registrada;
- toda abertura de denúncia por analista **gera um registro de auditoria**;
- o registro de auditoria **não pode ser alterado nem apagado**;
- depois de muitas senhas erradas, o acompanhamento é **bloqueado**;
- o titular consegue apagar os próprios dados e a denúncia segue anônima.

---

## 8. Limitações e próximos passos

Para uso em produção, seria necessário:
- trocar o **SQLite** por PostgreSQL ou similar;
- guardar a chave de criptografia em um cofre de segredos, com plano de troca;
- publicar atrás de **HTTPS** e configurar o servidor para repassar o IP real;
- enviar os logs de auditoria a um serviço externo (hoje a imutabilidade vale dentro do sistema; quem tem acesso direto ao banco ainda poderia alterá-los);
- adicionar autenticação em dois fatores para analistas;
- implementar o fluxo de **comunicação de incidente à ANPD e aos titulares** (o sistema atual só recebe denúncias);
- oferecer uma tela para o titular **acessar e corrigir** seus dados (hoje esses pedidos vão por e-mail ao Encarregado);
- fazer a revisão jurídica da Política de Privacidade.

---

## 9. Cuidados com o repositório

- O `.gitignore` impede o envio de `.env` e `db.sqlite3`. Confira com `git status` antes de cada commit.
- Nunca publique o conteúdo do `.env`. Se ele vazar, gere chaves novas (os dados já gravados ficarão ilegíveis).
- Apague o usuário `analista_demo` antes de qualquer uso real.
