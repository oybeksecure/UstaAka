"""Usta uchun Telegram bot. Ishga tushirish: python -m bot.run"""
import asyncio
import base64
import io
import logging
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from aiogram import Bot, Dispatcher, F, Router  # noqa: E402
from aiogram.filters import Command, CommandObject, CommandStart  # noqa: E402
from aiogram.fsm.context import FSMContext  # noqa: E402
from aiogram.fsm.state import State, StatesGroup  # noqa: E402
from aiogram.types import (  # noqa: E402
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from asgiref.sync import sync_to_async  # noqa: E402
from django.conf import settings  # noqa: E402

from catalog import bot_logic as logic  # noqa: E402
from catalog.models import Category  # noqa: E402
from catalog.notify import notify_admin_new_design  # noqa: E402

router = Router()

BTN_CATALOG = "📋 Katalogim"
BTN_NEW = "➕ Yangi mahsulot"
MENU = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=BTN_CATALOG), KeyboardButton(text=BTN_NEW)]],
    resize_keyboard=True,
)

STATUS_TEXT = {
    "accepted": "✅ Qabul qilindi",
    "declined": "❌ Rad etildi",
    "done": "🏁 Bajarildi",
}


class PriceState(StatesGroup):
    waiting = State()


class NewDesign(StatesGroup):
    title = State()
    category = State()
    photo = State()
    description = State()
    price = State()


async def get_shop(message_or_cb):
    shop = await sync_to_async(logic.shop_by_telegram)(message_or_cb.from_user.id)
    if shop is None:
        text = "Avval administrator bergan shaxsiy havola orqali botga ulaning."
        if isinstance(message_or_cb, CallbackQuery):
            await message_or_cb.answer(text, show_alert=True)
        else:
            await message_or_cb.answer(text)
    return shop


