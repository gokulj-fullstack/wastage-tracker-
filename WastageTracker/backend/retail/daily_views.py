from datetime import time
from decimal import Decimal
import hashlib,io,csv,zipfile
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.exceptions import ValidationError,PermissionDenied,NotFound
from rest_framework.response import Response
from common.tenancy import OwnerOnly
from tracking.models import Item
from .models import BusinessDay, Balance, StockBatch, Device, DeviceProduct, SalesReport, PriceHistory, ScheduledPrice
from .day_service import lock_shop,ensure_day,current_day,reconciliation,close_day,reopen_day
from .price_schedule import apply_price_update, apply_due_scheduled_prices
from .sales_sync import stage,preview,apply_sales
from .adapters import digest
from .views import checked_write,validated,queue,snapshot

class Owner(APIView):
    permission_classes=[OwnerOnly]
    def initial(self,request,*args,**kwargs):
        super().initial(request,*args,**kwargs)
        if request.method not in ("GET","HEAD","OPTIONS"): checked_write(request.user)

def day_response(day):
    if not day:return {"day":None}
    return {"day":day.pk,"date":day.date,"status":day.status,**reconciliation(day)}

class Day(Owner):
    def get(self,request):
        return Response(day_response(current_day(request.user.shop_id)))
    def post(self,request):
        class Input(serializers.Serializer):
            opening_cash=serializers.DecimalField(max_digits=14,decimal_places=2,min_value=Decimal("0"),required=False)
        d=validated(Input,request)
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            return Response(day_response(ensure_day(request.user.shop_id,opening_cash=d.get("opening_cash"))))
    def patch(self,request):
        class Input(serializers.Serializer):
            opening_cash=serializers.DecimalField(max_digits=14,decimal_places=2,min_value=Decimal("0"))
        d=validated(Input,request)
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            day=BusinessDay.objects.select_for_update().filter(shop_id=request.user.shop_id,status="open").first()
            if not day: raise ValidationError("No open business day.")
            day.opening_cash=d["opening_cash"]
            day.save(update_fields=["opening_cash"])
            return Response(day_response(day))

class Count(serializers.Serializer):
    item_id=serializers.IntegerField(min_value=1)
    physical=serializers.DecimalField(max_digits=14,decimal_places=3,min_value=Decimal("0"))
    reason=serializers.CharField(max_length=300,required=False,allow_blank=True)

class Close(Owner):
    def post(self,request,pk):
        class Input(serializers.Serializer):
            expected=serializers.CharField(max_length=64)
            counts=Count(many=True,max_length=5000)
            skip_reason=serializers.CharField(max_length=300,required=False,allow_blank=True,default="")
            actual_cash=serializers.DecimalField(max_digits=14,decimal_places=2,min_value=Decimal("0"),required=False,allow_null=True)
            cash_note=serializers.CharField(max_length=300,required=False,allow_blank=True,default="")
        data=validated(Input,request)
        return Response(day_response(close_day(request.user,pk,**data)))

class Reopen(Owner):
    def post(self,request,pk):
        class Input(serializers.Serializer):
            reason=serializers.CharField(max_length=300)
        return Response(day_response(reopen_day(request.user,pk,validated(Input,request)["reason"])))

class Days(Owner):
    def get(self,request):
        qs=BusinessDay.objects.filter(shop_id=request.user.shop_id).order_by("-date")
        return Response(list(qs.values("id","date","status","closed_at")[:366]))

class DayDetail(Owner):
    def get(self,request,pk):
        day=BusinessDay.objects.filter(shop_id=request.user.shop_id,pk=pk).first()
        if not day: raise NotFound()
        return Response({**day_response(day),"audit":list(day.audit_events.values("action","reason","created_at"))})

