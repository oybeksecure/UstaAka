from django.conf import settings

from .models import Category


def categories(request):
    return {
        "categories": Category.objects.all(),
        "bot_username": settings.TELEGRAM_BOT_USERNAME,
    }
