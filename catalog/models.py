import secrets

from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from . import builder


def unique_slug(model, source, pk=None, max_len=150, fallback="element"):
    base = slugify(source)[:max_len] or fallback
    candidate, n = base, 2
    while model.objects.filter(slug=candidate).exclude(pk=pk).exists():
        candidate = f"{base}-{n}"
        n += 1
    return candidate


class AutoSlugMixin:
    """Havola nomi bo'sh qolsa, nomidan avtomatik yasaydi (adminda slug ko'rsatilmaydi)."""

    slug_source = "name"
    slug_fallback = "element"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(
                type(self), getattr(self, self.slug_source), self.pk, fallback=self.slug_fallback
            )
        super().save(*args, **kwargs)


class Region(AutoSlugMixin, models.Model):
    name = models.CharField("Hudud", max_length=100, unique=True)
    slug = models.SlugField("Havola nomi", unique=True, blank=True)

    class Meta:
        verbose_name = "Hudud"
        verbose_name_plural = "Hududlar"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Category(AutoSlugMixin, models.Model):
    name = models.CharField("Kategoriya", max_length=100)
    slug = models.SlugField("Havola nomi", unique=True, blank=True)
    order = models.PositiveIntegerField("Tartib raqami", default=0)

    class Meta:
        verbose_name = "Kategoriya"
        verbose_name_plural = "Kategoriyalar"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Design(AutoSlugMixin, models.Model):
    slug_source = "title"
    slug_fallback = "mahsulot"

    class Unit(models.TextChoices):
        M2 = "m2", "kv.m uchun"
        PIECE = "piece", "dona uchun (standart o'lcham)"

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="designs", verbose_name="Kategoriya")
    title = models.CharField("Nomi", max_length=200)
    slug = models.SlugField("Havola nomi", unique=True, blank=True)
    short_description = models.CharField("Qisqa tavsif", max_length=250)
    description = models.TextField("To'liq tavsif", blank=True)
    materials = models.CharField("Material", max_length=250, blank=True)
    paint_options = models.CharField("Rang-boyoq", max_length=250, blank=True)
    unit = models.CharField("Narx birligi", max_length=10, choices=Unit.choices, default=Unit.M2)
    price_min = models.PositiveIntegerField("Narx (dan), so'm", null=True, blank=True)
    price_max = models.PositiveIntegerField("Narx (gacha), so'm", null=True, blank=True)
    photo = models.ImageField("Rasm", upload_to="designs/", blank=True)
    is_published = models.BooleanField("Nashr qilingan", default=False)
    created_by = models.ForeignKey(
        "Shop", null=True, blank=True, on_delete=models.SET_NULL, related_name="created_designs",
        verbose_name="Qo'shgan usta",
    )
    needs_review = models.BooleanField("Tekshirilishi kerak", default=False)
    build_pattern = models.CharField(
        "Lazer naqshi (konstruktor uchun)", max_length=12, choices=builder.PATTERN_CHOICES, blank=True
    )
    build_material = models.CharField(
        "Material turi (konstruktor uchun)", max_length=12, choices=builder.MATERIAL_CHOICES, blank=True
    )
    created_at = models.DateTimeField("Qo'shilgan vaqti", auto_now_add=True)

    class Meta:
        verbose_name = "Mahsulot"
        verbose_name_plural = "Mahsulotlar (katalog)"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Shop(AutoSlugMixin, models.Model):
    slug_fallback = "usta"

    class Level(models.IntegerChoices):
        NEW = 0, "Yangi"
        EXPERIENCED = 1, "Tajribali"
        TOP = 2, "Top"

    name = models.CharField("Usta / sex nomi", max_length=150)
    slug = models.SlugField("Havola nomi", max_length=170, unique=True, blank=True)
    about = models.TextField("O'zi haqida", blank=True)
    photo = models.ImageField("Profil rasmi", upload_to="shops/", blank=True)
    owner_name = models.CharField("Ism", max_length=150, blank=True)
    phone = models.CharField("Telefon", max_length=30)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name="shops", verbose_name="Hudud")
    years_experience = models.PositiveSmallIntegerField("Tajriba (yil)", default=0)
    level = models.IntegerField("Daraja", choices=Level.choices, default=Level.NEW)
    verified = models.BooleanField("Tasdiqlangan", default=False)
    is_active = models.BooleanField("Faol", default=True)
    premium_until = models.DateTimeField("Premium muddati", null=True, blank=True)
    telegram_id = models.BigIntegerField("Telegram ID", null=True, blank=True, unique=True)
    link_code = models.CharField("Ulanish kodi", max_length=32, unique=True, default=secrets.token_urlsafe, editable=False)
    designs = models.ManyToManyField(Design, through="ShopDesign", related_name="shops")
    created_at = models.DateTimeField("Qo'shilgan vaqti", auto_now_add=True)

    class Meta:
        verbose_name = "Usta"
        verbose_name_plural = "Ustalar"

    def __str__(self):
        return self.name

    @property
    def is_premium(self):
        return bool(self.premium_until and self.premium_until > timezone.now())


