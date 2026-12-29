import hashlib, secrets, csv, io
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import transaction, IntegrityError
from django.db.models import Sum, Q, F, Max, Min, ExpressionWrapper, DecimalField, OuterRef, Subquery
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, mixins, serializers
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError, NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from common.tenancy import OwnerOnly, ShopScopedQuerysetMixin
from tracking.models import Item, ProductCategory, Wastage, WastageType
from tracking.audit import audit
from tracking.photos import save_photo, local_photo, delete_photo, photo_url
from tracking.views import EntryPages
from .models import *
from .serializers import *
from .services import post_document, post_customer_return, pay, move, exact_cost, collect_customer_payment, customer_due_snapshot, pay_supplier_dues, money, quantity_ok, ZERO
from .adapters import ADAPTERS, digest

def validated(cls,request):
    s=cls(data=request.data); s.is_valid(raise_exception=True); return s.validated_data

def checked_write(user):
    if user.shop.closed_at: raise PermissionDenied("Shop is closed.")
    if settings.ENFORCE_SUBSCRIPTION and user.shop.plan_status!="active":
        raise PermissionDenied("Shop subscription is not active.")

class OwnerView(ShopScopedQuerysetMixin,viewsets.GenericViewSet):
    permission_classes=[OwnerOnly]
    pagination_class=EntryPages
    def initial(self,request,*args,**kwargs):
        super().initial(request,*args,**kwargs)
        if request.method not in ("GET","HEAD","OPTIONS"): checked_write(request.user)

class MasterView(mixins.ListModelMixin,mixins.RetrieveModelMixin,mixins.CreateModelMixin,mixins.UpdateModelMixin,OwnerView):
    def perform_create(self,serializer):
        try:
            with transaction.atomic(): serializer.save(shop_id=self.request.user.shop_id)
        except IntegrityError: raise ValidationError("This name already exists.")
    def perform_update(self,serializer):
        try:
            with transaction.atomic(): serializer.save()
        except IntegrityError: raise ValidationError("This name already exists.")

def _annotate_party_dues(parties, docs, id_attr, today):
    by_party={}
    for d in docs:
        bal=getattr(d,"_open_bal",None)
        if bal is None:
            paid=sum((p.amount for p in d.payments.all()),ZERO)
            ret=sum((r.total for r in d.returns.all() if not r.voided),ZERO)
            bal=d.total-paid-ret
        if bal>ZERO:
            pid=getattr(d,id_attr)
            info=by_party.setdefault(pid,{"bal":ZERO,"oldest":None,"open":0,"ages":[]})
            info["bal"]+=bal
            info["open"]+=1
            dt=d.day.date if d.day_id else timezone.localdate(d.created_at)
            info["ages"].append(((today-dt).days,bal))
            if info["oldest"] is None or dt<info["oldest"]:
                info["oldest"]=dt
    for party in parties:
        info=by_party.get(party.pk)
        party.balance_due=info["bal"] if info else ZERO
        party.open_invoices=info["open"] if info else 0
        party.oldest_due_days=(today-info["oldest"]).days if info and info["oldest"] else 0
        if hasattr(party,"overdue_amount"):
            terms=getattr(party,"payment_terms_days",0) or 0
            party.overdue_amount=sum((b for age,b in info["ages"] if age>terms),ZERO) if (info and terms>0) else ZERO


def _party_ledger_data(docs, today):
    bills=[]
    total_due=ZERO
    oldest_days=0
    for d in docs:
        paid=sum((p.amount for p in d.payments.all()),ZERO)
        ret=sum((r.total for r in d.returns.all() if not r.voided),ZERO)
        bal=max(ZERO,d.total-paid-ret)
        dt=d.day.date if d.day_id else timezone.localdate(d.created_at)
        if bal>ZERO:
            total_due+=bal
            oldest_days=max(oldest_days,(today-dt).days)
        bills.append({
            "id":str(d.pk),
            "date":str(dt),
            "total":str(d.total),
            "paid":str(paid),
            "returned":str(ret),
            "balance_due":str(bal),
            "items":", ".join(f"{l.name} ({l.quantity} {l.unit})" for l in d.lines.all()),
        })
    return bills, total_due, oldest_days


def _open_party_docs(shop_id, doc_kind, id_filter):
    docs = list(
        Document.objects.filter(shop_id=shop_id, kind=doc_kind, voided=False, **id_filter)
        .select_related("day")
        .only("id", "total", "customer_id", "supplier_id", "created_at", "day__date")
        .order_by("created_at", "pk")
    )
    if not docs:
        return []
    doc_ids = [d.pk for d in docs]
    paid_map = dict(
        Payment.objects.filter(shop_id=shop_id, document_id__in=doc_ids)
        .values("document_id")
        .annotate(s=Sum("amount"))
        .values_list("document_id", "s")
    )
    ret_map = dict(
        Document.objects.filter(shop_id=shop_id, original_id__in=doc_ids, voided=False)
        .values("original_id")
        .annotate(s=Sum("total"))
        .values_list("original_id", "s")
    )
    open_docs = []
    for d in docs:
        paid = paid_map.get(d.pk) or ZERO
        ret = ret_map.get(d.pk) or ZERO
        bal = (d.total or ZERO) - paid - ret
        if bal > ZERO:
            d._open_bal = bal
            open_docs.append(d)
    return open_docs


class Suppliers(MasterView):
    queryset=Supplier.objects.order_by("name")
    serializer_class=SupplierSerializer
    def get_queryset(self):
        qs=super().get_queryset()
        q=(self.request.query_params.get("search") or "").strip()
        return qs.filter(Q(name__icontains=q)|Q(phone__icontains=q)) if q else qs
    def list(self,request,*args,**kwargs):
        today=timezone.localdate()
        qs=self.get_queryset()
        page=self.paginate_queryset(qs)
        suppliers=list(page if page is not None else qs)
        if suppliers:
            docs=_open_party_docs(request.user.shop_id,"purchase",{"supplier_id__in":[s.pk for s in suppliers]})
            _annotate_party_dues(suppliers,docs,"supplier_id",today)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(suppliers,many=True).data)
        return Response(self.get_serializer(suppliers,many=True).data)
    @action(detail=True,methods=["get"])
    def ledger(self,request,pk=None):
        sup=self.get_object()
        today=timezone.localdate()
        docs=Document.objects.filter(shop_id=request.user.shop_id,supplier=sup,kind="purchase",voided=False).select_related("day").prefetch_related("payments","returns","lines").order_by("-created_at","-pk")
        bills,total_due,oldest_days=_party_ledger_data(docs,today)
        payments=list(Payment.objects.filter(shop_id=request.user.shop_id,document__supplier=sup,document__kind="purchase").order_by("-created_at")[:50].values("id","amount","method","reference","created_at"))
        from .printing import supplier_statement_html
        return Response({
            "supplier":SupplierSerializer(sup).data,
            "balance_due":str(total_due),
            "oldest_due_days":oldest_days,
            "bills":bills[:60],
            "payments":payments,
            "statement_html":supplier_statement_html(request.user.shop.name,sup,bills[:40],f"{total_due:.2f}",request.query_params.get("width","80")),
        })
    @action(detail=True,methods=["post"])
    def pay(self,request,pk=None):
        d=validated(CustomerCollectInput,request)
        return Response(pay_supplier_dues(request.user,int(pk),d),status=201)

class Customers(MasterView):
    queryset=Customer.objects.order_by("name")
    serializer_class=CustomerSerializer
    def get_queryset(self):
        qs=super().get_queryset()
        q=(self.request.query_params.get("search") or "").strip()
        return qs.filter(Q(name__icontains=q)|Q(phone__icontains=q)) if q else qs
    def list(self,request,*args,**kwargs):
        today=timezone.localdate()
        qs=self.get_queryset()
        page=self.paginate_queryset(qs)
        customers=list(page if page is not None else qs)
        if customers:
            sale_docs=_open_party_docs(request.user.shop_id,"sale",{"customer_id__in":[c.pk for c in customers]})
            _annotate_party_dues(customers,sale_docs,"customer_id",today)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(customers,many=True).data)
        return Response(self.get_serializer(customers,many=True).data)
    @action(detail=True,methods=["get"])
    def ledger(self,request,pk=None):
        cust=self.get_object()
        today=timezone.localdate()
        docs=Document.objects.filter(shop_id=request.user.shop_id,customer=cust,kind="sale",voided=False).select_related("day").prefetch_related("payments","returns","lines").order_by("-created_at","-pk")
        bills,total_due,oldest_days=_party_ledger_data(docs,today)
        payments=list(Payment.objects.filter(shop_id=request.user.shop_id,document__customer=cust,document__kind="sale").order_by("-created_at")[:50].values("id","amount","method","reference","created_at"))
        from .printing import customer_statement_html
        reminder=(
            f"Vanakkam {cust.name}, your pending balance at {request.user.shop.name} is ₹{total_due:.2f}. "
            f"Kindly settle when convenient. / வணக்கம் {cust.name}, {request.user.shop.name} கடையில் உங்கள் நிலுவைத் தொகை ₹{total_due:.2f}. நன்றி!"
        )
        return Response({
            "customer":CustomerSerializer(cust).data,
            "balance_due":str(total_due),
            "oldest_due_days":oldest_days,
            "bills":bills[:60],
            "payments":payments,
            "reminder_text":reminder,
            "statement_html":customer_statement_html(request.user.shop.name,cust,bills[:40],f"{total_due:.2f}",request.query_params.get("width","80")),
        })
    @action(detail=False,methods=["get"])
    def aging(self,request):
        today=timezone.localdate()
        open_docs=_open_party_docs(request.user.shop_id,"sale",{"customer__isnull":False})
        buckets={"0_7":ZERO,"8_15":ZERO,"16_30":ZERO,"30_plus":ZERO}
        for d in open_docs:
            bal=getattr(d,"_open_bal",ZERO)
            if bal<=ZERO: continue
            age=(today-(d.day.date if d.day_id else timezone.localdate(d.created_at))).days
            if age<=7: buckets["0_7"]+=bal
            elif age<=15: buckets["8_15"]+=bal
            elif age<=30: buckets["16_30"]+=bal
            else: buckets["30_plus"]+=bal
        return Response({k:str(v.quantize(Decimal("0.01"))) for k,v in buckets.items()})
    @action(detail=True,methods=["post"])
    def collect(self,request,pk=None):
        d=validated(CustomerCollectInput,request)
        return Response(collect_customer_payment(request.user,int(pk),d),status=201)
    @action(detail=True,methods=["get"],url_path="last-bill")
    def last_bill(self,request,pk=None):
        from .price_schedule import apply_due_scheduled_prices
        cust=self.get_object()
        apply_due_scheduled_prices(request.user.shop_id)
        doc=(
            Document.objects.filter(shop_id=request.user.shop_id,customer=cust,kind="sale",voided=False)
            .select_related("day")
            .prefetch_related("lines__item__price_tiers")
            .order_by("-created_at","-pk")
            .first()
        )
        if not doc:
            return Response({"found":False,"customer":CustomerSerializer(cust).data,"lines":[],"skipped_inactive":0})
        lines=[]
        skipped=0
        for l in doc.lines.all():
            if not l.item or not l.item.is_active:
                skipped+=1
                continue
            live_price=l.item.selling_price
            best_tier=None
            for t in l.item.price_tiers.all():
                if l.quantity>=t.min_quantity and (best_tier is None or t.min_quantity>best_tier.min_quantity):
                    best_tier=t
            if best_tier is not None:
                live_price=best_tier.unit_price
            lines.append({
                "item_id":l.item_id,
                "name":l.item.name_en,
                "unit":l.item.unit,
                "quantity":str(l.quantity),
                "price":str(live_price),
                "old_price":str(l.price),
                "price_changed":live_price!=l.price,
            })
        dt=doc.day.date if doc.day_id else timezone.localdate(doc.created_at)
        return Response({
            "found":True,
            "customer":CustomerSerializer(cust).data,
            "document_id":str(doc.pk),
            "date":str(dt),
            "lines":lines,
            "skipped_inactive":skipped,
        })

