import time
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError
from django.test import override_settings
from django.urls import reverse

from .limitador import montar_chave, registrar
from .models import ApresentacaoNapne, FeedbackPublico, Noticia, Notificacao
from .sanitizacao import sanitizar_html
from .tests import HASH_RAPIDO, MEDIA_TESTE, PRIVADO_TESTE, BaseTestes
from .validators import normalizar_periodo_letivo

SENHA = 'senha-forte-123'


class PeriodoLetivoSemReDoSTests(BaseTestes):
    """Alerta do code scanning: regex polinomial em validators.py (normalizar_periodo_letivo)."""

    def test_entrada_maliciosa_longa_e_rejeitada_rapido(self):
        entradas = [
            '2026' + ' ' * 50_000 + 'x',
            '2026' + '\t \t' * 20_000 + 'x',
            '2026' + ' .' * 20_000 + 'x',
            '1' * 100_000,
        ]
        for entrada in entradas:
            inicio = time.perf_counter()
            normalizar_periodo_letivo(entrada)
            self.assertLess(time.perf_counter() - inicio, 0.5, entrada[:12])

    def test_entrada_longa_volta_sem_ser_reescrita(self):
        longa = '2026 1 ' + 'a' * 100
        self.assertEqual(normalizar_periodo_letivo(longa), longa)

    def test_formatos_validos_continuam_funcionando(self):
        casos = {
            '2026.1': '2026.1', '2026/1': '2026.1', '2026-2': '2026.2', '2026 1': '2026.1',
            '2026 . 1': '2026.1', ' 2026  1 ': '2026.1', '20261': '2026.1', 'abc': 'abc',
        }
        for entrada, esperado in casos.items():
            self.assertEqual(normalizar_periodo_letivo(entrada), esperado, entrada)

    def test_filtro_da_lista_de_peis_aguenta_periodo_gigante(self):
        self.client.force_login(self.napne)
        inicio = time.perf_counter()
        resposta = self.client.get(reverse('listar_peis'), {'periodo': '2026' + ' ' * 100_000 + 'x'})
        self.assertEqual(resposta.status_code, 200)
        self.assertLess(time.perf_counter() - inicio, 2)


@override_settings(MEDIA_ROOT=MEDIA_TESTE, PEI_ARMAZENAMENTO_PRIVADO=PRIVADO_TESTE, PASSWORD_HASHERS=HASH_RAPIDO)
class RedirecionamentoAbertoNoLoginTests(BaseTestes):
    """Alerta do code scanning: redirecionamento com dado da requisição em portal/views.py (login_napne)."""

    def entrar(self, next_=None):
        url = reverse('login_napne')
        if next_ is not None:
            url += '?next=' + next_
        return self.client.post(url, {'username': self.napne.username, 'password': SENHA})

    def test_next_do_proprio_site_e_respeitado(self):
        resposta = self.entrar('/sobre/')
        self.assertRedirects(resposta, '/sobre/', fetch_redirect_response=False)

    def test_sem_next_vai_para_a_pagina_inicial(self):
        self.assertRedirects(self.entrar(), reverse('index'), fetch_redirect_response=False)

    def test_next_para_outro_site_e_ignorado(self):
        destinos_perigosos = [
            'https://site-falso.exemplo/login',
            'http://site-falso.exemplo',
            '//site-falso.exemplo',
            '///site-falso.exemplo',
            '/\\site-falso.exemplo',
            'javascript:alert(1)',
            'https:site-falso.exemplo',
        ]
        for destino in destinos_perigosos:
            self.client.logout()
            resposta = self.entrar(destino)
            self.assertRedirects(resposta, reverse('index'), fetch_redirect_response=False, msg_prefix=destino)

    def test_next_com_o_mesmo_host_e_aceito(self):
        resposta = self.entrar('http://testserver/sobre/')
        self.assertRedirects(resposta, 'http://testserver/sobre/', fetch_redirect_response=False)


@override_settings(MEDIA_ROOT=MEDIA_TESTE, PEI_ARMAZENAMENTO_PRIVADO=PRIVADO_TESTE, PASSWORD_HASHERS=HASH_RAPIDO)
class RedirecionamentoAoResponderFeedbackTests(BaseTestes):
    """Alerta do code scanning: redirect(request.path) em core/views.py (responder_feedback)."""

    def test_conflito_ao_responder_volta_para_a_propria_tela_de_resposta(self):
        noticia = Noticia.objects.create(titulo='Semana da Inclusão', conteudo='<p>Texto</p>')
        feedback = FeedbackPublico.objects.create(noticia=noticia, conteudo='Gostei', autor=self.estudante)
        self.client.force_login(self.napne)
        url = reverse('responder_feedback_publico', args=[feedback.id])

        with mock.patch.object(Notificacao.objects, 'create', side_effect=IntegrityError):
            resposta = self.client.post(url, {'conteudo': 'Obrigado pelo comentário!'})

        self.assertRedirects(resposta, url, fetch_redirect_response=False)


