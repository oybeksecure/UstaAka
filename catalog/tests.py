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
        self.assertContains(resp, 'id="gate-leaf"')
        self.assertContains(resp, 'id="gate-skip"')
        self.assertContains(resp, 'aria-modal="true"')
        self.assertContains(resp, "/static/catalog/gate-frame.webp")
        self.assertContains(resp, "/static/catalog/gate-leaf.webp")

    def test_gate_supports_keyboard_and_reduced_motion(self):
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, "prefers-reduced-motion: reduce")
        self.assertContains(resp, "event.key === 'Escape'")
        self.assertContains(resp, 'id="gate-rig"')
        self.assertContains(resp, "walkThrough")
        self.assertContains(resp, 'id="gate-tap"')
        self.assertContains(resp, "OPEN_MS")
        self.assertNotContains(resp, "window.setTimeout(start")

    def test_gate_only_on_home(self):
        resp = self.client.get(reverse("design", args=[self.design.slug]))
        self.assertNotContains(resp, 'id="gate"')


import io
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from . import bot_logic
from .notify import notify_admin_new_design


def _png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), "gray").save(buf, "PNG")
    return buf.getvalue()


class ShopProfileTests(BaseData):
    def test_slug_is_generated_and_unique(self):
        s1 = Shop.objects.create(name="Usta Akmal", phone="+998904444444", region=self.tashkent)
        s2 = Shop.objects.create(name="Usta Akmal", phone="+998905555555", region=self.tashkent)
        self.assertEqual(s1.slug, "usta-akmal")
        self.assertEqual(s2.slug, "usta-akmal-2")

    def test_shop_page_lists_catalog(self):
        resp = self.client.get(reverse("shop", args=[self.shop_a.slug]))
        self.assertContains(resp, "Usta A")
        self.assertContains(resp, "Kovka darvoza")
        self.assertNotContains(resp, "Qoralama")

    def test_shop_page_404_for_inactive(self):
        self.shop_a.is_active = False
        self.shop_a.save()
        self.assertEqual(self.client.get(reverse("shop", args=[self.shop_a.slug])).status_code, 404)

    def test_design_page_links_shop_and_creator(self):
        self.design.created_by = self.shop_b
        self.design.save()
        resp = self.client.get(reverse("design", args=[self.design.slug]))
        self.assertContains(resp, reverse("shop", args=[self.shop_b.slug]))
        self.assertContains(resp, "Mahsulotni qo'shgan usta")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(), TELEGRAM_BOT_TOKEN="", TELEGRAM_ADMIN_CHAT_ID="")
