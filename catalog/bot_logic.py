"""Bot ishlatadigan oddiy (sinxron) mantiq: botdan alohida test qilinadi."""
from .models import Lead, Shop

ACTIONS = {
    "accept": Lead.Status.ACCEPTED,
    "decline": Lead.Status.DECLINED,
    "done": Lead.Status.DONE,
}


def link_shop(code: str, telegram_id: int):
    """Usta botga havola orqali kirganda uni do'koniga bog'laydi."""
    shop = Shop.objects.filter(link_code=code).first()
    if not shop:
        return None
    # Bir Telegram akkaunt bitta ustaga bog'lanadi
    Shop.objects.filter(telegram_id=telegram_id).exclude(pk=shop.pk).update(telegram_id=None)
    shop.telegram_id = telegram_id
    shop.save(update_fields=["telegram_id"])
    return shop


def update_lead_status(lead_id: int, action: str, telegram_id: int):
    """Faqat zakaz egasi (usta) holatni o'zgartira oladi. Lead yoki None qaytaradi."""
    status = ACTIONS.get(action)
    if status is None:
        return None
    lead = Lead.objects.select_related("design", "shop").filter(pk=lead_id).first()
    if not lead or lead.shop.telegram_id != telegram_id:
        return None
    lead.status = status
    lead.save(update_fields=["status"])
    return lead
