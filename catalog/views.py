from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import LeadForm
from .models import Banner, Category, Design, Lead, Region, Shop, ShopDesign
from .notify import send_lead_to_shop


def home(request):
    return render(
        request,
        "catalog/home.html",
        {
            "categories": Category.objects.all(),
            "banners": Banner.visible(),
            "designs": Design.objects.filter(is_published=True).select_related("category")[:12],
        },
    )


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug)
    designs = category.designs.filter(is_published=True)
    return render(
        request,
        "catalog/category.html",
        {"category": category, "categories": Category.objects.all(), "designs": designs},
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
    return render(
        request,
        "catalog/design.html",
        {
            "design": design,
            "shop_designs": shop_designs,
            "regions": Region.objects.all(),
            "region_slug": region_slug,
            "form": LeadForm(),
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