class Categories(MasterView):
    queryset=ProductCategory.objects.order_by("name")
    serializer_class=CategorySerializer

class ReadView(mixins.ListModelMixin,mixins.RetrieveModelMixin,OwnerView):
    pass

class Stock(ReadView):
    queryset=Balance.objects.select_related("item").order_by("item__name_en")
    serializer_class=BalanceSerializer
    def get_queryset(self):
        from .price_schedule import apply_due_scheduled_prices
        apply_due_scheduled_prices(self.request.user.shop_id)
        return super().get_queryset()
    @action(detail=False,methods=["post"])
    def adjust(self,request):
        d=validated(AdjustmentInput,request)
        with transaction.atomic():
            from .day_service import lock_shop, ensure_day
            lock_shop(request.user.shop_id)
            item=Item.objects.select_for_update().filter(pk=d["item_id"],shop_id=request.user.shop_id,is_active=True).first()
            if not item: raise NotFound("Product not found.")
            prior_w=Wastage.objects.filter(shop_id=request.user.shop_id,pk=d["id"]).first()
            if prior_w:
                if prior_w.item_id!=item.pk or d["quantity"]>=0 or prior_w.weight_kg!=abs(d["quantity"]): raise ValidationError("Adjustment ID conflict.")
                payload=BalanceSerializer(Balance.objects.get(item=item),context={"request":request}).data
                payload["wastage_id"]=str(prior_w.pk)
                payload["disposition"]="waste"
                return Response(payload)
            prior=Movement.objects.filter(shop_id=request.user.shop_id,kind="adjustment",reference=str(d["id"])).first()
            if prior:
                if prior.item_id!=item.pk or prior.quantity!=d["quantity"] or prior.reason!=d["reason"]: raise ValidationError("Adjustment ID conflict.")
                return Response(MovementSerializer(prior).data)
            if d.get("expiry") and d["quantity"]<=0:
                raise ValidationError("Expiry date applies only when adding stock.")
            if d["quantity"]<0 and d.get("disposition")=="waste":
                day=ensure_day(request.user.shop_id)
                if d.get("wastage_type_id"):
                    wt=WastageType.objects.filter(pk=d["wastage_type_id"],is_active=True).first()
                    if not wt: raise ValidationError("Invalid wastage reason.")
                else:
                    wt=(WastageType.objects.filter(is_active=True).first() or WastageType.objects.get_or_create(name="Spoiled / Damaged",defaults={"is_active":True})[0])
                move(request.user,item,d["quantity"],"wastage",d["id"],None,d["reason"] or wt.name,initialize=False,day=day)
                total_cost=exact_cost(request.user,item,"wastage",d["id"])
                w_unit_cost=(total_cost/abs(d["quantity"])).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
                w_entry=Wastage.objects.create(
                    id=d["id"],
                    shop_id=request.user.shop_id,
                    item=item,
                    wastage_type=wt,
                    weight_kg=abs(d["quantity"]),
                    weight_source=Wastage.Source.MANUAL,
                    cost_per_unit=w_unit_cost,
                    total_cost=money(total_cost),
                    entered_by=request.user,
                    business_day=day,
                )
                audit(request.user,"create","wastage",w_entry.pk)
                bal_obj=Balance.objects.get(item=item)
                payload=BalanceSerializer(bal_obj,context={"request":request}).data
                payload["wastage_id"]=str(w_entry.pk)
                payload["disposition"]="waste"
                return Response(payload,status=201)
            if d.get("unit_cost") is not None:
                cost=d["unit_cost"]
                if d["quantity"]>0:
                    item.cost_price=cost
                    item.save(update_fields=["cost_price"])
            else:
                cost=item.cost_price if not Balance.objects.filter(item=item,quantity__gt=0).exists() else None
            move(request.user,item,d["quantity"],"adjustment",d["id"],cost,d["reason"],initialize=True,expiry=d.get("expiry") if d["quantity"]>0 else None)
            bal_obj=Balance.objects.get(item=item)
            payload=BalanceSerializer(bal_obj,context={"request":request}).data
            if d["quantity"]>0:
                warnings,_=_evaluate_item_margins({item.pk:bal_obj},[item],request=request)
                payload["margin_warnings"]=warnings
            return Response(payload,status=201)

class Movements(ReadView):
    queryset=Movement.objects.select_related("item").order_by("-created_at")
    serializer_class=MovementSerializer

class Prices(ReadView):
    queryset=PriceHistory.objects.select_related("item").order_by("-created_at")
    serializer_class=PriceSerializer

class Documents(ReadView):
    queryset=Document.objects.select_related("supplier","customer","photo_connection").prefetch_related("lines","payments","returns").order_by("-created_at")
    serializer_class=DocumentSerializer
    def get_queryset(self):
        qs=super().get_queryset()
        kind=self.request.query_params.get("kind")
        return qs.filter(kind=kind) if kind else qs
    def create(self,request):
        data=validated(DocumentInput,request)
        prior=self.get_queryset().filter(pk=data["id"],actor=request.user).first()
        if prior:
            actual={l.item_id:(l.quantity,l.price) for l in prior.lines.all()}
            if prior.kind!=data["kind"] or prior.number!=data.get("number","") or prior.original_id!=data.get("original_id") or (prior.kind=="purchase" and prior.supplier_id!=data.get("supplier_id")) or (prior.kind=="sale" and prior.customer_id!=data.get("customer_id")) or prior.discount_amount!=(data.get("discount_amount",ZERO) or ZERO) or prior.extra_charge!=(data.get("extra_charge",ZERO) or ZERO) or prior.round_off!=(data.get("round_off",ZERO) or ZERO) or len(actual)!=len(data["lines"]) or any(r["item_id"] not in actual or actual[r["item_id"]][0]!=r["quantity"] or (not prior.kind.endswith("return") and actual[r["item_id"]][1]!=r["price"]) for r in data["lines"]):
                raise ValidationError("Invoice ID conflict; refresh history.")
            return Response(self.get_serializer(prior).data)
        try: doc=post_document(request.user,data)
        except IntegrityError: raise ValidationError("Invoice ID or supplier invoice number already used; refresh history.")
        payload=self.get_serializer(doc).data
        if doc.kind=="purchase":
            p_ids=list(doc.lines.values_list("item_id",flat=True))
            bals={b.item_id:b for b in Balance.objects.filter(shop_id=request.user.shop_id,item_id__in=p_ids)}
            p_items=list(Item.objects.filter(shop_id=request.user.shop_id,pk__in=p_ids).select_related("photo_connection"))
            warnings,_=_evaluate_item_margins(bals,p_items,request=request)
            payload["margin_warnings"]=warnings
        return Response(payload,status=201)
    @action(detail=True,methods=["post"])
    def photo(self,request,pk=None):
        doc=self.get_object()
        if doc.kind!="purchase": raise ValidationError("Only purchase invoices accept photos.")
        class Photo(serializers.Serializer):
            photo=serializers.ImageField()
        image=validated(Photo,request)["photo"]
        with transaction.atomic():
            doc=Document.objects.select_for_update().get(pk=doc.pk,shop_id=request.user.shop_id)
            if doc.photo_key: raise ValidationError("Invoice already has a photo.")
            key,conn=save_photo(image,request.user.shop_id,"invoices",str(doc.pk))
            doc.photo_key=key; doc.photo_connection=conn
            doc.save(update_fields=["photo_key","photo_connection"])
        return Response(self.get_serializer(doc).data)
    @action(detail=True,methods=["get"])
    def printout(self,request,pk=None):
        from .printing import invoice_html
        doc=self.get_object()
        return Response({"html":invoice_html(doc,request.user.shop.name,request.query_params.get("width","80"))})


