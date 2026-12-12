from django import template

register = template.Library()


def _som(value):
    try:
        return f"{int(value):,}".replace(",", " ")
    except (TypeError, ValueError):
        return ""


@register.filter
def som(value):
    """900000 -> '900 000' (qattiq bo'shliq bilan)."""
    return _som(value)


@register.simple_tag
def price(low, high=None):
    """'900 000 – 1 500 000 so'm' yoki '900 000 so'm dan'."""
    if not low and not high:
        return ""
    if low and high and high != low:
        return f"{_som(low)} – {_som(high)} so'm"
    if low:
        return f"{_som(low)} so'm dan"
    return f"{_som(high)} so'm gacha"


@register.filter
def initials(name):
    parts = [p for p in str(name or "").replace("-", " ").split() if p]
    return "".join(p[0] for p in parts[:2]).upper() or "U"
