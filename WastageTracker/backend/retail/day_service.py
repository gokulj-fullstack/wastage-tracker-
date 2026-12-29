from decimal import Decimal
from django.db import transaction
from django.db.models import Sum, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from accounts.models import Shop
from .models import BusinessDay, DayAudit, Balance, Movement, Document, Device, SalesReport, StockBatch, Line, Expense, BatchAllocation, Payment, CustomerAdvance
from .adapters import digest

ZERO=Decimal("0")
def lock_shop(shop_id):
    from django.db import connection
    kwargs = {"no_key": True} if getattr(connection.features, "has_select_for_update_no_key", False) else {}
    return Shop.objects.select_for_update(**kwargs).get(pk=shop_id)

def inventory_snapshot(shop_id):
    vals={}
    for batch in StockBatch.objects.filter(shop_id=shop_id,remaining__gt=0): vals[batch.item_id]=vals.get(batch.item_id,ZERO)+batch.remaining*batch.cost
    return {str(b.item_id):{"name":b.item.name_en,"unit":b.item.unit,"quantity":str(b.quantity),"value":str(vals.get(b.item_id,b.quantity*b.average_cost))}
            for b in Balance.objects.filter(shop_id=shop_id).select_related("item").order_by("item_id")}

def _auto_close_past_day(day):
    """Automatically close an unclosed past business day during midnight rollover so the shop stays ready today."""
    from accounts.models import User
    summary = reconciliation(day)
    for row in summary["rows"]:
        row["physical"] = row["expected"]
        row["difference"] = "0"
        row["reason"] = ""
    summary["skip_reason"] = "Auto-closed on next business day rollover"
    summary["closing_stock"] = inventory_snapshot(day.shop_id)
    summary["financials"]["reconciliation_value"] = "0"
    summary["financials"]["operating_estimate_after_variance"] = summary["financials"]["operating_estimate"]
    exp_cash = Decimal(summary["cash_drawer"]["expected_cash"])
    day.closing_cash_expected = exp_cash
    day.closing_cash_actual = exp_cash
    summary["cash_drawer"]["actual_cash"] = str(exp_cash)
    summary["cash_drawer"]["cash_difference"] = "0.00"
    summary["cash_drawer"]["cash_note"] = "Auto-carried forward"
    day.closing = summary
    day.status = "closed"
    day.closed_at = timezone.now()
    day.save(update_fields=["closing", "closing_cash_expected", "closing_cash_actual", "status", "closed_at"])
    actor = User.objects.filter(shop_id=day.shop_id).order_by("id").first()
    if actor:
        DayAudit.objects.create(
            shop_id=day.shop_id,
            day=day,
            actor=actor,
            action="auto_close",
            reason="Auto-closed on day rollover",
            snapshot=summary,
        )


def ensure_day(shop_id, date=None, opening_cash=None):
    """Caller holds shop row lock. Automatically rolls over expired past open days to keep shop online."""
    from .price_schedule import apply_due_scheduled_prices
    today=timezone.localdate()
    date=date or today
    apply_due_scheduled_prices(shop_id, as_of=date)
    day=BusinessDay.objects.filter(shop_id=shop_id,status="open").first()
    if day:
        if day.date!=date:
            if day.date < date and date == today:
                _auto_close_past_day(day)
            else:
                raise ValidationError(f"Business day {day.date} is still open. Close it before starting {date}.")
        else:
            return day
    if date!=today: raise ValidationError("Only today's business day can be opened; close an existing past day first.")
    if BusinessDay.objects.filter(shop_id=shop_id,date__gte=date).exists(): raise ValidationError("This business day is already closed.")
    if opening_cash is None:
        prev=BusinessDay.objects.filter(shop_id=shop_id,status="closed").order_by("-date").first()
        opening_cash=prev.closing_cash_actual if (prev and prev.closing_cash_actual is not None) else ZERO
    return BusinessDay.objects.create(shop_id=shop_id,date=date,opening=inventory_snapshot(shop_id),opening_cash=opening_cash)

def current_day(shop_id):
    today = timezone.localdate()
    with transaction.atomic():
        lock_shop(shop_id)
        if not BusinessDay.objects.filter(shop_id=shop_id, date__gte=today, status="closed").exists():
            return ensure_day(shop_id, date=today)
    from .price_schedule import apply_due_scheduled_prices
    apply_due_scheduled_prices(shop_id)
    return BusinessDay.objects.filter(shop_id=shop_id).order_by("-date").first()

