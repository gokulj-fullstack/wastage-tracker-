from django.http import HttpResponse
from django.views.decorators.http import require_GET
from pathlib import Path

@require_GET
def subscription_website(request):
    response = HttpResponse(Path(__file__).with_name("subscription.html").read_text(), content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
    return response
