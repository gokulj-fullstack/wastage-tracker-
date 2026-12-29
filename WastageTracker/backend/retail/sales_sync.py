"""Generic daily sales summary ingest. No physical device protocol is assumed."""
import csv,io
from decimal import Decimal,InvalidOperation
from django.db import transaction
from django.db.models import Q
from rest_framework.exceptions import ValidationError
from django.utils import timezone
from tracking.models import Item
from .models import Device,DeviceProduct,SalesReport,Document,Line,Balance
from .day_service import lock_shop,ensure_day
from .services import move,exact_cost,money,ZERO
from .adapters import digest

FIELDS=("code","sold_quantity","sales_revenue","returned_quantity","refund","restocked_quantity","discount")
def decimal_value(v,places,max_value):
    try:
        d=Decimal(str(v or "0"))
        if not d.is_finite() or d<0 or d>Decimal(max_value) or d!=d.quantize(Decimal(1).scaleb(-places)): raise ValueError()
        return d
    except (InvalidOperation,ValueError,TypeError): raise ValidationError("Invalid numeric value in sales report.")

def parse_csv(content):
    if len(content)>500000: raise ValidationError("Sales CSV is too large.")
    try:
        reader=csv.DictReader(io.StringIO(content.lstrip("\ufeff")))
        if not reader.fieldnames or not set(FIELDS[:3]).issubset(reader.fieldnames) or len(reader.fieldnames)!=len(set(reader.fieldnames)): raise ValueError()
        result=[]; seen=set()
        for row in reader:
            if len(result)>=2000 or None in row: raise ValueError()
            code=(row.get("code") or "").strip()
            if not code or len(code)>64 or code in seen: raise ValueError()
            seen.add(code)
            q=decimal_value(row["sold_quantity"],3,"999999999")
            revenue=decimal_value(row["sales_revenue"],2,"999999999999")
            ret=decimal_value(row.get("returned_quantity"),3,"999999999")
            refund=decimal_value(row.get("refund"),2,"999999999999")
            restock=decimal_value(row.get("restocked_quantity"),3,"999999999")
            discount=decimal_value(row.get("discount"),2,"999999999999")
            if ret>q or restock>ret or refund>revenue or (not q and (revenue or discount)) or (not ret and refund): raise ValidationError("Returns must relate to same-day sales; restocked quantity cannot exceed returns.")
            result.append(dict(zip(FIELDS,[code,str(q.quantize(Decimal(".001"))),str(revenue.quantize(Decimal(".01"))),str(ret.quantize(Decimal(".001"))),str(refund.quantize(Decimal(".01"))),str(restock.quantize(Decimal(".001"))),str(discount.quantize(Decimal(".01")))])))
        # Header-only report is a valid explicit zero-sales report.
        return sorted(result,key=lambda r:r["code"])
    except (ValueError,csv.Error): raise ValidationError("Expected unique product codes and columns code,sold_quantity,sales_revenue (optional returned_quantity,refund,restocked_quantity,discount).")

def get_mapping(report):
    explicit={m.plu:m.item for m in DeviceProduct.objects.filter(shop_id=report.shop_id,device=report.device).select_related("item")}
    codes={i.code:i for i in Item.objects.filter(shop_id=report.shop_id,is_active=True).exclude(code="")}
    return {r["code"]:explicit.get(r["code"],codes.get(r["code"])) for r in report.rows}