class ShopDesign(models.Model):
    """Usta shu dizaynni yasay olishi, o'z narxi va muddati."""

    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, verbose_name="Usta")
    design = models.ForeignKey(Design, on_delete=models.CASCADE, verbose_name="Mahsulot")
    price_from = models.PositiveIntegerField("Narx (dan)", null=True, blank=True)
    price_to = models.PositiveIntegerField("Narx (gacha)", null=True, blank=True)
    lead_days = models.PositiveSmallIntegerField("Tayyor bo'lish muddati (kun)", null=True, blank=True)
    is_active = models.BooleanField("Yasayman", default=True)

    class Meta:
        verbose_name = "Ustaning mahsuloti"
        verbose_name_plural = "Ustaning mahsulotlari"
        constraints = [models.UniqueConstraint(fields=["shop", "design"], name="uniq_shop_design")]

    def __str__(self):
        return f"{self.shop} → {self.design}"


class Lead(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Yangi"
        ACCEPTED = "accepted", "Qabul qilindi"
        DECLINED = "declined", "Rad etildi"
        DONE = "done", "Bajarildi"

    design = models.ForeignKey(Design, on_delete=models.PROTECT, related_name="leads", verbose_name="Mahsulot")
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT, related_name="leads", verbose_name="Usta")
    client_name = models.CharField("Mijoz ismi", max_length=150, blank=True)
    client_phone = models.CharField("Mijoz telefoni", max_length=30)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, verbose_name="Mijoz hududi")
    note = models.TextField("Izoh", blank=True)
    status = models.CharField("Holati", max_length=10, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField("Vaqti", auto_now_add=True)

    class Meta:
        verbose_name = "Zakaz"
        verbose_name_plural = "Zakazlar"
        ordering = ["-created_at"]

    def __str__(self):
        return f"#{self.pk} {self.design} → {self.shop}"


class Banner(models.Model):
    """Bosh sahifadagi aylanib turuvchi slayd (admindan boshqariladi)."""

    title = models.CharField("Sarlavha", max_length=120)
    text = models.CharField("Qisqa matn", max_length=220, blank=True)
    image = models.ImageField("Rasm", upload_to="banners/", blank=True)
    link_url = models.CharField("Havola (ixtiyoriy)", max_length=300, blank=True,
                                help_text="Masalan: /dizayn/kovka-darvoza/ yoki https://...")
    link_label = models.CharField("Tugma matni", max_length=40, blank=True, default="Batafsil")
    order = models.PositiveIntegerField("Tartib", default=0)
    is_active = models.BooleanField("Ko'rsatilsin", default=True)
    starts_at = models.DateTimeField("Boshlanishi", null=True, blank=True)
    ends_at = models.DateTimeField("Tugashi", null=True, blank=True)

    class Meta:
        verbose_name = "Slayd"
        verbose_name_plural = "Slaydlar"
        ordering = ["order", "-id"]

    def __str__(self):
        return self.title

    @classmethod
    def visible(cls):
        now = timezone.now()
        return cls.objects.filter(is_active=True).filter(
            models.Q(starts_at__isnull=True) | models.Q(starts_at__lte=now),
            models.Q(ends_at__isnull=True) | models.Q(ends_at__gte=now),
        )
