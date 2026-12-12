"""Namuna (demo) ma'lumotlar. Haqiqiy ustalar emas: faqat sayt ishlashini ko'rish uchun."""
from django.core.management.base import BaseCommand

from catalog.models import Category, Design, Region, Shop, ShopDesign

REGIONS = ["Toshkent", "Samarqand", "Farg'ona", "Andijon", "Namangan", "Buxoro"]
CATEGORIES = ["Darvoza", "Eshik", "Naves", "Panjara", "Perila"]


class Command(BaseCommand):
    help = "Namuna hudud, kategoriya, dizayn va ustalarni qo'shadi"

    def handle(self, *args, **options):
        from django.utils.text import slugify

        regions = {n: Region.objects.get_or_create(name=n, defaults={"slug": slugify(n)})[0] for n in REGIONS}
        cats = {}
        for i, n in enumerate(CATEGORIES):
            cats[n] = Category.objects.get_or_create(name=n, defaults={"slug": slugify(n), "order": i})[0]

        designs = []
        for title, cat, pmin, pmax in [
            ("Oddiy profil trubali darvoza", "Darvoza", 450000, 600000),
            ("Kovka naqshli darvoza", "Darvoza", 900000, 1400000),
            ("Romb naqshli lazer darvoza", "Darvoza", 700000, 1000000),
            ("To'lqin naqshli lazer darvoza", "Darvoza", 850000, 1200000),
            ("Temir kirish eshigi", "Eshik", 1500000, 2500000),
            ("Hovli uchun naves", "Naves", 350000, 550000),
        ]:
            d, _ = Design.objects.get_or_create(
                slug=slugify(title),
                defaults=dict(
                    title=title,
                    category=cats[cat],
                    short_description=f"{title}: namuna ma'lumot",
                    materials="Profil truba, list 2 mm",
                    paint_options="Moy bo'yoq, kukunli bo'yoq",
                    price_min=pmin,
                    price_max=pmax,
                    is_published=True,
                ),
            )
            tags = {
                "Oddiy profil trubali darvoza": ("chiziq", "truba"),
                "Kovka naqshli darvoza": ("gul", "list2"),
                "Romb naqshli lazer darvoza": ("romb", "list2"),
                "To'lqin naqshli lazer darvoza": ("toolqin", "list3"),
            }.get(title)
            if tags and not d.build_pattern:
                d.build_pattern, d.build_material = tags
                d.save(update_fields=["build_pattern", "build_material"])
            designs.append(d)

        for i, region in enumerate(["Toshkent", "Samarqand", "Farg'ona"], start=1):
            shop, _ = Shop.objects.get_or_create(
                name=f"Namuna usta {i}",
                defaults=dict(phone=f"+99890000000{i}", region=regions[region], years_experience=3 * i, level=i - 1),
            )
            for d in designs:
                ShopDesign.objects.get_or_create(
                    shop=shop, design=d, defaults=dict(price_from=d.price_min, price_to=d.price_max, lead_days=5 + i)
                )
        from catalog.models import Banner

        for i, (t, txt, link, lbl) in enumerate([
            ("Usta qilgan haqiqiy ishlar", "Admin'da Slaydlar bo'limidan o'z rasmlaringizni yuklang.", "", ""),
            ("Eng ko'p buyurtma qilingan darvoza", "Kovka naqshli darvoza: ustalar narxini solishtiring.", "/dizayn/kovka-naqshli-darvoza/", "Ko'rish"),
            ("Qanday ishlaydi?", "Dizayn tanlang, usta bilan bog'laning, usta o'lchab beradi.", "", ""),
        ]):
            Banner.objects.get_or_create(title=t, defaults=dict(text=txt, link_url=link, link_label=lbl or "Batafsil", order=i))
        self.stdout.write(self.style.SUCCESS("Namuna ma'lumotlar qo'shildi"))