def _cash_drawer_summary(day, d_start, d_end):
    pays = Payment.objects.filter(shop_id=day.shop_id, document__voided=False).filter(
        Q(day=day) | Q(day__isnull=True, created_at__gte=d_start, created_at__lt=d_end)
    ).values("document__kind", "method").annotate(v=Sum("amount"))
    cash_sales = upi_sales = card_bank_sales = ZERO
    cash_purchases = upi_purchases = cash_refunds = ZERO
    for p in pays:
        amt = p["v"] or ZERO
        m = (p["method"] or "cash").lower()
        if m == "advance":
            continue
        if p["document__kind"] == "sale":
            if m == "cash": cash_sales += amt
            elif m == "upi": upi_sales += amt
            else: card_bank_sales += amt
        elif p["document__kind"] == "purchase":
            if m == "cash": cash_purchases += amt
            else: upi_purchases += amt
        elif p["document__kind"] == "sale_return":
            if m == "cash": cash_refunds += amt
    adv_rows = CustomerAdvance.objects.filter(shop_id=day.shop_id).filter(
        Q(day=day) | Q(day__isnull=True, created_at__gte=d_start, created_at__lt=d_end)
    ).values("method").annotate(v=Sum("amount"))
    cash_advances = digital_advances = ZERO
    for a in adv_rows:
        amt = a["v"] or ZERO
        if (a["method"] or "cash").lower() == "cash": cash_advances += amt
        else: digital_advances += amt
    exp_rows = Expense.objects.filter(shop_id=day.shop_id).filter(
        Q(day=day) | Q(day__isnull=True, created_at__gte=d_start, created_at__lt=d_end)
    ).values("entry_type", "method").annotate(v=Sum("amount"))
    cash_expenses = upi_expenses = cash_transfers_out = ZERO
    for e in exp_rows:
        amt = e["v"] or ZERO
        et = e["entry_type"] or "expense"
        is_cash = (e["method"] or "cash").lower() == "cash"
        if et == "expense":
            if is_cash: cash_expenses += amt
            else: upi_expenses += amt
        else:
            if is_cash: cash_transfers_out += amt
    expected_cash = day.opening_cash + cash_sales + cash_advances - cash_purchases - cash_refunds - cash_expenses - cash_transfers_out
    actual_cash = day.closing_cash_actual
    return {
        "opening_cash": str(day.opening_cash),
        "cash_sales": str(cash_sales),
        "cash_advances": str(cash_advances),
        "digital_advances": str(digital_advances),
        "upi_sales": str(upi_sales),
        "card_bank_sales": str(card_bank_sales),
        "cash_purchases": str(cash_purchases),
        "upi_purchases": str(upi_purchases),
        "cash_refunds": str(cash_refunds),
        "cash_expenses": str(cash_expenses),
        "upi_expenses": str(upi_expenses),
        "cash_transfers_out": str(cash_transfers_out),
        "expected_cash": str(expected_cash),
        "actual_cash": str(actual_cash) if actual_cash is not None else None,
        "cash_difference": str(actual_cash - expected_cash) if actual_cash is not None else None,
    }

def reconciliation(day):
    if day.status=="closed": return day.closing
    actual=inventory_snapshot(day.shop_id)
    movements=Movement.objects.filter(day=day,shop_id=day.shop_id).values("item_id","kind").annotate(q=Sum("quantity"))
    changes={}
    for m in movements:
        changes.setdefault(str(m["item_id"]),{})[m["kind"]]=m["q"]
    rows=[]
    for key in sorted(set(actual)|set(day.opening),key=int):
        o=day.opening.get(key,{})
        b=actual.get(key,o)
        vals=changes.get(key,{})
        q=Decimal(b.get("quantity","0"))
        rows.append({"item_id":int(key),"name":b["name"],"unit":b["unit"],"opening":o.get("quantity","0"),
                     "purchased":str(vals.get("purchase",ZERO)),"sold":str(-vals.get("sale",ZERO)-vals.get("sale_void",ZERO)),
                     "wastage":str(-vals.get("wastage",ZERO)-vals.get("wastage_reversal",ZERO)),
                     "returns":str(vals.get("sale_return",ZERO)+vals.get("sale_return_void",ZERO)+vals.get("purchase_return",ZERO)),
                     "adjustments":str(vals.get("adjustment",ZERO)+vals.get("reconciliation",ZERO)),
                     "expected":str(q),"value":b.get("value","0")})
    docs=Document.objects.filter(day=day,shop_id=day.shop_id,voided=False)
    totals={r["kind"]:str(r["total"]) for r in docs.values("kind").annotate(total=Sum("total"))}
    imported=list(SalesReport.objects.filter(day=day,shop_id=day.shop_id).order_by("device_id","created_at").values("device_id","status"))
    missing=list(Device.objects.filter(shop_id=day.shop_id,sales_enabled=True).exclude(pk__in=[r["device_id"] for r in imported if r["status"]=="applied"]).order_by("id").values("id","name"))
    from tracking.models import Wastage
    sales=Decimal(totals.get("sale","0"))-Decimal(totals.get("sale_return","0"))
    cogs=ZERO
    for line in Line.objects.filter(document__in=docs,document__kind__in=["sale","sale_return"]).select_related("document"):
        cogs+=(1 if line.document.kind=="sale" else -1)*(line.cost_total if line.cost_total is not None else line.quantity*line.unit_cost)
    wastage=ZERO
    for a in BatchAllocation.objects.filter(movement__day=day,movement__kind__in=["wastage","wastage_reversal"]).select_related("batch"):
        wastage-=a.quantity*a.batch.cost
    tracked_refs=set(Movement.objects.filter(day=day,kind="wastage").values_list("reference",flat=True))
    from common.dates import local_day_bounds
    d_start,d_end=local_day_bounds(day.date)
    untracked=sum((w.total_cost for w in Wastage.objects.filter(shop_id=day.shop_id).filter(Q(business_day=day)|Q(business_day__isnull=True,created_at__gte=d_start,created_at__lt=d_end)).only("id","total_cost") if str(w.pk) not in tracked_refs),ZERO)
    wastage+=untracked
    expenses=Expense.objects.filter(shop_id=day.shop_id,entry_type="expense").filter(Q(day=day)|Q(day__isnull=True,created_at__gte=d_start,created_at__lt=d_end)).aggregate(total=Sum("amount"))["total"] or ZERO
    cash_drawer=_cash_drawer_summary(day,d_start,d_end)
    summary={"rows":rows,"totals":totals,"missing_devices":missing,"imports":imported,"financials":{"net_sales":str(sales),"cogs":str(cogs),"gross_profit":str(sales-cogs),"wastage_cost":str(wastage),"expenses":str(expenses),"operating_estimate":str(sales-cogs-wastage-expenses)},"cash_drawer":cash_drawer}
    summary["digest"]=digest(summary)
    return summary