def preview(report):
    if report.status in ("applied","voided") and report.applied_preview:
        return {**report.applied_preview,"status":report.status}
    mapping=get_mapping(report)
    balances={b.item_id:b.quantity for b in Balance.objects.filter(shop_id=report.shop_id,item_id__in=[i.pk for i in mapping.values() if i])}
    result=[]; seen=set(); fingerprint=[]; errors=[]
    for r in report.rows:
        item=mapping[r["code"]]
        q=Decimal(r["sold_quantity"]); ret=Decimal(r["returned_quantity"]); restock=Decimal(r["restocked_quantity"])
        stock=balances.get(item.pk,ZERO) if item else ZERO
        problem=""
        if not item or not item.is_active: problem="Unknown or inactive product code."
        elif item.pk in seen: problem="Two codes map to the same product."
        elif item.unit in Item.WHOLE_UNITS and any(x!=x.to_integral_value() for x in [q,ret,restock]): problem="Count units require whole quantities."
        elif q and Decimal(r["sales_revenue"])/q>Decimal("99999999.99"): problem="Effective sales unit price exceeds limit."
        elif ret and Decimal(r["refund"])/ret>Decimal("99999999.99"): problem="Effective return unit price exceeds limit."
        elif q>stock: problem="Insufficient stock for gross sales; reconcile purchases before posting."
        if item: seen.add(item.pk)
        if problem: errors.append(f"{r['code']}: {problem}")
        row={**r,"item_id":item.pk if item else None,"name":item.name_en if item else None,"stock":str(stock),"expected":str(stock-q+restock),"warning":problem}
        result.append(row);fingerprint.append(row)
    if report.status!="applied":
        manual=Document.objects.filter(shop_id=report.shop_id,kind="sale",source="manual",voided=False).filter(Q(day=report.day)|Q(day__isnull=True,created_at__date=report.day.date)).exists()
        if manual: errors.append("Manual sales already exist for this day. Do not import overlapping billing-machine totals.")
    return {"id":str(report.pk),"device_id":report.device_id,"date":str(report.day.date),"status":report.status,"digest":report.digest,
            "preview_digest":digest({"rows":fingerprint,"errors":errors}),"rows":result,"errors":errors,
            "sales":str(sum((Decimal(r["sales_revenue"]) for r in report.rows),ZERO)),
            "refund":str(sum((Decimal(r["refund"]) for r in report.rows),ZERO)),
            "discount":str(sum((Decimal(r["discount"]) for r in report.rows),ZERO))}

@transaction.atomic
def stage(shop_id,device_id,date,content):
    lock_shop(shop_id)
    device=Device.objects.filter(shop_id=shop_id,pk=device_id,sales_enabled=True).first()
    if not device: raise ValidationError("Select a sales-enabled device from this shop.")
    rows=parse_csv(content); hashed=digest(rows)
    existing=SalesReport.objects.filter(shop_id=shop_id,device=device,day__date=date,status__in=["staged","applied"]).first()
    if existing:
        if existing.digest!=hashed: raise ValidationError("A different report already exists for this counter/day. Reject the staged report first; posted totals require an audited correction.")
        return existing
    day=ensure_day(shop_id,date)
    return SalesReport.objects.create(shop_id=shop_id,device=device,day=day,digest=hashed,rows=rows)

@transaction.atomic
def apply_sales(user,report_id,expected):
    lock_shop(user.shop_id)
    report=SalesReport.objects.select_for_update().filter(shop_id=user.shop_id,pk=report_id).select_related("day").first()
    if not report: raise ValidationError("Sales report not found.")
    if report.status=="applied": return report
    if report.status!="staged" or report.day.status!="open": raise ValidationError("Report or day is not open.")
    data=preview(report)
    if data["errors"]: raise ValidationError(data["errors"])
    if data["preview_digest"]!=expected: raise ValidationError("Stock or product mappings changed. Review the fresh preview.")
    mapping=get_mapping(report)
    ids=[i.pk for i in mapping.values()]
    products={i.pk:i for i in Item.objects.select_for_update().filter(shop_id=user.shop_id,pk__in=ids).order_by("pk")}
    sale_rows=[r for r in report.rows if Decimal(r["sold_quantity"])]
    ret_rows=[r for r in report.rows if Decimal(r["returned_quantity"])]
    sale=Document.objects.create(shop_id=user.shop_id,day=report.day,actor=user,kind="sale",source="machine",number=f"POS-{report.device_id}-{report.day.date}") if sale_rows else None
    ret=Document.objects.create(shop_id=user.shop_id,day=report.day,actor=user,kind="sale_return",source="machine",original=sale,number=f"POS-RETURN-{report.device_id}-{report.day.date}") if ret_rows else None
    for row in sorted(sale_rows,key=lambda r:mapping[r["code"]].pk):
        item=products[mapping[row["code"]].pk]
        q=Decimal(row["sold_quantity"]); net=Decimal(row["sales_revenue"])
        unit_cost=move(user,item,-q,"sale",sale.pk,day=report.day)
        Line.objects.create(document=sale,item=item,name=item.name_en,unit=item.unit,quantity=q,price=money(net/q),total=net,unit_cost=unit_cost,cost_total=exact_cost(user,item,"sale",sale.pk))
        sale.total+=net
    for row in sorted(ret_rows,key=lambda r:mapping[r["code"]].pk):
        item=products[mapping[row["code"]].pk];qty=Decimal(row["returned_quantity"]);returned=Decimal(row["restocked_quantity"]);refund=Decimal(row["refund"])
        cost=ZERO
        if returned:
            move(user,item,returned,"sale_return",ret.pk,day=report.day,original=sale)
            cost=exact_cost(user,item,"sale_return",ret.pk)
        Line.objects.create(document=ret,item=item,name=item.name_en,unit=item.unit,quantity=qty,price=money(refund/qty),total=refund,unit_cost=(cost/qty).quantize(Decimal(".0001")),cost_total=cost)
        ret.total+=refund
    for doc in [sale,ret]:
        if doc:doc.save(update_fields=["total"])
    report.applied_preview=data;report.sale=sale;report.returns=ret;report.status="applied";report.applied_by=user;report.applied_at=timezone.now()
    report.save(update_fields=["applied_preview","sale","returns","status","applied_by","applied_at"])
    return report