class Batches(Owner):
    def get(self,request):
        qs=StockBatch.objects.filter(shop_id=request.user.shop_id,remaining__gt=0).select_related("item")
        item=request.query_params.get("item")
        if item:
            try: qs=qs.filter(item_id=int(item))
            except ValueError: raise ValidationError("Invalid item.")
        return Response(list(qs.order_by("item__name_en","acquired","pk").values("id","item_id","item__name_en","acquired","expiry","source","initial","remaining","cost")[:5000]))
    def patch(self,request):
        class Input(serializers.Serializer):
            id=serializers.IntegerField(min_value=1)
            expiry=serializers.DateField(allow_null=True)
        d=validated(Input,request)
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            b=StockBatch.objects.filter(shop_id=request.user.shop_id,pk=d["id"]).first()
            if not b: raise NotFound()
            if d["expiry"] and d["expiry"]<b.acquired: raise ValidationError("Expiry cannot precede receipt date.")
            b.expiry=d["expiry"];b.save(update_fields=["expiry"])
        return Response({"id":b.pk,"expiry":b.expiry})

class PriceInput(serializers.Serializer):
    item_id=serializers.IntegerField(min_value=1)
    expected=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal("0"))
    price=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal("0"))
    regular_price=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal("0"),required=False)
    cost_price=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal("0"),required=False)

class BulkPrices(Owner):
    def post(self,request):
        class Input(serializers.Serializer):
            rows=PriceInput(many=True,allow_empty=False,max_length=5000)
            queue_sync=serializers.BooleanField(default=True)
            effective_date=serializers.DateField(required=False)
            effective_time=serializers.TimeField(required=False,default=time(0,0))
        d=validated(Input,request);ids=[r["item_id"] for r in d["rows"]]
        if len(set(ids))!=len(ids):raise ValidationError("Duplicate product.")
        now=timezone.localtime()
        today=now.date()
        eff_date=d.get("effective_date") or today
        eff_time=d.get("effective_time") or time(0,0)
        is_future=eff_date>today or (eff_date==today and eff_time>now.time())
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            items={i.pk:i for i in Item.objects.select_for_update().filter(shop_id=request.user.shop_id,is_active=True,pk__in=ids).order_by("pk")}
            if len(items)!=len(ids):raise ValidationError("Product not found.")
            if is_future:
                scheduled=0
                for r in d["rows"]:
                    i=items[r["item_id"]]
                    ScheduledPrice.objects.filter(
                        shop_id=request.user.shop_id,item=i,effective_date=eff_date,effective_time=eff_time,status="pending"
                    ).update(status="cancelled")
                    ScheduledPrice.objects.create(
                        shop_id=request.user.shop_id,
                        item=i,
                        effective_date=eff_date,
                        effective_time=eff_time,
                        cost_price=r["cost_price"] if "cost_price" in r else None,
                        regular_price=r.get("regular_price",i.regular_price),
                        selling_price=r["price"],
                        status="pending",
                        actor=request.user,
                    )
                    scheduled+=1
                return Response({"changed":0,"scheduled":scheduled,"effective_date":eff_date.isoformat(),"effective_time":eff_time.strftime("%H:%M"),"queued_jobs":[],"device_confirmed":False})

            ensure_day(request.user.shop_id)
            changed=0
            for r in d["rows"]:
                i=items[r["item_id"]]
                if i.selling_price!=r["expected"]:raise ValidationError(f"Price changed for {i.name_en}; refresh first.")
                next_reg=r.get("regular_price",i.regular_price)
                next_cost=r["cost_price"] if "cost_price" in r else None
                if apply_price_update(request.user.shop_id,i,r["price"],regular_price=next_reg,cost_price=next_cost,actor=request.user):
                    changed+=1
            # Only file relay transports are supported; sending a job is not physical confirmation.
            jobs=[]
            if changed and d["queue_sync"]:
                for device in Device.objects.filter(shop_id=request.user.shop_id,transport__in=["file","computer_usb"]):
                    j=queue(device);jobs.append(str(j.pk))
            return Response({"changed":changed,"scheduled":0,"queued_jobs":jobs,"device_confirmed":False})


