"""Razorpay subscription operations for external website and signed webhooks only."""
import hashlib
import hmac
import json
from datetime import datetime, timezone as dt_timezone
from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework.exceptions import APIException, ValidationError, NotFound
from rest_framework.response import Response
from rest_framework.views import APIView
import razorpay
from accounts.models import Shop
from common.tenancy import for_shop, OwnerOnly
from .models import Subscription

class GatewayUnavailable(APIException):
    status_code = 503
    default_detail = "Subscription service is not configured or unavailable."

def payment_mode():
    key = settings.RAZORPAY_KEY_ID
    if key.startswith("rzp_test_"):
        return "test"
    if key.startswith("rzp_live_"):
        return "live"
    return "unconfigured"


def client():
    mode = payment_mode()
    if not settings.RAZORPAY_KEY_SECRET or mode == "unconfigured":
        raise GatewayUnavailable()
    if (settings.DEBUG and mode != "test") or (not settings.DEBUG and mode != "live"):
        raise GatewayUnavailable("Payment keys do not match the application environment.")
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

def plans():
    return {
        "monthly": (settings.RAZORPAY_MONTHLY_PLAN_ID or settings.RAZORPAY_PLAN_ID, "monthly", settings.RAZORPAY_TOTAL_COUNT),
        "yearly": (settings.RAZORPAY_YEARLY_PLAN_ID, "yearly", settings.RAZORPAY_YEARLY_TOTAL_COUNT),
    }

class MembershipPlansView(APIView):
    permission_classes = [OwnerOnly]
    def get(self, request):
        configured = [(code, cfg) for code, cfg in plans().items() if cfg[0]]
        if not configured: return Response({"plans":[], "configured":False, "mode":payment_mode()})
        gateway = client()
        rows = []
        try:
            for code, (ident, period, count) in configured:
                data = gateway.plan.fetch(ident)
                item = data.get("item", {})
                if data.get("id") != ident or data.get("period") != period or data.get("interval") != 1 or item.get("currency") != "INR" or not isinstance(item.get("amount"), int) or item["amount"] <= 0 or count < 1:
                    raise GatewayUnavailable("Membership plan configuration is invalid.")
                rows.append({"code":code,"amount_minor":item["amount"],"currency":"INR","period":period,"cycles":count})
        except (razorpay.errors.BadRequestError, razorpay.errors.GatewayError, razorpay.errors.ServerError, OSError) as exc:
            raise GatewayUnavailable() from exc
        return Response({"plans":rows,"configured":True,"mode":payment_mode()})

class RefreshSubscriptionView(APIView):
    permission_classes = [OwnerOnly]
    def post(self, request):
        with transaction.atomic():
            shop=Shop.objects.select_for_update().get(pk=request.user.shop_id)
            sub=Subscription.objects.filter(shop=shop).order_by("-id").first()
            if not sub: return Response({"status":shop.plan_status})
            try:
                apply_status(sub, client().subscription.fetch(sub.razorpay_subscription_id))
            except (razorpay.errors.BadRequestError, razorpay.errors.GatewayError, razorpay.errors.ServerError, OSError) as exc:
                raise GatewayUnavailable() from exc
            return Response({"status":sub.status})

def apply_status(sub, data):
    if data.get("id") != sub.razorpay_subscription_id:
        raise ValidationError("Provider subscription does not match.")
    state = data.get("status", "unknown")
    if state not in {"created", "authenticated", "active", "pending", "halted", "cancelled", "completed", "expired", "paused"}:
        raise ValidationError("Unknown subscription state.")
    sub.status = state
    end = data.get("current_end")
    sub.current_period_end = datetime.fromtimestamp(int(end), tz=dt_timezone.utc) if end else None
    sub.save(update_fields=["status", "current_period_end"])
    # An old subscription's cancellation must not override a newer subscription.
    latest = Subscription.objects.filter(shop_id=sub.shop_id).order_by("-id").first()
    if latest and latest.pk == sub.pk:
        Shop.objects.filter(pk=sub.shop_id,closed_at__isnull=True).update(plan_status=state)

RESUMABLE_STATES = {"created", "authenticated", "active", "pending", "paused", "halted"}


def checked_plan(gateway, plan_id, period, cycles):
    if not plan_id:
        raise ValidationError("This membership plan is not configured.")
    info = gateway.plan.fetch(plan_id)
    item = info.get("item", {})
    if (info.get("id") != plan_id or info.get("period") != period
            or info.get("interval") != 1 or item.get("currency") != "INR"
            or type(item.get("amount")) is not int or item["amount"] <= 0 or cycles < 1):
        raise GatewayUnavailable("Membership plan configuration is invalid.")
    return info


