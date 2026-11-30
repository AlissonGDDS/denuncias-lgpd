# Canal Seguro: sistema de denúncias de vazamento de dados

Projeto Integrador VI-B (2026.2): **Direito e Ética na Computação + Programação Backend**.

Sistema web em **Django (Python)** onde colaboradores, parceiros e terceiros relatam, de forma
segura e confidencial, vazamentos de dados, práticas inadequadas de segurança ou atividades
suspeitas. O próprio sistema foi construído para cumprir a **LGPD** (Lei nº 13.709/2018).

> A ideia central do projeto: **da norma ao código**. Cada exigência da lei virou uma decisão
> técnica concreta. A tabela da seção 4 mostra qual.

---

## 1. Como rodar no seu computador (passo a passo)

Você precisa ter o **Python 3.10 ou mais novo** instalado. Para conferir, abra o terminal e digite
`python --version` (em alguns computadores é `python3 --version`).

**Passo 1 – Entrar na pasta do projeto**
```
cd denuncias-lgpd
```

**Passo 2 – Criar um "ambiente virtual"** (uma caixinha só para este projeto, para não bagunçar o resto do computador)
```
python -m venv .venv
```

**Passo 3 – Ligar o ambiente virtual**
- Windows: `.venv\Scripts\activate`
- Linux ou Mac: `source .venv/bin/activate`

Se deu certo, aparece `(.venv)` no começo da linha do terminal.

**Passo 4 – Instalar as bibliotecas**
```
pip install -r requirements.txt
```

**Passo 5 – Criar as tabelas do banco de dados**
```
python manage.py migrate
```
Na primeira vez que você roda qualquer comando, o sistema cria sozinho o arquivo `.env` com as chaves
secretas (uma delas é a chave que criptografa os dados). **Não apague esse arquivo e não envie
para o GitHub**: sem a chave, os dados criptografados não podem mais ser lidos.

**Passo 6 – Criar um usuário analista** (quem pode ler as denúncias)
```
python manage.py criar_analista maria
```
Ele pede uma senha (não aparece enquanto você digita). Precisa ter pelo menos 10 caracteres.

> Para a **apresentação**, existe um atalho que já cria um analista de demonstração e 4 denúncias de exemplo:
> `python manage.py popular_demo` (a senha do analista aparece na tela).

**Passo 7 – Ligar o servidor**
```
python manage.py runserver
```
Abra no navegador: **http://127.0.0.1:8000**

Para desligar, aperte `Ctrl + C` no terminal.

---

## 2. Como usar

| Quem | Onde | O que faz |
|------|------|-----------|
| Qualquer pessoa | `/denunciar/` | Envia uma denúncia (anônima ou identificada). Recebe **protocolo + senha**. |
| Qualquer pessoa | `/acompanhar/` | Digita protocolo + senha e vê o andamento. Pode apagar os próprios dados. |
| Qualquer pessoa | `/privacidade/` | Lê o Aviso de Privacidade em linguagem simples. |
| Analista | `/entrar/` → `/painel/` | Vê a lista, abre denúncias, muda o status e escreve mensagens. |
| Administrador | `/auditoria/` | Vê a trilha de auditoria (quem acessou o quê e quando). |

Para criar um **administrador** (que também enxerga a auditoria): `python manage.py createsuperuser`.

**Trocar o nome do site:** abra o arquivo `.env` e acrescente (ou mude) a linha `NOME_SITE=Nome Que Você Quiser`. Pare o servidor (`Ctrl + C`) e ligue de novo. O nome muda no topo, no rodapé e na aba do navegador.

---

## 3. Como o código está organizado

```
denuncias-lgpd/
├── manage.py                 ← o "painel de controle" (runserver, migrate, test...)
├── config/
│   ├── settings.py           ← configurações (segurança, banco, limites)
│   └── env.py                ← lê/cria o arquivo .env com as chaves secretas
└── denuncias/                ← o aplicativo principal
    ├── models.py             ← as 3 tabelas: Denuncia, Andamento, LogAuditoria
    ├── fields.py             ← o campo que CRIPTOGRAFA antes de gravar no banco
    ├── services.py           ← as regras de negócio (criar denúncia, checar senha...)
    ├── acesso.py             ← quem pode entrar onde (analista, administrador)
    ├── auditoria.py          ← grava a trilha de auditoria
    ├── ratelimit.py          ← limite de tentativas (contra spam e adivinhar senha)
    ├── forms.py              ← valida o que a pessoa digitou
    ├── views.py + urls.py    ← as telas HTML
    ├── api.py + api_urls.py  ← a API em JSON
    ├── signals.py            ← registra login/logout automaticamente
    ├── templates/ e static/  ← as páginas e o visual
    ├── management/commands/  ← comandos extras (criar_analista, popular_demo, purgar_denuncias_antigas)
    └── tests.py              ← 24 testes automáticos
```

Dica para estudar: comece por `models.py` (o que é guardado), depois `services.py` (as regras) e só
então `views.py` (como as telas chamam as regras). **As telas e a API usam as mesmas funções do
`services.py`**, então cada regra existe em um lugar só.

---

## 4. Da norma ao código (LGPD → o que foi feito)