class Quotations(ReadView):
    queryset=Quotation.objects.select_related("shop","customer","supplier","converted_document").prefetch_related("lines").order_by("-created_at")
    serializer_class=QuotationSerializer
    def get_queryset(self):
        qs=super().get_queryset()
        st=self.request.query_params.get("status")
        ok=self.request.query_params.get("order_kind")
        if st: qs=qs.filter(status=st)
        if ok: qs=qs.filter(order_kind=ok)
        return qs
    def create(self,request):
        d=validated(QuotationInput,request)
        prior=self.get_queryset().filter(pk=d["id"],actor=request.user).first()
        if prior:
            return Response(self.get_serializer(prior).data)
        rows=d["lines"]
        ids=[r["item_id"] for r in rows]
        if len(ids)!=len(set(ids)):
            raise ValidationError("Combine duplicate product lines.")
        order_kind=d.get("order_kind","sale")
        cust=None
        sup=None
        if d.get("customer_id"):
            cust=Customer.objects.filter(shop_id=request.user.shop_id,pk=d["customer_id"],active=True).first()
            if not cust: raise ValidationError("Customer not found.")
        if d.get("supplier_id"):
            sup=Supplier.objects.filter(shop_id=request.user.shop_id,pk=d["supplier_id"],active=True).first()
            if not sup: raise ValidationError("Supplier not found.")
        if order_kind=="purchase" and not sup:
            raise ValidationError("Pick a supplier for a purchase order.")
        with transaction.atomic():
            products={i.pk:i for i in Item.objects.filter(shop_id=request.user.shop_id,pk__in=ids,is_active=True)}
            if len(products)!=len(ids): raise ValidationError("Product not found.")
            quote=Quotation.objects.create(
                id=d["id"],
                shop_id=request.user.shop_id,
                order_kind=order_kind,
                status=d.get("status","open"),
                customer=cust,
                supplier=sup,
                customer_name=(sup.name if sup else (cust.name if cust else (d.get("customer_name") or "").strip())),
                valid_until=d.get("valid_until"),
                notes=(d.get("notes") or "").strip(),
                actor=request.user,
            )
            total=ZERO
            for r in rows:
                it=products[r["item_id"]]
                quantity_ok(it,r["quantity"])
                line_total=money(r["quantity"]*r["price"])
                QuotationLine.objects.create(quotation=quote,item=it,name=it.name_en,unit=it.unit,quantity=r["quantity"],price=r["price"],total=line_total)
                total+=line_total
            quote.total=total
            quote.save(update_fields=["total"])
        quote=self.get_queryset().get(pk=quote.pk)
        return Response(self.get_serializer(quote).data,status=201)
    @action(detail=True,methods=["get"])
    def printout(self,request,pk=None):
        from .printing import quotation_html
        q=self.get_object()
        ser=self.get_serializer(q).data
        return Response({"html":quotation_html(q,request.user.shop.name,request.query_params.get("width","80")),"whatsapp_text":ser["whatsapp_text"]})
    @action(detail=True,methods=["post"])
    def convert(self,request,pk=None):
        class ConvertInput(serializers.Serializer):
            document_id=serializers.UUIDField()
            paid_method=serializers.ChoiceField(choices=["none","cash","upi","bank","card","other"],default="cash")
            paid_amount=serializers.DecimalField(max_digits=16,decimal_places=2,required=False,min_value=Decimal("0"))
        cd=validated(ConvertInput,request)
        from .day_service import lock_shop
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            q=Quotation.objects.select_for_update().prefetch_related("lines").filter(shop_id=request.user.shop_id,pk=pk).first()
            if not q: raise NotFound("Estimate not found.")
            if q.status=="converted" and q.converted_document_id==cd["document_id"]:
                return Response({"quotation":self.get_serializer(self.get_queryset().get(pk=q.pk)).data,"document":DocumentSerializer(q.converted_document,context={"request":request}).data})
            if q.status not in ("open","held"):
                raise ValidationError(f"Cannot convert estimate in '{q.status}' status.")
            doc_data={
                "id":cd["document_id"],
                "kind":"purchase" if q.order_kind=="purchase" else "sale",
                "paid_method":cd["paid_method"],
                "notes":q.notes,
                "lines":[{"item_id":l.item_id,"quantity":l.quantity,"price":l.price} for l in q.lines.all()],
            }
            if q.order_kind=="purchase" and q.supplier_id: doc_data["supplier_id"]=q.supplier_id
            elif q.customer_id: doc_data["customer_id"]=q.customer_id
            if cd.get("paid_amount") is not None: doc_data["paid_amount"]=cd["paid_amount"]
            doc=post_document(request.user,doc_data)
            q.status="converted"; q.converted_document=doc
            q.save(update_fields=["status","converted_document"])
        return Response({"quotation":self.get_serializer(self.get_queryset().get(pk=q.pk)).data,"document":DocumentSerializer(doc,context={"request":request}).data},status=201)
    @action(detail=True,methods=["post"])
    def cancel(self,request,pk=None):
        q=self.get_object()
        if q.status not in ("open","held"): raise ValidationError("Only open or held orders can be cancelled.")
        q.status="cancelled"; q.save(update_fields=["status"])
        return Response(self.get_serializer(q).data)

class Payments(ReadView):
    queryset=Payment.objects.order_by("-created_at")
    serializer_class=PaymentSerializer
    def create(self,request):
        data=validated(PaymentInput,request)
        prior=self.get_queryset().filter(pk=data["id"],actor=request.user).first()
        if prior:
            if prior.document_id!=data["document_id"] or prior.amount!=data["amount"] or prior.method!=data["method"]: raise ValidationError("Payment ID conflict.")
            return Response(self.get_serializer(prior).data)
        try: p=pay(request.user,data)
        except IntegrityError: raise ValidationError("Payment ID already used.")
        return Response(self.get_serializer(p).data,status=201)

class Expenses(ReadView):
    queryset=Expense.objects.order_by("-created_at")
    serializer_class=ExpenseSerializer
    def create(self,request):
        data=validated(ExpenseInput,request)
        prior=self.get_queryset().filter(pk=data["id"],actor=request.user).first()
        if prior:
            if prior.amount!=data["amount"] or prior.description!=data["description"] or prior.supplier_id!=data.get("supplier_id") or prior.method!=data.get("method","cash"): raise ValidationError("Expense ID conflict.")
            return Response(self.get_serializer(prior).data)
        if data.get("supplier_id") and not Supplier.objects.filter(shop_id=request.user.shop_id,pk=data["supplier_id"]).exists(): raise NotFound("Supplier not found.")
        try:
            with transaction.atomic():
                from .day_service import lock_shop,ensure_day
                lock_shop(request.user.shop_id)
                e=Expense.objects.create(shop_id=request.user.shop_id,actor=request.user,day=ensure_day(request.user.shop_id),**data)
        except IntegrityError: raise ValidationError("Expense ID already used.")
        return Response(self.get_serializer(e).data,status=201)

def snapshot(device):
    mappings=dict(DeviceProduct.objects.filter(shop_id=device.shop_id,device=device).values_list("item_id","plu"))
    rows=[dict(code=mappings.get(i.pk) or i.code or f"UNASSIGNED-{i.pk}",barcode=i.barcode,name=i.name_en,unit=i.unit,price=str(i.selling_price))
          for i in Item.objects.filter(shop_id=device.shop_id,is_active=True).order_by("id")]
    if len({r["code"] for r in rows})!=len(rows): raise ValidationError("Duplicate catalogue codes; assign unique codes before syncing.")
    return rows

def queue(device):
    data=snapshot(device); d=digest(data)
    return DeviceJob.objects.create(shop=device.shop,device=device,payload=data,digest=d)

class Devices(MasterView):
    queryset=Device.objects.order_by("name")
    serializer_class=DeviceSerializer
    @action(detail=True,methods=["post"])
    def provision(self,request,pk=None):
        d=self.get_object(); token=secrets.token_urlsafe(32)
        d.token_hash=hashlib.sha256(token.encode()).hexdigest(); d.save(update_fields=["token_hash"])
        return Response({"token":token,"device_id":d.pk})
    @action(detail=True,methods=["post"])
    def sync(self,request,pk=None):
        with transaction.atomic():
            from .day_service import lock_shop
            lock_shop(request.user.shop_id)
            d=Device.objects.select_for_update().get(pk=self.get_object().pk)
            if d.transport not in ("file","computer_usb"): raise ValidationError("No verified adapter for this transport; use file or computer USB CSV relay.")
            return Response(JobSerializer(queue(d)).data,status=201)

class Jobs(ReadView):
    queryset=DeviceJob.objects.select_related("device").order_by("-created_at")
    serializer_class=JobSerializer
    @action(detail=True,methods=["get"])
    def export(self,request,pk=None):
        j=self.get_object()
        return Response({"csv":ADAPTERS[j.device.adapter].export(j.payload),"digest":j.digest,"status":j.status})
    @action(detail=True,methods=["post"])
    def retry(self,request,pk=None):
        with transaction.atomic():
            from .day_service import lock_shop
            lock_shop(request.user.shop_id)
            j=DeviceJob.objects.select_for_update().get(pk=self.get_object().pk)
            if j.status not in ["failed","exported","conflict","awaiting_confirmation"]: raise ValidationError("Job cannot be retried.")
            if digest(snapshot(j.device))!=j.digest:
                j.status="conflict"; j.detail="Catalogue changed; create a fresh sync."; j.save()
            else:
                j.status="queued"; j.detail=""; j.save()
            return Response(self.get_serializer(j).data)

class Agent(APIView):
    authentication_classes=[]
    permission_classes=[AllowAny]
    def post(self,request,device_id):
        auth=request.headers.get("Authorization","")
        if not auth.startswith("Device "): raise PermissionDenied()
        hashed=hashlib.sha256(auth[7:].encode()).hexdigest()
        with transaction.atomic():
            device=Device.objects.filter(pk=device_id,token_hash=hashed).first()
            if not device: raise PermissionDenied()
            from .day_service import lock_shop
            lock_shop(device.shop_id)
            device=Device.objects.select_for_update().filter(pk=device_id,token_hash=hashed).first()
            if not device: raise PermissionDenied()
            if device.shop.closed_at or (settings.ENFORCE_SUBSCRIPTION and device.shop.plan_status!="active"): raise PermissionDenied()
            if device.transport not in ("file","computer_usb"): raise ValidationError("No adapter for this transport.")
            device.last_seen=timezone.now(); device.save(update_fields=["last_seen"])
            if request.data.get("job_id"):
                from uuid import UUID
                try: job_id=UUID(str(request.data["job_id"]))
                except ValueError: raise ValidationError("Invalid job ID.")
                job=DeviceJob.objects.select_for_update().filter(device=device,shop=device.shop,pk=job_id).first()
                if not job: raise NotFound()
                if job.status not in ["queued","exported","awaiting_confirmation"]: raise ValidationError("Job not pending.")
                if request.data.get("digest")!=job.digest:
                    job.status="conflict"; job.detail="Digest mismatch."
                elif request.data.get("status")=="confirmed":
                    if not ADAPTERS[device.adapter].verify_acknowledgement(job,request.data.get("evidence")):
                        raise ValidationError("No verified device acknowledgement adapter.")
                    job.status="confirmed"
                elif request.data.get("status") in ["exported","failed","awaiting_confirmation"]:
                    job.status=request.data["status"]; job.detail=str(request.data.get("detail",""))[:300]
                else: raise ValidationError("Invalid status.")
                job.save()
                return Response({"status":job.status})
            if device.auto_sync:
                current=digest(snapshot(device))
                last=DeviceJob.objects.filter(device=device).order_by("-created_at").first()
                if not last or last.digest!=current: queue(device)
            job=DeviceJob.objects.filter(device=device,status="queued").order_by("created_at").first()
            if job:
                if digest(snapshot(device))!=job.digest:
                    job.status="conflict"; job.detail="Catalogue changed"; job.save()
                    return Response({"job":None})
                job.attempts+=1; job.save(update_fields=["attempts","updated_at"])
                return Response({"job":str(job.pk),"digest":job.digest,"csv":ADAPTERS[device.adapter].export(job.payload)})
            return Response({"job":None})