class CreateSubscriptionView(APIView):
    permission_classes = [OwnerOnly]

    def post(self, request):
        code = request.data.get("plan", "monthly")
        if not isinstance(code, str) or code not in plans():
            raise ValidationError("Choose monthly or yearly membership.")
        plan_id, period, cycles = plans()[code]
        with transaction.atomic():
            shop = Shop.objects.select_for_update().get(pk=request.user.shop_id)
            if shop.closed_at:
                raise ValidationError("Shop is closed.")
            sub = for_shop(Subscription.objects.all(), request.user).order_by("-id").first()
            # Existing subscriptions may be refreshed even if their plan has been
            # removed from the current catalogue, but no new checkout can use it.
            if (not sub or sub.status not in RESUMABLE_STATES) and not plan_id:
                raise ValidationError("This membership plan is not configured.")
            gateway = client()
            try:
                if sub and sub.status in RESUMABLE_STATES:
                    data = gateway.subscription.fetch(sub.razorpay_subscription_id)
                    apply_status(sub, data)
                    if sub.status in RESUMABLE_STATES:
                        if (sub.plan_code or "monthly") != code:
                            return Response({"status": sub.status, "checkout_url": None,
                                             "plan_code": sub.plan_code or "monthly",
                                             "detail": "An existing membership must be resumed or ended before choosing another plan."})
                        return self.checkout_response(sub, data)
                if not plan_id:
                    # Keep the canonical terminal status observed above.
                    return Response({"detail": "This membership plan is not configured."}, status=400)
                checked_plan(gateway, plan_id, period, cycles)
                data = gateway.subscription.create({
                    "plan_id": plan_id, "total_count": cycles, "customer_notify": 1,
                    "notes": {"shop_id": str(shop.pk)},
                })
                ident = data.get("id")
                if not isinstance(ident, str) or not ident.startswith("sub_") or len(ident) > 100:
                    raise GatewayUnavailable("The provider did not confirm a subscription ID.")
                sub = Subscription.objects.create(shop=shop, razorpay_subscription_id=ident, plan_code=code)
                apply_status(sub, data)
                return self.checkout_response(sub, data)
            except (razorpay.errors.BadRequestError, razorpay.errors.GatewayError,
                    razorpay.errors.ServerError, OSError) as exc:
                raise GatewayUnavailable() from exc

    @staticmethod
    def checkout_response(sub, data):
        from urllib.parse import urlsplit
        url = data.get("short_url")
        link = None
        if sub.status in {"created", "authenticated", "pending"} and isinstance(url, str):
            try:
                parts = urlsplit(url)
                host = parts.hostname or ""
                if (parts.scheme == "https" and not parts.username and not parts.password
                        and (host == "rzp.io" or host == "razorpay.com" or host.endswith(".razorpay.com"))):
                    link = url
            except ValueError:
                pass
        result = {"status": sub.status, "plan_code": sub.plan_code or "monthly",
                  "checkout_url": link}
        if sub.status in {"created", "authenticated", "pending"} and link is None:
            result["detail"] = "No verified checkout link is available. Refresh membership or contact support."
        return Response(result)


class VerifySubscriptionView(APIView):
    permission_classes = [OwnerOnly]
    def post(self, request):
        sub_id, payment_id, signature = (request.data.get(k) for k in ("razorpay_subscription_id", "razorpay_payment_id", "razorpay_signature"))
        if not all(isinstance(v, str) and 0 < len(v) <= 256 for v in (sub_id, payment_id, signature)):
            raise ValidationError("Missing verification fields.")
        sub = for_shop(Subscription.objects.all(), request.user).filter(razorpay_subscription_id=sub_id).first()
        if not sub: raise NotFound()
        gateway = client()
        expected = hmac.new(settings.RAZORPAY_KEY_SECRET.encode(), f"{payment_id}|{sub_id}".encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature): raise ValidationError("Invalid signature.")
        try:
            with transaction.atomic():
                Shop.objects.select_for_update().get(pk=request.user.shop_id)
                sub = for_shop(Subscription.objects.select_for_update(), request.user).get(pk=sub.pk)
                apply_status(sub, gateway.subscription.fetch(sub_id))
        except (razorpay.errors.BadRequestError, razorpay.errors.GatewayError, razorpay.errors.ServerError, OSError) as exc: raise GatewayUnavailable() from exc
        return Response({"status": sub.status})

