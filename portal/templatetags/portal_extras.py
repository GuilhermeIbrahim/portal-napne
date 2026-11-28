from django import template
from django.utils.safestring import mark_safe

from core.sanitizacao import sanitizar_html

register = template.Library()

@register.filter
def has_group(user, group_name):
    if not user or not user.is_authenticated:
        return False
    return user.groups.filter(name=group_name).exists()

@register.filter
def resto(valor, divisor):
    try:
        return int(valor) % int(divisor)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0

@register.filter
def html_seguro(valor):
    """Exibe o HTML do CKEditor depois de removido tudo que não está na lista de permissões."""
    return mark_safe(sanitizar_html(valor))