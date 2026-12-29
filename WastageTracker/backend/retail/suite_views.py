"""Modular business suite APIs: voiding, cashbook, analytics scorecard, bulk markup, exports, and staff tasks."""
import csv
import io
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db import IntegrityError, transaction
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Max, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from common.dates import local_day_bounds
from common.tenancy import OwnerOnly, ShopScopedQuerysetMixin
from tracking.models import Item, Wastage
from .day_service import lock_shop
from .models import (
    Balance,
    BusinessDay,
    Customer,
    CustomerAdvance,
    DayAudit,
    Document,
    Expense,
    Line,
    Movement,
    Payment,
    PriceHistory,
    ShopTask,
    StockBatch,
    Supplier,
)
from .price_schedule import apply_price_update
from .printing import barcode_stickers_html, cycle_count_sheet_html
from .serializers import DocumentSerializer, ShopTaskSerializer
from .services import ZERO, money, void_document
from .views import _pending_party_due, _safe_csv_cell, checked_write, validated


class DocumentVoidView(APIView):
    """Void an open-day invoice and atomically reverse inventory & customer points/advance."""
    permission_classes = [OwnerOnly]

    def post(self, request, pk):
        checked_write(request.user)
        reason = str(request.data.get("reason", "") or "").strip()[:200]
        doc = void_document(request.user, pk, reason=reason)
        return Response(DocumentSerializer(doc, context={"request": request}).data)


