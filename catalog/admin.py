from datetime import timedelta

from django.conf import settings
from django.contrib import admin
from django.contrib.auth.models import Group
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.html import format_html

from .models import Banner, Category, Design, Lead, Region, Shop, ShopDesign

admin.site.site_header = "UstaAka boshqaruvi"
admin.site.site_title = "UstaAka"
admin.site.index_title = "Boshqaruv paneli"
admin.site.unregister(Group)

MODEL_ORDER = ["Lead", "Shop", "Design", "Banner", "Category", "Region"]


def _thumb(image, size=56):
    if not image:
        return "—"
    return format_html(
        '<img src="{}" style="width:{}px;height:{}px;object-fit:cover;border-radius:6px">', image.url, size, size
    )


class SimpleRelatedMixin:
    """Bog'langan maydonlardagi ortiqcha qo'shish/o'zgartirish/o'chirish tugmalarini yashiradi."""

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        widget = getattr(field, "widget", None)
        if hasattr(widget, "can_add_related"):
            widget.can_add_related = widget.can_change_related = False
            widget.can_delete_related = widget.can_view_related = False
        return field


# ---------- Hududlar va kategoriyalar ----------

@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ("name", "shop_count")
    fields = ("name",)
    search_fields = ("name",)

    @admin.display(description="Ustalar soni")
    def shop_count(self, obj):
        return obj.shops.count()


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "design_count", "order")
    list_editable = ("order",)
    fields = ("name", "order")

    @admin.display(description="Mahsulotlar soni")
    def design_count(self, obj):
        return obj.designs.count()


# ---------- Mahsulotlar (katalog) ----------

@admin.register(Design)
class DesignAdmin(SimpleRelatedMixin, admin.ModelAdmin):
    list_display = ("rasm", "title", "category", "narx", "kim_qoshgan", "tekshiruv", "is_published")
    list_display_links = ("rasm", "title")
    list_filter = ("needs_review", "is_published", "category")
    search_fields = ("title", "short_description")
    list_per_page = 30
    save_on_top = True
    actions = ["mark_reviewed", "publish", "unpublish"]
    readonly_fields = ("created_by", "created_at")
    fieldsets = (
        ("Asosiy", {"fields": ("title", "category", "photo", "short_description", "description")}),
        ("Material va narx", {"fields": ("materials", "paint_options", "unit", ("price_min", "price_max"))}),
        ("Darvoza konstruktori uchun", {
            "fields": ("build_pattern", "build_material"),
            "description": "Faqat darvozalar uchun. Mijoz konstruktorda darvoza yig'ganda narx shu belgilarga qarab o'xshash mahsulotdan olinadi.",
        }),
        ("Holati", {"fields": ("is_published", "needs_review", "created_by", "created_at")}),
    )

    @admin.display(description="Rasm")
    def rasm(self, obj):
        return _thumb(obj.photo)

    @admin.display(description="Taxminiy narx")
    def narx(self, obj):
        if not obj.price_min:
            return "—"
        return f"{obj.price_min:,} – {obj.price_max:,}".replace(",", " ") if obj.price_max else f"{obj.price_min:,}".replace(",", " ")

    @admin.display(description="Kim qo'shgan")
    def kim_qoshgan(self, obj):
        return obj.created_by.name if obj.created_by else "Administrator"

    @admin.display(description="Tekshiruv", boolean=True)
    def tekshiruv(self, obj):
        return not obj.needs_review

    @admin.action(description="Tekshirildi deb belgilash")
    def mark_reviewed(self, request, queryset):
        n = queryset.update(needs_review=False)
        self.message_user(request, f"{n} ta mahsulot tekshirildi deb belgilandi.")

    @admin.action(description="Saytda ko'rsatish")
    def publish(self, request, queryset):
        n = queryset.update(is_published=True)
        self.message_user(request, f"{n} ta mahsulot saytda ko'rsatiladi.")

    @admin.action(description="Saytdan olib tashlash (yashirish)")
    def unpublish(self, request, queryset):
        n = queryset.update(is_published=False)
        self.message_user(request, f"{n} ta mahsulot saytdan yashirildi.")


# ---------- Ustalar ----------

class ShopDesignInline(SimpleRelatedMixin, admin.TabularInline):
    model = ShopDesign
    extra = 0
    fields = ("design", "price_from", "price_to", "lead_days", "is_active")
    verbose_name = "Ustaning mahsuloti"
    verbose_name_plural = "Usta yasay oladigan mahsulotlar va narxlari"


