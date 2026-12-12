# Manual técnico — Portal NAPNE

Documento para quem vai instalar, manter ou evoluir o sistema. O passo a passo rápido de instalação
está no [README](../README.md); o uso do site está no [manual do usuário](https://guilhermeibrahim.github.io/portal-napne/).

## Sumário

1. [Arquitetura](#arquitetura)
2. [Estrutura de pastas](#estrutura-de-pastas)
3. [Modelo de dados](#modelo-de-dados)
4. [Perfis e permissões](#perfis-e-permissões)
5. [Configuração (`.env`)](#configuração-env)
6. [Login pelo SUAP](#login-pelo-suap)
7. [Primeiro acesso da equipe](#primeiro-acesso-da-equipe)
8. [Segurança](#segurança)
9. [Testes automatizados](#testes-automatizados)
10. [Colocando em produção](#colocando-em-produção)
11. [Manutenção](#manutenção)
12. [Problemas comuns](#problemas-comuns)

---

## Arquitetura

Aplicação Django no padrão **MVT** (Model–View–Template), em dois apps:

| App | Responsabilidade |
|---|---|
| `portal` | Telas dos usuários: notícias, PEI do professor, feedbacks, notificações, login e cadastro NAPNE, Sobre, Privacidade |
| `core` | Modelos de dados, painel do NAPNE (`/painel/`), validações, sanitização de HTML, limite de tentativas, adaptador do SUAP |

```
Navegador ──► Django (config/urls.py)
               ├─ /accounts/…   django-allauth (login SUAP)
               ├─ /painel/…     core.urls   (somente grupo NAPNE)
               ├─ /ckeditor5/…  editor de texto das notícias
               └─ /…            portal.urls (público e usuários logados)
             └─► Banco (SQLite em dev / MySQL em produção)
             └─► Arquivos: MEDIA_ROOT (imagens públicas) e PEI_ARMAZENAMENTO_PRIVADO (PEIs)
```

Principais bibliotecas (`requirements.txt`): Django 6, django-allauth + django-allauth-suap, django-ckeditor-5,
adminlte-django (painel), crispy-forms/bootstrap5, python-decouple (leitura do `.env`), Pillow.

## Estrutura de pastas

```
config/settings.py     configurações (lê variáveis do .env)
config/urls.py         rotas principais
core/models.py         modelos (usuário, notícia, PEI, feedback, notificação…)
core/views.py          telas do painel do NAPNE
core/forms.py          formulários e validações de tela
core/validators.py     regras de matrícula, período, nome, título e arquivo do PEI
core/sanitizacao.py    limpeza de HTML (contra XSS)
core/limitador.py      limite de tentativas de login e cadastro
core/adapters.py       liga o tipo de usuário do SUAP aos grupos do sistema
core/decorators.py     @napne_required e @professor_required
core/management/       comando apagar_arquivos_orfaos_pei
core/tests*.py         testes automatizados (vários arquivos)
portal/views.py        telas públicas e de usuários logados
templates/ e */templates/   HTML
static/                CSS, JS, imagens
docs/                  documentação
```

## Modelo de dados

| Modelo | Para que serve |
|---|---|
| `Usuario` | Usuário do sistema (estende o `AbstractUser` do Django) |
| `Noticia` | Notícia: título, imagem de capa, data e conteúdo (HTML do editor) |
| `Pei` | PEI enviado por um professor: dados do estudante, título, status e arquivo |
| `VersaoPei` | Cada arquivo enviado para o mesmo PEI (versão 1, 2, …) |
| `HistoricoPei` | Linha do tempo: cada mudança de status, com autor, data e observação |
| `RegistroAcessoPei` | Registro de quem viu ou baixou o PEI (sem IP, por LGPD) |
| `SolicitacaoNapne` | Pedido de cadastro NAPNE: pendente, aprovado ou recusado |
| `FeedbackPublico`, `FeedbackPrivado` | Comentários em notícias e mensagens privadas |
| `RespostaFeedback` | Resposta do NAPNE a um feedback (uma por feedback) |
| `Notificacao` | Aviso com público-alvo (todos, professores, alunos, NAPNE, um usuário) |
| `ApresentacaoNapne`, `ImagemCarrossel` | Conteúdo da página "Sobre o NAPNE" |

**Status do PEI:** `Em análise` → (`Analisado` \| `Devolvido` \| `Ajustes solicitados`). Em *Devolvido* e
*Ajustes solicitados* o professor envia nova versão e o PEI volta a *Em análise*. As transições são
validadas no modelo (`Pei.registrar_analise` e `Pei.enviar_nova_versao`).

## Perfis e permissões

Os perfis são **grupos do Django**, criados automaticamente após o `migrate`: `NAPNE`, `Estudante`, `Servidor`.

- No login pelo SUAP, o adaptador (`core/adapters.py`) lê o campo `tipo_usuario`: `Aluno` → grupo `Estudante`;
  `Servidor` → grupo `Servidor` (professor). O grupo é atualizado a cada login.
- O grupo `NAPNE` **não vem do SUAP**: é dado quando um membro aprova a solicitação de cadastro
  (ou pelo admin do Django).
- As views são protegidas por `@login_required`, `@professor_required` (grupo Servidor) e `@napne_required` (grupo NAPNE).
  Sem permissão, o usuário recebe a página 403.
- Ser *superusuário* **não** dá acesso ao painel: é preciso estar no grupo `NAPNE`.

## Configuração (`.env`)

O arquivo `.env` fica na raiz do projeto (copie o `.env.example`) e **nunca** deve ser versionado.

| Variável | Padrão | Descrição |
|---|---|---|
| `SECRET_KEY` | *(obrigatória)* | Chave secreta do Django. Gere uma nova para cada ambiente |
| `DEBUG` | `False` | `True` só em desenvolvimento |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost` | Domínios/IPs permitidos, separados por vírgula |
| `SUAP_CLIENT_ID`, `SUAP_CLIENT_SECRET` | *(obrigatórias)* | Credenciais do aplicativo cadastrado no SUAP |
| `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | vazio → SQLite | Em produção: `django.db.backends.mysql` e dados do banco |
| `STATIC_ROOT` | `./staticfiles` | Destino do `collectstatic` |
| `MEDIA_ROOT` | `./media` | Imagens públicas (capas, carrossel, editor) |
| `PEI_ARMAZENAMENTO_PRIVADO` | `./media_privada` | Arquivos dos PEIs. **Nunca** servir publicamente |
| `PEI_TAMANHO_MAXIMO_MB` | `10` | Limite do arquivo de PEI |
| `FORCAR_HTTPS` | `False` | `True`: redireciona para HTTPS, cookies seguros e HSTS |
| `PROXY_HTTPS` | `False` | `True` só atrás de proxy reverso que envia `X-Forwarded-Proto` |
| `CSRF_TRUSTED_ORIGINS` | vazio | Origens HTTPS confiáveis, com esquema |
| `SECURE_HSTS_SECONDS` | `31536000` | Tempo do HSTS |
| `LOGIN_MAX_FALHAS` / `LOGIN_JANELA_SEGUNDOS` | `5` / `900` | Tentativas de login permitidas na janela |
| `CADASTRO_MAX_POR_JANELA` / `CADASTRO_JANELA_SEGUNDOS` | `10` / `3600` | Cadastros NAPNE permitidos por rede |

Outras configurações fixas em `config/settings.py`: sessão de **30 minutos** de inatividade, encerrada ao
fechar o navegador; fuso `America/Fortaleza`; idioma `pt-br`.

## Login pelo SUAP

1. No SUAP, cadastre um aplicativo (*OAuth2*) para o portal, com o escopo `identificacao` e `email`.
2. Informe como *URI de redirecionamento* o endereço de retorno do allauth:
   `https://SEU-DOMINIO/accounts/suap/login/callback/` (em teste local, `http://127.0.0.1:8000/accounts/suap/login/callback/`).
3. Copie o *Client ID* e o *Client Secret* para `SUAP_CLIENT_ID` e `SUAP_CLIENT_SECRET` no `.env`.

Sem credenciais reais o sistema funciona, mas o botão **Entrar com SUAP** não completa o login.
Confirme no SUAP o procedimento atual e o formato exato do endereço de retorno.

## Primeiro acesso da equipe

Como a aprovação de cadastros é feita por quem já é do NAPNE, o primeiro membro é criado manualmente:

1. `python manage.py createsuperuser`
2. Entre em `/admin/` → **Usuários** → o usuário → em *Grupos*, escolha **NAPNE** → salvar.
3. Esse usuário entra por `/napne/login/` e passa a aprovar os próximos cadastros em **Painel → Solicitações NAPNE**.

## Segurança

Resumo do que o sistema faz (os testes correspondentes estão em `core/tests_seguranca.py`):

- **Controle de acesso** por grupo em todas as telas restritas; arquivos de PEI em área privada, com nome aleatório, entregues só por views autorizadas.
- **Registro de acesso** a PEI (quem, quando, ação), sem IP.
- **Upload de PEI:** extensão (`.pdf`/`.docx`), tamanho máximo e **conteúdo real** do arquivo conferidos no servidor.
- **Título do PEI** não pode conter nome nem matrícula do estudante.
- **XSS:** o conteúdo HTML do editor passa por sanitização com lista de permissões (`core/sanitizacao.py`) e filtro `html_seguro`; envio de imagens pelo editor só para o NAPNE.
- **Redirecionamento aberto:** destinos de `next` são validados com `url_has_allowed_host_and_scheme`.
- **ReDoS:** entradas de busca e período letivo têm tamanho máximo e regex sem repetição aninhada.
- **Limite de tentativas** em login e cadastro NAPNE (`core/limitador.py`, cache em memória do processo).
- **Cabeçalhos e cookies:** `HttpOnly`, `SameSite=Lax`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`; `Secure`, HSTS e redirecionamento HTTPS com `FORCAR_HTTPS=True`.
- **SQL injection:** todo acesso ao banco usa o ORM do Django (consultas parametrizadas).
- **CSRF:** middleware ativo em todos os formulários.
- **Dependabot** monitora dependências (`.github/dependabot.yml`).

## Testes automatizados

```bash
python manage.py test                     # todos
python manage.py test core.tests_seguranca  # um módulo
python manage.py test -v 2                # detalhado
```

Os testes ficam em `core/tests*.py` e `portal/tests.py` (validações, upload de PEI, fluxo de status, feedbacks,
notificações, painel, segurança). Usam banco temporário. Os testes **de aceitação** (manuais, com prints)
são registrados como issues no quadro kanban, com a label `testing`.

## Colocando em produção

O repositório traz `requirements-prod.txt` (inclui `gunicorn` e `mysqlclient`). Visão geral:

1. **Servidor:** Linux com Python 3.12+, MySQL/MariaDB e um servidor web (Nginx ou Apache) como proxy reverso.
2. **Código e dependências**
   ```bash
   git clone https://github.com/guilhermeibrahim/portal-napne.git && cd portal-napne
   python -m venv venv && source venv/bin/activate
   pip install -r requirements-prod.txt
   ```
3. **`.env` de produção:** `DEBUG=False`, `SECRET_KEY` nova e secreta, `ALLOWED_HOSTS` com o domínio/IP do servidor,
   `DB_ENGINE=django.db.backends.mysql` + credenciais, `STATIC_ROOT`, `MEDIA_ROOT` e `PEI_ARMAZENAMENTO_PRIVADO`
   em pastas **fora** do diretório servido pelo web server (a de PEI nunca pública), credenciais do SUAP.
4. **Banco e estáticos**
   ```bash
   python manage.py migrate
   python manage.py collectstatic
   ```
5. **Aplicação:** `gunicorn config.wsgi:application --bind 127.0.0.1:8000` (use `systemd` para manter ativo).
6. **Web server:** repasse as requisições ao gunicorn e sirva `STATIC_ROOT` em `/static/` e `MEDIA_ROOT` em `/media/`.
   Com `DEBUG=False` o Django **não** serve esses arquivos. **Não** exponha `PEI_ARMAZENAMENTO_PRIVADO`.
7. **HTTP x HTTPS:** hoje o servidor opera em HTTP (sem certificado), então mantenha `FORCAR_HTTPS=False`.
   Quando houver HTTPS: `FORCAR_HTTPS=True`, `CSRF_TRUSTED_ORIGINS=https://seu-dominio`, e `PROXY_HTTPS=True`
   se houver proxy reverso. Em HTTP, senhas e sessões trafegam sem criptografia: restrinja o acesso à rede interna do campus sempre que possível.
8. **Limite de tentativas com vários processos:** o contador usa o cache local de cada processo. Com mais de um
   *worker* do gunicorn, configure um cache compartilhado (Redis/Memcached) em `CACHES` para o limite valer no conjunto.
9. **Conferência final:** `python manage.py check --deploy` (com `FORCAR_HTTPS` ligado os avisos de HTTPS somem).

## Manutenção

- **Backup:** banco de dados **e** as pastas `MEDIA_ROOT` e `PEI_ARMAZENAMENTO_PRIVADO`. Os PEIs têm dados sensíveis: criptografe e restrinja o backup.
- **Arquivos órfãos de PEI:** `python manage.py apagar_arquivos_orfaos_pei` lista arquivos sem PEI; com `--apagar` remove.
- **Atualizações:** o Dependabot abre PRs de dependências; rode `python manage.py test` antes de aceitar.
- **Migrações:** ao receber código novo, rode `python manage.py migrate`.
- **Logs:** o login pelo SUAP registra a matrícula mascarada (só os 3 últimos caracteres).

## Problemas comuns

| Sintoma | Causa provável | Solução |
|---|---|---|
| `decouple.UndefinedValueError: SECRET_KEY…` | Falta o `.env` | `cp .env.example .env` e preencher |
| `DisallowedHost` / erro 400 | Domínio fora do `ALLOWED_HOSTS` | Incluir o domínio no `.env` |
| Página sem estilo em produção | Faltou `collectstatic` ou o web server não serve `/static/` | Rodar `collectstatic` e configurar o servidor |
| Imagens das notícias não aparecem em produção | `/media/` não está sendo servido | Servir `MEDIA_ROOT` no web server |
| `403` para um administrador | Superusuário não está no grupo `NAPNE` | Adicionar o grupo no admin |
| Login SUAP falha | Credenciais ou URI de retorno errados | Conferir `.env` e o cadastro no SUAP |
| Erro CSRF atrás de proxy HTTPS | Falta `CSRF_TRUSTED_ORIGINS`/`PROXY_HTTPS` | Ajustar o `.env` |
| `mysqlclient` não instala | Faltam bibliotecas de desenvolvimento do MySQL | Instalar o pacote `-dev` do cliente MySQL |
