from django import template

register = template.Library()


@register.filter
def plural_ru(value, forms):
    one, few, many = forms.split(",")
    n = abs(int(value)) % 100
    return many if 11 <= n <= 14 else one if n % 10 == 1 else few if 2 <= n % 10 <= 4 else many