| O que a LGPD pede | Princípio / artigo | Como o sistema cumpre | Onde no código |
|---|---|---|---|
| Coletar só o necessário | Necessidade (art. 6º, III) | Denúncia anônima **descarta** nome e contato. Só pede o essencial. Não guarda IP do denunciante. | `services.criar_denuncia`, `ratelimit.py` |
| Usar só para o fim informado | Finalidade (art. 6º, I) | Dados de identificação servem só para apurar a denúncia. Dito no formulário e no aviso. | `privacidade.html`, `forms.py` |
| Proteger contra acesso indevido | Segurança (art. 6º, VII) | Texto, nome, contato e notas internas são **criptografados (AES/Fernet)** no banco. | `fields.py`, `models.py` |
| Proteção em trânsito | Segurança | Em produção: só HTTPS, cookies seguros, HSTS. | `settings.py` (bloco `if not DEBUG`) |
| Sigilo da identidade | Segurança / ética | Anonimato real + senha de acompanhamento guardada só como **hash**. | `models.Denuncia.definir_senha` |
| Acesso restrito | Segurança | Só o grupo **Analistas** lê denúncias; os demais recebem 403. Lista não carrega campos sensíveis. | `acesso.py`, `views.painel_lista` |
| Trilha de auditoria | Responsabilização (art. 6º, X) | Login, logout, tentativas falhas, acessos negados, abertura e mudança de denúncias. Registro **não pode ser editado nem apagado** pelo sistema. | `models.LogAuditoria`, `auditoria.py`, `signals.py` |
| Transparência | Transparência (art. 6º, VI) | Aviso de Privacidade em linguagem clara, com contato do Encarregado (DPO). | `/privacidade/` |
| Consentimento | Base legal (art. 7º, I) | Quem se identifica precisa marcar o consentimento; a data fica registrada. | `forms.py`, `services.py` |
| Direitos do titular | Art. 18 | O titular **apaga seus dados** e revoga o consentimento sozinho, em `/acompanhar/`. | `services.remover_identificacao` |
| Eliminar quando acabar a finalidade | Art. 16 | Comando que elimina denúncias encerradas após 730 dias (e registra isso). | `purgar_denuncias_antigas.py` |
| Proteger o denunciante contra retaliação | Ética | Admin do Django **não** mostra denúncias (não burla a auditoria). Analista é lembrado do sigilo na tela. | `admin.py`, `painel_detalhe.html` |

---

## 5. A API (para um front-end consumir)

**Pública**
```bash
# Registrar denúncia (devolve protocolo e senha, a senha só aparece agora)
curl -X POST http://127.0.0.1:8000/api/denuncias/ -H "Content-Type: application/json" \
  -d '{"vinculo":"colaborador","tipo":"vazamento","empresa":"Minha Empresa","descricao":"Descrição com pelo menos 20 caracteres.","anonima":true}'

# Acompanhar
curl -X POST http://127.0.0.1:8000/api/acompanhar/ -H "Content-Type: application/json" \
  -d '{"protocolo":"DEN-XXXXXXXXXX","senha":"XXXX-XXXX-XXXX"}'
```

**Restrita (analistas)**
```bash
# 1) Pegar o token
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

## 6. Testes automáticos

```
python manage.py test
```
São 24 testes. Os mais importantes para a apresentação provam que:
- o texto da denúncia **não aparece** quando se lê o banco "cru" (criptografia funciona);
- denúncia anônima **não guarda** nome nem contato;
- a senha de acompanhamento **não fica em texto puro**;
- usuário sem permissão recebe **403** e a tentativa fica registrada;
- toda abertura de denúncia por analista **gera um registro de auditoria**;
- o registro de auditoria **não pode ser alterado nem apagado**;
- depois de muitas senhas erradas, o acompanhamento é **bloqueado**.

---

## 7. Limitações (seja honesto na apresentação)

Este é um projeto acadêmico. Antes de usar de verdade, seria preciso:
- trocar o **SQLite** por PostgreSQL ou similar;
- guardar a chave de criptografia em um cofre de segredos (e ter plano para trocá-la);
- colocar atrás de **HTTPS** de verdade e configurar o servidor para repassar o IP real;
- a imutabilidade da auditoria vale **dentro do sistema**; quem tem acesso direto ao banco ainda poderia alterá-la (solução: enviar os logs para um serviço externo);
- adicionar autenticação em dois fatores para analistas;
- implementar o fluxo de **comunicação de incidente à ANPD e aos titulares** (aqui, o sistema só recebe denúncias);
- revisão jurídica do Aviso de Privacidade (o e-mail do Encarregado é um exemplo: troque em `.env`, variável `ENCARREGADO_EMAIL`).

Também vale **alinhar o escopo final com o professor**, como o próprio enunciado pede.

---

## 8. Cuidados ao enviar para o GitHub

- O arquivo `.gitignore` já impede o envio de `.env` e `db.sqlite3`. **Confira** com `git status` antes do primeiro commit.
- Nunca publique a chave do `.env`. Se vazar, gere outra (mas os dados já gravados ficarão ilegíveis).
- Apague o usuário `analista_demo` depois da apresentação.