@admin.register(Shop)
class ShopAdmin(SimpleRelatedMixin, admin.ModelAdmin):
    list_display = ("name", "phone", "region", "level", "verified", "premium", "telegram", "is_active")
    list_filter = ("region", "level", "verified", "is_active")
    search_fields = ("name", "phone", "owner_name")
    list_per_page = 30
    save_on_top = True
    inlines = [ShopDesignInline]
    actions = ["verify", "give_premium", "deactivate", "activate"]
    readonly_fields = ("bot_link", "telegram_status")
    fieldsets = (
        ("Usta haqida", {"fields": ("name", "owner_name", "phone", "region", "years_experience", "about", "photo")}),
        ("Reyting va holat", {"fields": ("level", "verified", "premium_until", "is_active")}),
        ("Telegram bot", {"fields": ("telegram_status", "bot_link")}),
    )

    @admin.display(description="Premium", boolean=True)
    def premium(self, obj):
        return obj.is_premium

    @admin.display(description="Telegram", boolean=True)
    def telegram(self, obj):
        return bool(obj.telegram_id)

    @admin.display(description="Botga ulanganmi")
    def telegram_status(self, obj):
        if not obj.pk:
            return "Avval ustani saqlang, keyin ulanish havolasi paydo bo'ladi."
        return "Ha, ulangan" if obj.telegram_id else "Yo'q, hali ulanmagan"

    @admin.display(description="Botga ulanish havolasi")
    def bot_link(self, obj):
        if not obj.pk:
            return "—"
        if not settings.TELEGRAM_BOT_USERNAME:
            return "TELEGRAM_BOT_USERNAME sozlanmagan"
        url = f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}?start={obj.link_code}"
        return format_html('<a href="{0}" target="_blank">{0}</a><br>Shu havolani ustaga yuboring.', url)

    @admin.action(description="Tasdiqlangan deb belgilash")
    def verify(self, request, queryset):
        self.message_user(request, f"{queryset.update(verified=True)} ta usta tasdiqlandi.")

    @admin.action(description="Premium berish (+30 kun)")
    def give_premium(self, request, queryset):
        now = timezone.now()
        for shop in queryset:
            start = shop.premium_until if shop.premium_until and shop.premium_until > now else now
            shop.premium_until = start + timedelta(days=30)
            shop.save(update_fields=["premium_until"])
        self.message_user(request, f"{queryset.count()} ta ustaga 30 kunlik premium berildi.")

    @admin.action(description="Saytdan yashirish (faolsizlantirish)")
    def deactivate(self, request, queryset):
        self.message_user(request, f"{queryset.update(is_active=False)} ta usta yashirildi.")

    @admin.action(description="Saytda ko'rsatish (faollashtirish)")
    def activate(self, request, queryset):
        self.message_user(request, f"{queryset.update(is_active=True)} ta usta faollashtirildi.")


# ---------- Zakazlar ----------

@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ("id", "vaqt", "design", "shop", "client_name", "client_phone", "region", "status")
    list_filter = ("status", "region", "shop")
    search_fields = ("client_phone", "client_name", "design__title", "shop__name")
    date_hierarchy = "created_at"
    list_per_page = 30
    actions = ["set_new", "set_done"]
    readonly_fields = ("design", "shop", "client_name", "client_phone", "region", "note", "created_at")
    fields = ("design", "shop", "client_name", "client_phone", "region", "note", "created_at", "status")

    def has_add_permission(self, request):
        return False

    @admin.display(description="Vaqti", ordering="created_at")
    def vaqt(self, obj):
        return timezone.localtime(obj.created_at).strftime("%d.%m.%Y %H:%M")

    @admin.action(description="Holatini «Yangi» qilish")
    def set_new(self, request, queryset):
        self.message_user(request, f"{queryset.update(status=Lead.Status.NEW)} ta zakaz yangilandi.")

    @admin.action(description="Holatini «Bajarildi» qilish")
    def set_done(self, request, queryset):
        self.message_user(request, f"{queryset.update(status=Lead.Status.DONE)} ta zakaz yangilandi.")


# ---------- Slaydlar ----------

@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ("rasm", "title", "order", "is_active")
    list_display_links = ("rasm", "title")
    list_editable = ("order", "is_active")
    fieldsets = (
        (None, {"fields": ("title", "text", "image", ("link_url", "link_label"), "order", "is_active")}),
        ("Ko'rsatish muddati (ixtiyoriy)", {"fields": (("starts_at", "ends_at"),)}),
    )

    @admin.display(description="Rasm")
    def rasm(self, obj):
        return _thumb(obj.image, 72)


# ---------- Bosh sahifa va menyu tartibi ----------

_original_index = admin.site.index
_original_get_app_list = admin.site.get_app_list


def _index(request, extra_context=None):
    ctx = dict(extra_context or {})
    shops = Shop.objects.filter(is_active=True)
    ctx["stats"] = [
        {"label": "Yangi zakazlar", "value": Lead.objects.filter(status=Lead.Status.NEW).count(),
         "url": "/admin/catalog/lead/?status__exact=new", "hot": True},
        {"label": "Tekshirilishi kerak mahsulotlar", "value": Design.objects.filter(needs_review=True).count(),
         "url": "/admin/catalog/design/?needs_review__exact=1", "hot": True},
        {"label": "Botga ulanmagan ustalar", "value": shops.filter(telegram_id__isnull=True).count(),
         "url": "/admin/catalog/shop/?is_active__exact=1", "hot": False},
        {"label": "Faol ustalar", "value": shops.count(), "url": "/admin/catalog/shop/", "hot": False},
        {"label": "Saytdagi mahsulotlar", "value": Design.objects.filter(is_published=True).count(),
         "url": "/admin/catalog/design/", "hot": False},
        {"label": "Jami zakazlar", "value": Lead.objects.count(), "url": "/admin/catalog/lead/", "hot": False},
    ]
    return _original_index(request, ctx)


def _get_app_list(request, app_label=None):
    apps = _original_get_app_list(request, app_label)
    apps.sort(key=lambda a: 0 if a["app_label"] == "catalog" else 1)
    for app in apps:
        app["models"].sort(
            key=lambda m: MODEL_ORDER.index(m["object_name"]) if m["object_name"] in MODEL_ORDER else 99
        )
    return apps


admin.site.index = _index
admin.site.index_template = "admin/ustaaka_index.html"
admin.site.get_app_list = _get_app_list
