# Portal NAPNE

Sistema web do Núcleo de Atendimento às Pessoas com Necessidades Educacionais Específicas (NAPNE) do
IFRN, Campus São Paulo do Potengi. Centraliza a comunicação e a gestão documental do núcleo: envio e
acompanhamento do Plano Educacional Individualizado (PEI), notícias, notificações e feedbacks.

**📘 Manual do usuário (GitHub Pages):** https://guilhermeibrahim.github.io/portal-napne/
**🛠 Manual técnico:** [docs/manual-tecnico.md](docs/manual-tecnico.md)

---

## Sobre o projeto

O levantamento de requisitos foi feito com entrevistas semiestruturadas e observação dos processos
existentes. O sistema prevê autenticação integrada ao SUAP, controle de acesso por perfis, interface
responsiva e arquitetura Model-View-Template (MVT), com foco em eficiência, acessibilidade, segurança
e organização dos processos do NAPNE.

## Funcionalidades

- Entrada com a conta do SUAP (estudantes e professores) e cadastro próprio, com aprovação, para a equipe do NAPNE;
- Envio do PEI pelos professores (PDF ou DOCX), análise e devolução com parecer pela equipe do NAPNE, com versões e histórico;
- Feedback público (comentários em notícias) e privado, com resposta do NAPNE;
- Publicação de notícias, com imagem de capa e pesquisa;
- Notificações segmentadas por público (todos, professores, alunos, equipe ou uma pessoa);
- Página "Sobre o NAPNE" editável e Aviso de Privacidade (LGPD);
- Painel de gestão para a equipe do NAPNE.

## Perfis

| Perfil | Como entra | Pode |
|---|---|---|
| Visitante | — | Ler notícias e a página Sobre |
| Estudante | SUAP (vínculo *Aluno*) | Comentar, feedback privado, notificações |
| Professor | SUAP (vínculo *Servidor*) | Tudo do estudante + enviar e acompanhar PEIs |
| NAPNE | Cadastro próprio aprovado por outro membro | Painel completo |

## Tecnologias

[![SkillIcons](https://skillicons.dev/icons?i=py,html,django,bootstrap)](https://skillicons.dev)

Python · Django 6 · django-allauth (provedor SUAP) · django-ckeditor-5 · AdminLTE (painel) · Bootstrap 5 · SQLite (desenvolvimento) / MySQL (produção).

---

## Requisitos

- Python 3.12 ou superior (exigência do Django 6; confira em <https://docs.djangoproject.com/>)
- `pip` e `venv`
- Git
- Para produção com MySQL: servidor MySQL/MariaDB e bibliotecas de desenvolvimento do cliente MySQL

## Como rodar (instalação local)

1. **Clone o repositório e entre na pasta**
   ```bash
   git clone https://github.com/guilhermeibrahim/portal-napne.git
   cd portal-napne
   ```

2. **Crie e ative o ambiente virtual**
   ```bash
   python -m venv venv
   ```
   ```bash
   # Windows (PowerShell)
   .\venv\Scripts\Activate.ps1
   # Linux / macOS
   source venv/bin/activate
   ```

3. **Instale as dependências**
   ```bash
   pip install -r requirements.txt
   ```

4. **Crie o arquivo de configuração**
   ```bash
   cp .env.example .env        # Windows: copy .env.example .env
   ```
   Abra o `.env` e troque pelo menos `SECRET_KEY`. Para gerar uma chave:
   ```bash
   python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
   ```
   `SUAP_CLIENT_ID` e `SUAP_CLIENT_SECRET` só são necessários para o login pelo SUAP funcionar
   (veja [Login pelo SUAP](docs/manual-tecnico.md#login-pelo-suap)); o sistema inicia sem credenciais reais.

5. **Crie o banco de dados** (SQLite, arquivo `db.sqlite3`; os grupos `NAPNE`, `Estudante` e `Servidor` são criados automaticamente)
   ```bash
   python manage.py migrate
   ```

6. **Crie o administrador**
   ```bash
   python manage.py createsuperuser
   ```

7. **Torne o administrador um membro do NAPNE** (necessário só na primeira vez)
   Inicie o servidor (passo 8), entre em <http://127.0.0.1:8000/admin/>, abra **Usuários → seu usuário** e
   marque o grupo **NAPNE**. Os demais membros da equipe se cadastram pelo portal e são aprovados por quem já é do NAPNE.

8. **Inicie o servidor**
   ```bash
   python manage.py runserver
   ```
   Acesse <http://127.0.0.1:8000/>. Para entrar como NAPNE: <http://127.0.0.1:8000/napne/login/>.

## Rodando os testes automatizados

```bash
python manage.py test
```

Todos os testes devem terminar com `OK`. Eles usam um banco temporário e não alteram seus dados.

## Estrutura do repositório

```
config/      Configurações do Django (settings, urls)
core/        Modelos, painel do NAPNE, validações, segurança e testes
portal/      Páginas públicas, PEI do professor, feedbacks e notificações
templates/   Modelos HTML compartilhados (base, erros, painel)
static/      CSS, JavaScript e imagens
docs/        Documentação: manual do usuário (index.html), manual técnico, diagramas e protótipos
.github/     Modelos de issue e Dependabot
```

## Documentação

- [Manual do usuário](https://guilhermeibrahim.github.io/portal-napne/) (fonte: [`docs/index.html`](docs/index.html))
- [Manual técnico](docs/manual-tecnico.md): arquitetura, configuração, produção, segurança e testes
- [Diagramas](docs/diagramas/) e [protótipos](docs/prototipos/)
- [Guia de contribuição](CONTRIBUTING.md)

## Equipe do projeto

### Discentes desenvolvedores
- Ibrahim Guilherme Moraes de Oliveira
- Luanna Davi de Souza

### Orientadora
- Prof.ª Fernanda Lígia Rodrigues Lopes

## Licença

Veja o arquivo [LICENSE](LICENSE).
