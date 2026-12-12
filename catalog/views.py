from django.db.models import Case, Count, F, IntegerField, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from django.http import JsonResponse

from . import builder
from .forms import LeadForm
from .models import Banner, Category, Design, Lead, Region, Shop, ShopDesign
from .notify import send_lead_to_shop

SORTS = {
    "new": ("Yangilari", ["-created_at"]),
    "price_asc": ("Arzonroq", [F("price_min").asc(nulls_last=True), "-created_at"]),
    "price_desc": ("Qimmatroq", [F("price_min").desc(nulls_last=True), "-created_at"]),
}


def published_designs():
    """Nashr etilgan mahsulotlar + nechta usta yasashini ko'rsatuvchi son."""
    return (
        Design.objects.filter(is_published=True)
        .select_related("category")
        .annotate(
            shop_count=Count(
                "shopdesign",
                filter=Q(shopdesign__is_active=True, shopdesign__shop__is_active=True),
                distinct=True,
            )
        )
    )


def _norm(q):
    for ch in ("\u02bb", "\u02bc", "\u2019", "\u2018", "`", "\u00b4"):
        q = q.replace(ch, "'")
    return q.strip()


def home(request):
    return render(
        request,
        "catalog/home.html",
        {
            "categories": Category.objects.annotate(
                total=Count("designs", filter=Q(designs__is_published=True))
            ),
            "banners": Banner.visible(),
            "designs": published_designs()[:12],
            "shop_total": Shop.objects.filter(is_active=True).count(),
        },
    )


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug)
    sort = request.GET.get("sort", "new")
    if sort not in SORTS:
        sort = "new"
    designs = published_designs().filter(category=category).order_by(*SORTS[sort][1])
    return render(
        request,
        "catalog/category.html",
        {
            "category": category,
            "designs": designs,
            "sort": sort,
            "sorts": [(k, v[0]) for k, v in SORTS.items()],
        },
    )


def gate_builder(request):
    import json

    return render(
        request,
        "catalog/builder.html",
        {"cfg_json": json.dumps(builder.config(), ensure_ascii=False)},
    )


def gate_builder_estimate(request):
    gates = list(published_designs().filter(category__slug__icontains="darvoza"))
    data = builder.estimate(request.GET, gates)
    return JsonResponse(data)


def search(request):
    q = _norm(request.GET.get("q", ""))
    designs, shops = [], []
    if q:
        designs = (
            published_designs()
            .filter(
                Q(title__icontains=q)
                | Q(short_description__icontains=q)
                | Q(description__icontains=q)
                | Q(materials__icontains=q)
                | Q(category__name__icontains=q)
            )
            .order_by("-created_at")[:48]
        )
        shops = (
            Shop.objects.filter(is_active=True)
            .filter(Q(name__icontains=q) | Q(region__name__icontains=q))
            .select_related("region")[:12]
        )
    return render(
        request, "catalog/search.html", {"q": q, "designs": designs, "shops": shops}
    )


def design_detail(request, slug):
    design = get_object_or_404(Design, slug=slug, is_published=True)
    region_slug = request.GET.get("region", "")
    now = timezone.now()
    shop_designs = (
        ShopDesign.objects.filter(design=design, is_active=True, shop__is_active=True)
        .select_related("shop", "shop__region")
        .annotate(
            done=Count("shop__leads", filter=Q(shop__leads__status=Lead.Status.DONE), distinct=True),
            premium=Case(
                When(shop__premium_until__gt=now, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            ),
        )
        .order_by("-premium", "-shop__level", "-done", "-shop__years_experience")
    )
    if region_slug:
        shop_designs = shop_designs.filter(shop__region__slug=region_slug)
    shop_designs = list(shop_designs)
    # har bir ustaning boshqa ishlari (ko'pi bilan 3 ta) profilga olib borish uchun
    others = {}
    for it in (
        ShopDesign.objects.filter(
            shop_id__in=[sd.shop_id for sd in shop_designs],
            is_active=True,
            design__is_published=True,
        )
        .exclude(design=design)
        .select_related("design", "design__category")
        .order_by("-design__created_at")
    ):
        others.setdefault(it.shop_id, []).append(it)
    for sd in shop_designs:
        rest = others.get(sd.shop_id, [])
        sd.other_works = rest[:3]
        sd.other_count = len(rest)
    return render(
        request,
        "catalog/design.html",
        {
            "design": design,
            "shop_designs": shop_designs,
            "regions": Region.objects.all(),
            "region_slug": region_slug,
            "form": LeadForm(),
            "custom": request.GET.get("custom", "").strip()[:400],
            "creator": design.created_by if design.created_by and design.created_by.is_active else None,
        },
    )


def shop_detail(request, slug):
    shop = get_object_or_404(Shop.objects.select_related("region"), slug=slug, is_active=True)
    items = (
        ShopDesign.objects.filter(shop=shop, is_active=True, design__is_published=True)
        .select_related("design", "design__category")
        .order_by("design__category__order", "design__title")
    )
    done = shop.leads.filter(status=Lead.Status.DONE).count()
    return render(request, "catalog/shop.html", {"shop": shop, "items": items, "done": done})


@require_POST
def lead_create(request, slug):
    design = get_object_or_404(Design, slug=slug, is_published=True)
    form = LeadForm(request.POST)
    if not form.is_valid():
        return render(
            request,
            "catalog/lead_error.html",
            {"design": design, "form": form},
            status=400,
        )
    data = form.cleaned_data
    shop_design = (
        ShopDesign.objects.filter(
            design=design, shop_id=data["shop"], is_active=True, shop__is_active=True
        )
        .select_related("shop")
        .first()
    )
    if shop_design is None:
        return render(
            request,
            "catalog/lead_error.html",
            {"design": design, "form": form, "message": "Bu usta bu dizaynni yasamaydi."},
            status=400,
        )
    lead = Lead.objects.create(
        design=design,
        shop=shop_design.shop,
        client_name=data["client_name"],
        client_phone=data["client_phone"],
        region=data["region"],
        note=data["note"],
    )
    send_lead_to_shop(lead)
    return redirect("lead_thanks", pk=lead.pk)


def lead_thanks(request, pk):
    lead = get_object_or_404(Lead.objects.select_related("shop", "design"), pk=pk)
    return render(request, "catalog/thanks.html", {"lead": lead})