class Reports(APIView):
    permission_classes=[OwnerOnly]
    @staticmethod
    def _period_metrics(shop,start,end,item_id=None,type_id=None):
        from common.dates import local_day_bounds
        start_dt,end_dt=local_day_bounds(start,end)
        docs=Document.objects.filter(shop_id=shop,voided=False).filter(Q(day__date__range=(start,end))|Q(day__isnull=True,created_at__gte=start_dt,created_at__lt=end_dt))
        if item_id is not None:
            line_qs=Line.objects.filter(document__in=docs,item_id=item_id)
            sums={r["document__kind"]:r["value"] or ZERO for r in line_qs.values("document__kind").annotate(value=Sum("total"))}
        else:
            line_qs=Line.objects.filter(document__in=docs)
            sums={r["kind"]:r["value"] or ZERO for r in docs.values("kind").annotate(value=Sum("total"))}
        expenses=Expense.objects.filter(shop_id=shop,entry_type="expense").filter(Q(day__date__range=(start,end))|Q(day__isnull=True,created_at__gte=start_dt,created_at__lt=end_dt)).aggregate(v=Sum("amount"))["v"] or ZERO
        waste_qs=Wastage.objects.filter(shop_id=shop).filter(Q(business_day__date__range=(start,end))|Q(business_day__isnull=True,created_at__gte=start_dt,created_at__lt=end_dt))
        if item_id is not None:
            waste_qs=waste_qs.filter(item_id=item_id)
        if type_id is not None:
            waste_qs=waste_qs.filter(wastage_type_id=type_id)
        wastage=waste_qs.aggregate(v=Sum("total_cost"))["v"] or ZERO
        product={}
        line_cost=ExpressionWrapper(F("quantity")*F("unit_cost"),output_field=DecimalField(max_digits=26,decimal_places=7))
        for row in line_qs.filter(document__kind__in=["sale","sale_return"]).values("item_id","document__kind").annotate(revenue=Sum("total"),cogs=Sum(Coalesce("cost_total",line_cost,output_field=DecimalField(max_digits=26,decimal_places=7)))):
            p=product.setdefault(row["item_id"],{"item_id":row["item_id"],"revenue":ZERO,"cogs":ZERO})
            sign=1 if row["document__kind"]=="sale" else -1
            p["revenue"]+=sign*(row["revenue"] or ZERO); p["cogs"]+=sign*(row["cogs"] or ZERO)
        net_sales=(sums.get("sale",ZERO) or ZERO)-(sums.get("sale_return",ZERO) or ZERO)
        total_cost=sum((p["cogs"] for p in product.values()),ZERO)
        gross_profit=net_sales-total_cost
        net_profit=gross_profit-expenses-wastage
        return docs,sums,expenses,wastage,product,net_sales,total_cost,gross_profit,net_profit

    def get(self,request):
        shop=request.user.shop_id
        today=timezone.localdate()
        try:
            start=date.fromisoformat(request.query_params.get("date_from",today.replace(day=1).isoformat()))
            end=date.fromisoformat(request.query_params.get("date_to",today.isoformat()))
            if end<start or (end-start).days>366: raise ValueError()
            item_id=int(request.query_params["item"]) if request.query_params.get("item") else None
            type_id=int(request.query_params["type"]) if request.query_params.get("type") else None
        except ValueError: raise ValidationError("Invalid filter or date range.")
        docs,sums,expenses,wastage,product,net_sales,total_cost,gross_profit,net_profit=self._period_metrics(shop,start,end,item_id=item_id,type_id=type_id)
        names=dict(Item.objects.filter(shop_id=shop,pk__in=product.keys()).values_list("pk","name_en"))
        for k,p in product.items(): p["name"]=names.get(k,"Product")
        for p in product.values(): p["gross_profit"]=p["revenue"]-p["cogs"]
        suppliers=list(docs.filter(supplier__isnull=False).values("supplier_id","supplier__name","kind").annotate(total=Sum("total")))
        batch_qs=StockBatch.objects.filter(shop_id=shop,remaining__gt=0)
        if item_id is not None: batch_qs=batch_qs.filter(item_id=item_id)
        stock_value=batch_qs.aggregate(v=Sum(ExpressionWrapper(F("remaining")*F("cost"),output_field=DecimalField(max_digits=28,decimal_places=7))))["v"] or ZERO
        from common.dates import local_day_bounds
        start_dt,end_dt=local_day_bounds(start,end)
        payment_totals=list(Payment.objects.filter(shop_id=shop).filter(Q(day__date__range=(start,end))|Q(day__isnull=True,created_at__gte=start_dt,created_at__lt=end_dt)).values("document__kind").annotate(total=Sum("amount")))
        m_start=today.replace(day=1)
        _,m_sums,m_exp,m_waste,_,m_sales,m_cost,m_gross,m_net=self._period_metrics(shop,m_start,today,item_id=item_id,type_id=type_id)
        return Response({
            "payment_totals":payment_totals,
            "date_from":start,"date_to":end,
            "totals":sums,"expenses":expenses,"wastage":wastage,"stock_value":stock_value,
            "net_sales":net_sales,"total_cost":total_cost,"gross_profit":gross_profit,"net_profit":net_profit,
            "monthly":{
                "month":m_start.strftime("%Y-%m"),
                "date_from":m_start,"date_to":today,
                "sales":m_sums.get("sale",ZERO),"net_sales":m_sales,
                "purchases":m_sums.get("purchase",ZERO),
                "total_cost":m_cost,"gross_profit":m_gross,
                "expenses":m_exp,"wastage":m_waste,"net_profit":m_net,
            },
            "product_profit":list(product.values()),"supplier_totals":suppliers,
        })
class InvoicePhoto(APIView):
    permission_classes=[OwnerOnly]
    def get(self,request,pk):
        doc=Document.objects.filter(pk=pk,shop_id=request.user.shop_id).first()
        if not doc: raise NotFound()
        return local_photo(doc.photo_key)
class Label(APIView):
    permission_classes=[OwnerOnly]
    def get(self,request,pk):
        from decimal import Decimal, InvalidOperation
        from .printing import label_html, offer_label_html
        item=Item.objects.filter(pk=pk,shop_id=request.user.shop_id).first()
        if not item: raise NotFound()
        if request.query_params.get("style")=="offer":
            try:
                default_reg=item.regular_price or item.selling_price
                reg=Decimal(request.query_params["regular"]) if request.query_params.get("regular") else default_reg
                disc=Decimal(request.query_params["discount"]) if request.query_params.get("discount") else item.selling_price
            except (InvalidOperation, ValueError):
                raise ValidationError("Invalid price.")
            title=(request.query_params.get("title") or "SPECIAL OFFER")[:40]
            return Response({"html":offer_label_html(item,reg,disc,title)})
        return Response({"html":label_html(item)})