class BulkThresholds(Owner):
    def post(self,request):
        class RowInput(serializers.Serializer):
            item_id=serializers.IntegerField(min_value=1)
            min_stock_threshold=serializers.DecimalField(max_digits=12,decimal_places=3,min_value=Decimal("0"))
        class Input(serializers.Serializer):
            rows=RowInput(many=True,allow_empty=False,max_length=500)
        d=validated(Input,request)
        ids=[r["item_id"] for r in d["rows"]]
        if len(set(ids))!=len(ids): raise ValidationError("Duplicate product.")
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            items={i.pk:i for i in Item.objects.select_for_update().filter(shop_id=request.user.shop_id,is_active=True,pk__in=ids).order_by("pk")}
            if len(items)!=len(ids): raise ValidationError("Product not found.")
            updated=0
            for r in d["rows"]:
                it=items[r["item_id"]]
                if it.min_stock_threshold!=r["min_stock_threshold"]:
                    it.min_stock_threshold=r["min_stock_threshold"]
                    it.save(update_fields=["min_stock_threshold"])
                    updated+=1
        return Response({"updated":updated})


class ScheduledPrices(Owner):
    def get(self,request):
        apply_due_scheduled_prices(request.user.shop_id)
        rows=(
            ScheduledPrice.objects.filter(shop_id=request.user.shop_id,status="pending")
            .select_related("item")
            .order_by("effective_date","effective_time","item__name_en")
        )
        return Response([
            {
                "id":r.pk,
                "item_id":r.item_id,
                "item_name":r.item.name_en,
                "unit":r.item.unit,
                "effective_date":r.effective_date.isoformat(),
                "effective_time":r.effective_time.strftime("%H:%M"),
                "cost_price":str(r.cost_price) if r.cost_price is not None else None,
                "regular_price":str(r.regular_price) if r.regular_price is not None else None,
                "selling_price":str(r.selling_price),
            }
            for r in rows[:500]
        ])
    def delete(self,request,pk=None):
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            row=ScheduledPrice.objects.filter(shop_id=request.user.shop_id,pk=pk,status="pending").first()
            if not row: raise NotFound("Scheduled price change not found.")
            row.status="cancelled"
            row.save(update_fields=["status"])
        return Response(status=204)

class Mapping(Owner):
    def get(self,request,device_id):
        if not Device.objects.filter(shop_id=request.user.shop_id,pk=device_id).exists(): raise NotFound()
        return Response(list(DeviceProduct.objects.filter(shop_id=request.user.shop_id,device_id=device_id).values("plu","item_id","item__name_en")))
    def post(self,request,device_id):
        class Input(serializers.Serializer):
            plu=serializers.CharField(max_length=64)
            item_id=serializers.IntegerField(min_value=1)
        d=validated(Input,request)
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            device=Device.objects.filter(shop_id=request.user.shop_id,pk=device_id).first()
            item=Item.objects.filter(shop_id=request.user.shop_id,pk=d["item_id"],is_active=True).first()
            if not device or not item:raise NotFound()
            if DeviceProduct.objects.filter(device=device,item=item).exclude(plu=d["plu"]).exists():raise ValidationError("Product already has a different PLU.")
            m,_=DeviceProduct.objects.update_or_create(device=device,plu=d["plu"],defaults={"shop_id":request.user.shop_id,"item":item})
        return Response({"plu":m.plu,"item_id":m.item_id})

def sales_content(request):
    class Input(serializers.Serializer):
        date=serializers.DateField()
        csv=serializers.CharField(max_length=500000,required=False,allow_blank=True)
        file=serializers.FileField(required=False)
    d=validated(Input,request)
    if ("csv" in d)==("file" in d):raise ValidationError("Supply either CSV text or a CSV/XLSX file.")
    if "csv" in d:return d["date"],d["csv"]
    f=d["file"]
    if f.size>1000000:raise ValidationError("File exceeds 1 MB.")
    raw=f.read()
    if f.name.lower().endswith(".csv"):
        try:return d["date"],raw.decode("utf-8-sig")
        except UnicodeError:raise ValidationError("Use UTF-8 CSV.")
    if not f.name.lower().endswith(".xlsx"):raise ValidationError("Use CSV or XLSX.")
    try:
        from openpyxl import load_workbook
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist())>10000000 or len(z.infolist())>1000:raise ValueError()
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=False)
        out=io.StringIO(); writer=csv.writer(out)
        for n,row in enumerate(w.active.iter_rows(values_only=True)):
            if n>2000 or len(row)>20 or any(isinstance(v,str) and v.startswith("=") for v in row):raise ValueError()
            writer.writerow(["" if v is None else v for v in row])
        w.close()
        return d["date"],out.getvalue()
    except Exception:raise ValidationError("Invalid or oversized XLSX; export values only.")

