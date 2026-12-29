from rest_framework.exceptions import NotAuthenticated
from rest_framework.permissions import BasePermission


def for_shop(queryset, user, tenant_field="shop_id"):
    if not user.is_authenticated or not getattr(user, "shop_id", None):
        raise NotAuthenticated()
    return queryset.filter(**{tenant_field: user.shop_id})


class ShopScopedQuerysetMixin:
    """Every private tenant queryset uses this common boundary."""
    tenant_field = "shop_id"
    def get_queryset(self):
        return for_shop(super().get_queryset(), self.request.user, self.tenant_field)


class OwnerOnly(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == "owner")
