"""Bot ishlatadigan oddiy (sinxron) mantiq: botdan alohida test qilinadi."""
import re
from uuid import uuid4

from django.core.files.base import ContentFile
from django.utils.text import slugify

from .models import Category, Design, Lead, Shop, ShopDesign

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


def shop_by_telegram(telegram_id: int):
    return Shop.objects.filter(telegram_id=telegram_id, is_active=True).first()


def category_overview(shop):
    """[(kategoriya, nechta yasay oladi, jami nashr qilingan)]"""
    mine = set(ShopDesign.objects.filter(shop=shop, is_active=True).values_list("design_id", flat=True))
    result = []
    for cat in Category.objects.all():
        ids = list(cat.designs.filter(is_published=True).values_list("id", flat=True))
        if ids:
            result.append((cat, len(mine.intersection(ids)), len(ids)))
    return result


def designs_for_category(shop, category_id: int):
    """[(dizayn, usta yasay oladimi)]"""
    mine = set(ShopDesign.objects.filter(shop=shop, is_active=True).values_list("design_id", flat=True))
    designs = Design.objects.filter(category_id=category_id, is_published=True).order_by("title")
    return [(d, d.id in mine) for d in designs]


def toggle_design(shop, design_id: int):
    """Belgini almashtiradi. True: endi yasay oladi, False: olib tashlandi, None: topilmadi."""
    design = Design.objects.filter(pk=design_id, is_published=True).first()
    if not design:
        return None
    sd, created = ShopDesign.objects.get_or_create(shop=shop, design=design)
    if created:
        return True
    sd.is_active = not sd.is_active
    sd.save(update_fields=["is_active"])
    return sd.is_active


def parse_price_range(text: str):
    """'900000', '900 000 - 1 400 000' -> (min, max). Noto'g'ri bo'lsa None."""
    cleaned = text.replace("\u00a0", " ").strip()
    parts = re.split(r"\s*[-\u2013\u2014]\s*", cleaned)
    try:
        nums = [int(re.sub(r"\D", "", part)) for part in parts if part.strip()]
    except ValueError:
        return None
    if not nums or len(nums) > 2:
        return None
    low, high = nums[0], nums[-1]
    if low > high:
        low, high = high, low
    if low < 1000 or high > 10_000_000_000:
        return None
    return low, (high if high != low else None)


def set_shop_price(shop, design_id: int, text: str):
    parsed = parse_price_range(text)
    sd = ShopDesign.objects.filter(shop=shop, design_id=design_id).first()
    if not parsed or not sd:
        return False
    sd.price_from, sd.price_to = parsed
    sd.save(update_fields=["price_from", "price_to"])
    return True


def create_artisan_design(shop, title: str, category_id: int, description: str, price_text: str,
                          photo_bytes: bytes, filename: str = "photo.jpg"):
    """Usta yangi mahsulot qo'shadi: darhol nashr qilinadi, lekin admin tekshiradi.

    ("created", design) yoki ("exists", mavjud design) yoki ("invalid", None) qaytaradi.
    """
    title = title.strip()
    category = Category.objects.filter(pk=category_id).first()
    parsed = parse_price_range(price_text)
    if not category or not title or not parsed:
        return "invalid", None
    existing = Design.objects.filter(title__iexact=title, is_published=True).first()
    if existing:
        return "exists", existing
    base = slugify(title)[:80] or "mahsulot"
    slug = f"{base}-{uuid4().hex[:6]}"
    design = Design(
        category=category, title=title, slug=slug,
        short_description=description.strip()[:250], description=description.strip(),
        price_min=parsed[0], price_max=parsed[1], is_published=True,
        created_by=shop, needs_review=True,
    )
    design.photo.save(filename, ContentFile(photo_bytes), save=False)
    design.save()
    ShopDesign.objects.create(shop=shop, design=design, price_from=parsed[0], price_to=parsed[1])
    return "created", design
