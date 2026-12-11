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