class BatchLabels(APIView):
    permission_classes=[OwnerOnly]
    def post(self,request):
        from .price_schedule import apply_due_scheduled_prices
        apply_due_scheduled_prices(request.user.shop_id)
        from decimal import Decimal
        from tracking.photos import photo_url
        from .printing import batch_labels_html, bulk_a4_labels_html
        class LabelRow(serializers.Serializer):
            item_id=serializers.IntegerField(min_value=1)
            style=serializers.ChoiceField(choices=["price_a4","offer","barcode"],default="price_a4")
            copies=serializers.IntegerField(min_value=1,max_value=50,default=1)
            regular=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal("0"),required=False)
            selling=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal("0"),required=False)
            discount=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal("0"),required=False)
            title=serializers.CharField(max_length=40,required=False,default="SPECIAL OFFER")
        class Input(serializers.Serializer):
            template=serializers.ChoiceField(
                choices=["fresh_green","sunset_gold","royal_navy","berry_bold","modern_slate"],
                default="fresh_green",
                required=False,
            )
            labels=LabelRow(many=True,allow_empty=False,max_length=500)
        d=validated(Input,request)
        template=d.get("template") or "fresh_green"
        ids=[r["item_id"] for r in d["labels"]]
        items={i.pk:i for i in Item.objects.filter(shop_id=request.user.shop_id,pk__in=ids)}
        if len(items)!=len(set(ids)): raise ValidationError("Product not found.")
        if all(r["style"]=="price_a4" for r in d["labels"]):
            entries=[]
            for r in d["labels"]:
                item=items[r["item_id"]]
                reg=r.get("regular",item.regular_price or item.selling_price)
                sell=r.get("selling",item.selling_price)
                pic=photo_url(item.photo,request,"items",item.pk,item.photo_connection) if item.photo else None
                for _ in range(r["copies"]):
                    entries.append({"item":item,"regular":reg,"selling":sell,"photo_url":pic})
            return Response({"html":bulk_a4_labels_html(entries,template=template),"template":template,"total_labels":len(entries),"sheets":(len(entries)+1)//2})
        entries=[]
        for r in d["labels"]:
            item=items[r["item_id"]]
            for _ in range(r["copies"]):
                if r["style"]=="offer":
                    reg=r.get("regular",item.regular_price or item.selling_price)
                    disc=r.get("discount",item.selling_price)
                    entries.append(("offer",item,reg,disc,r.get("title") or "SPECIAL OFFER"))
                else:
                    entries.append(("barcode",item))
        return Response({"html":batch_labels_html(entries),"total_labels":len(entries),"sheets":len(entries)})


class RateBoardView(APIView):
    """Daily counter rate board (A4 printable HTML + bilingual WhatsApp price list)."""
    permission_classes=[OwnerOnly]

    def get(self,request):
        from .price_schedule import apply_due_scheduled_prices
        from .printing import rate_board_html
        shop=request.user.shop
        apply_due_scheduled_prices(shop.pk)
        qs=Item.objects.filter(shop_id=shop.pk,is_active=True,selling_price__gt=0).order_by("category","name_en")
        cat=(request.query_params.get("category") or "").strip()
        if cat and cat!="all":
            qs=qs.filter(category=cat)
        items=list(qs[:200])
        today=timezone.localdate()
        wa_lines=[f"*{shop.name}* — Today's Rates ({today})"]
        for it in items:
            ta=f" ({it.name_ta})" if it.name_ta else ""
            wa_lines.append(f"- {it.name_en}{ta}: ₹{it.selling_price} / {it.unit}")
        return Response({
            "date":str(today),
            "count":len(items),
            "whatsapp_text":"\n".join(wa_lines) if items else f"{shop.name}: No priced products yet.",
            "html":rate_board_html(shop.name,today,items),
        })


class ShopActivityView(APIView):
    """Unified owner audit feed across prices, stock adjustments, wastage, day close/reopen, returns, and expenses."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        from accounts.models import User
        shop_id = request.user.shop_id
        cat = (request.query_params.get("category") or "all").strip().lower()
        raw_actor = (request.query_params.get("actor_id") or "").strip()
        actor_id = None
        if raw_actor:
            try:
                actor_id = int(raw_actor)
            except ValueError:
                raise ValidationError("Invalid actor_id.")

        events = []

        def add_ev(ev_id, ev_cat, title, detail, actor, ts):
            events.append({
                "id": ev_id,
                "category": ev_cat,
                "title": title,
                "detail": detail,
                "actor_id": actor.pk if actor else None,
                "actor_name": actor.name if actor else "System",
                "actor_role": actor.role if actor else "system",
                "timestamp": ts.isoformat() if ts else "",
            })

        if cat in ("all", "prices"):
            qs = PriceHistory.objects.filter(shop_id=shop_id).select_related("item", "actor").order_by("-created_at")
            if actor_id: qs = qs.filter(actor_id=actor_id)
            for p in qs[:40]:
                add_ev(
                    f"price-{p.pk}",
                    "prices",
                    f"Price updated: {p.item.name_en}",
                    f"Buy ₹{p.purchase_price} → Sell ₹{p.selling_price} / {p.item.unit}",
                    p.actor,
                    p.created_at,
                )

        if cat in ("all", "stock"):
            qs = Movement.objects.filter(
                shop_id=shop_id,
                kind__in=["adjustment", "reconciliation", "repack_out", "repack_in"],
            ).select_related("item", "actor").order_by("-created_at")
            if actor_id: qs = qs.filter(actor_id=actor_id)
            for m in qs[:40]:
                sign = "+" if m.quantity > 0 else ""
                add_ev(
                    f"mov-{m.pk}",
                    "stock",
                    f"Stock {m.kind.replace('_', ' ')}: {m.item.name_en}",
                    f"{sign}{m.quantity} {m.item.unit}" + (f" · {m.reason}" if m.reason else ""),
                    m.actor,
                    m.created_at,
                )

        if cat in ("all", "day"):
            qs = DayAudit.objects.filter(shop_id=shop_id).select_related("day", "actor").order_by("-created_at")
            if actor_id: qs = qs.filter(actor_id=actor_id)
            for da in qs[:30]:
                add_ev(
                    f"day-{da.pk}",
                    "day",
                    f"Business day {da.action}: {da.day.date}",
                    da.reason or f"Status recorded ({da.day.status})",
                    da.actor,
                    da.created_at,
                )

        if cat in ("all", "waste"):
            qs = Wastage.objects.filter(shop_id=shop_id).select_related("item", "wastage_type", "entered_by").order_by("-created_at")
            if actor_id: qs = qs.filter(entered_by_id=actor_id)
            for w in qs[:40]:
                add_ev(
                    f"waste-{w.pk}",
                    "waste",
                    f"Waste: {w.item.name_en} ({w.weight_kg} {w.item.unit})",
                    f"₹{w.total_cost} · {w.wastage_type.name}",
                    w.entered_by,
                    w.created_at,
                )

        if cat in ("all", "cash"):
            dqs = Document.objects.filter(shop_id=shop_id).filter(
                Q(kind__endswith="return") | Q(voided=True)
            ).select_related("actor", "customer", "supplier").order_by("-created_at")
            if actor_id: dqs = dqs.filter(actor_id=actor_id)
            for d in dqs[:30]:
                who = (d.customer.name if d.customer_id and d.customer else (d.supplier.name if d.supplier_id and d.supplier else "Walk-in"))
                add_ev(
                    f"doc-{d.pk}",
                    "cash",
                    f"{'Voided ' if d.voided else ''}{d.kind.replace('_', ' ').title()} ({who})",
                    f"Amount ₹{d.total}",
                    d.actor,
                    d.created_at,
                )
            eqs = Expense.objects.filter(shop_id=shop_id).select_related("actor").order_by("-created_at")
            if actor_id: eqs = eqs.filter(actor_id=actor_id)
            for e in eqs[:30]:
                add_ev(
                    f"exp-{e.pk}",
                    "cash",
                    f"Shop spend: {e.description}",
                    f"₹{e.amount} ({e.method.upper()})",
                    e.actor,
                    e.created_at,
                )

        events.sort(key=lambda r: r["timestamp"], reverse=True)
        actors = list(User.objects.filter(shop_id=shop_id).order_by("role", "name").values("id", "name", "role"))
        return Response({
            "count": len(events[:120]),
            "actors": actors,
            "events": events[:120],
        })


class ItemPriceTiersView(APIView):
    """Manage quantity-based wholesale/bulk pricing slabs on a shop product."""
    permission_classes = [OwnerOnly]

    @staticmethod
    def _serialize(item):
        return [
            {"id": t.pk, "min_quantity": str(t.min_quantity), "unit_price": str(t.unit_price), "label": t.label}
            for t in PriceTier.objects.filter(shop_id=item.shop_id, item=item).order_by("min_quantity", "id")
        ]

    def get(self, request, item_id):
        item = Item.objects.filter(shop_id=request.user.shop_id, pk=item_id).first()
        if not item:
            raise NotFound("Product not found.")
        return Response(self._serialize(item))

    def post(self, request, item_id):
        class TierInput(serializers.Serializer):
            min_quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
            unit_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0"))
            label = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
        class Input(serializers.Serializer):
            tiers = TierInput(many=True, max_length=20)
        d = validated(Input, request)
        mins = [t["min_quantity"] for t in d["tiers"]]
        if len(mins) != len(set(mins)):
            raise ValidationError("Duplicate minimum quantity in price tiers.")
        from .day_service import lock_shop
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            item = Item.objects.select_for_update().filter(shop_id=request.user.shop_id, pk=item_id).first()
            if not item:
                raise NotFound("Product not found.")
            for t in d["tiers"]:
                quantity_ok(item, t["min_quantity"])
            PriceTier.objects.filter(shop_id=request.user.shop_id, item=item).delete()
            PriceTier.objects.bulk_create([
                PriceTier(
                    shop_id=request.user.shop_id,
                    item=item,
                    min_quantity=t["min_quantity"],
                    unit_price=t["unit_price"],
                    label=(t.get("label") or "").strip(),
                )
                for t in sorted(d["tiers"], key=lambda x: x["min_quantity"])
            ])
        return Response(self._serialize(item))

    def put(self, request, item_id):
        return self.post(request, item_id)


class InsightsView(APIView):
    """Real database-backed alerts & retail dashboard metrics. Never fabricates data."""
    permission_classes=[OwnerOnly]
    def get(self,request):
        from datetime import timedelta
        shop=request.user.shop
        today=timezone.localdate()
        pers=getattr(shop,"personalization",None)
        alert_days=pers.expiry_alert_days if pers else 3
        cutoff=today+timedelta(days=alert_days)

        low_stock=[]
        for b in Balance.objects.filter(shop_id=shop.pk,item__is_active=True,item__min_stock_threshold__gt=0).select_related("item"):
            if b.quantity<=b.item.min_stock_threshold:
                low_stock.append({"item_id":b.item_id,"name":b.item.name_en,"unit":b.item.unit,"quantity":str(b.quantity),"threshold":str(b.item.min_stock_threshold)})

        expiring=[]
        expired_count=0
        expiring_soon_count=0
        expiry_risk_value=ZERO
        for batch in StockBatch.objects.filter(shop_id=shop.pk,remaining__gt=0,expiry__isnull=False,expiry__lte=cutoff).select_related("item").order_by("expiry")[:25]:
            val=(batch.remaining*batch.cost).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
            expiry_risk_value+=val
            if batch.expiry<today: expired_count+=1
            else: expiring_soon_count+=1
            expiring.append({"batch_id":batch.pk,"item_id":batch.item_id,"name":batch.item.name_en,"unit":batch.item.unit,"remaining":str(batch.remaining),"expiry":str(batch.expiry),"expired":batch.expiry<=today,"days_left":(batch.expiry-today).days,"at_risk_value":str(val)})

        from common.dates import local_day_bounds
        t_start,t_end=local_day_bounds(today)
        today_docs_list=list(Document.objects.filter(shop_id=shop.pk,voided=False).filter(Q(day__date=today)|Q(day__isnull=True,created_at__gte=t_start,created_at__lt=t_end)).values("id","kind","total"))
        today_doc_ids=[d["id"] for d in today_docs_list]
        today_sale_ids=[d["id"] for d in today_docs_list if d["kind"]=="sale"]
        today_purchases=sum((d["total"] for d in today_docs_list if d["kind"]=="purchase"),ZERO)
        today_sales_gross=sum((d["total"] for d in today_docs_list if d["kind"]=="sale"),ZERO)
        today_sales_returns=sum((d["total"] for d in today_docs_list if d["kind"]=="sale_return"),ZERO)
        today_sales=today_sales_gross-today_sales_returns
        line_cost=ExpressionWrapper(F("quantity")*F("unit_cost"),output_field=DecimalField(max_digits=26,decimal_places=7))
        today_cogs=ZERO
        if today_doc_ids:
            cogs_rows=Line.objects.filter(document_id__in=today_doc_ids,document__kind__in=["sale","sale_return"]).values("document__kind").annotate(
                c=Sum(Coalesce("cost_total",line_cost,output_field=DecimalField(max_digits=26,decimal_places=7)))
            )
            for row in cogs_rows:
                sign=1 if row["document__kind"]=="sale" else -1
                today_cogs+=sign*(row["c"] or ZERO)
        today_gross_profit=today_sales-today_cogs
        tracked_items=Balance.objects.filter(shop_id=shop.pk,quantity__gt=0).count()

        supplier_due=_pending_party_due(shop.pk,"purchase")
        customer_due=_pending_party_due(shop.pk,"sale")

        best_sellers=list(
            Line.objects.filter(document_id__in=today_sale_ids)
            .values("item_id","name","unit")
            .annotate(quantity=Sum("quantity"),revenue=Sum("total"))
            .order_by("-revenue")[:5]
        ) if today_sale_ids else []
        stock_value=StockBatch.objects.filter(shop_id=shop.pk,remaining__gt=0).aggregate(
            v=Sum(ExpressionWrapper(F("remaining")*F("cost"),output_field=DecimalField(max_digits=28,decimal_places=7)))
        )["v"] or ZERO
        devices=list(Device.objects.filter(shop_id=shop.pk).values("id","name","last_seen","sales_enabled"))
        queued_jobs=DeviceJob.objects.filter(shop_id=shop.pk,status="queued").count()
        profit_alerts=_compute_profit_alerts(shop.pk, min_margin_pct=Decimal("5"), dead_days=30, request=request)

        return Response({
            "low_stock":low_stock,
            "expiring_soon":expiring,
            "expired_count":expired_count,
            "expiring_soon_count":expiring_soon_count,
            "expiry_risk_value":str(expiry_risk_value.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)),
            "today_purchases":str(today_purchases),
            "today_sales":str(today_sales),
            "today_gross_profit":str(today_gross_profit),
            "tracked_items":tracked_items,
            "stock_value":str(stock_value),
            "supplier_due":str(supplier_due),
            "customer_due":str(customer_due),
            "best_sellers":best_sellers,
            "devices":devices,
            "queued_jobs":queued_jobs,
            "expiry_alert_days":alert_days,
            "margin_alerts_count":profit_alerts["margin_alerts_count"],
            "below_cost_count":profit_alerts["below_cost_count"],
            "dead_stock_count":profit_alerts["dead_stock_count"],
            "dead_stock_value":profit_alerts["dead_stock_value"],
        })


def _evaluate_item_margins(bals, items, min_margin_pct=Decimal("5"), request=None):
    denom = Decimal("1") - (min_margin_pct / Decimal("100"))
    margin_alerts = []
    below_cost_count = 0
    for it in items:
        bal = bals.get(it.pk)
        eff_cost = bal.average_cost if (bal and bal.quantity > ZERO and bal.average_cost > ZERO) else it.cost_price
        if eff_cost <= ZERO:
            continue
        sell = it.selling_price
        if sell < eff_cost:
            status = "below_cost"
            below_cost_count += 1
        else:
            margin_pct_val = ((sell - eff_cost) / sell * Decimal("100")) if sell > ZERO else Decimal("-100")
            if min_margin_pct > ZERO and margin_pct_val < min_margin_pct:
                status = "low_margin"
            else:
                continue
        margin_pct = ((sell - eff_cost) / sell * Decimal("100")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) if sell > ZERO else Decimal("-100.0")
        margin_amt = (sell - eff_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        suggested = (eff_cost / denom if denom > ZERO else eff_cost * Decimal("1.10")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        margin_alerts.append({
            "item_id": it.pk,
            "name": it.name_en,
            "category": it.category,
            "icon_key": it.icon_key,
            "photo_url": photo_url(it.photo, request, "items", it.pk, it.photo_connection) if request and it.photo else None,
            "unit": it.unit,
            "stock_qty": str(bal.quantity if bal else ZERO),
            "cost_price": str(eff_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "selling_price": str(sell.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "regular_price": str((it.regular_price or sell).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "margin_amount": str(margin_amt),
            "margin_pct": str(margin_pct),
            "suggested_price": str(suggested),
            "status": status,
        })
    margin_alerts.sort(key=lambda r: (0 if r["status"] == "below_cost" else 1, Decimal(r["margin_pct"])))
    return margin_alerts, below_cost_count


def _compute_profit_alerts(shop_id, min_margin_pct=Decimal("5"), dead_days=30, request=None):
    today = timezone.localdate()
    bals = {b.item_id: b for b in Balance.objects.filter(shop_id=shop_id).select_related("item", "item__photo_connection")}
    items = list(Item.objects.filter(shop_id=shop_id, is_active=True).select_related("photo_connection").order_by("name_en"))
    margin_alerts, below_cost_count = _evaluate_item_margins(bals, items, min_margin_pct=min_margin_pct, request=request)

    batch_stats = {
        row["item_id"]: row
        for row in StockBatch.objects.filter(shop_id=shop_id, remaining__gt=0)
        .values("item_id")
        .annotate(
            first_got=Min("acquired"),
            locked_val=Sum(ExpressionWrapper(F("remaining") * F("cost"), output_field=DecimalField(max_digits=28, decimal_places=7))),
        )
    }
    sales_stats = {
        row["item_id"]: row["last_sold"]
        for row in Movement.objects.filter(shop_id=shop_id, kind="sale")
        .values("item_id")
        .annotate(last_sold=Max("created_at"))
    }
    dead_stock = []
    total_locked = ZERO
    for bal in bals.values():
        if bal.quantity <= ZERO or not bal.item.is_active:
            continue
        bstat = batch_stats.get(bal.item_id)
        last_dt = sales_stats.get(bal.item_id)
        ref_date = timezone.localdate(last_dt) if last_dt else (bstat["first_got"] if bstat else None)
        days_unsold = (today - ref_date).days if ref_date else 0
        if days_unsold >= dead_days:
            raw_locked = bstat["locked_val"] if (bstat and bstat["locked_val"] is not None) else (bal.quantity * bal.average_cost)
            locked_val = Decimal(raw_locked).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total_locked += locked_val
            it = bal.item
            dead_stock.append({
                "item_id": it.pk,
                "name": it.name_en,
                "category": it.category,
                "icon_key": it.icon_key,
                "photo_url": photo_url(it.photo, request, "items", it.pk, it.photo_connection) if request and it.photo else None,
                "unit": it.unit,
                "quantity": str(bal.quantity),
                "average_cost": str(bal.average_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "selling_price": str(it.selling_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "regular_price": str((it.regular_price or it.selling_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "locked_value": str(locked_val),
                "days_unsold": days_unsold,
                "last_sold": str(timezone.localdate(last_dt)) if last_dt else None,
            })
    dead_stock.sort(key=lambda r: Decimal(r["locked_value"]), reverse=True)
    return {
        "min_margin_pct": str(min_margin_pct),
        "dead_days": dead_days,
        "margin_alerts_count": len(margin_alerts),
        "below_cost_count": below_cost_count,
        "margin_alerts": margin_alerts[:100],
        "dead_stock_count": len(dead_stock),
        "dead_stock_value": str(total_locked.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "dead_stock": dead_stock[:100],
    }


class ProfitAlertsView(APIView):
    """Exact margin-guard & dead-stock capital breakdown from real inventory & sales rows."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        try:
            min_margin = Decimal(request.query_params.get("min_margin", "5"))
            dead_days = int(request.query_params.get("dead_days", "30"))
            if min_margin < 0 or min_margin >= 100 or dead_days < 0 or dead_days > 3650:
                raise ValueError()
        except Exception:
            raise ValidationError("Invalid min_margin or dead_days parameter.")
        return Response(
            _compute_profit_alerts(
                request.user.shop_id,
                min_margin_pct=min_margin,
                dead_days=dead_days,
                request=request,
            )
        )


def _compute_expiry_alerts(shop, days=None, request=None):
    from datetime import timedelta
    today = timezone.localdate()
    pers = getattr(shop, "personalization", None)
    if days is None:
        days = pers.expiry_alert_days if pers else 3
    cutoff = today + timedelta(days=days)
    rows = list(
        StockBatch.objects.filter(shop_id=shop.pk, remaining__gt=0, expiry__isnull=False, expiry__lte=cutoff)
        .select_related("item", "item__photo_connection")
        .order_by("expiry", "pk")[:150]
    )
    batches = []
    expired_count = 0
    expiring_soon_count = 0
    expired_value = ZERO
    expiring_soon_value = ZERO
    for batch in rows:
        it = batch.item
        if not it.is_active:
            continue
        days_left = (batch.expiry - today).days
        at_risk = (batch.remaining * batch.cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        base = it.selling_price if it.selling_price > ZERO else it.regular_price
        if days_left < 0:
            batch_status = "expired"
            expired_count += 1
            expired_value += at_risk
            suggested = None
        else:
            batch_status = "expires_today" if days_left == 0 else "expiring_soon"
            expiring_soon_count += 1
            expiring_soon_value += at_risk
            disc = Decimal("30") if days_left <= 1 else (Decimal("20") if days_left <= 3 else Decimal("10"))
            if base > ZERO:
                cand = (base * (Decimal("100") - disc) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if base > batch.cost > ZERO and cand < batch.cost:
                    cand = batch.cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                suggested = str(cand)
            else:
                suggested = "0.00"
        batches.append({
            "batch_id": batch.pk,
            "item_id": it.pk,
            "name": it.name_en,
            "category": it.category,
            "icon_key": it.icon_key,
            "photo_url": photo_url(it.photo, request, "items", it.pk, it.photo_connection) if request and it.photo else None,
            "unit": it.unit,
            "acquired": str(batch.acquired),
            "expiry": str(batch.expiry),
            "days_left": days_left,
            "status": batch_status,
            "remaining": str(batch.remaining),
            "batch_cost": str(batch.cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "at_risk_value": str(at_risk),
            "regular_price": str((it.regular_price or it.selling_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "selling_price": str(it.selling_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "suggested_markdown_price": suggested,
        })
    total_risk = (expired_value + expiring_soon_value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "days": days,
        "expired_count": expired_count,
        "expiring_soon_count": expiring_soon_count,
        "total_count": len(batches),
        "expired_value": str(expired_value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "expiring_soon_value": str(expiring_soon_value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "total_at_risk_value": str(total_risk),
        "batches": batches,
    }


class ExpiryAlertsView(APIView):
    """Real near-expiry and expired batch breakdown with clearance suggestions."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        raw = request.query_params.get("days")
        days = None
        if raw is not None:
            try:
                days = int(raw)
                if days < 0 or days > 90:
                    raise ValueError()
            except ValueError:
                raise ValidationError("Invalid days parameter (0-90).")
        return Response(_compute_expiry_alerts(request.user.shop, days=days, request=request))


class ExpiryMarkdownView(APIView):
    """Apply a 1-tap clearance markdown price to a near-expiry batch's product."""
    permission_classes = [OwnerOnly]

    def post(self, request, batch_id):
        checked_write(request.user)
        class Input(serializers.Serializer):
            selling_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
            regular_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0"), required=False)
        d = validated(Input, request)
        from .day_service import lock_shop
        from .price_schedule import apply_price_update
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            batch = StockBatch.objects.select_for_update().filter(shop_id=request.user.shop_id, pk=batch_id, remaining__gt=0).first()
            if not batch:
                raise NotFound("Stock batch not found or already empty.")
            if batch.expiry and batch.expiry < timezone.localdate():
                raise ValidationError("Expired stock cannot be marked down for sale; write off as wastage instead.")
            item = Item.objects.select_for_update().get(pk=batch.item_id, shop_id=request.user.shop_id)
            if not item.is_active:
                raise ValidationError("Inactive product cannot be updated.")
            next_reg = d.get("regular_price")
            if next_reg is None:
                next_reg = item.regular_price if item.regular_price > ZERO else item.selling_price
            apply_price_update(
                request.user.shop_id,
                item,
                selling_price=d["selling_price"],
                regular_price=next_reg,
                actor=request.user,
            )
            return Response({
                "batch_id": batch.pk,
                "item_id": item.pk,
                "name": item.name_en,
                "regular_price": str(item.regular_price),
                "selling_price": str(item.selling_price),
            })


class ExpiryWriteoffView(APIView):
    """Idempotent atomic write-off of an expired/damaged StockBatch to Wastage + FEFO inventory."""
    permission_classes = [OwnerOnly]

    def post(self, request, batch_id):
        checked_write(request.user)
        class Input(serializers.Serializer):
            id = serializers.UUIDField()
            quantity = serializers.DecimalField(max_digits=14, decimal_places=3, min_value=Decimal("0.001"), required=False)
            wastage_type_id = serializers.IntegerField(min_value=1, required=False)
        d = validated(Input, request)
        from .day_service import lock_shop, ensure_day
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            prior = Wastage.objects.filter(shop_id=request.user.shop_id, pk=d["id"]).first()
            if prior:
                batch_now = StockBatch.objects.filter(shop_id=request.user.shop_id, pk=batch_id).first()
                return Response({
                    "wastage_id": str(prior.pk),
                    "batch_id": batch_id,
                    "item_id": prior.item_id,
                    "name": prior.item.name_en,
                    "quantity": str(prior.weight_kg),
                    "total_cost": str(prior.total_cost),
                    "batch_remaining": str(batch_now.remaining if batch_now else ZERO),
                })
            batch = StockBatch.objects.select_for_update().filter(shop_id=request.user.shop_id, pk=batch_id, remaining__gt=0).first()
            if not batch:
                raise NotFound("Stock batch not found or already empty.")
            item = Item.objects.select_for_update().get(pk=batch.item_id, shop_id=request.user.shop_id)
            qty = d.get("quantity") if d.get("quantity") is not None else batch.remaining
            if qty > batch.remaining:
                raise ValidationError("Write-off quantity exceeds remaining stock in this batch.")
            quantity_ok(item, qty)
            wt = None
            if d.get("wastage_type_id"):
                wt = WastageType.objects.filter(pk=d["wastage_type_id"], is_active=True).first()
                if not wt:
                    raise ValidationError("Invalid wastage reason.")
            else:
                wt = (
                    WastageType.objects.filter(name__icontains="Lifespan", is_active=True).first()
                    or WastageType.objects.filter(is_active=True).first()
                )
            if not wt:
                raise ValidationError("No active wastage reason configured.")
            day = ensure_day(request.user.shop_id)
            unit_cost = (batch.cost if batch.cost > ZERO else item.cost_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total_cost = money(qty * unit_cost)
            entry = Wastage.objects.create(
                id=d["id"],
                shop_id=request.user.shop_id,
                item=item,
                wastage_type=wt,
                weight_kg=qty,
                weight_source="manual",
                cost_per_unit=unit_cost,
                total_cost=total_cost,
                entered_by=request.user,
                business_day=day,
            )
            move(
                request.user,
                item,
                -qty,
                "wastage",
                entry.pk,
                reason=f"Batch #{batch.pk} expiry write-off",
                day=day,
                preferred_batch_id=batch.pk,
            )
            batch.refresh_from_db()
            return Response({
                "wastage_id": str(entry.pk),
                "batch_id": batch.pk,
                "item_id": item.pk,
                "name": item.name_en,
                "quantity": str(qty),
                "total_cost": str(total_cost),
                "batch_remaining": str(batch.remaining),
            }, status=201)


class RestockListView(APIView):
    """Low-stock reorder checklist with last supplier, last buy rate, and WhatsApp-ready text."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        from decimal import ROUND_CEILING
        shop = request.user.shop
        bals = {
            b.item_id: b
            for b in Balance.objects.filter(shop_id=shop.pk)
        }
        low_items = list(
            Item.objects.filter(shop_id=shop.pk, is_active=True, min_stock_threshold__gt=0)
            .select_related("photo_connection")
            .order_by("name_en")
        )
        to_order = []
        for it in low_items:
            bal = bals.get(it.pk)
            qty = bal.quantity if bal else ZERO
            if qty <= it.min_stock_threshold:
                to_order.append((it, qty, bal))

        item_ids = [it.pk for it, _, _ in to_order]
        last_purchase = {}
        if item_ids:
            p_lines = (
                Line.objects.filter(
                    document__shop_id=shop.pk,
                    document__kind="purchase",
                    document__voided=False,
                    item_id__in=item_ids,
                )
                .select_related("document__supplier")
                .order_by("item_id", "-document__created_at", "-pk")
            )
            for ln in p_lines:
                if ln.item_id not in last_purchase:
                    last_purchase[ln.item_id] = ln

        rows = []
        total_est = ZERO
        for it, qty, bal in to_order:
            ln = last_purchase.get(it.pk)
            unit_cost = (
                ln.price if ln and ln.price > ZERO
                else (bal.average_cost if bal and bal.average_cost > ZERO else it.cost_price)
            )
            unit_cost_q = Decimal(unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            target = it.min_stock_threshold * Decimal("2")
            rec_qty = max(Decimal("1"), target - qty)
            if it.unit in Item.WHOLE_UNITS:
                rec_qty = rec_qty.to_integral_value(rounding=ROUND_CEILING)
            else:
                rec_qty = rec_qty.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP).normalize()
            est_cost = money(rec_qty * unit_cost_q)
            total_est += est_cost
            sup = ln.document.supplier if ln and ln.document.supplier_id else None
            rows.append({
                "item_id": it.pk,
                "name": it.name_en,
                "name_ta": it.name_ta,
                "category": it.category,
                "icon_key": it.icon_key,
                "photo_url": photo_url(it.photo, request, "items", it.pk, it.photo_connection) if it.photo else None,
                "unit": it.unit,
                "current_qty": str(qty),
                "min_stock_threshold": str(it.min_stock_threshold),
                "recommended_qty": str(rec_qty),
                "unit_cost": str(unit_cost_q),
                "estimated_cost": str(est_cost),
                "last_supplier_id": sup.pk if sup else None,
                "last_supplier_name": sup.name if sup else None,
                "last_supplier_phone": sup.phone if sup else "",
            })

        lines_txt = [
            "- " + r["name"] + (f" ({r['name_ta']})" if r["name_ta"] else "") + f": {r['recommended_qty']} {r['unit']}"
            for r in rows
        ]
        whatsapp_text = (
            f"Restock Order - {shop.name} ({timezone.localdate()}):\n" + "\n".join(lines_txt)
            if rows
            else f"{shop.name}: All items are above minimum stock levels."
        )
        return Response({
            "count": len(rows),
            "total_estimated_cost": str(total_est.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "items": rows,
            "whatsapp_text": whatsapp_text,
        })


def _pending_party_due(shop_id, doc_kind):
    doc_total = Document.objects.filter(shop_id=shop_id, voided=False, kind=doc_kind).aggregate(s=Sum("total"))["s"] or ZERO
    if doc_total <= ZERO:
        return ZERO
    paid_total = Payment.objects.filter(shop_id=shop_id, document__kind=doc_kind, document__voided=False).aggregate(s=Sum("amount"))["s"] or ZERO
    ret_total = Document.objects.filter(shop_id=shop_id, original__kind=doc_kind, original__voided=False, voided=False).aggregate(s=Sum("total"))["s"] or ZERO
    return max(ZERO, doc_total - paid_total - ret_total)


def _safe_csv_cell(v):
    s = str(v)
    return "'" + s if s and s[0] in ("=", "+", "-", "@", "\t", "\r") else s


class BusinessStatementView(APIView):
    """Accountant-ready P&L, Cash/UPI split, and tax-rate summary export (HTML/PDF + CSV)."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        from common.dates import local_day_bounds
        from .printing import business_statement_html
        shop = request.user.shop
        today = timezone.localdate()
        try:
            start = date.fromisoformat(request.query_params.get("date_from", today.replace(day=1).isoformat()))
            end = date.fromisoformat(request.query_params.get("date_to", today.isoformat()))
            if end < start or (end - start).days > 366:
                raise ValueError()
        except ValueError:
            raise ValidationError("Invalid date range.")

        docs, sums, expenses, wastage, product, net_sales, total_cost, gross_profit, net_profit = Reports._period_metrics(
            shop.pk, start, end
        )
        start_dt, end_dt = local_day_bounds(start, end)
        stock_value = StockBatch.objects.filter(shop_id=shop.pk, remaining__gt=0).aggregate(
            v=Sum(ExpressionWrapper(F("remaining") * F("cost"), output_field=DecimalField(max_digits=28, decimal_places=7)))
        )["v"] or ZERO

        pays = Payment.objects.filter(shop_id=shop.pk, document__voided=False).filter(
            Q(day__date__range=(start, end)) | Q(day__isnull=True, created_at__gte=start_dt, created_at__lt=end_dt)
        ).values("document__kind", "method").annotate(v=Sum("amount"))
        sale_cash = sale_upi = sale_card_bank = sale_advance = ZERO
        pur_cash = pur_digital = ZERO
        for row in pays:
            amt = row["v"] or ZERO
            m = (row["method"] or "cash").lower()
            if row["document__kind"] == "sale":
                if m == "cash": sale_cash += amt
                elif m == "upi": sale_upi += amt
                elif m == "advance": sale_advance += amt
                else: sale_card_bank += amt
            elif row["document__kind"] == "purchase":
                if m == "cash": pur_cash += amt
                else: pur_digital += amt

        exp_rows = Expense.objects.filter(shop_id=shop.pk, entry_type="expense").filter(
            Q(day__date__range=(start, end)) | Q(day__isnull=True, created_at__gte=start_dt, created_at__lt=end_dt)
        ).values("method").annotate(v=Sum("amount"))
        exp_cash = exp_digital = ZERO
        for row in exp_rows:
            amt = row["v"] or ZERO
            if (row["method"] or "cash").lower() == "cash": exp_cash += amt
            else: exp_digital += amt

        sale_credit_uncollected = max(ZERO, net_sales - (sale_cash + sale_upi + sale_card_bank + sale_advance))

        # Informational GST/Tax summary grouped by Item.tax_rate on net sales
        tax_buckets = {}
        qty_by_item = {}
        for row in (
            Line.objects.filter(document__in=docs, document__kind__in=["sale", "sale_return"])
            .values("item_id", "item__tax_rate", "document__kind")
            .annotate(rev=Sum("total"), qty=Sum("quantity"))
        ):
            sign = Decimal("1") if row["document__kind"] == "sale" else Decimal("-1")
            rate = row["item__tax_rate"] or ZERO
            tax_buckets[rate] = tax_buckets.get(rate, ZERO) + sign * (row["rev"] or ZERO)
            qty_by_item[row["item_id"]] = qty_by_item.get(row["item_id"], ZERO) + sign * (row["qty"] or ZERO)

        tax_summary = []
        for rate in sorted(tax_buckets.keys()):
            rev = tax_buckets[rate]
            est_tax = (rev * rate / (Decimal("100") + rate)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if rate > ZERO else ZERO
            tax_summary.append({
                "tax_rate": str(rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "sales_total": str(rev.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "estimated_tax": str(est_tax),
            })

        items_meta = {i.pk: i for i in Item.objects.filter(shop_id=shop.pk, pk__in=product.keys())}
        top_products = []
        for pid, p in product.items():
            it = items_meta.get(pid)
            gp = p["revenue"] - p["cogs"]
            top_products.append({
                "item_id": pid,
                "name": it.name_en if it else "Product",
                "unit": it.unit if it else "",
                "quantity": str(qty_by_item.get(pid, ZERO).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP).normalize()),
                "revenue": str(p["revenue"].quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "cogs": str(p["cogs"].quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "gross_profit": str(gp.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            })
        top_products.sort(key=lambda r: Decimal(r["gross_profit"]), reverse=True)
        top_products = top_products[:25]

        receivables_due = _pending_party_due(shop.pk, "sale")
        payables_due = _pending_party_due(shop.pk, "purchase")

        q2 = lambda x: str(Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        payload = {
            "date_from": str(start),
            "date_to": str(end),
            "pnl": {
                "gross_sales": q2(sums.get("sale", ZERO)),
                "sale_returns": q2(sums.get("sale_return", ZERO)),
                "net_sales": q2(net_sales),
                "total_cost": q2(total_cost),
                "gross_profit": q2(gross_profit),
                "purchases": q2(sums.get("purchase", ZERO)),
                "expenses": q2(expenses),
                "wastage": q2(wastage),
                "net_profit": q2(net_profit),
                "stock_value": q2(stock_value),
            },
            "payments": {
                "sale_cash": q2(sale_cash),
                "sale_upi": q2(sale_upi),
                "sale_card_bank": q2(sale_card_bank),
                "sale_credit_uncollected": q2(sale_credit_uncollected),
                "purchase_cash": q2(pur_cash),
                "purchase_digital": q2(pur_digital),
                "expense_cash": q2(exp_cash),
                "expense_digital": q2(exp_digital),
            },
            "tax_summary": tax_summary,
            "receivables_due": q2(receivables_due),
            "payables_due": q2(payables_due),
            "top_products": top_products,
        }

        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Section", "Metric / Product", "Detail", "Amount (INR)"])
        for label, key in [
            ("Gross Sales", "gross_sales"),
            ("Sale Returns", "sale_returns"),
            ("Net Sales", "net_sales"),
            ("Buy Cost (COGS)", "total_cost"),
            ("Gross Profit", "gross_profit"),
            ("Shop Expenses", "expenses"),
            ("Recorded Wastage", "wastage"),
            ("Net Profit", "net_profit"),
            ("Stock Purchases", "purchases"),
            ("Current Stock Value", "stock_value"),
        ]:
            w.writerow(["Profit & Loss", label, f"{start} to {end}", payload["pnl"][key]])
        for label, key in [
            ("Sales Cash Collected", "sale_cash"),
            ("Sales UPI / Digital", "sale_upi"),
            ("Sales Card / Bank", "sale_card_bank"),
            ("Uncollected Credit Sales", "sale_credit_uncollected"),
            ("Purchases Paid (Cash)", "purchase_cash"),
            ("Purchases Paid (UPI/Bank)", "purchase_digital"),
            ("Expenses Paid (Cash)", "expense_cash"),
            ("Expenses Paid (UPI/Bank)", "expense_digital"),
        ]:
            w.writerow(["Cash & Payments", label, f"{start} to {end}", payload["payments"][key]])
        w.writerow(["Open Balances", "Customer Khata Receivable", "As of today", payload["receivables_due"]])
        w.writerow(["Open Balances", "Supplier Payables Open", "As of today", payload["payables_due"]])
        for t in tax_summary:
            w.writerow(["Tax Summary (Est.)", f"Tax Rate {t['tax_rate']}%", f"Sales ₹{t['sales_total']}", t["estimated_tax"]])
        for p in top_products:
            w.writerow(["Product Profit", _safe_csv_cell(p["name"]), f"{p['quantity']} {p['unit']} | Sales ₹{p['revenue']} | COGS ₹{p['cogs']}", p["gross_profit"]])

        payload["csv"] = buf.getvalue()
        payload["html"] = business_statement_html(shop.name, start, end, payload)
        return Response(payload)


class StockConvertView(APIView):
    """Convert or repack stock accurately across compatible or packaging units."""
    permission_classes=[OwnerOnly]
    def post(self,request):
        checked_write(request.user)
        from .units import convert_quantity
        from .day_service import lock_shop, ensure_day
        class Input(serializers.Serializer):
            id=serializers.UUIDField()
            source_item_id=serializers.IntegerField(min_value=1)
            target_item_id=serializers.IntegerField(min_value=1,required=False)
            quantity=serializers.DecimalField(max_digits=12,decimal_places=3,min_value=Decimal("0.001"))
            target_unit=serializers.CharField(max_length=16)
        d=validated(Input,request)
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            day=ensure_day(request.user.shop_id)
            src=Item.objects.select_for_update().filter(shop_id=request.user.shop_id,pk=d["source_item_id"],is_active=True).first()
            if not src: raise NotFound("Source product not found.")
            dst_id=d.get("target_item_id") or src.pk
            dst=src if dst_id==src.pk else Item.objects.select_for_update().filter(shop_id=request.user.shop_id,pk=dst_id,is_active=True).first()
            if not dst: raise NotFound("Target product not found.")
            converted=convert_quantity(d["quantity"],src.unit,d["target_unit"],item=src)
            if dst.pk!=src.pk:
                if dst.unit.lower()!=d["target_unit"].strip().lower():
                    raise ValidationError(f"Target product unit ({dst.unit}) does not match {d['target_unit']}.")
                unit_cost=move(request.user,src,-d["quantity"],"repack_out",str(d["id"]),reason=f"Repack to {dst.name_en}",day=day)
                total_val=d["quantity"]*unit_cost
                new_cost=(total_val/converted).quantize(Decimal("0.0001"))
                move(request.user,dst,converted,"repack_in",str(d["id"]),cost=new_cost,reason=f"Repack from {src.name_en}",initialize=True,day=day)
        return Response({
            "source_item":src.name_en,
            "source_quantity":str(d["quantity"]),
            "source_unit":src.unit,
            "converted_quantity":str(converted),
            "target_unit":d["target_unit"],
            "repacked":dst.pk!=src.pk,
        },status=201 if dst.pk!=src.pk else 200)

class CatalogueImport(APIView):
    permission_classes=[OwnerOnly]
    def post(self,request):
        checked_write(request.user)
        class Input(serializers.Serializer):
            csv=serializers.CharField(max_length=250000)
            confirm=serializers.BooleanField(default=False)
            expected=serializers.CharField(max_length=64,required=False)
        d=validated(Input,request)
        try:
            reader=csv.DictReader(io.StringIO(d["csv"]))
            if not reader.fieldnames or not {"code","name","price"}.issubset(reader.fieldnames):
                raise ValueError()
            rows=list(reader)
            if not rows or len(rows)>1000: raise ValueError()
        except (ValueError,csv.Error): raise ValidationError("CSV requires code,name,price columns and 1–1000 rows.")
        from decimal import InvalidOperation
        with transaction.atomic():
            from .day_service import lock_shop
            lock_shop(request.user.shop_id)
            products={i.code:i for i in Item.objects.select_for_update().filter(shop_id=request.user.shop_id,is_active=True).exclude(code="").order_by("pk")}
            changes=[]; seen=set()
            for r in rows:
                try:
                    code=r["code"].strip(); name=r["name"].strip(); price=Decimal(r["price"])
                    if code in seen or code not in products or not name or len(name)>100 or not price.is_finite() or price<0 or price>Decimal("99999999.99") or price!=price.quantize(Decimal(".01")):
                        raise ValueError()
                except (ValueError,TypeError,AttributeError,InvalidOperation): raise ValidationError("Invalid or unknown code, name or price. Import only matches explicit existing product codes.")
                seen.add(code); item=products[code]
                changes.append({"id":item.pk,"code":code,"old_name":item.name_en,"old_price":str(item.selling_price),"name":name,"price":str(price.quantize(Decimal(".01")))})
            fingerprint=digest(changes)
            if d["confirm"]:
                if d.get("expected")!=fingerprint: raise ValidationError("Catalogue changed or preview missing; preview again.")
                try:
                    with transaction.atomic():
                        for r in changes:
                            i=products[r["code"]]
                            if i.name_en==r["name"] and i.selling_price==Decimal(r["price"]): continue
                            if Item.objects.filter(shop_id=request.user.shop_id,name_en__iexact=r["name"]).exclude(pk=i.pk).exists(): raise ValidationError("Imported name conflicts with another product.")
                            i.name_en=r["name"];i.selling_price=Decimal(r["price"])
                            i.save(update_fields=["name_en","selling_price"])
                            PriceHistory.objects.create(shop_id=request.user.shop_id,item=i,purchase_price=i.cost_price,selling_price=i.selling_price,actor=request.user)
                except IntegrityError: raise ValidationError("Imported product conflicts; no changes applied.")
            return Response({"changes":changes,"digest":fingerprint,"applied":d["confirm"],"device_confirmed":False})


class CustomerReturnView(APIView):
    """Manual customer return supporting Restock (+inventory) or Waste (logged in Wastage without re-adding shelf stock)."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        qs = (
            Document.objects.filter(shop_id=request.user.shop_id, kind="sale_return")
            .select_related("customer")
            .prefetch_related("lines", "payments")
            .order_by("-created_at")[:50]
        )
        rows = []
        for d in qs:
            data = DocumentSerializer(d, context={"request": request}).data
            data["disposition"] = "waste" if (d.notes or "").startswith("[WASTE") else "restock"
            pay_methods = [p.method for p in d.payments.all()]
            data["refund_method"] = pay_methods[0] if pay_methods else "none"
            rows.append(data)
        return Response({"results": rows})

    def post(self, request):
        checked_write(request.user)
        d = validated(CustomerReturnInput, request)
        doc, disposition, wastage_id = post_customer_return(request.user, d)
        doc = (
            Document.objects.filter(shop_id=request.user.shop_id, pk=doc.pk)
            .select_related("customer")
            .prefetch_related("lines", "payments", "returns")
            .first()
        )
        out = DocumentSerializer(doc, context={"request": request}).data
        out["disposition"] = disposition
        out["wastage_id"] = wastage_id
        pay_methods = [p.method for p in doc.payments.all()]
        out["refund_method"] = pay_methods[0] if pay_methods else "none"
        return Response(out, status=201)