@override_settings(MEDIA_ROOT=MEDIA_TESTE, PEI_ARMAZENAMENTO_PRIVADO=PRIVADO_TESTE, PASSWORD_HASHERS=HASH_RAPIDO)
class OutrasCorrecoesDeSegurancaTests(BaseTestes):
    def test_feedback_privado_sem_login_vai_para_o_login_e_nao_da_erro_500(self):
        resposta = self.client.get(reverse('fazer_feedback_privado'))
        self.assertEqual(resposta.status_code, 302)
        self.assertIn('/accounts/suap/login/', resposta['Location'])

    def test_feedback_privado_com_login_continua_abrindo(self):
        self.client.force_login(self.estudante)
        self.assertEqual(self.client.get(reverse('fazer_feedback_privado')).status_code, 200)

    def test_api_aceita_desde_normal_e_rejeita_valor_fora_da_faixa(self):
        url = reverse('api_noticias_novas')
        self.assertEqual(self.client.get(url, {'desde': '0'}).status_code, 200)
        for ruim in ('-1', str(2**63), '9' * 40, 'abc'):
            self.assertEqual(self.client.get(url, {'desde': ruim}).status_code, 400, ruim)

    def test_pesquisa_corta_termo_gigante_sem_erro(self):
        resposta = self.client.get(reverse('pesquisar_noticias'), {'q': 'a' * 100_000})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), {'resultados': []})

    def test_link_da_notificacao_so_aceita_caminho_interno(self):
        casos = {
            '/meus-peis/3/': '/meus-peis/3/',
            '': '',
            'javascript:alert(1)': '',
            'https://site-falso.exemplo': '',
            '//site-falso.exemplo': '',
            '/\\site-falso.exemplo': '',
        }
        for link, esperado in casos.items():
            self.assertEqual(Notificacao(link=link).link_seguro, esperado, link)

    def test_tela_da_notificacao_nao_gera_href_perigoso(self):
        notificacao = Notificacao.objects.create(
            titulo='Aviso', conteudo='Olá', destino_tipo=Notificacao.TODOS, link='javascript:alert(1)',
        )
        self.client.force_login(self.estudante)
        resposta = self.client.get(reverse('detalhar_notificacao', args=[notificacao.id]))
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, 'javascript:alert')


class SanitizacaoDeHtmlTests(BaseTestes):
    """Item 5 da issue: XSS armazenado via conteúdo do CKEditor."""

    def test_mantem_o_html_legitimo_do_editor(self):
        html = (
            '<h2>Título</h2><p>Texto <strong>forte</strong> e <em>itálico</em></p>'
            '<ul><li>um</li></ul><blockquote>citação</blockquote>'
            '<figure class="image"><img src="/media/a.png" alt="foto"></figure>'
        )
        self.assertEqual(sanitizar_html(html), html)

    def test_remove_scripts_eventos_e_esquemas_perigosos(self):
        perigosos = [
            '<script>alert(1)</script>',
            '<img src=x onerror=alert(1)>',
            '<p onclick="x()">a</p>',
            '<a href="javascript:alert(1)">x</a>',
            '<a href="jav&#x09;ascript:alert(1)">x</a>',
            '<iframe src="https://site-falso.exemplo"></iframe>',
            '<svg onload=alert(1)></svg>',
            '<img src="data:text/html;base64,AAAA">',
            '<p style="background:url(javascript:alert(1))">x</p>',
            '<oembed url="javascript:alert(1)"></oembed>',
        ]
        for html in perigosos:
            saida = sanitizar_html(html).lower()
            for trecho in ('<script', 'onerror', 'onclick', 'onload', 'javascript:', '<iframe', '<svg', 'data:', 'style='):
                self.assertNotIn(trecho, saida, html)

    def test_links_externos_ganham_rel_noopener(self):
        saida = sanitizar_html('<a href="https://exemplo.org" target="_blank">x</a>')
        self.assertIn('rel="noopener noreferrer"', saida)

    def test_html_quebrado_sai_bem_formado_e_sem_texto_perdido(self):
        self.assertEqual(sanitizar_html('<p><b>aberta'), '<p><b>aberta</b></p>')
        self.assertEqual(sanitizar_html('a < b & c'), 'a &lt; b &amp; c')

    def test_entrada_gigante_e_processada_rapido(self):
        inicio = time.perf_counter()
        sanitizar_html('<p>' * 50_000 + 'x')
        sanitizar_html('<a ' * 20_000)
        self.assertLess(time.perf_counter() - inicio, 3)

    def test_paginas_publicas_nao_exibem_script_salvo_no_banco(self):
        noticia = Noticia.objects.create(titulo='Aviso', conteudo='<p>Oi</p><script>alert("xss")</script>')
        apresentacao = ApresentacaoNapne.obter_instancia()
        apresentacao.conteudo = '<p>Sobre</p><img src=x onerror=alert(1)>'
        apresentacao.save()

        pagina = self.client.get(reverse('detalhe', args=[noticia.id]))
        self.assertContains(pagina, '<p>Oi</p>', html=False)
        self.assertNotContains(pagina, 'alert("xss")')

        pagina = self.client.get(reverse('apresentacao_napne'))
        self.assertContains(pagina, '<p>Sobre</p>', html=False)
        self.assertNotContains(pagina, 'onerror')