@transaction.atomic
def close_day(user,day_id,counts,skip_reason,expected,actual_cash=None,cash_note=""):
    lock_shop(user.shop_id)
    day=BusinessDay.objects.filter(shop_id=user.shop_id,pk=day_id).first()
    if not day: raise ValidationError("Business day not found.")
    if day.status=="closed": raise ValidationError("Business day already closed.")
    summary=reconciliation(day)
    if summary["digest"]!=expected: raise ValidationError("Business day changed; refresh and recount before closing.")
    if SalesReport.objects.filter(day=day,status="staged").exists(): raise ValidationError("Resolve staged sales reports before closing.")
    if summary["missing_devices"] and not skip_reason: raise ValidationError("Import all expected device reports or explicitly record why they are missing.")
    input_by_id={str(row["item_id"]):row for row in counts}
    if len(input_by_id)!=len(counts) or set(input_by_id)!={str(r["item_id"]) for r in summary["rows"]}: raise ValidationError("Count every tracked product exactly once.")
    from tracking.models import Item
    from .services import move
    for row in summary["rows"]:
        data=input_by_id[str(row["item_id"])]
        delta=data["physical"]-Decimal(row["expected"])
        if row["unit"] in Item.WHOLE_UNITS and data["physical"]!=data["physical"].to_integral_value(): raise ValidationError(f"{row['unit'].title()} counts must be whole numbers.")
        if delta and not data.get("reason"): raise ValidationError(f"Explain the stock difference for {row['name']}.")
        if delta:
            item=Item.objects.select_for_update().get(pk=row["item_id"],shop_id=user.shop_id)
            move(user,item,delta,"reconciliation",f"day-{day.pk}-{day.audit_events.count()}",reason=data["reason"],day=day)
        row["physical"]=str(data["physical"]);row["difference"]=str(delta);row["reason"]=data.get("reason","")
    summary["skip_reason"]=skip_reason
    summary["closing_stock"]=inventory_snapshot(user.shop_id)
    variance=ZERO
    for alloc in BatchAllocation.objects.filter(movement__day=day,movement__kind="reconciliation").select_related("batch"): variance+=alloc.quantity*alloc.batch.cost
    summary["financials"]["reconciliation_value"]=str(variance)
    summary["financials"]["operating_estimate_after_variance"]=str(Decimal(summary["financials"]["operating_estimate"])+variance)
    exp_cash=Decimal(summary["cash_drawer"]["expected_cash"])
    day.closing_cash_expected=exp_cash
    day.closing_cash_actual=actual_cash
    summary["cash_drawer"]["actual_cash"]=str(actual_cash) if actual_cash is not None else None
    summary["cash_drawer"]["cash_difference"]=str(actual_cash-exp_cash) if actual_cash is not None else None
    summary["cash_drawer"]["cash_note"]=cash_note
    day.closing=summary;day.status="closed";day.closed_at=timezone.now();day.closed_by=user
    day.save(update_fields=["closing","closing_cash_expected","closing_cash_actual","status","closed_at","closed_by"])
    DayAudit.objects.create(shop_id=user.shop_id,day=day,actor=user,action="close",reason=skip_reason or cash_note,snapshot=summary)
    return day

@transaction.atomic
def reopen_day(user,day_id,reason):
    lock_shop(user.shop_id)
    day=BusinessDay.objects.filter(shop_id=user.shop_id,pk=day_id,status="closed").first()
    if not day or BusinessDay.objects.filter(shop_id=user.shop_id,date__gt=day.date).exists(): raise ValidationError("Only the latest closed day can be reopened.")
    DayAudit.objects.create(shop_id=user.shop_id,day=day,actor=user,action="reopen",reason=reason,snapshot=day.closing)
    day.status="open";day.closed_at=None;day.closed_by=None;day.closing_cash_actual=None;day.closing_cash_expected=None
    day.save(update_fields=["status","closed_at","closed_by","closing_cash_actual","closing_cash_expected"])
    return day