class ArtisanCatalogTests(BaseData):
    def test_toggle_and_overview(self):
        new_design = Design.objects.create(
            category=self.design.category, title="Boshqa", slug="boshqa", short_description="x", is_published=True
        )
        self.assertTrue(bot_logic.toggle_design(self.shop_a, new_design.pk))
        self.assertFalse(bot_logic.toggle_design(self.shop_a, new_design.pk))
        self.assertTrue(bot_logic.toggle_design(self.shop_a, new_design.pk))
        self.assertIsNone(bot_logic.toggle_design(self.shop_a, self.draft.pk))
        (cat, mine, total), = bot_logic.category_overview(self.shop_a)
        self.assertEqual((mine, total), (2, 2))

    def test_parse_price_range(self):
        p = bot_logic.parse_price_range
        self.assertEqual(p("900000-1400000"), (900000, 1400000))
        self.assertEqual(p("900 000 – 1 400 000"), (900000, 1400000))
        self.assertEqual(p("1400000-900000"), (900000, 1400000))
        self.assertEqual(p("1200000"), (1200000, None))
        for bad in ("", "abc", "5", "1-2-3", "99999999999999"):
            self.assertIsNone(p(bad), bad)

    def test_set_shop_price(self):
        self.assertTrue(bot_logic.set_shop_price(self.shop_a, self.design.pk, "800000-1100000"))
        sd = ShopDesign.objects.get(shop=self.shop_a, design=self.design)
        self.assertEqual((sd.price_from, sd.price_to), (800000, 1100000))
        self.assertFalse(bot_logic.set_shop_price(self.shop_a, self.design.pk, "narx"))

    def test_create_artisan_design_is_live_but_flagged(self):
        status, design = bot_logic.create_artisan_design(
            self.shop_a, "Yangi turdagi darvoza", self.design.category_id,
            "Qalin profil, ikki qavat bo'yoq", "1000000-1500000", _png_bytes(),
        )
        self.assertEqual(status, "created")
        self.assertTrue(design.is_published and design.needs_review)
        self.assertEqual(design.created_by, self.shop_a)
        self.assertTrue(design.photo.name.startswith("designs/"))
        self.assertTrue(ShopDesign.objects.filter(shop=self.shop_a, design=design).exists())
        self.assertContains(self.client.get(reverse("home")), "Yangi turdagi darvoza")

    def test_create_artisan_design_rejects_duplicates_and_bad_input(self):
        status, existing = bot_logic.create_artisan_design(
            self.shop_a, "kovka DARVOZA", self.design.category_id, "tavsif tavsif", "1000000", _png_bytes()
        )
        self.assertEqual((status, existing), ("exists", self.design))
        status, _ = bot_logic.create_artisan_design(
            self.shop_a, "Boshqa", self.design.category_id, "tavsif tavsif", "narx yo'q", _png_bytes()
        )
        self.assertEqual(status, "invalid")

    def test_notify_admin_without_token_is_noop(self):
        status, design = bot_logic.create_artisan_design(
            self.shop_a, "Yana bitta", self.design.category_id, "tavsif tavsif", "1000000", _png_bytes()
        )
        self.assertFalse(notify_admin_new_design(design))

    def test_admin_actions(self):
        from django.contrib.auth import get_user_model

        user = get_user_model().objects.create_superuser("adm", "a@a.uz", "pw")
        self.client.force_login(user)
        self.design.needs_review = True
        self.design.save()
        url = reverse("admin:catalog_design_changelist")
        self.client.post(url, {"action": "mark_reviewed", "_selected_action": [self.design.pk]})
        self.design.refresh_from_db()
        self.assertFalse(self.design.needs_review)
        self.client.post(url, {"action": "unpublish", "_selected_action": [self.design.pk]})
        self.design.refresh_from_db()
        self.assertFalse(self.design.is_published)


class AdminPanelTests(BaseData):
    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model

        self.admin_user = get_user_model().objects.create_superuser("boss", "b@b.uz", "pw")
        self.client.force_login(self.admin_user)

    def test_all_admin_pages_render_in_uzbek(self):
        urls = [
            reverse("admin:index"),
            reverse("admin:catalog_design_changelist"), reverse("admin:catalog_design_add"),
            reverse("admin:catalog_design_change", args=[self.design.pk]),
            reverse("admin:catalog_shop_changelist"), reverse("admin:catalog_shop_add"),
            reverse("admin:catalog_shop_change", args=[self.shop_a.pk]),
            reverse("admin:catalog_lead_changelist"),
            reverse("admin:catalog_banner_changelist"), reverse("admin:catalog_banner_add"),
            reverse("admin:catalog_category_changelist"), reverse("admin:catalog_region_changelist"),
        ]
        for url in urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            html = resp.content.decode()
            for english in ("Home", "Welcome", "Log out", "Save and", "Toggle theme"):
                self.assertNotIn(english, html, f"{english} in {url}")

    def test_dashboard_shows_stats(self):
        resp = self.client.get(reverse("admin:index"))
        self.assertContains(resp, "Yangi zakazlar")
        self.assertContains(resp, "UstaAka boshqaruvi")

    def test_slug_is_not_required_in_admin(self):
        resp = self.client.post(reverse("admin:catalog_region_add"), {"name": "Qashqadaryo"})
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Region.objects.filter(name="Qashqadaryo", slug="qashqadaryo").exists())

    def test_give_premium_and_verify_actions(self):
        url = reverse("admin:catalog_shop_changelist")
        self.client.post(url, {"action": "give_premium", "_selected_action": [self.shop_a.pk]})
        self.client.post(url, {"action": "verify", "_selected_action": [self.shop_a.pk]})
        self.shop_a.refresh_from_db()
        self.assertTrue(self.shop_a.is_premium and self.shop_a.verified)

    def test_leads_cannot_be_added_manually(self):
        self.assertEqual(self.client.get(reverse("admin:catalog_lead_add")).status_code, 403)