class UploadDoCkeditorTests(BaseTestes):
    """Item 6 da issue: só o NAPNE envia arquivos pelo editor."""

    def test_anonimo_vai_para_o_login(self):
        resposta = self.client.post(reverse('ck_editor_5_upload_file'))
        self.assertEqual(resposta.status_code, 302)
        self.assertIn('/accounts/suap/login/', resposta['Location'])

    def test_estudante_professor_e_conta_pendente_recebem_403(self):
        for usuario in (self.estudante, self.professor, self.pendente):
            self.client.force_login(usuario)
            resposta = self.client.post(reverse('ck_editor_5_upload_file'))
            self.assertEqual(resposta.status_code, 403, usuario.username)

    def test_get_nao_e_aceito(self):
        self.client.force_login(self.napne)
        self.assertEqual(self.client.get(reverse('ck_editor_5_upload_file')).status_code, 405)

    def test_napne_passa_pela_checagem_de_permissao(self):
        self.client.force_login(self.napne)
        resposta = self.client.post(reverse('ck_editor_5_upload_file'))  # sem arquivo: o pacote responde erro
        self.assertNotIn(resposta.status_code, (302, 403, 405))


@override_settings(
    MEDIA_ROOT=MEDIA_TESTE, PEI_ARMAZENAMENTO_PRIVADO=PRIVADO_TESTE, PASSWORD_HASHERS=HASH_RAPIDO,
    LOGIN_MAX_FALHAS=3, CADASTRO_MAX_POR_JANELA=2,
)
class LimiteDeTentativasTests(BaseTestes):
    """Item 8 da issue: força bruta no login e criação em massa de contas."""

    def setUp(self):
        super().setUp()
        cache.clear()
        self.addCleanup(cache.clear)

    def tentar_login(self, senha, username=None):
        return self.client.post(reverse('login_napne'), {'username': username or self.napne.username, 'password': senha})

    def test_bloqueia_depois_de_muitas_senhas_erradas_mesmo_com_a_senha_certa(self):
        for _ in range(3):
            self.assertEqual(self.tentar_login('errada').status_code, 200)
        self.assertEqual(self.tentar_login('errada').status_code, 429)
        self.assertEqual(self.tentar_login(SENHA).status_code, 429)

    def test_bloqueio_de_um_usuario_nao_afeta_outro(self):
        for _ in range(3):
            self.tentar_login('errada')
        self.assertEqual(self.tentar_login(SENHA, username=self.professor.username).status_code, 302)

    def test_login_correto_zera_a_contagem(self):
        self.tentar_login('errada')
        self.tentar_login('errada')
        self.assertEqual(self.tentar_login(SENHA).status_code, 302)
        self.client.logout()
        for _ in range(3):
            self.assertEqual(self.tentar_login('errada').status_code, 200)

    def test_cadastro_tem_limite_por_rede(self):
        chave = montar_chave('cadastro', '127.0.0.1')  # IP do cliente de testes
        registrar(chave, 60)
        registrar(chave, 60)
        resposta = self.client.post(reverse('cadastro_napne'), {'username': 'novo'})
        self.assertEqual(resposta.status_code, 429)
        self.assertFalse(get_user_model().objects.filter(username='novo').exists())
