from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4
from django.db import transaction
from django.db.models import Sum
from rest_framework.exceptions import NotFound, ValidationError
from .models import Balance, Movement, Document, Line, Payment, Supplier, Customer, CustomerAdvance, PriceHistory, StockBatch, BatchAllocation, DayAudit
from .day_service import lock_shop, ensure_day
from django.utils import timezone
from tracking.models import Item, Wastage, WastageType
from tracking.audit import audit

ZERO = Decimal("0")
def money(v):
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def quantity_ok(item, qty):
    if not qty or (item.unit in Item.WHOLE_UNITS and qty != qty.to_integral_value()):
        raise ValidationError("Use nonzero quantities and whole numbers for piece/bunch/packet/dozen products.")

def move(user, item, qty, kind, reference, cost=None, reason="", initialize=False, day=None, original=None, expiry=None, preferred_batch_id=None):
    # Caller holds shop and item locks, in that order.
    quantity_ok(item, qty)
    day=day or ensure_day(user.shop_id)
    if day.shop_id!=user.shop_id or day.status!="open": raise ValidationError("Business day is not open.")
    balance=Balance.objects.select_for_update().filter(shop_id=user.shop_id,item=item).first()
    if balance is None:
        if not initialize: raise ValidationError("Enter opening stock or receive a purchase first.")
        balance=Balance.objects.create(shop_id=user.shop_id,item=item)
    if balance.quantity+qty<ZERO: raise ValidationError(f"Insufficient stock for {item.name_en}.")
    # Existing balance is converted at its recorded cost; no historical costs are invented.
    if balance.quantity and not StockBatch.objects.filter(shop_id=user.shop_id,item=item).exists():
        StockBatch.objects.create(shop_id=user.shop_id,item=item,acquired=day.date,source="legacy",reference="opening",initial=balance.quantity,remaining=balance.quantity,cost=balance.average_cost)
    batches=StockBatch.objects.select_for_update().filter(shop_id=user.shop_id,item=item)
    allocations=[]
    if qty<0:
        from django.db.models import Case, F, IntegerField, When
        # FEFO when expiry is known; otherwise oldest acquisition first (or specific batch first if requested).
        available=batches.filter(remaining__gt=0)
        if kind=="purchase_return" and original and batches.filter(source="purchase",reference=str(original.pk)).exists():
            available=available.filter(source="purchase",reference=str(original.pk))
        order_fields=[F("expiry").asc(nulls_last=True),"acquired","pk"]
        if preferred_batch_id is not None:
            available=available.annotate(_pref=Case(When(pk=preferred_batch_id,then=0),default=1,output_field=IntegerField()))
            order_fields=["_pref",*order_fields]
        remaining=-qty
        for batch in available.order_by(*order_fields):
            take=min(batch.remaining,remaining)
            batch.remaining-=take;batch.save(update_fields=["remaining"]);allocations.append((batch,-take,None));remaining-=take
            if not remaining: break
        if remaining: raise ValidationError("Insufficient stock in the eligible purchase batches.")
    else:
        remaining=qty
        if original and kind in ("sale_return","wastage_reversal","sale_void"):
            original_kind="sale" if kind in ("sale_return","sale_void") else "wastage"
            prior=BatchAllocation.objects.filter(movement__shop_id=user.shop_id,movement__item=item,movement__kind=original_kind,movement__reference=str(getattr(original,"pk",original)),quantity__lt=0).select_related("batch").order_by("pk")
            for alloc in prior:
                restored=alloc.restorations.aggregate(q=Sum("quantity"))["q"] or ZERO
                take=min(remaining,-alloc.quantity-restored)
                if not take: continue
                batch=StockBatch.objects.select_for_update().get(pk=alloc.batch_id)
                batch.remaining+=take;batch.save(update_fields=["remaining"]);allocations.append((batch,take,alloc));remaining-=take
                if not remaining: break
            if prior.exists() and remaining: raise ValidationError("Return exceeds the remaining original batch allocation.")
        if remaining:
            value=cost if cost is not None else (balance.average_cost if balance.quantity else item.cost_price)
            batch=StockBatch.objects.create(shop_id=user.shop_id,item=item,acquired=day.date,expiry=expiry,source=kind,reference=str(reference),initial=remaining,remaining=remaining,cost=value)
            allocations.append((batch,remaining,None))
    value=sum((abs(q)*b.cost for b,q,_ in allocations),ZERO)
    unit_cost=(value/abs(qty)).quantize(Decimal(".0001"),rounding=ROUND_HALF_UP)
    remaining_batches=list(batches.filter(remaining__gt=0))
    balance.quantity=sum((b.remaining for b in remaining_batches),ZERO)
    stock_value=sum((b.remaining*b.cost for b in remaining_batches),ZERO)
    balance.average_cost=(stock_value/balance.quantity).quantize(Decimal(".0001"),rounding=ROUND_HALF_UP) if balance.quantity else ZERO
    balance.save()
    movement=Movement.objects.create(shop_id=user.shop_id,item=item,day=day,kind=kind,quantity=qty,unit_cost=unit_cost,reference=str(reference),reason=reason,actor=user)
    BatchAllocation.objects.bulk_create([BatchAllocation(movement=movement,batch=b,quantity=q,restored_from=a) for b,q,a in allocations])
    return unit_cost