class GateBuilderTests(TestCase):
    def setUp(self):
        from catalog import builder  # noqa: F401

        self.cat = Category.objects.create(name="Darvoza", slug="darvoza")
        self.region = Region.objects.create(name="Toshkent", slug="toshkent")
        self.flower = Design.objects.create(
            category=self.cat, title="Gul darvoza", slug="gul-darvoza", short_description="x",
            is_published=True, price_min=1000000, price_max=1200000, build_pattern="gul", build_material="list2",
        )
        self.bars = Design.objects.create(
            category=self.cat, title="Chiziqli darvoza", slug="chiziqli", short_description="x",
            is_published=True, price_min=500000, price_max=600000, build_pattern="chiziq", build_material="truba",
        )

    def est(self, **q):
        return self.client.get(reverse("builder_estimate"), q).json()

    def test_page(self):
        resp = self.client.get(reverse("builder"))
        self.assertContains(resp, 'id="gb"')
        self.assertContains(resp, "gateart.js")

    def test_picks_most_similar_design(self):
        d = self.est(pattern="gul", material="list2", w="3", h="2")
        self.assertTrue(d["ok"])
        self.assertEqual(d["match"]["title"], "Gul darvoza")
        self.assertEqual(d["similarity"], 100)
        self.assertTrue(d["order_url"].startswith("/dizayn/gul-darvoza/?custom="))
        # 6 kv.m * 1 000 000 .. 1 200 000 (ramka orta, boshqa qo'shimcha yo'q)
        self.assertEqual((d["low"], d["high"]), (6000000, 7200000))

    def test_pipe_only_forces_bars_and_matches_bars_design(self):
        d = self.est(pattern="gul", material="truba", w="3", h="2")
        self.assertEqual(d["cfg"]["pattern"], "chiziq")
        self.assertEqual(d["match"]["title"], "Chiziqli darvoza")

    def test_bigger_and_extras_cost_more(self):
        base = self.est(pattern="gul", material="list2", w="3", h="2")
        big = self.est(pattern="gul", material="list2", w="4", h="2")
        extra = self.est(pattern="gul", material="list2", w="3", h="2", wicket="1", top="arka")
        self.assertGreater(big["low"], base["low"])
        self.assertGreater(extra["low"], base["low"])

    def test_bad_input_is_clamped(self):
        d = self.est(shape="x", w="999", h="abc", pattern="zzz")
        self.assertEqual(d["cfg"]["w"], 6.0)
        self.assertEqual(d["cfg"]["h"], 2.0)
        self.assertEqual(d["cfg"]["shape"], "ikki")

    def test_no_priced_gates_gives_message(self):
        Design.objects.all().delete()
        d = self.est()
        self.assertFalse(d["ok"])
        self.assertIn("message", d)

    def test_custom_spec_prefills_order_note(self):
        shop = Shop.objects.create(name="U", phone="+998900000000", region=self.region)
        ShopDesign.objects.create(shop=shop, design=self.flower, price_from=1000000)
        resp = self.client.get(reverse("design", args=["gul-darvoza"]), {"custom": "Ikki qanotli, 3x2 m"})
        self.assertContains(resp, "Maxsus loyiha: Ikki qanotli, 3x2 m")
