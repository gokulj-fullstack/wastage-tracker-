from django.urls import include, path
from tracking.web import subscription_website

from accounts.legal import draft_policy
urlpatterns = [path("legal/<str:kind>/", draft_policy),path("", subscription_website),path("api/retail/", include("retail.urls")), path("api/auth/", include("accounts.urls")), path("api/", include("tracking.urls")), path("subscribe/", subscription_website)]
