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
        self.stdout.write(self.style.SUCCESS("Namuna ma'lumotlar qo'shildi"))
