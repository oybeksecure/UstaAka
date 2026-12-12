"""Ustaga Telegram orqali xabar yuborish (bot tokeni bo'lsa)."""
import html
import logging

import httpx
from django.conf import settings

log = logging.getLogger(__name__)


def lead_text(lead) -> str:
    lines = [
        "🆕 <b>Yangi zakaz</b>",
        f"Dizayn: <b>{html.escape(lead.design.title)}</b>",
        f"Mijoz hududi: {html.escape(lead.region.name)}",
        f"Mijoz: {html.escape(lead.client_name or '—')}",
        f"Telefon: {html.escape(lead.client_phone)}",
    ]
    if lead.note:
        lines.append(f"Izoh: {html.escape(lead.note)}")
    return "\n".join(lines)


def lead_keyboard(lead) -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "✅ Qabul qildim", "callback_data": f"lead:accept:{lead.pk}"},
                {"text": "❌ Rad etaman", "callback_data": f"lead:decline:{lead.pk}"},
            ]
        ]
    }


def send_lead_to_shop(lead) -> bool:
    """Ustaga zakaz haqida xabar. Token yoki telegram_id yo'q bo'lsa False."""
    token = settings.TELEGRAM_BOT_TOKEN
    chat_id = lead.shop.telegram_id
    if not token or not chat_id:
        log.info("Lead %s: Telegram yuborilmadi (token yoki telegram_id yo'q)", lead.pk)
        return False
    try:
        resp = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": lead_text(lead),
                "parse_mode": "HTML",
                "reply_markup": lead_keyboard(lead),
            },
            timeout=10,
        )
        resp.raise_for_status()
        return True
    except httpx.HTTPError:
        log.exception("Lead %s: Telegramga yuborishda xato", lead.pk)
        return False


def send_text(chat_id, text: str) -> bool:
    token = settings.TELEGRAM_BOT_TOKEN
    if not token or not chat_id:
        return False
    try:
        resp = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=10,
        )
        resp.raise_for_status()
        return True
    except httpx.HTTPError:
        log.exception("Telegramga xabar yuborishda xato")
        return False


def notify_admin_new_design(design) -> bool:
    """Admin ga: usta yangi mahsulot qo'shdi, tekshirib chiqing."""
    chat_id = settings.TELEGRAM_ADMIN_CHAT_ID
    shop = design.created_by
    text = (
        "🆕 <b>Usta yangi mahsulot qo'shdi</b>\n"
        f"Mahsulot: <b>{html.escape(design.title)}</b>\n"
        f"Kategoriya: {html.escape(design.category.name)}\n"
        f"Usta: {html.escape(shop.name if shop else '—')}\n"
        f"Narx: {design.price_min or '—'} – {design.price_max or '—'} so'm\n"
        f"Tavsif: {html.escape(design.short_description[:200])}\n\n"
        f"Tekshirish: {settings.SITE_URL}/admin/catalog/design/{design.pk}/change/"
    )
    return send_text(chat_id, text)
