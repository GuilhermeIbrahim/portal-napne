"""
Limitação simples de tentativas (força bruta no login, criação em massa de contas no cadastro).
"""
import hashlib

from django.core.cache import cache


def ip_do_cliente(request):
    return request.META.get("REMOTE_ADDR", "") or "desconhecido"


def montar_chave(prefixo, *partes):
    bruto = "\x1f".join(str(p).strip().lower() for p in partes)
    return f"limite:{prefixo}:{hashlib.sha256(bruto.encode()).hexdigest()}"


def excedeu(chave, maximo):
    return cache.get(chave, 0) >= maximo


def registrar(chave, janela_segundos):
    """Soma uma tentativa. A janela começa na primeira tentativa e não é renovada pelas seguintes."""
    cache.add(chave, 0, janela_segundos)
    try:
        cache.incr(chave)
    except ValueError:  # a chave expirou entre o add e o incr
        cache.set(chave, 1, janela_segundos)


def limpar(chave):
    cache.delete(chave)
