from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("konstruktor/", views.gate_builder, name="builder"),
    path("konstruktor/narx/", views.gate_builder_estimate, name="builder_estimate"),
    path("qidiruv/", views.search, name="search"),
    path("kategoriya/<slug:slug>/", views.category_detail, name="category"),
    path("dizayn/<slug:slug>/", views.design_detail, name="design"),
    path("dizayn/<slug:slug>/zakaz/", views.lead_create, name="lead_create"),
    path("usta/<slug:slug>/", views.shop_detail, name="shop"),
    path("rahmat/<int:pk>/", views.lead_thanks, name="lead_thanks"),
]
