from django.conf import settings
from django.http import HttpResponse, Http404
from django.utils.html import escape
from pathlib import Path
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

def legal_config():
    configured=bool(settings.LEGAL_VERSION and settings.LEGAL_TERMS_URL.startswith("https://") and settings.LEGAL_PRIVACY_URL.startswith("https://"))
    if configured:
        return {"configured":True,"version":settings.LEGAL_VERSION,"terms_url":settings.LEGAL_TERMS_URL,"privacy_url":settings.LEGAL_PRIVACY_URL,"draft":False}
    if settings.DEBUG:
        return {"configured":True,"version":"development-draft-v1","terms_url":"/legal/terms/","privacy_url":"/legal/privacy/","draft":True}
    return {"configured":False,"version":"","terms_url":"","privacy_url":"","draft":False}

class LegalView(APIView):
    permission_classes=[AllowAny]
    authentication_classes=[]
    def get(self,request):return Response(legal_config())

def draft_policy(request,kind):
    if not settings.DEBUG or kind not in {"terms","privacy"}: raise Http404()
    filename="TERMS_OF_SERVICE_DRAFT.md" if kind=="terms" else "PRIVACY_POLICY_DRAFT.md"
    raw=(Path(__file__).resolve().parents[2]/"docs"/filename).read_text()
    response=HttpResponse('<meta name="viewport" content="width=device-width, initial-scale=1"><title>Development policy draft</title><main style="max-width:760px;margin:32px auto;padding:20px;font:16px system-ui;color:#183326"><h1>Development draft — not approved for production</h1><pre style="white-space:pre-wrap;font:inherit">'+escape(raw)+'</pre></main>')
    response["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"
    return response
