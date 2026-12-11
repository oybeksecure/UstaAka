from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .bot_logic import link_shop, update_lead_status
from .models import Banner, Category, Design, Lead, Region, Shop, ShopDesign


class BaseData(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.tashkent = Region.objects.create(name="Toshkent", slug="toshkent")
        cls.samarkand = Region.objects.create(name="Samarqand", slug="samarqand")
        cat = Category.objects.create(name="Darvoza", slug="darvoza")
        cls.design = Design.objects.create(
            category=cat, title="Kovka darvoza", slug="kovka-darvoza",
            short_description="Naqshli", price_min=900000, price_max=1400000, is_published=True,
        )
        cls.draft = Design.objects.create(
            category=cat, title="Qoralama", slug="qoralama", short_description="x", is_published=False
        )
        cls.shop_a = Shop.objects.create(name="Usta A", phone="+998901111111", region=cls.tashkent, years_experience=2)
        cls.shop_b = Shop.objects.create(
            name="Usta B", phone="+998902222222", region=cls.samarkand, years_experience=10, level=Shop.Level.TOP
        )
        cls.shop_c = Shop.objects.create(
            name="Usta C", phone="+998903333333", region=cls.tashkent,
            premium_until=timezone.now() + timedelta(days=5),
        )
        for s in (cls.shop_a, cls.shop_b, cls.shop_c):
            ShopDesign.objects.create(shop=s, design=cls.design, price_from=1000000, price_to=1200000)


class CatalogViewTests(BaseData):
    def test_home_and_category(self):
        self.assertContains(self.client.get(reverse("home")), "Kovka darvoza")
        resp = self.client.get(reverse("category", args=["darvoza"]))
        self.assertContains(resp, "Kovka darvoza")
        self.assertNotContains(resp, "Qoralama")

    def test_unpublished_design_is_404(self):
        self.assertEqual(self.client.get(reverse("design", args=["qoralama"])).status_code, 404)

    def test_premium_shop_listed_first(self):
        resp = self.client.get(reverse("design", args=["kovka-darvoza"]))
        names = [sd.shop.name for sd in resp.context["shop_designs"]]
        self.assertEqual(names[0], "Usta C")  # premium
        self.assertEqual(names[1], "Usta B")  # keyingi: yuqori daraja

    def test_region_filter(self):
        resp = self.client.get(reverse("design", args=["kovka-darvoza"]) + "?region=samarqand")
        names = [sd.shop.name for sd in resp.context["shop_designs"]]
        self.assertEqual(names, ["Usta B"])

    def test_expired_premium_is_not_premium(self):
        self.shop_c.premium_until = timezone.now() - timedelta(days=1)
        self.shop_c.save()
        resp = self.client.get(reverse("design", args=["kovka-darvoza"]))
        self.assertEqual(resp.context["shop_designs"][0].shop.name, "Usta B")


class LeadTests(BaseData):
    def post(self, **over):
        data = {
            "shop": self.shop_a.id,
            "client_name": "Ali",
            "client_phone": "+998 90 123 45 67",
            "region": self.tashkent.id,
            "note": "3x2 m",
        }
        data.update(over)
        return self.client.post(reverse("lead_create", args=["kovka-darvoza"]), data)

    @mock.patch("catalog.views.send_lead_to_shop")
    def test_lead_created_and_shop_notified(self, notify):
        resp = self.post()
        lead = Lead.objects.get()
        self.assertRedirects(resp, reverse("lead_thanks", args=[lead.pk]))
        self.assertEqual(lead.shop, self.shop_a)
        self.assertEqual(lead.status, Lead.Status.NEW)
        notify.assert_called_once_with(lead)

    @mock.patch("catalog.views.send_lead_to_shop")
    def test_bad_phone_rejected(self, notify):
        resp = self.post(client_phone="12")
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(Lead.objects.exists())
        notify.assert_not_called()

    @mock.patch("catalog.views.send_lead_to_shop")
    def test_shop_must_offer_design(self, notify):
        ShopDesign.objects.filter(shop=self.shop_a).delete()
        self.assertEqual(self.post().status_code, 400)
        self.assertFalse(Lead.objects.exists())

    def test_lead_without_token_does_not_crash(self):
        with self.settings(TELEGRAM_BOT_TOKEN=""):
            self.assertEqual(self.post().status_code, 302)


class BotLogicTests(BaseData):
    def test_link_shop(self):
        shop = link_shop(self.shop_a.link_code, 111)
        self.assertEqual(shop, self.shop_a)
        self.shop_a.refresh_from_db()
        self.assertEqual(self.shop_a.telegram_id, 111)
        self.assertIsNone(link_shop("noto'g'ri-kod", 222))

    def test_relink_moves_telegram_account(self):
        link_shop(self.shop_a.link_code, 111)
        link_shop(self.shop_b.link_code, 111)
        self.shop_a.refresh_from_db()
        self.assertIsNone(self.shop_a.telegram_id)

    def test_only_owner_can_change_status(self):
        link_shop(self.shop_a.link_code, 111)
        lead = Lead.objects.create(
            design=self.design, shop=self.shop_a, client_phone="+998901234567", region=self.tashkent
        )
        self.assertIsNone(update_lead_status(lead.pk, "accept", 999))  # begona
        self.assertIsNone(update_lead_status(lead.pk, "hack", 111))  # noto'g'ri amal
        updated = update_lead_status(lead.pk, "accept", 111)
        self.assertEqual(updated.status, Lead.Status.ACCEPTED)


class BannerTests(BaseData):
    def test_home_shows_active_banner_and_gate(self):
        Banner.objects.create(title="Aksiya qishda", text="10%")
        Banner.objects.create(title="Yashirin", is_active=False)
        Banner.objects.create(title="Tugagan", ends_at=timezone.now() - timedelta(days=1))
        Banner.objects.create(title="Hali boshlanmagan", starts_at=timezone.now() + timedelta(days=1))
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, "Aksiya qishda")
        for hidden in ("Yashirin", "Tugagan", "Hali boshlanmagan"):
            self.assertNotContains(resp, hidden)
        self.assertContains(resp, 'id="gate"')
        self.assertContains(resp, 'id="home-content"')
        self.assertContains(resp, 'id="gate-video"')
        self.assertContains(resp, 'id="gate-skip"')
        self.assertContains(resp, 'aria-modal="true"')
        self.assertContains(resp, "/static/catalog/gate-entrance.mp4")
        self.assertContains(resp, "/static/catalog/gate-entrance-poster.jpg")
        self.assertNotContains(resp, 'id="gate-door"')

    def test_gate_supports_keyboard_and_reduced_motion(self):
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, "prefers-reduced-motion: reduce")
        self.assertContains(resp, "event.key === 'Escape'")
        self.assertContains(resp, "video.play()")
        self.assertContains(resp, "video.currentTime >= .72")
        self.assertContains(resp, "video.currentTime >= 1.2")
        self.assertContains(resp, 'id="gate-tap"')
        self.assertContains(resp, "PLAYBACK_SPEED")
        self.assertNotContains(resp, "window.setTimeout(start")

    def test_gate_only_on_home(self):
        resp = self.client.get(reverse("design", args=[self.design.slug]))
        self.assertNotContains(resp, 'id="gate"')
