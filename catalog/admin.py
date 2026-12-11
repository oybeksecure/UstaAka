from django.contrib import admin

from .models import Banner, Category, Design, Lead, Region, Shop, ShopDesign


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("name",)}
    list_display = ("name", "order")


@admin.register(Design)
class DesignAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("title",)}
    list_display = ("title", "category", "price_min", "price_max", "is_published")
    list_filter = ("category", "is_published")
    search_fields = ("title",)


class ShopDesignInline(admin.TabularInline):
    model = ShopDesign
    extra = 0


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "region", "level", "verified", "is_active", "telegram_id")
    list_filter = ("region", "level", "verified", "is_active")
    search_fields = ("name", "phone", "owner_name")
    readonly_fields = ("link_code",)
    inlines = [ShopDesignInline]


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ("id", "design", "shop", "client_phone", "region", "status", "created_at")
    list_filter = ("status", "region")


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ("title", "order", "is_active", "starts_at", "ends_at")
    list_editable = ("order", "is_active")