class SalesReports(Owner):
    def get(self,request):
        return Response(list(SalesReport.objects.filter(shop_id=request.user.shop_id).order_by("-created_at").values("id","device_id","day__date","status","digest","reason")[:366]))
    def post(self,request,device_id=None):
        if device_id is None:raise ValidationError("Select device.")
        date,content=sales_content(request)
        return Response(preview(stage(request.user.shop_id,device_id,date,content)))

class SalesDetail(Owner):
    def get(self,request,pk):
        r=SalesReport.objects.filter(shop_id=request.user.shop_id,pk=pk).first()
        if not r:raise NotFound()
        return Response(preview(r))
    def post(self,request,pk):
        class Input(serializers.Serializer):
            preview_digest=serializers.CharField(max_length=64)
        return Response(preview(apply_sales(request.user,pk,validated(Input,request)["preview_digest"])))

class SalesReject(Owner):
    def post(self,request,pk):
        class Input(serializers.Serializer):
            reason=serializers.CharField(max_length=300)
        reason=validated(Input,request)["reason"]
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            r=SalesReport.objects.filter(shop_id=request.user.shop_id,pk=pk,status="staged").first()
            if not r:raise ValidationError("Only staged reports can be rejected.")
            r.status="rejected";r.reason=reason;r.save(update_fields=["status","reason"])
        return Response({"status":"rejected"})

class AgentSales(APIView):
    authentication_classes=[]
    permission_classes=[AllowAny]
    def post(self,request,device_id):
        auth=request.headers.get("Authorization","")
        if not auth.startswith("Device "):raise PermissionDenied()
        hashed=hashlib.sha256(auth[7:].encode()).hexdigest()
        with transaction.atomic():
            device=Device.objects.filter(pk=device_id,token_hash=hashed,sales_enabled=True,transport__in=["file","computer_usb"]).first()
            if not device:raise PermissionDenied()
            lock_shop(device.shop_id)
            device=Device.objects.select_for_update().filter(pk=device_id,token_hash=hashed,sales_enabled=True,transport__in=["file","computer_usb"]).first()
            if not device:raise PermissionDenied()
            if device.shop.closed_at or (settings.ENFORCE_SUBSCRIPTION and device.shop.plan_status!="active"):raise PermissionDenied()
            date,content=sales_content(request)
            r=stage(device.shop_id,device.pk,date,content)
            device.last_seen=timezone.now();device.save(update_fields=["last_seen"])
            return Response({"id":str(r.pk),"status":r.status,"digest":r.digest})

class SalesVoid(Owner):
    def post(self,request,pk):
        from .sales_sync import void_sales
        class Input(serializers.Serializer):
            reason=serializers.CharField(max_length=300)
        r=void_sales(request.user,pk,validated(Input,request)["reason"])
        return Response({"id":str(r.pk),"status":r.status})

class DayExport(Owner):
    def get(self,request,pk):
        day=BusinessDay.objects.filter(shop_id=request.user.shop_id,pk=pk).first()
        if not day:raise NotFound()
        if day.status!="closed":raise ValidationError("Close the day before exporting the final report.")
        summary=day.closing
        stream=io.StringIO()
        writer=csv.writer(stream)
        def safe(value):
            if isinstance(value,str) and value.startswith(("=","+","@","\t","\r")):return "'"+value
            if isinstance(value,str) and value.startswith("-"):
                try:Decimal(value)
                except Exception:return "'"+value
            return value
        writer.writerow(["Business day",str(day.date),"Closed"])
        fields=["item_id","name","unit","opening","purchased","sold","wastage","returns","adjustments","expected","physical","difference","reason"]
        writer.writerow(fields)
        for row in summary["rows"]:writer.writerow([safe(row.get(k,"")) for k in fields])
        writer.writerow([])
        for key,value in summary["financials"].items():writer.writerow([key,value])
        return Response({"csv":stream.getvalue()})