def exact_cost(user,item,kind,ref):
    return sum((abs(a.quantity)*a.batch.cost for a in BatchAllocation.objects.filter(movement__shop_id=user.shop_id,movement__item=item,movement__kind=kind,movement__reference=str(ref)).select_related("batch")),ZERO)

def wastage_move(user, item, entry):
    if Balance.objects.filter(shop_id=user.shop_id,item=item).exists():
        move(user,item,-entry.weight_kg,"wastage",entry.pk,day=entry.business_day)

def reverse_wastage(user, entry):
    item = Item.objects.select_for_update().get(pk=entry.item_id,shop_id=user.shop_id)
    original = Movement.objects.filter(shop_id=user.shop_id,item=item,kind="wastage",reference=str(entry.pk)).first()
    if original and original.day_id and original.day.status=="closed": raise ValidationError("Reopen the originating business day before correcting wastage.")
    if original and not Movement.objects.filter(shop_id=user.shop_id,item=item,kind="wastage_reversal",reference=str(entry.pk)).exists():
        move(user,item,-original.quantity,"wastage_reversal",entry.pk,original.unit_cost,original=entry.pk,day=original.day)

@transaction.atomic
def post_document(user, data):
    lock_shop(user.shop_id)
    day=ensure_day(user.shop_id)
    rows = data.pop("lines")
    supplier_id = data.pop("supplier_id",None)
    customer_id = data.pop("customer_id",None)
    original_id = data.pop("original_id",None)
    paid_method = data.pop("paid_method","none")
    paid_amount = data.pop("paid_amount",None)
    split_payments = data.pop("payments", None) or []
    discount_amount = data.pop("discount_amount", ZERO) or ZERO
    discount_pct = data.pop("discount_pct", ZERO) or ZERO
    extra_charge = data.pop("extra_charge", ZERO) or ZERO
    round_off = data.pop("round_off", ZERO) or ZERO
    notes = (data.pop("notes", "") or "").strip()
    redeem_points = int(data.pop("redeem_points", 0) or 0)
    use_advance = bool(data.pop("use_advance", False))
    kind = data["kind"]
    if kind == "sale" and day.salesreport_set.filter(status="applied").exists(): raise ValidationError("Machine sales already imported for this day; do not enter them again manually.")
    ids = [r["item_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValidationError("Combine duplicate product lines.")
    supplier = None
    if supplier_id:
        supplier = Supplier.objects.filter(shop_id=user.shop_id,pk=supplier_id,active=True).first()
        if not supplier: raise ValidationError("Supplier not found.")
    if kind == "purchase" and supplier and (data.get("number") or "").strip():
        inv_num = data["number"].strip()
        if Document.objects.filter(shop_id=user.shop_id, supplier=supplier, kind="purchase", number=inv_num).exists():
            raise ValidationError("Supplier invoice number already used; refresh history.")
    customer = None
    if customer_id:
        customer = Customer.objects.select_for_update().filter(shop_id=user.shop_id,pk=customer_id,active=True).first()
        if not customer: raise ValidationError("Customer not found.")
    original = None
    if kind.endswith("return"):
        original = Document.objects.select_for_update().filter(shop_id=user.shop_id,pk=original_id,voided=False,kind=kind.replace("_return","")).first()
        if not original: raise ValidationError("Select the original invoice.")
        supplier = original.supplier
        customer = original.customer
    elif original_id:
        raise ValidationError("Original is only valid for returns.")
    if kind == "purchase" and not supplier: raise ValidationError("Select a supplier.")
    if kind == "purchase" and customer: raise ValidationError("Purchases cannot have a customer.")
    if kind == "sale" and supplier: raise ValidationError("Sales cannot have a supplier.")
    if redeem_points > 0:
        if kind != "sale" or not customer: raise ValidationError("Pick a customer to redeem loyalty points.")
        if redeem_points > customer.loyalty_points: raise ValidationError(f"Only {customer.loyalty_points} loyalty point(s) available.")
    products = {i.pk:i for i in Item.objects.select_for_update().filter(shop_id=user.shop_id,pk__in=ids).order_by("pk")}
    if len(products)!=len(ids): raise ValidationError("Product not found.")
    doc = Document.objects.create(shop_id=user.shop_id,actor=user,supplier=supplier,customer=customer,original=original,day=day,notes=notes,**data)
    subtotal = ZERO
    for row in sorted(rows,key=lambda r:r["item_id"]):
        item = products[row["item_id"]]
        if not item.is_active and not original: raise ValidationError("Inactive product.")
        q,price = row["quantity"],row["price"]
        if row.get("expiry") and (kind!="purchase" or row["expiry"]<day.date): raise ValidationError("Expiry must be on or after the purchase date.")
        cost = None
        if kind == "purchase":
            cost = price
        if original:
            prior = original.lines.filter(item=item).first()
            returned = Line.objects.filter(document__shop_id=user.shop_id,document__original=original,document__voided=False,item=item).aggregate(q=Sum("quantity"))["q"] or ZERO
            if not prior or returned+q>prior.quantity: raise ValidationError("Return exceeds original quantity.")
            price = prior.price
            cost = prior.unit_cost if kind=="sale_return" else None
        direction = q if kind in ("purchase","sale_return") else -q
        unit_cost = move(user,item,direction,kind,doc.pk,cost,initialize=kind=="purchase",day=day,original=original,expiry=row.get("expiry"))
        line_total = money(q*price)
        Line.objects.create(document=doc,item=item,name=item.name_en,unit=item.unit,quantity=q,price=price,unit_cost=unit_cost,total=line_total,cost_total=exact_cost(user,item,kind,doc.pk))
        subtotal += line_total
        if kind=="purchase" and item.cost_price != price:
            item.cost_price=price
            item.save(update_fields=["cost_price"])
            PriceHistory.objects.create(shop_id=user.shop_id,item=item,purchase_price=price,selling_price=item.selling_price,actor=user)
    if kind != "sale" and (discount_amount or discount_pct or extra_charge or round_off or redeem_points or use_advance or split_payments):
        raise ValidationError("Discounts, extra charges, loyalty points, advance credit, and split payments are only valid on sales.")
    if discount_pct > ZERO:
        if discount_amount > ZERO:
            raise ValidationError("Specify either discount amount or discount percentage, not both.")
        discount_amount = money(subtotal * discount_pct / Decimal("100"))
    if kind == "sale" and discount_amount + Decimal(redeem_points) > subtotal:
        raise ValidationError("Discount and redeemed points cannot exceed bill subtotal.")
    total = max(ZERO, money(subtotal - discount_amount - Decimal(redeem_points) + extra_charge + round_off))
    doc.subtotal = subtotal
    doc.discount_amount = discount_amount
    doc.extra_charge = extra_charge
    doc.round_off = round_off
    doc.total = total
    doc.points_redeemed = redeem_points
    paid_rows = []
    adv_used = ZERO
    if kind == "sale" and customer and use_advance and customer.advance_balance > ZERO and not split_payments and paid_amount is None:
        adv_used = min(customer.advance_balance, doc.total)
        if adv_used > ZERO:
            customer.advance_balance -= adv_used
            paid_rows.append(("advance", adv_used, "Advance credit"))
    paid_so_far = adv_used
    if kind in ("sale", "purchase"):
        if split_payments:
            for sp in split_payments:
                if sp["amount"] > ZERO:
                    paid_rows.append((sp["method"], sp["amount"], (sp.get("reference") or "").strip()))
        elif paid_method and paid_method != "none":
            rem_after_adv = max(ZERO, doc.total - paid_so_far)
            amt = rem_after_adv if paid_amount is None else min(rem_after_adv, paid_amount)
            if amt > ZERO:
                paid_rows.append((paid_method, amt, ""))
    paid_now = sum((a for _, a, _ in paid_rows), ZERO)
    if paid_now > doc.total:
        raise ValidationError("Split payments total exceeds the bill total.")
    if kind == "sale" and customer and use_advance and adv_used == ZERO and customer.advance_balance > ZERO and doc.total > paid_now:
        adv_used = min(customer.advance_balance, doc.total - paid_now)
        if adv_used > ZERO:
            customer.advance_balance -= adv_used
            paid_rows.append(("advance", adv_used, "Advance credit"))
            paid_now += adv_used
    if kind == "sale" and customer:
        unpaid_new = max(ZERO, doc.total - paid_now)
        if unpaid_new > ZERO:
            if customer.credit_blocked:
                raise ValidationError(f"Credit sales are frozen for {customer.name}. Collect full payment via Cash/UPI.")
            if customer.credit_limit > ZERO:
                prior_due = customer_due_snapshot(user.shop_id, customer.pk, exclude_doc_id=doc.pk)[0]
                if prior_due + unpaid_new > customer.credit_limit:
                    raise ValidationError(f"Credit limit of ₹{customer.credit_limit} exceeded for {customer.name} (current due ₹{prior_due}).")
        if redeem_points > 0:
            customer.loyalty_points -= redeem_points
        pers = getattr(user.shop, "personalization", None)
        if pers and pers.loyalty_enabled and pers.loyalty_earn_per_100 > 0 and paid_now >= Decimal("100"):
            earned = int((paid_now // Decimal("100")) * pers.loyalty_earn_per_100)
            if earned > 0:
                doc.points_earned = earned
                customer.loyalty_points += earned
        if redeem_points > 0 or adv_used > ZERO or doc.points_earned > 0:
            customer.save(update_fields=["loyalty_points", "advance_balance"])
    doc.save(update_fields=["subtotal", "discount_amount", "extra_charge", "round_off", "total", "points_redeemed", "points_earned"])
    for m, a, r in paid_rows:
        Payment.objects.create(shop_id=user.shop_id, document=doc, amount=a, day=day, method=m, reference=r, actor=user)
    return doc


@transaction.atomic
def void_document(user, doc_id, reason=""):
    lock_shop(user.shop_id)
    day = ensure_day(user.shop_id)
    doc = Document.objects.select_for_update().prefetch_related("lines__item", "returns", "payments").filter(shop_id=user.shop_id, pk=doc_id).first()
    if not doc:
        raise NotFound("Document not found.")
    if doc.voided:
        return doc
    if doc.day_id and doc.day_id != day.pk and doc.day.status == "closed":
        raise ValidationError("Reopen the closed business day before voiding this document.")
    if doc.returns.filter(voided=False).exists():
        raise ValidationError("Void the return document(s) first.")
    if doc.kind == "sale_return":
        linked_mv = Movement.objects.filter(
            shop_id=user.shop_id,
            kind="wastage",
            reason__startswith=f"Customer return #{str(doc.pk)[:8]}",
        ).first()
        if linked_mv:
            w_entry = Wastage.objects.filter(shop_id=user.shop_id, pk=linked_mv.reference).first()
            if w_entry:
                reverse_wastage(user, w_entry)
                w_entry.delete()
                audit(user, "delete", "wastage", linked_mv.reference)
    for line in doc.lines.select_related("item").all().order_by("item_id"):
        item = Item.objects.select_for_update().get(pk=line.item_id, shop_id=user.shop_id)
        rev_qty = line.quantity if doc.kind in ("sale", "purchase_return") else -line.quantity
        move(user, item, rev_qty, f"{doc.kind}_void", doc.pk, cost=line.unit_cost, reason=reason or "Voided document", day=day, original=doc)
    if doc.kind == "sale" and doc.customer_id:
        cust = Customer.objects.select_for_update().get(pk=doc.customer_id, shop_id=user.shop_id)
        adv_paid = sum((p.amount for p in doc.payments.all() if p.method == "advance"), ZERO)
        if adv_paid > ZERO:
            cust.advance_balance += adv_paid
        cust.loyalty_points = max(0, cust.loyalty_points + doc.points_redeemed - doc.points_earned)
        cust.save(update_fields=["advance_balance", "loyalty_points"])
    doc.voided = True
    if reason:
        doc.notes = (f"[VOID: {reason}] " + doc.notes)[:300]
    doc.save(update_fields=["voided", "notes"])
    DayAudit.objects.create(shop_id=user.shop_id, day=day, action="void", reason=f"Voided {doc.kind} #{str(doc.pk)[:8]}" + (f": {reason}" if reason else ""), actor=user)
    return doc


@transaction.atomic
def post_customer_return(user, data):
    """Record a standalone or invoice-linked customer return as either Restock (+stock) or Waste (logged in Wastage, shelf stock unchanged)."""
    lock_shop(user.shop_id)
    prior = (
        Document.objects.filter(shop_id=user.shop_id, pk=data["id"], kind="sale_return")
        .select_related("customer", "day")
        .prefetch_related("lines", "payments")
        .first()
    )
    if prior:
        p_line = prior.lines.first()
        if not p_line or p_line.item_id != data["item_id"] or p_line.quantity != data["quantity"]:
            raise ValidationError("Return ID conflict; refresh history.")
        disp = "waste" if (prior.notes or "").startswith("[WASTE") else "restock"
        return prior, disp, None

    day = ensure_day(user.shop_id)
    item = Item.objects.select_for_update().filter(shop_id=user.shop_id, pk=data["item_id"]).first()
    if not item:
        raise ValidationError("Product not found.")
    qty = data["quantity"]
    quantity_ok(item, qty)

    original = None
    customer = None
    if data.get("original_id"):
        original = Document.objects.select_for_update().filter(
            shop_id=user.shop_id, pk=data["original_id"], voided=False, kind="sale"
        ).first()
        if not original:
            raise ValidationError("Original sale bill not found.")
        prior_sale_line = original.lines.filter(item=item).first()
        returned_so_far = (
            Line.objects.filter(
                document__shop_id=user.shop_id,
                document__original=original,
                document__voided=False,
                item=item,
            ).aggregate(q=Sum("quantity"))["q"]
            or ZERO
        )
        if not prior_sale_line or returned_so_far + qty > prior_sale_line.quantity:
            raise ValidationError("Return exceeds original sold quantity.")
        customer = original.customer
        unit_price = prior_sale_line.price
        cost_basis = prior_sale_line.unit_cost
    else:
        if not item.is_active:
            raise ValidationError("Inactive product.")
        if data.get("customer_id"):
            customer = Customer.objects.select_for_update().filter(
                shop_id=user.shop_id, pk=data["customer_id"], active=True
            ).first()
            if not customer:
                raise ValidationError("Customer not found.")
        unit_price = data["refund_price"] if data.get("refund_price") is not None else item.selling_price
        bal = Balance.objects.filter(shop_id=user.shop_id, item=item).first()
        cost_basis = bal.average_cost if (bal and bal.quantity > ZERO and bal.average_cost > ZERO) else item.cost_price

    disposition = data["disposition"]
    wt = None
    if disposition == "waste":
        if data.get("wastage_type_id"):
            wt = WastageType.objects.filter(pk=data["wastage_type_id"], is_active=True).first()
            if not wt:
                raise ValidationError("Invalid wastage reason.")
        else:
            wt = (
                WastageType.objects.filter(name__icontains="pressing", is_active=True).first()
                or WastageType.objects.filter(is_active=True).first()
                or WastageType.objects.get_or_create(name="Customer return spoilage", defaults={"is_active": True})[0]
            )

    user_note = (data.get("notes") or "").strip()
    tag = "[RESTOCK]" if disposition == "restock" else f"[WASTE: {wt.name}]"
    full_notes = f"{tag} {user_note}".strip()[:300]
    line_total = money(qty * unit_price)

    doc = Document.objects.create(
        id=data["id"],
        shop_id=user.shop_id,
        day=day,
        actor=user,
        customer=customer,
        original=original,
        kind="sale_return",
        source="manual",
        number=f"RET-{str(data['id'])[:8].upper()}",
        subtotal=line_total,
        total=line_total,
        notes=full_notes,
    )

    ret_unit_cost = move(
        user,
        item,
        qty,
        "sale_return",
        doc.pk,
        cost=cost_basis,
        reason=full_notes,
        initialize=True,
        day=day,
        original=original,
    )
    ret_cost_total = exact_cost(user, item, "sale_return", doc.pk)
    Line.objects.create(
        document=doc,
        item=item,
        name=item.name_en,
        unit=item.unit,
        quantity=qty,
        price=unit_price,
        unit_cost=ret_unit_cost,
        total=line_total,
        cost_total=ret_cost_total,
    )

    wastage_id = None
    if disposition == "waste":
        alloc = (
            BatchAllocation.objects.filter(
                movement__shop_id=user.shop_id,
                movement__item=item,
                movement__kind="sale_return",
                movement__reference=str(doc.pk),
                quantity__gt=0,
            )
            .order_by("-pk")
            .first()
        )
        w_unit_cost = ret_unit_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        w_entry = Wastage.objects.create(
            id=uuid4(),
            shop_id=user.shop_id,
            item=item,
            wastage_type=wt,
            weight_kg=qty,
            weight_source=Wastage.Source.MANUAL,
            cost_per_unit=w_unit_cost,
            total_cost=money(qty * w_unit_cost),
            entered_by=user,
            business_day=day,
        )
        move(
            user,
            item,
            -qty,
            "wastage",
            w_entry.pk,
            reason=f"Customer return #{str(doc.pk)[:8]} · {wt.name}",
            day=day,
            preferred_batch_id=alloc.batch_id if alloc else None,
        )
        audit(user, "create", "wastage", w_entry.pk)
        wastage_id = str(w_entry.pk)

    refund_method = data.get("refund_method") or "none"
    if refund_method != "none" and doc.total > ZERO:
        Payment.objects.create(
            shop_id=user.shop_id,
            document=doc,
            amount=doc.total,
            day=day,
            method=refund_method,
            reference=f"Customer return ({disposition})",
            actor=user,
        )

    audit(user, "create", f"return_{disposition}", doc.pk)
    DayAudit.objects.create(
        shop_id=user.shop_id,
        day=day,
        action=f"return_{disposition}",
        reason=f"Return #{str(doc.pk)[:8]} ({item.name_en} × {qty} -> {disposition})",
        actor=user,
    )
    return doc, disposition, wastage_id

def _party_due_snapshot(shop_id, doc_kind, party_filter, exclude_doc_id=None):
    qs = Document.objects.filter(shop_id=shop_id, kind=doc_kind, voided=False, **party_filter).select_related("day").prefetch_related("payments", "returns").order_by("created_at", "pk")
    if exclude_doc_id:
        qs = qs.exclude(pk=exclude_doc_id)
    total_due = ZERO
    unpaid = []
    oldest_date = None
    for d in qs:
        paid = sum((p.amount for p in d.payments.all()), ZERO)
        ret = sum((r.total for r in d.returns.all() if not r.voided), ZERO)
        bal = d.total - paid - ret
        if bal > ZERO:
            total_due += bal
            unpaid.append((d, bal))
            if oldest_date is None:
                oldest_date = d.day.date if d.day_id else timezone.localdate(d.created_at)
    return total_due, unpaid, oldest_date


def customer_due_snapshot(shop_id, customer_id, exclude_doc_id=None):
    return _party_due_snapshot(shop_id, "sale", {"customer_id": customer_id}, exclude_doc_id=exclude_doc_id)


def supplier_due_snapshot(shop_id, supplier_id, exclude_doc_id=None):
    return _party_due_snapshot(shop_id, "purchase", {"supplier_id": supplier_id}, exclude_doc_id=exclude_doc_id)


def _settle_party_dues(user, model_cls, party_id, data, *, doc_kind, party_filter, ref_tag, not_found_msg, out_key):
    lock_shop(user.shop_id)
    party = model_cls.objects.select_for_update().filter(shop_id=user.shop_id, pk=party_id).first()
    if not party:
        raise ValidationError(not_found_msg)
    ref_prefix = f"{ref_tag}:{data['id']}"
    prior = list(Payment.objects.filter(shop_id=user.shop_id, reference__startswith=ref_prefix))
    prior_adv = list(CustomerAdvance.objects.filter(shop_id=user.shop_id, reference__startswith=ref_prefix)) if model_cls is Customer else []
    if prior or prior_adv:
        prior_total = sum((p.amount for p in prior), ZERO) + sum((a.amount for a in prior_adv), ZERO)
        prior_method = prior[0].method if prior else prior_adv[0].method
        if prior_total != data["amount"] or prior_method != data["method"]:
            raise ValidationError("Payment ID conflict.")
        bal_after = _party_due_snapshot(user.shop_id, doc_kind, party_filter)[0]
        adv_amt = sum((a.amount for a in prior_adv), ZERO)
        return {out_key: str(prior_total), "invoices_settled": len(prior), "remaining_due": str(bal_after), "advance_added": str(adv_amt)}
    day = ensure_day(user.shop_id)
    total_due, unpaid, _ = _party_due_snapshot(user.shop_id, doc_kind, party_filter)
    allow_adv = bool(data.get("allow_advance")) and model_cls is Customer
    if data["amount"] > total_due and not allow_adv:
        raise ValidationError(f"Amount ₹{data['amount']} exceeds open balance ₹{total_due}.")
    remaining = min(data["amount"], total_due)
    excess = max(ZERO, data["amount"] - total_due)
    user_ref = (data.get("reference") or "").strip()
    ref_val = f"{ref_prefix}|{user_ref}"[:100] if user_ref else ref_prefix
    created = 0
    for doc, doc_bal in unpaid:
        if remaining <= ZERO:
            break
        take = min(remaining, doc_bal)
        Payment.objects.create(shop_id=user.shop_id, document=doc, amount=take, day=day, method=data["method"], reference=ref_val, actor=user)
        remaining -= take
        created += 1
    if excess > ZERO and allow_adv:
        CustomerAdvance.objects.create(shop_id=user.shop_id, customer=party, day=day, amount=excess, method=data["method"], reference=ref_val, actor=user)
        party.advance_balance += excess
        party.save(update_fields=["advance_balance"])
    return {out_key: str(data["amount"]), "invoices_settled": created, "remaining_due": str(max(ZERO, total_due - data["amount"])), "advance_added": str(excess)}


@transaction.atomic
def collect_customer_payment(user, customer_id, data):
    return _settle_party_dues(
        user, Customer, customer_id, data,
        doc_kind="sale", party_filter={"customer_id": customer_id},
        ref_tag="khata", not_found_msg="Customer not found.", out_key="collected",
    )


@transaction.atomic
def pay_supplier_dues(user, supplier_id, data):
    return _settle_party_dues(
        user, Supplier, supplier_id, data,
        doc_kind="purchase", party_filter={"supplier_id": supplier_id},
        ref_tag="suppay", not_found_msg="Supplier not found.", out_key="paid",
    )

@transaction.atomic
def pay(user,data):
    lock_shop(user.shop_id)
    day=ensure_day(user.shop_id)
    doc = Document.objects.select_for_update().filter(shop_id=user.shop_id,pk=data.pop("document_id"),voided=False,kind__in=["purchase","sale"]).first()
    if not doc: raise ValidationError("Invoice not found.")
    paid = doc.payments.aggregate(s=Sum("amount"))["s"] or ZERO
    returns = doc.returns.filter(voided=False).aggregate(s=Sum("total"))["s"] or ZERO
    if paid+data["amount"]>doc.total-returns: raise ValidationError("Payment exceeds remaining balance.")
    return Payment.objects.create(shop_id=user.shop_id,document=doc,actor=user,day=day,**data)