@transaction.atomic
def void_sales(user,report_id,reason):
    """Owner correction while no later movement depends on the imported allocations."""
    from .models import Movement,BatchAllocation,StockBatch,DayAudit
    lock_shop(user.shop_id)
    report=SalesReport.objects.select_for_update().filter(shop_id=user.shop_id,pk=report_id,status="applied").select_related("day").first()
    if not report or report.day.status!="open": raise ValidationError("Open the originating day before voiding applied sales.")
    docs=[d for d in [report.sale,report.returns] if d]
    doc_ids=[d.pk for d in docs]
    if any(d.payments.exists() or d.returns.exclude(pk__in=doc_ids).exists() for d in docs):
        raise ValidationError("Report has dependent payments or returns; reconcile those before correction.")
    movements=list(Movement.objects.filter(shop_id=user.shop_id,day=report.day,reference__in=[str(pk) for pk in doc_ids],kind__in=["sale","sale_return"]).order_by("-pk"))
    latest={}
    for m in movements:latest.setdefault(m.item_id,m.pk)
    for item_id,pk in latest.items():
        if Movement.objects.filter(shop_id=user.shop_id,item_id=item_id,pk__gt=pk).exists():
            raise ValidationError("Later stock movements depend on this sale. Use a controlled accounting correction rather than voiding it.")
    for m in movements:
        item=Item.objects.select_for_update().get(shop_id=user.shop_id,pk=m.item_id)
        reverse=Movement.objects.create(shop_id=user.shop_id,item=item,day=report.day,kind=m.kind+"_void",quantity=-m.quantity,unit_cost=m.unit_cost,reference=str(report.pk),reason=reason,actor=user)
        for alloc in m.allocations.all():
            batch=StockBatch.objects.select_for_update().get(pk=alloc.batch_id,shop_id=user.shop_id)
            if batch.remaining-alloc.quantity<0:raise ValidationError("Batch stock has changed; cannot void safely.")
            batch.remaining-=alloc.quantity;batch.save(update_fields=["remaining"])
            BatchAllocation.objects.create(movement=reverse,batch=batch,quantity=-alloc.quantity)
        balance=Balance.objects.select_for_update().get(item=item,shop_id=user.shop_id)
        remaining=list(StockBatch.objects.filter(shop_id=user.shop_id,item=item,remaining__gt=0))
        balance.quantity=sum((b.remaining for b in remaining),ZERO)
        balance.average_cost=(sum((b.remaining*b.cost for b in remaining),ZERO)/balance.quantity).quantize(Decimal(".0001")) if balance.quantity else ZERO
        balance.save()
    Document.objects.filter(shop_id=user.shop_id,pk__in=doc_ids).update(voided=True)
    report.status="voided";report.reason=reason;report.save(update_fields=["status","reason"])
    DayAudit.objects.create(shop_id=user.shop_id,day=report.day,action="void_sales",reason=reason,snapshot={"report_id":str(report.pk),"digest":report.digest},actor=user)
    return report