@csrf_exempt
def webhook(request):
    if request.method != "POST": return HttpResponse(status=405)
    secret = settings.RAZORPAY_WEBHOOK_SECRET
    if not secret: return HttpResponse(status=503)
    signature = request.headers.get("X-Razorpay-Signature", "")
    expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected): return HttpResponse(status=400)
    try:
        payload = json.loads(request.body)
        sub_id = payload["payload"]["subscription"]["entity"]["id"]
    except (KeyError, TypeError, ValueError):
        return HttpResponse(status=200)  # unrelated verified event
    # Signed provider identity is the webhook's authentication boundary. Derive
    # the shop from our existing provider mapping, not from request notes.
    try:
        with transaction.atomic():
            sub = Subscription.objects.filter(razorpay_subscription_id=sub_id).first()
            if not sub: return HttpResponse(status=200)
            Shop.objects.select_for_update().get(pk=sub.shop_id)
            sub = Subscription.objects.select_for_update().get(pk=sub.pk)
            # Re-fetch canonical status; a delayed/replayed webhook cannot regress state.
            apply_status(sub, client().subscription.fetch(sub_id))
    except Exception:
        return HttpResponse(status=503)
    return HttpResponse(status=200)

class ManageSubscriptionView(APIView):
    permission_classes=[OwnerOnly]
    def post(self,request):
        from rest_framework import serializers
        class Input(serializers.Serializer):
            action=serializers.ChoiceField(choices=["cancel","pause","resume"])
            password=serializers.CharField(write_only=True,max_length=256,trim_whitespace=False)
            confirm=serializers.BooleanField()
        form=Input(data=request.data);form.is_valid(raise_exception=True);d=form.validated_data
        if not d["confirm"] or not request.user.check_password(d["password"]):raise ValidationError("Confirm the action using your current password.")
        with transaction.atomic():
            shop=Shop.objects.select_for_update().get(pk=request.user.shop_id)
            if shop.closed_at:raise ValidationError("Shop is closed.")
            sub=Subscription.objects.filter(shop=shop).order_by("-id").first()
            if not sub:raise NotFound("No membership to manage.")
            gateway=client()
            try:
                data=gateway.subscription.fetch(sub.razorpay_subscription_id);apply_status(sub,data)
                action=d["action"];ident=sub.razorpay_subscription_id
                if action=="cancel":
                    if sub.status not in {"cancelled","completed","expired"}:gateway.subscription.cancel(ident,{"cancel_at_cycle_end":0})
                elif action=="pause":
                    if sub.status not in {"active","paused"}:raise ValidationError("Only an active membership can be paused.")
                    if sub.status=="active":gateway.subscription.pause(ident,{"pause_at":"now"})
                elif action=="resume":
                    if sub.status not in {"paused","active"}:raise ValidationError("Only a paused membership can be resumed.")
                    if sub.status=="paused":gateway.subscription.resume(ident,{"resume_at":"now"})
                apply_status(sub,gateway.subscription.fetch(ident))
            except (razorpay.errors.BadRequestError,razorpay.errors.GatewayError,razorpay.errors.ServerError,OSError) as exc:raise GatewayUnavailable() from exc
            return Response({"status":sub.status})

class MembershipInvoicesView(APIView):
    permission_classes=[OwnerOnly]
    def get(self,request):
        from urllib.parse import urlsplit
        from rest_framework import serializers
        class Input(serializers.Serializer):
            subscription=serializers.IntegerField(min_value=1,required=False)
            offset=serializers.IntegerField(min_value=0,max_value=100000,default=0)
        form=Input(data=request.query_params);form.is_valid(raise_exception=True);d=form.validated_data
        subs=Subscription.objects.filter(shop_id=request.user.shop_id).order_by("-id")
        sub=subs.filter(pk=d["subscription"]).first() if "subscription" in d else subs.first()
        if "subscription" in d and not sub:raise NotFound()
        choices=list(subs.values("id","plan_code","status")[:100])
        if not sub:return Response({"subscriptions":choices,"subscription":None,"invoices":[],"next_offset":None})
        try:
            result=client().invoice.all({"subscription_id":sub.razorpay_subscription_id,"count":20,"skip":d["offset"]})
        except (razorpay.errors.BadRequestError,razorpay.errors.GatewayError,razorpay.errors.ServerError,OSError) as exc:raise GatewayUnavailable() from exc
        rows=[]
        for r in result.get("items",[]):
            if r.get("subscription_id")!=sub.razorpay_subscription_id:continue
            raw=r.get("short_url") or "";u=urlsplit(raw)
            link=raw if u.scheme=="https" and (u.hostname=="rzp.io" or u.hostname=="razorpay.com" or (u.hostname or "").endswith(".razorpay.com")) else None
            rows.append({"id":r.get("id"),"status":r.get("status"),"amount_minor":r.get("amount"),"amount_paid_minor":r.get("amount_paid"),"currency":r.get("currency"),"created_at":r.get("created_at"),"url":link})
        return Response({"subscriptions":choices,"subscription":sub.pk,"invoices":rows,"next_offset":d["offset"]+20 if len(result.get("items",[]))>=20 else None})
