from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import (ItemViewSet, WastageViewSet, TypesView, PhotoView, ShopView, DashboardView, ReportsView, SubscriptionView, IndustriesView, ShopImportCatalogueView, BulkItemsView)
from .staff import StaffViewSet
from .billing import CreateSubscriptionView, VerifySubscriptionView, MembershipPlansView, RefreshSubscriptionView, ManageSubscriptionView, MembershipInvoicesView, webhook
from .web import subscription_website
from .cloud_views import CloudStorageView
from .exports import WastageExportView

router = SimpleRouter()
router.register("items", ItemViewSet, basename="item")
router.register("wastage", WastageViewSet, basename="wastage")
router.register("staff", StaffViewSet, basename="staff")
urlpatterns = [
    path("industries/", IndustriesView.as_view()),
    path("items/bulk/", BulkItemsView.as_view()),
    path("shop/import-catalogue/", ShopImportCatalogueView.as_view()),
    path("exports/wastage/", WastageExportView.as_view()),
    path("", include(router.urls)),
    path("types/", TypesView.as_view()), path("shop/", ShopView.as_view()),
    path("cloud-storage/", CloudStorageView.as_view()),
    path("photos/<str:kind>/<str:pk>/", PhotoView.as_view()),
    path("dashboard/", DashboardView.as_view()), path("reports/", ReportsView.as_view()),
    path("billing/", SubscriptionView.as_view()), path("billing/create/", CreateSubscriptionView.as_view()),
    path("billing/plans/", MembershipPlansView.as_view()), path("billing/refresh/", RefreshSubscriptionView.as_view()),
    path("billing/manage/",ManageSubscriptionView.as_view()), path("billing/invoices/",MembershipInvoicesView.as_view()),
    path("billing/verify/", VerifySubscriptionView.as_view()), path("billing/webhook/", webhook),
]
