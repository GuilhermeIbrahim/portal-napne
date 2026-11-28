"""
Sanitização do HTML produzido pelo CKEditor antes de exibi-lo com ``|safe``.

Usa só a biblioteca padrão e funciona por lista de permissões: tudo que não está nas tabelas abaixo
é descartado. O HTML é reconstruído a partir dos eventos do parser (texto e valores de atributos
sempre escapados), então o resultado é sempre bem formado.
"""
import re
from html import escape
from html.parser import HTMLParser

# Tags permitidas -> atributos permitidos. Baseado na barra de ferramentas de CKEDITOR_5_CONFIGS.
TAGS_PERMITIDAS = {
    "p": {"class"},
    "br": set(),
    "strong": set(),
    "b": set(),
    "em": set(),
    "i": set(),
    "u": set(),
    "s": set(),
    "h1": set(), "h2": set(), "h3": set(), "h4": set(), "h5": set(), "h6": set(),
    "ul": set(),
    "ol": {"start"},
    "li": set(),
    "blockquote": set(),
    "a": {"href", "target", "title"},
    "img": {"src", "alt", "width", "height", "class"},
    "figure": {"class"},
    "figcaption": set(),
    "oembed": {"url"},  # incorporação de mídia do CKEditor (vídeo etc.)
}
TAGS_SEM_FECHAMENTO = {"br", "img"}
# Tags cujo CONTEÚDO também é descartado (não só a tag).
TAGS_DESCARTADAS_COM_CONTEUDO = {
    "script", "style", "iframe", "object", "embed", "noscript", "template", "textarea",
    "title", "head", "svg", "math", "frameset", "applet",
}

ESQUEMAS_LINK = {"http", "https", "mailto", "tel"}
ESQUEMAS_MIDIA = {"http", "https"}

_CARACTERES_DE_CONTROLE = re.compile(r"[\x00-\x20\x7f-\x9f]+")
_ESQUEMA = re.compile(r"^([^/?#]*?):")
_CLASSE_VALIDA = re.compile(r"^[A-Za-z0-9_\-]+$")
_NUMERO = re.compile(r"^\d{1,5}$")


def url_segura(valor, esquemas):
    """Devolve a URL limpa se for relativa ou usar um esquema permitido; senão, ``None``."""
    # Navegadores ignoram espaços/controles dentro do esquema ("java\tscript:"), então eles saem antes.
    url = _CARACTERES_DE_CONTROLE.sub("", valor or "")
    if not url:
        return None
    correspondencia = _ESQUEMA.match(url)
    if correspondencia:
        if correspondencia.group(1).lower() not in esquemas:
            return None
    elif url.startswith("//") or url.startswith("\\\\"):
        return None  # protocolo relativo = outro site
    return url


def _atributo_seguro(tag, nome, valor):
    """Devolve o valor higienizado do atributo ou ``None`` para descartá-lo."""
    valor = valor or ""
    if nome == "href":
        return url_segura(valor, ESQUEMAS_LINK)
    if nome in ("src", "url"):
        return url_segura(valor, ESQUEMAS_MIDIA)
    if nome == "class":
        classes = [c for c in valor.split() if _CLASSE_VALIDA.match(c)]
        return " ".join(classes) or None
    if nome in ("width", "height", "start"):
        return valor if _NUMERO.match(valor) else None
    if nome == "target":
        return "_blank" if valor == "_blank" else None
    return valor[:500]  # alt, title


class _Sanitizador(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.saida = []
        self.abertas = []
        self.descartando = 0  # profundidade dentro de uma tag descartada com conteúdo

    # -- tags
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in TAGS_DESCARTADAS_COM_CONTEUDO:
            self.descartando += 1
            return
        if self.descartando or tag not in TAGS_PERMITIDAS:
            return

        permitidos = TAGS_PERMITIDAS[tag]
        partes = []
        vistos = set()
        for nome, valor in attrs:
            nome = (nome or "").lower()
            if nome not in permitidos or nome in vistos:
                continue
            limpo = _atributo_seguro(tag, nome, valor)
            if limpo is None:
                continue
            vistos.add(nome)
            partes.append(f' {nome}="{escape(limpo, quote=True)}"')

        if tag == "a" and "href" in vistos:
            partes.append(' rel="noopener noreferrer"')

        self.saida.append(f"<{tag}{''.join(partes)}>")
        if tag not in TAGS_SEM_FECHAMENTO:
            self.abertas.append(tag)

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        if tag in TAGS_DESCARTADAS_COM_CONTEUDO:
            return  # <script/> sem conteúdo: nada a fazer, nem abrir o modo de descarte
        self.handle_starttag(tag, attrs)
        if tag in TAGS_PERMITIDAS and tag not in TAGS_SEM_FECHAMENTO and not self.descartando:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in TAGS_DESCARTADAS_COM_CONTEUDO:
            if self.descartando:
                self.descartando -= 1
            return
        if self.descartando or tag not in TAGS_PERMITIDAS or tag in TAGS_SEM_FECHAMENTO:
            return
        if tag not in self.abertas:
            return  # fechamento sem abertura correspondente
        while self.abertas:
            aberta = self.abertas.pop()
            self.saida.append(f"</{aberta}>")
            if aberta == tag:
                break

    # -- conteúdo
    def handle_data(self, dados):
        if not self.descartando:
            self.saida.append(escape(dados, quote=False))

    # Comentários, declarações (<!DOCTYPE>, <![CDATA[ ]]>) e instruções (<?php ?>) são ignorados.
    def handle_comment(self, dados):
        pass

    def handle_decl(self, decl):
        pass

    def handle_pi(self, dados):
        pass

    def unknown_decl(self, dados):
        pass

    def finalizar(self):
        self.close()
        while self.abertas:
            self.saida.append(f"</{self.abertas.pop()}>")
        return "".join(self.saida)


def sanitizar_html(html):
    """Devolve ``html`` só com as tags e atributos permitidos. Não confia em nada do que vier."""
    if not html:
        return ""
    sanitizador = _Sanitizador()
    sanitizador.feed(str(html))
    return sanitizador.finalizar()