class CashbookView(APIView):
    """Running cash & digital money ledger including bank deposits, owner draws, and expense breakdown."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        shop = request.user.shop
        today = timezone.localdate()
        try:
            start = date.fromisoformat(request.query_params.get("date_from", today.replace(day=1).isoformat()))
            end = date.fromisoformat(request.query_params.get("date_to", today.isoformat()))
            if end < start or (end - start).days > 366:
                raise ValueError()
        except ValueError:
            raise ValidationError("Invalid date range.")
        start_dt, end_dt = local_day_bounds(start, end)

        pays = list(
            Payment.objects.filter(shop_id=shop.pk, document__voided=False)
            .filter(Q(day__date__range=(start, end)) | Q(day__isnull=True, created_at__gte=start_dt, created_at__lt=end_dt))
            .select_related("document__customer", "document__supplier")
            .order_by("-created_at")[:150]
        )
        exps = list(
            Expense.objects.filter(shop_id=shop.pk)
            .filter(Q(day__date__range=(start, end)) | Q(day__isnull=True, created_at__gte=start_dt, created_at__lt=end_dt))
            .order_by("-created_at")[:150]
        )
        advs = list(
            CustomerAdvance.objects.filter(shop_id=shop.pk)
            .filter(Q(day__date__range=(start, end)) | Q(day__isnull=True, created_at__gte=start_dt, created_at__lt=end_dt))
            .select_related("customer")
            .order_by("-created_at")[:150]
        )

        entries = []
        cash_in = digital_in = cash_out = digital_out = deposits_draws = ZERO
        exp_by_cat = {}
        for p in pays:
            kind = p.document.kind
            is_in = kind == "sale"
            m = (p.method or "cash").lower()
            if m == "advance":
                continue
            if is_in:
                if m == "cash": cash_in += p.amount
                else: digital_in += p.amount
            elif kind in ("purchase", "sale_return"):
                if m == "cash": cash_out += p.amount
                else: digital_out += p.amount
            who = p.document.customer.name if p.document.customer_id else (p.document.supplier.name if p.document.supplier_id else "Counter")
            entries.append({
                "id": f"pay-{p.pk}",
                "direction": "in" if is_in else "out",
                "title": f"{'Received' if is_in else ('Refund' if kind == 'sale_return' else 'Paid')} · {who}",
                "method": m.upper(),
                "category": kind,
                "amount": str(p.amount),
                "created_at": p.created_at.isoformat(),
            })

        for a in advs:
            m = (a.method or "cash").lower()
            if m == "cash": cash_in += a.amount
            else: digital_in += a.amount
            entries.append({
                "id": f"adv-{a.pk}",
                "direction": "in",
                "title": f"Advance Deposit · {a.customer.name}",
                "method": m.upper(),
                "category": "advance",
                "amount": str(a.amount),
                "created_at": a.created_at.isoformat(),
            })

        for e in exps:
            m = (e.method or "cash").lower()
            if e.entry_type == "expense":
                exp_by_cat[e.category] = exp_by_cat.get(e.category, ZERO) + e.amount
                if m == "cash": cash_out += e.amount
                else: digital_out += e.amount
            else:
                if m == "cash":
                    cash_out += e.amount
                    deposits_draws += e.amount
            entries.append({
                "id": f"exp-{e.pk}",
                "direction": "out",
                "title": f"{e.get_entry_type_display()}: {e.description}",
                "method": m.upper(),
                "category": e.category if e.entry_type == "expense" else e.entry_type,
                "amount": str(e.amount),
                "created_at": e.created_at.isoformat(),
            })

        entries.sort(key=lambda r: r["created_at"], reverse=True)
        q2 = lambda v: str(Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        closed_days = list(
            BusinessDay.objects.filter(shop_id=shop.pk, status="closed", date__range=(start, end))
            .order_by("-date")
            .values("date", "closing_cash_expected", "closing_cash_actual")[:30]
        )
        cum_var = sum(
            ((d["closing_cash_actual"] or ZERO) - (d["closing_cash_expected"] or ZERO))
            for d in closed_days
            if d["closing_cash_actual"] is not None and d["closing_cash_expected"] is not None
        )
        return Response({
            "date_from": str(start),
            "date_to": str(end),
            "cash_in": q2(cash_in),
            "digital_in": q2(digital_in),
            "cash_out": q2(cash_out),
            "digital_out": q2(digital_out),
            "net_cash_flow": q2(cash_in - cash_out),
            "deposits_and_draws": q2(deposits_draws),
            "cumulative_drawer_variance": q2(cum_var),
            "expense_by_category": [{"category": k, "total": q2(v)} for k, v in sorted(exp_by_cat.items(), key=lambda x: -x[1])],
            "entries": entries[:150],
        })


class AnalyticsSuiteView(APIView):
    """Comprehensive database-backed store analytics, hourly/weekday heatmaps, ABC/FSN velocity, and 0-100 health score."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        shop = request.user.shop
        try:
            days = int(request.query_params.get("days", "30"))
            if days < 1 or days > 365:
                raise ValueError()
        except ValueError:
            raise ValidationError("Invalid days parameter (1-365).")

        today = timezone.localdate()
        start = today - timedelta(days=days - 1)
        start_dt, end_dt = local_day_bounds(start, today)
        docs = Document.objects.filter(shop_id=shop.pk, voided=False).filter(
            Q(day__date__range=(start, today)) | Q(day__isnull=True, created_at__gte=start_dt, created_at__lt=end_dt)
        )
        sales_docs = list(docs.filter(kind="sale"))
        total_bills = len(sales_docs)
        total_sales_gross = sum((d.total for d in sales_docs), ZERO)
        avg_basket = (total_sales_gross / total_bills).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if total_bills else ZERO

        hourly = [{"hour": h, "bills": 0, "sales": ZERO} for h in range(24)]
        weekdays = [{"day": n, "bills": 0, "sales": ZERO} for n in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")]
        for d in sales_docs:
            lt = timezone.localtime(d.created_at)
            hourly[lt.hour]["bills"] += 1
            hourly[lt.hour]["sales"] += d.total
            wd = (d.day.date if d.day_id else lt.date()).weekday()
            weekdays[wd]["bills"] += 1
            weekdays[wd]["sales"] += d.total

        # Item & Category profitability + true net profit after wastage
        line_cost = ExpressionWrapper(F("quantity") * F("unit_cost"), output_field=DecimalField(max_digits=26, decimal_places=7))
        item_stats = {}
        for r in (
            Line.objects.filter(document__in=docs, document__kind__in=["sale", "sale_return"])
            .values("item_id", "item__name_en", "item__category", "item__unit", "document__kind")
            .annotate(
                qty=Sum("quantity"),
                rev=Sum("total"),
                cogs=Sum(Coalesce("cost_total", line_cost, output_field=DecimalField(max_digits=26, decimal_places=7))),
            )
        ):
            sign = Decimal("1") if r["document__kind"] == "sale" else Decimal("-1")
            st = item_stats.setdefault(r["item_id"], {
                "item_id": r["item_id"], "name": r["item__name_en"], "category": r["item__category"],
                "unit": r["item__unit"], "qty": ZERO, "rev": ZERO, "cogs": ZERO, "waste": ZERO,
            })
            st["qty"] += sign * (r["qty"] or ZERO)
            st["rev"] += sign * (r["rev"] or ZERO)
            st["cogs"] += sign * (r["cogs"] or ZERO)

        waste_rows = list(
            Wastage.objects.filter(shop_id=shop.pk)
            .filter(Q(business_day__date__range=(start, today)) | Q(business_day__isnull=True, created_at__gte=start_dt, created_at__lt=end_dt))
            .select_related("item", "wastage_type", "entered_by")
        )
        waste_total = ZERO
        waste_photos = 0
        waste_ocr = 0
        by_reason = {}
        by_staff = {}
        for w in waste_rows:
            waste_total += w.total_cost
            if w.photo_key: waste_photos += 1
            if w.weight_source != Wastage.Source.MANUAL: waste_ocr += 1
            rn = w.wastage_type.name
            by_reason[rn] = by_reason.get(rn, ZERO) + w.total_cost
            sn = w.entered_by.name if w.entered_by_id else "Staff"
            st_b = by_staff.setdefault(sn, {"name": sn, "entries": 0, "total": ZERO})
            st_b["entries"] += 1
            st_b["total"] += w.total_cost
            if w.item_id in item_stats:
                item_stats[w.item_id]["waste"] += w.total_cost

        cat_map = {}
        ranked_items = []
        for it_row in item_stats.values():
            gp = it_row["rev"] - it_row["cogs"]
            net_after_waste = gp - it_row["waste"]
            ranked_items.append({
                "item_id": it_row["item_id"],
                "name": it_row["name"],
                "category": it_row["category"],
                "unit": it_row["unit"],
                "qty_sold": str(it_row["qty"]),
                "revenue": str(money(it_row["rev"])),
                "gross_profit": str(money(gp)),
                "waste_cost": str(money(it_row["waste"])),
                "true_net_profit": str(money(net_after_waste)),
            })
            cm = cat_map.setdefault(it_row["category"], {"category": it_row["category"], "revenue": ZERO, "gross_profit": ZERO, "waste": ZERO, "stock_value": ZERO})
            cm["revenue"] += it_row["rev"]
            cm["gross_profit"] += gp
            cm["waste"] += it_row["waste"]

        bals = {b.item_id: b for b in Balance.objects.filter(shop_id=shop.pk).select_related("item")}
        active_items = list(Item.objects.filter(shop_id=shop.pk, is_active=True))
        zero_stock_count = 0
        total_stock_val = ZERO
        velocity_list = []
        for it in active_items:
            bal = bals.get(it.pk)
            qty = bal.quantity if bal else ZERO
            val = (qty * bal.average_cost) if bal else ZERO
            total_stock_val += val
            if qty <= ZERO:
                zero_stock_count += 1
            cm = cat_map.setdefault(it.category, {"category": it.category, "revenue": ZERO, "gross_profit": ZERO, "waste": ZERO, "stock_value": ZERO})
            cm["stock_value"] += val
            sold_q = item_stats.get(it.pk, {}).get("qty", ZERO)
            daily_rate = sold_q / Decimal(days)
            days_left = int((qty / daily_rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) if daily_rate > ZERO and qty > ZERO else None
            vel = "fast" if sold_q > ZERO and daily_rate >= Decimal("1") else ("slow" if sold_q > ZERO else "idle")
            if qty > ZERO or sold_q > ZERO:
                velocity_list.append({
                    "item_id": it.pk,
                    "name": it.name_en,
                    "unit": it.unit,
                    "stock_qty": str(qty),
                    "avg_daily_sale": str(daily_rate.quantize(Decimal("0.01"))),
                    "days_left": days_left,
                    "suggested_daily_stock": str((daily_rate * Decimal("1.1")).quantize(Decimal("0.01"))),
                    "velocity": vel,
                })

        # Period-over-period (this 7d vs previous 7d)
        cur7_start = today - timedelta(days=6)
        prev7_start = today - timedelta(days=13)
        prev7_end = today - timedelta(days=7)
        c_s, c_e = local_day_bounds(cur7_start, today)
        p_s, p_e = local_day_bounds(prev7_start, prev7_end)
        sales_this_7d = Document.objects.filter(shop_id=shop.pk, kind="sale", voided=False).filter(
            Q(day__date__range=(cur7_start, today)) | Q(day__isnull=True, created_at__gte=c_s, created_at__lt=c_e)
        ).aggregate(v=Sum("total"))["v"] or ZERO
        sales_prev_7d = Document.objects.filter(shop_id=shop.pk, kind="sale", voided=False).filter(
            Q(day__date__range=(prev7_start, prev7_end)) | Q(day__isnull=True, created_at__gte=p_s, created_at__lt=p_e)
        ).aggregate(v=Sum("total"))["v"] or ZERO
        growth_pct = ((sales_this_7d - sales_prev_7d) / sales_prev_7d * Decimal("100")).quantize(Decimal("0.1")) if sales_prev_7d > ZERO else None

        period_exp = Expense.objects.filter(shop_id=shop.pk, entry_type="expense").filter(
            Q(day__date__range=(start, today)) | Q(day__isnull=True, created_at__gte=start_dt, created_at__lt=end_dt)
        ).aggregate(v=Sum("amount"))["v"] or ZERO
        tot_rev = sum((x["rev"] for x in item_stats.values()), ZERO)
        tot_gp = sum((x["rev"] - x["cogs"] for x in item_stats.values()), ZERO)
        gm_ratio = (tot_gp / tot_rev) if tot_rev > ZERO else Decimal("0.20")
        daily_exp = period_exp / Decimal(days)
        break_even_daily = (daily_exp / gm_ratio).quantize(Decimal("0.01")) if gm_ratio > ZERO else ZERO

        rec_due = _pending_party_due(shop.pk, "sale")
        pay_due = _pending_party_due(shop.pk, "purchase")
        working_capital = total_stock_val + rec_due - pay_due

        # Real 0-100 Store Health Scorecard
        pers = getattr(shop, "personalization", None)
        waste_limit_pct = pers.monthly_waste_pct_limit if pers else Decimal("5.00")
        waste_pct = (waste_total / tot_rev * Decimal("100")) if tot_rev > ZERO else ZERO
        in_stock_pct = ((len(active_items) - zero_stock_count) / len(active_items) * 100) if active_items else 100
        below_cost_items = sum(1 for it in active_items if it.cost_price > ZERO and it.selling_price < it.cost_price)
        margin_score = max(0, 25 - below_cost_items * 5)
        stock_score = min(25, round(in_stock_pct * 0.25))
        waste_score = 25 if waste_pct <= waste_limit_pct else max(0, int(25 - float(waste_pct - waste_limit_pct) * 2))
        credit_score = 25 if (tot_rev <= ZERO or rec_due <= tot_rev * Decimal("0.3")) else 15
        health_score = margin_score + stock_score + waste_score + credit_score

        return Response({
            "days": days,
            "health_score": {
                "total": health_score,
                "margin_score": margin_score,
                "stock_score": stock_score,
                "waste_score": waste_score,
                "credit_score": credit_score,
                "waste_pct": str(waste_pct.quantize(Decimal("0.1"))),
                "waste_limit_pct": str(waste_limit_pct),
            },
            "summary": {
                "total_bills": total_bills,
                "avg_basket": str(avg_basket),
                "sales_this_7d": str(money(sales_this_7d)),
                "sales_prev_7d": str(money(sales_prev_7d)),
                "sales_growth_7d_pct": str(growth_pct) if growth_pct is not None else None,
                "break_even_daily_sales": str(break_even_daily),
                "working_capital": str(money(working_capital)),
                "zero_stock_count": zero_stock_count,
                "active_items_count": len(active_items),
            },
            "hourly_sales": [{"hour": h["hour"], "bills": h["bills"], "sales": str(money(h["sales"]))} for h in hourly],
            "weekday_sales": [{"day": w["day"], "bills": w["bills"], "sales": str(money(w["sales"]))} for w in weekdays],
            "top_by_net_profit": sorted(ranked_items, key=lambda r: Decimal(r["true_net_profit"]), reverse=True)[:15],
            "category_breakdown": [
                {"category": c["category"], "revenue": str(money(c["revenue"])), "gross_profit": str(money(c["gross_profit"])), "waste": str(money(c["waste"])), "stock_value": str(money(c["stock_value"]))}
                for c in sorted(cat_map.values(), key=lambda x: x["revenue"], reverse=True)
            ],
            "velocity": sorted(velocity_list, key=lambda x: (x["days_left"] is None, x["days_left"] or 9999))[:30],
            "wastage_analytics": {
                "entries": len(waste_rows),
                "total_cost": str(money(waste_total)),
                "photo_compliance_pct": round(waste_photos / len(waste_rows) * 100, 1) if waste_rows else 100,
                "ocr_usage_pct": round(waste_ocr / len(waste_rows) * 100, 1) if waste_rows else 0,
                "by_reason": [{"reason": k, "total": str(money(v))} for k, v in sorted(by_reason.items(), key=lambda x: -x[1])],
                "by_staff": [{"name": v["name"], "entries": v["entries"], "total": str(money(v["total"]))} for v in by_staff.values()],
            },
        })


class BulkCategoryMarkupView(APIView):
    """Preview or apply percentage/flat price changes across an entire product category."""
    permission_classes = [OwnerOnly]

    def post(self, request):
        checked_write(request.user)
        class Input(serializers.Serializer):
            category = serializers.CharField(max_length=32, default="all")
            mode = serializers.ChoiceField(choices=["pct", "flat"])
            value = serializers.DecimalField(max_digits=10, decimal_places=2)
            apply = serializers.BooleanField(default=False)
        d = validated(Input, request)
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            qs = Item.objects.select_for_update().filter(shop_id=request.user.shop_id, is_active=True, selling_price__gt=0)
            if d["category"] and d["category"] != "all":
                qs = qs.filter(category=d["category"])
            changes = []
            changed = 0
            for it in qs.order_by("name_en"):
                if d["mode"] == "pct":
                    next_p = (it.selling_price * (Decimal("100") + d["value"]) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                else:
                    next_p = (it.selling_price + d["value"]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if next_p < ZERO:
                    next_p = ZERO
                changes.append({
                    "item_id": it.pk,
                    "name": it.name_en,
                    "old_price": str(it.selling_price),
                    "new_price": str(next_p),
                    "below_cost": it.cost_price > ZERO and next_p < it.cost_price,
                })
                if d["apply"] and apply_price_update(request.user.shop_id, it, selling_price=next_p, regular_price=it.regular_price, actor=request.user):
                    changed += 1
        return Response({"applied": d["apply"], "changed": changed, "preview_count": len(changes), "changes": changes[:100]})


class CycleCountSheetView(APIView):
    """Printable A4 offline cycle-count worksheet."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        shop = request.user.shop
        bals = {b.item_id: b.quantity for b in Balance.objects.filter(shop_id=shop.pk)}
        rows = [
            {"name": it.name_en, "category": it.category, "unit": it.unit, "expected": bals.get(it.pk, ZERO)}
            for it in Item.objects.filter(shop_id=shop.pk, is_active=True).order_by("category", "name_en")[:300]
        ]
        return Response({"count": len(rows), "html": cycle_count_sheet_html(shop.name, rows)})


class BarcodeStickersView(APIView):
    """Generate multi-up A4 Code 39 barcode sticker grid for loose/packed goods."""
    permission_classes = [OwnerOnly]

    def post(self, request):
        class Row(serializers.Serializer):
            item_id = serializers.IntegerField(min_value=1)
            copies = serializers.IntegerField(min_value=1, max_value=40, default=1)
        class Input(serializers.Serializer):
            items = Row(many=True, allow_empty=False, max_length=100)
        d = validated(Input, request)
        ids = [r["item_id"] for r in d["items"]]
        by_id = {i.pk: i for i in Item.objects.filter(shop_id=request.user.shop_id, pk__in=ids, is_active=True)}
        if len(by_id) != len(set(ids)):
            raise NotFound("Product not found.")
        entries = [(by_id[r["item_id"]], r["copies"]) for r in d["items"]]
        return Response({"html": barcode_stickers_html(request.user.shop.name, entries), "total_stickers": sum(r["copies"] for r in d["items"])})


class DataExportView(APIView):
    """Formula-safe CSV exports for items, customers, suppliers, stock batches, and expenses."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        kind = request.query_params.get("kind", "items")
        shop_id = request.user.shop_id
        buf = io.StringIO()
        w = csv.writer(buf)
        if kind == "items":
            w.writerow(["ID", "Name", "Tamil", "Category", "Unit", "Code", "Barcode", "Cost Price", "Regular Price", "Sell Price", "Min Stock"])
            for i in Item.objects.filter(shop_id=shop_id, is_active=True).order_by("name_en"):
                w.writerow([i.pk, _safe_csv_cell(i.name_en), _safe_csv_cell(i.name_ta), i.category, i.unit, _safe_csv_cell(i.code), _safe_csv_cell(i.barcode), i.cost_price, i.regular_price, i.selling_price, i.min_stock_threshold])
        elif kind == "customers":
            w.writerow(["ID", "Name", "Phone", "Type", "Credit Limit", "Credit Frozen", "Loyalty Points", "Advance Balance"])
            for c in Customer.objects.filter(shop_id=shop_id).order_by("name"):
                w.writerow([c.pk, _safe_csv_cell(c.name), _safe_csv_cell(c.phone), c.customer_type, c.credit_limit, c.credit_blocked, c.loyalty_points, c.advance_balance])
        elif kind == "suppliers":
            w.writerow(["ID", "Name", "Phone", "GSTIN", "Credit Terms (Days)"])
            for s in Supplier.objects.filter(shop_id=shop_id).order_by("name"):
                w.writerow([s.pk, _safe_csv_cell(s.name), _safe_csv_cell(s.phone), _safe_csv_cell(s.gst_number), s.payment_terms_days])
        elif kind == "stock":
            w.writerow(["Item", "Unit", "Stock Quantity", "Average Cost"])
            for b in Balance.objects.filter(shop_id=shop_id).select_related("item").order_by("item__name_en"):
                w.writerow([_safe_csv_cell(b.item.name_en), b.item.unit, b.quantity, b.average_cost])
        elif kind == "expenses":
            w.writerow(["Date", "Type", "Category", "Description", "Method", "Amount"])
            for e in Expense.objects.filter(shop_id=shop_id).order_by("-created_at")[:500]:
                w.writerow([timezone.localdate(e.created_at), e.entry_type, e.category, _safe_csv_cell(e.description), e.method, e.amount])
        else:
            raise ValidationError("Invalid export kind.")
        return Response({"kind": kind, "csv": buf.getvalue()})


class SupplierCostCompareView(APIView):
    """Compare buy prices paid across suppliers for each purchased item."""
    permission_classes = [OwnerOnly]

    def get(self, request):
        shop_id = request.user.shop_id
        qs = Line.objects.filter(
            document__shop_id=shop_id, document__kind="purchase", document__voided=False, document__supplier__isnull=False
        ).select_related("item", "document__supplier").order_by("-document__created_at")
        item_id = request.query_params.get("item_id")
        if item_id:
            try: qs = qs.filter(item_id=int(item_id))
            except ValueError: raise ValidationError("Invalid item_id.")
        seen = {}
        for l in qs[:300]:
            key = (l.item_id, l.document.supplier_id)
            if key not in seen:
                seen[key] = {
                    "item_id": l.item_id,
                    "item_name": l.item.name_en,
                    "unit": l.item.unit,
                    "supplier_id": l.document.supplier_id,
                    "supplier_name": l.document.supplier.name,
                    "last_rate": str(l.price),
                    "last_date": str(timezone.localdate(l.document.created_at)),
                }
        rows = sorted(seen.values(), key=lambda r: (r["item_name"], Decimal(r["last_rate"])))
        return Response({"rows": rows})


class ShopTasksViewSet(ShopScopedQuerysetMixin, mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Daily shop checklist tasks shared between owner and staff helpers."""
    queryset = ShopTask.objects.select_related("assigned_to", "completed_by", "created_by")
    serializer_class = ShopTaskSerializer

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve", "toggle") else [OwnerOnly()]

    def perform_create(self, serializer):
        uid = serializer.validated_data.get("assigned_to")
        if uid and uid.shop_id != self.request.user.shop_id:
            raise ValidationError("Staff helper not found.")
        serializer.save(shop_id=self.request.user.shop_id, created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def toggle(self, request, pk=None):
        task = self.get_object()
        if task.status == "pending":
            task.status = "done"
            task.completed_by = request.user
            task.completed_at = timezone.now()
        else:
            task.status = "pending"
            task.completed_by = None
            task.completed_at = None
        task.save(update_fields=["status", "completed_by", "completed_at"])
        return Response(self.get_serializer(task).data)


class AutoSkuBarcodeView(APIView):
    """Assign a shop-unique SKU code and 13-digit internal barcode if missing."""
    permission_classes = [OwnerOnly]

    def post(self, request, item_id):
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            item = Item.objects.select_for_update().filter(shop_id=request.user.shop_id, pk=item_id).first()
            if not item:
                raise NotFound("Product not found.")
            if not item.code:
                cand = f"SKU{request.user.shop_id:02d}{item.pk:04d}"
                if Item.objects.filter(shop_id=request.user.shop_id, code=cand).exclude(pk=item.pk).exists():
                    cand = f"SKU{request.user.shop_id:02d}{item.pk:04d}X"
                item.code = cand
            if not item.barcode:
                cand_b = f"200{request.user.shop_id:03d}{item.pk:07d}"[:13]
                if Item.objects.filter(shop_id=request.user.shop_id, barcode=cand_b).exclude(pk=item.pk).exists():
                    cand_b = f"290{request.user.shop_id:03d}{item.pk:07d}"[:13]
                item.barcode = cand_b
            item.save(update_fields=["code", "barcode"])
        return Response({"id": item.pk, "code": item.code, "barcode": item.barcode})


class LooseSkuCreateView(APIView):
    """Create a linked loose retail SKU from a bulk/sack/box product cleanly."""
    permission_classes = [OwnerOnly]

    def post(self, request, item_id):
        class Input(serializers.Serializer):
            name_en = serializers.CharField(max_length=100)
            target_unit = serializers.ChoiceField(choices=Item.Unit.choices, default="kg")
            conversion_factor = serializers.DecimalField(max_digits=12, decimal_places=4, min_value=Decimal("0.01"))
            selling_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0"), required=False, default=Decimal("0"))
        d = validated(Input, request)
        with transaction.atomic():
            lock_shop(request.user.shop_id)
            src = Item.objects.select_for_update().filter(shop_id=request.user.shop_id, pk=item_id).first()
            if not src:
                raise NotFound("Source product not found.")
            src.base_unit = d["target_unit"]
            src.conversion_factor = d["conversion_factor"]
            src.save(update_fields=["base_unit", "conversion_factor"])
            unit_cost = (src.cost_price / d["conversion_factor"]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if src.cost_price > ZERO else ZERO
            try:
                child = Item.objects.create(
                    shop_id=request.user.shop_id,
                    name_en=d["name_en"].strip(),
                    name_ta=src.name_ta,
                    category=src.category,
                    unit=d["target_unit"],
                    cost_price=unit_cost,
                    selling_price=d["selling_price"],
                    regular_price=d["selling_price"],
                    icon_key=src.icon_key,
                )
            except IntegrityError:
                raise ValidationError("A product with this name already exists.")
        return Response({"source_id": src.pk, "child_id": child.pk, "name_en": child.name_en, "unit": child.unit, "cost_price": str(child.cost_price)}, status=201)
