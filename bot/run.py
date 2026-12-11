"""Usta uchun Telegram bot. Ishga tushirish: python -m bot.run"""
import asyncio
import logging
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from aiogram import Bot, Dispatcher, F, Router  # noqa: E402
from aiogram.filters import CommandObject, CommandStart  # noqa: E402
from aiogram.types import CallbackQuery, Message  # noqa: E402
from asgiref.sync import sync_to_async  # noqa: E402
from django.conf import settings  # noqa: E402

from catalog.bot_logic import link_shop, update_lead_status  # noqa: E402

router = Router()

STATUS_TEXT = {
    "accepted": "✅ Qabul qilindi",
    "declined": "❌ Rad etildi",
    "done": "🏁 Bajarildi",
}


@router.message(CommandStart())
async def start(message: Message, command: CommandObject):
    if command.args:
        shop = await sync_to_async(link_shop)(command.args, message.from_user.id)
        if shop:
            await message.answer(
                f"Salom! «{shop.name}» do'koningiz ulandi. Yangi zakazlar shu yerga keladi."
            )
        else:
            await message.answer("Havola noto'g'ri yoki eskirgan. Administratorga murojaat qiling.")
        return
    await message.answer(
        "Assalomu alaykum, usta aka! Bu UstaAka boti. Ulanish uchun administrator bergan shaxsiy havolani oching."
    )


@router.callback_query(F.data.regexp(r"^lead:(accept|decline|done):\d+$"))
async def lead_action(callback: CallbackQuery):
    _, action, lead_id = callback.data.split(":")
    lead = await sync_to_async(update_lead_status)(int(lead_id), action, callback.from_user.id)
    if lead is None:
        await callback.answer("Bu zakazni o'zgartira olmaysiz.", show_alert=True)
        return
    await callback.answer(STATUS_TEXT[lead.status])
    suffix = f"\n\nHolat: {STATUS_TEXT[lead.status]}"
    if callback.message:
        await callback.message.edit_text(callback.message.html_text + suffix, parse_mode="HTML")


async def main():
    logging.basicConfig(level=logging.INFO)
    if not settings.TELEGRAM_BOT_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN o'rnatilmagan (.env faylini tekshiring).")
    bot = Bot(settings.TELEGRAM_BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