@router.message(CommandStart())
async def start(message: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    if command.args:
        shop = await sync_to_async(logic.link_shop)(command.args, message.from_user.id)
        if shop:
            await message.answer(
                f"Salom! «{shop.name}» do'koningiz ulandi. Yangi zakazlar shu yerga keladi.\n\n"
                f"Avval «{BTN_CATALOG}» tugmasini bosib, yasay oladigan mahsulotlaringizni belgilang. "
                f"Katalogda yo'q mahsulotni «{BTN_NEW}» orqali o'zingiz qo'shishingiz mumkin.",
                reply_markup=MENU,
            )
        else:
            await message.answer("Havola noto'g'ri yoki eskirgan. Administratorga murojaat qiling.")
        return
    shop = await sync_to_async(logic.shop_by_telegram)(message.from_user.id)
    if shop:
        await message.answer("Assalomu alaykum, usta aka! Pastdagi tugmalardan foydalaning.", reply_markup=MENU)
    else:
        await message.answer(
            "Assalomu alaykum, usta aka! Bu UstaAka boti. Ulanish uchun administrator bergan shaxsiy havolani oching."
        )


@router.message(Command("bekor"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Bekor qilindi.", reply_markup=MENU)


# ---------- Katalog: yasay oladigan mahsulotlarni belgilash ----------

async def categories_markup(shop):
    rows = await sync_to_async(logic.category_overview)(shop)
    buttons = [
        [InlineKeyboardButton(text=f"{cat.name} ({mine}/{total})", callback_data=f"cat:{cat.pk}")]
        for cat, mine, total in rows
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(F.text == BTN_CATALOG)
@router.message(Command("katalog"))
async def catalog_menu(message: Message, state: FSMContext):
    await state.clear()
    shop = await get_shop(message)
    if not shop:
        return
    await message.answer(
        "Kategoriyani tanlang. Qavs ichida: yasay olaman / jami mahsulot.",
        reply_markup=await categories_markup(shop),
    )


async def designs_markup(shop, category_id):
    rows = await sync_to_async(logic.designs_for_category)(shop, category_id)
    buttons = [
        [InlineKeyboardButton(text=f"{'✅' if on else '➕'} {d.title}"[:60], callback_data=f"tog:{d.pk}:{category_id}")]
        for d, on in rows
    ]
    buttons.append([InlineKeyboardButton(text="⬅️ Kategoriyalar", callback_data="cats")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.callback_query(F.data == "cats")
async def cb_categories(callback: CallbackQuery):
    shop = await get_shop(callback)
    if not shop:
        return
    await callback.message.edit_text(
        "Kategoriyani tanlang. Qavs ichida: yasay olaman / jami mahsulot.",
        reply_markup=await categories_markup(shop),
    )
    await callback.answer()


@router.callback_query(F.data.regexp(r"^cat:\d+$"))
async def cb_category(callback: CallbackQuery):
    shop = await get_shop(callback)
    if not shop:
        return
    category_id = int(callback.data.split(":")[1])
    category = await sync_to_async(Category.objects.filter(pk=category_id).first)()
    if not category:
        await callback.answer("Kategoriya topilmadi.", show_alert=True)
        return
    await callback.message.edit_text(
        f"<b>{category.name}</b>\nYasay oladiganlaringizni bosib belgilang (✅ = yasayman):",
        parse_mode="HTML",
        reply_markup=await designs_markup(shop, category_id),
    )
    await callback.answer()


@router.callback_query(F.data.regexp(r"^tog:\d+:\d+$"))
async def cb_toggle(callback: CallbackQuery, state: FSMContext):
    shop = await get_shop(callback)
    if not shop:
        return
    _, design_id, category_id = callback.data.split(":")
    result = await sync_to_async(logic.toggle_design)(shop, int(design_id))
    if result is None:
        await callback.answer("Mahsulot topilmadi.", show_alert=True)
        return
    await callback.message.edit_reply_markup(reply_markup=await designs_markup(shop, int(category_id)))
    if result:
        await callback.answer("Qo'shildi ✅")
        await state.set_state(PriceState.waiting)
        await state.update_data(design_id=int(design_id))
        await callback.message.answer(
            "Bu mahsulot uchun narxingizni yozing (so'mda), masalan: 900000-1400000\n"
            "O'tkazib yuborish: /skip"
        )
    else:
        await callback.answer("Olib tashlandi")


@router.message(PriceState.waiting, Command("skip"))
async def price_skip(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Yaxshi, narxni keyinroq qo'yasiz.", reply_markup=MENU)


@router.message(PriceState.waiting, F.text)
async def price_set(message: Message, state: FSMContext):
    shop = await get_shop(message)
    if not shop:
        await state.clear()
        return
    data = await state.get_data()
    ok = await sync_to_async(logic.set_shop_price)(shop, data["design_id"], message.text)
    if not ok:
        await message.answer("Narx tushunarsiz. Masalan: 900000-1400000 yoki 1200000. /skip bilan o'tkazing.")
        return
    await state.clear()
    await message.answer("Narx saqlandi ✅", reply_markup=MENU)


# ---------- Yangi mahsulot qo'shish ----------

@router.message(F.text == BTN_NEW)
@router.message(Command("yangi"))
async def new_design(message: Message, state: FSMContext):
    await state.clear()
    shop = await get_shop(message)
    if not shop:
        return
    await state.set_state(NewDesign.title)
    await message.answer(
        "Avval «📋 Katalogim» da bunday mahsulot yo'qligiga ishonch hosil qiling.\n\n"
        "Yangi mahsulot nomi? (masalan: Kovka naqshli darvoza). Bekor qilish: /bekor"
    )


@router.message(NewDesign.title, F.text)
async def new_title(message: Message, state: FSMContext):
    title = message.text.strip()
    if not 3 <= len(title) <= 120:
        await message.answer("Nom 3 dan 120 gacha belgi bo'lsin.")
        return
    await state.update_data(title=title)
    categories = await sync_to_async(list)(Category.objects.all())
    markup = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=c.name, callback_data=f"newcat:{c.pk}")] for c in categories]
    )
    await state.set_state(NewDesign.category)
    await message.answer("Qaysi kategoriyaga kiradi?", reply_markup=markup)


@router.callback_query(NewDesign.category, F.data.regexp(r"^newcat:\d+$"))
async def new_category(callback: CallbackQuery, state: FSMContext):
    await state.update_data(category_id=int(callback.data.split(":")[1]))
    await state.set_state(NewDesign.photo)
    await callback.message.answer(
        "Mahsulot rasmini yuboring. Yorug' joyda, to'liq ko'rinadigan, to'g'ridan-to'g'ri olingan surat bo'lsin."
    )
    await callback.answer()


@router.message(NewDesign.photo, F.photo)
async def new_photo(message: Message, state: FSMContext, bot: Bot):
    buffer = io.BytesIO()
    await bot.download(message.photo[-1], destination=buffer)
    await state.update_data(photo=base64.b64encode(buffer.getvalue()).decode())
    await state.set_state(NewDesign.description)
    await message.answer("Qisqa tavsif yozing: material, rang, nimasi bilan ajralib turadi.")


@router.message(NewDesign.photo)
async def new_photo_wrong(message: Message):
    await message.answer("Iltimos, rasm yuboring (fayl emas, oddiy surat sifatida).")


@router.message(NewDesign.description, F.text)
async def new_description(message: Message, state: FSMContext):
    text = message.text.strip()
    if len(text) < 10:
        await message.answer("Tavsifni biroz batafsilroq yozing (kamida 10 ta belgi).")
        return
    await state.update_data(description=text[:600])
    await state.set_state(NewDesign.price)
    await message.answer("Taxminiy narx oralig'i (so'm): masalan 900000-1400000")


@router.message(NewDesign.price, F.text)
async def new_price(message: Message, state: FSMContext):
    shop = await get_shop(message)
    if not shop:
        await state.clear()
        return
    if logic.parse_price_range(message.text) is None:
        await message.answer("Narx tushunarsiz. Masalan: 900000-1400000 yoki 1200000.")
        return
    data = await state.get_data()
    status, design = await sync_to_async(logic.create_artisan_design)(
        shop, data["title"], data["category_id"], data["description"], message.text,
        base64.b64decode(data["photo"]),
    )
    await state.clear()
    if status == "exists":
        await message.answer(
            f"Katalogda «{design.title}» allaqachon bor. «{BTN_CATALOG}» orqali belgilang.", reply_markup=MENU
        )
        return
    if status != "created":
        await message.answer("Xatolik bo'ldi. Qaytadan urinib ko'ring.", reply_markup=MENU)
        return
    await sync_to_async(notify_admin_new_design)(design)
    await message.answer(
        f"✅ «{design.title}» qo'shildi va saytda ko'rinadi. Administrator rasm va tavsifni tekshirib chiqadi, "
        "kerak bo'lsa siz bilan bog'lanadi.",
        reply_markup=MENU,
    )


# ---------- Zakazlar ----------

@router.callback_query(F.data.regexp(r"^lead:(accept|decline|done):\d+$"))
async def lead_action(callback: CallbackQuery):
    _, action, lead_id = callback.data.split(":")
    lead = await sync_to_async(logic.update_lead_status)(int(lead_id), action, callback.from_user.id)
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
