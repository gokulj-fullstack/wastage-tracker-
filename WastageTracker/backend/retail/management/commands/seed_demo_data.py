"""Seed 14 days of realistic Indian vegetable & fruit shop activity without deleting existing data."""
from datetime import datetime, time, timedelta
from decimal import Decimal
from uuid import uuid4
import random

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Shop, ShopPersonalization, User
from tracking.catalogue import seed_shop
from tracking.models import Item, Wastage, WastageType
from retail.models import (
    Balance, BusinessDay, Customer, CustomerAdvance, Device, Document, Expense,
    Line, Payment, PriceTier, Quotation, QuotationLine, ScheduledPrice, ShopTask,
    StockBatch, Supplier,
)
from retail.services import move, exact_cost, wastage_move, money
from retail.day_service import ensure_day, inventory_snapshot, close_day, lock_shop


DEMO_PRODUCTS = [
    # (name_en, code, buy_price, sell_price, daily_stock_kg, daily_sold_kg, daily_waste_kg)
    ("Tomato", "VEG01", Decimal("24.00"), Decimal("36.00"), Decimal("30.000"), Decimal("24.000"), Decimal("1.800")),
    ("Onion", "VEG02", Decimal("28.00"), Decimal("40.00"), Decimal("40.000"), Decimal("32.000"), Decimal("1.200")),
    ("Potato", "VEG03", Decimal("22.00"), Decimal("34.00"), Decimal("35.000"), Decimal("28.000"), Decimal("0.900")),
    ("Carrot", "VEG04", Decimal("38.00"), Decimal("55.00"), Decimal("18.000"), Decimal("14.000"), Decimal("0.750")),
    ("Brinjal", "VEG05", Decimal("30.00"), Decimal("46.00"), Decimal("16.000"), Decimal("12.000"), Decimal("0.850")),
    ("Okra", "VEG06", Decimal("34.00"), Decimal("50.00"), Decimal("15.000"), Decimal("11.500"), Decimal("0.900")),
    ("Green chilli", "VEG07", Decimal("45.00"), Decimal("70.00"), Decimal("8.000"), Decimal("6.000"), Decimal("0.400")),
    ("Cucumber", "VEG08", Decimal("20.00"), Decimal("32.00"), Decimal("20.000"), Decimal("16.000"), Decimal("0.800")),
    ("Coriander", "LEAF01", Decimal("18.00"), Decimal("30.00"), Decimal("10.000"), Decimal("7.500"), Decimal("0.950")),
    ("Apple", "FRT01", Decimal("110.00"), Decimal("150.00"), Decimal("20.000"), Decimal("15.000"), Decimal("0.600")),
    ("Banana", "FRT02", Decimal("35.00"), Decimal("52.00"), Decimal("28.000"), Decimal("22.000"), Decimal("1.500")),
    ("Orange", "FRT03", Decimal("65.00"), Decimal("92.00"), Decimal("18.000"), Decimal("14.000"), Decimal("0.700")),
    ("Pomegranate", "FRT04", Decimal("125.00"), Decimal("170.00"), Decimal("12.000"), Decimal("9.000"), Decimal("0.450")),
    ("Watermelon", "FRT05", Decimal("16.00"), Decimal("26.00"), Decimal("35.000"), Decimal("28.000"), Decimal("1.200")),
    ("Coconut", "FRT06", Decimal("22.00"), Decimal("35.00"), Decimal("40"), Decimal("30"), Decimal("1")),
]


class Command(BaseCommand):
    help = "Add 14 days of realistic vegetables & fruits shop data (non-destructive)."

    def add_arguments(self, parser):
        parser.add_argument("--shop-id", type=int, default=1)
        parser.add_argument("--days", type=int, default=14)
        parser.add_argument("--fill-empty", action="store_true", help="Populate all empty business suite sections non-destructively.")
        parser.add_argument("--all-shops", action="store_true", help="Apply across all active shops.")

    def _fill_shop_empty_sections(self, shop):
        owner = User.objects.filter(shop=shop, role="owner", is_active=True).first()
        if not owner:
            return
        seed_shop(shop)
        staff = User.objects.filter(shop=shop, role="staff", is_active=True).first()
        today = timezone.localdate()
        tz = timezone.get_current_timezone()
        is_super = any(c in ("supermarket", "kirana_general", "rice_provision") for c in shop.industry_codes())

        with transaction.atomic():
            lock_shop(shop.pk)
            day = ensure_day(shop.pk)

            # 1. Shop profile & loyalty defaults (only if empty)
            shop_upd = []
            if not shop.phone:
                shop.phone = "+91 98765 43210"; shop_upd.append("phone")
            if not shop.address:
                shop.address = "24 Bazaar Market Street, Tamil Nadu"; shop_upd.append("address")
            if not shop.gst_number:
                shop.gst_number = "33AABCU9603R1ZM"; shop_upd.append("gst_number")
            if not shop.receipt_footer:
                shop.receipt_footer = "Thank you for shopping with us! Visit again."; shop_upd.append("receipt_footer")
            if shop_upd:
                shop.save(update_fields=shop_upd)
            pers, _ = ShopPersonalization.objects.get_or_create(shop=shop)
            if not pers.loyalty_enabled:
                pers.loyalty_enabled = True
                pers.loyalty_earn_per_100 = 2
                pers.save(update_fields=["loyalty_enabled", "loyalty_earn_per_100"])

            # 2. Enrich unpriced products with MRP (regular_price), sell price, SKU, barcode, & thresholds
            PRESETS = [
                ("Tomato", Decimal("24"), Decimal("44"), Decimal("36"), Decimal("10")),
                ("Onion", Decimal("28"), Decimal("48"), Decimal("40"), Decimal("12")),
                ("Potato", Decimal("22"), Decimal("40"), Decimal("34"), Decimal("12")),
                ("Carrot", Decimal("38"), Decimal("65"), Decimal("55"), Decimal("6")),
                ("Brinjal", Decimal("30"), Decimal("52"), Decimal("46"), Decimal("5")),
                ("Okra", Decimal("34"), Decimal("58"), Decimal("50"), Decimal("5")),
                ("Green chilli", Decimal("45"), Decimal("80"), Decimal("70"), Decimal("3")),
                ("Cucumber", Decimal("20"), Decimal("38"), Decimal("32"), Decimal("6")),
                ("Coriander", Decimal("18"), Decimal("35"), Decimal("28"), Decimal("4")),
                ("Apple", Decimal("110"), Decimal("165"), Decimal("150"), Decimal("6")),
                ("Banana", Decimal("35"), Decimal("60"), Decimal("52"), Decimal("8")),
                ("Orange", Decimal("65"), Decimal("105"), Decimal("92"), Decimal("6")),
                ("Pomegranate", Decimal("125"), Decimal("190"), Decimal("170"), Decimal("4")),
                ("Watermelon", Decimal("16"), Decimal("32"), Decimal("26"), Decimal("8")),
                ("Coconut", Decimal("22"), Decimal("40"), Decimal("35"), Decimal("15")),
                ("Basmati Rice", Decimal("95"), Decimal("135"), Decimal("120"), Decimal("10")),
                ("Ponni Rice", Decimal("52"), Decimal("72"), Decimal("64"), Decimal("15")),
                ("Toor Dal", Decimal("125"), Decimal("168"), Decimal("152"), Decimal("8")),
                ("Moong Dal", Decimal("110"), Decimal("145"), Decimal("132"), Decimal("6")),
                ("Sunflower Oil", Decimal("118"), Decimal("155"), Decimal("138"), Decimal("8")),
                ("Sugar", Decimal("38"), Decimal("48"), Decimal("44"), Decimal("10")),
                ("Salt", Decimal("18"), Decimal("25"), Decimal("22"), Decimal("12")),
                ("Wheat Flour", Decimal("42"), Decimal("58"), Decimal("50"), Decimal("10")),
                ("Milk", Decimal("26"), Decimal("32"), Decimal("30"), Decimal("12")),
                ("Curd", Decimal("28"), Decimal("38"), Decimal("35"), Decimal("8")),
                ("Bread", Decimal("36"), Decimal("48"), Decimal("45"), Decimal("6")),
                ("Bath Soap", Decimal("32"), Decimal("45"), Decimal("40"), Decimal("10")),
                ("Detergent Powder", Decimal("92"), Decimal("125"), Decimal("112"), Decimal("5")),
                ("Tea Powder", Decimal("195"), Decimal("255"), Decimal("230"), Decimal("4")),
                ("Turmeric Powder", Decimal("42"), Decimal("65"), Decimal("56"), Decimal("5")),
            ]
            active_items = list(Item.objects.filter(shop=shop, is_active=True).order_by("id"))
            preset_map = {n.lower(): vals for n, *vals in PRESETS}
            priced_items = []
            for idx, it in enumerate(active_items):
                changed = []
                p = preset_map.get(it.name_en.lower())
                if p and it.selling_price <= 0:
                    c_p, r_p, s_p, thr = p
                    it.cost_price = c_p; it.regular_price = r_p; it.selling_price = s_p; it.min_stock_threshold = thr
                    changed.extend(["cost_price", "regular_price", "selling_price", "min_stock_threshold"])
                elif p and it.regular_price <= 0:
                    it.regular_price = max(p[1], it.selling_price + Decimal("6.00"))
                    changed.append("regular_price")
                elif idx < 25 and it.selling_price <= 0:
                    base = Decimal("50.00") if it.category in ("grain", "spice", "dry_fruit") else Decimal("35.00")
                    it.cost_price = (base * Decimal("0.75")).quantize(Decimal("0.01"))
                    it.regular_price = (base * Decimal("1.15")).quantize(Decimal("0.01"))
                    it.selling_price = base
                    if it.min_stock_threshold <= 0:
                        it.min_stock_threshold = Decimal("5") if it.unit in Item.WHOLE_UNITS else Decimal("5.000")
                    changed.extend(["cost_price", "regular_price", "selling_price", "min_stock_threshold"])
                elif it.selling_price > 0 and it.regular_price <= 0:
                    it.regular_price = it.selling_price + Decimal("8.00")
                    changed.append("regular_price")
                if not it.code and idx < 40:
                    it.code = f"SKU{shop.pk:02d}{idx + 1:03d}"
                    changed.append("code")
                if not it.barcode and idx < 40:
                    it.barcode = f"890{shop.pk:03d}{it.pk:07d}"[:13]
                    changed.append("barcode")
                if it.selling_price > 0 and it.min_stock_threshold <= 0 and idx < 20:
                    it.min_stock_threshold = Decimal("8") if it.unit in Item.WHOLE_UNITS else Decimal("8.000")
                    changed.append("min_stock_threshold")
                if changed:
                    it.save(update_fields=list(dict.fromkeys(changed)))
                if it.selling_price > 0:
                    priced_items.append(it)

            # Give one item low margin for Profit Alerts demo if none exists
            if len(priced_items) >= 4:
                alert_it = priced_items[3]
                if alert_it.cost_price >= alert_it.selling_price or alert_it.selling_price - alert_it.cost_price > alert_it.selling_price * Decimal("0.04"):
                    if not Document.objects.filter(shop=shop, day=day, lines__item=alert_it).exists():
                        alert_it.cost_price = alert_it.selling_price - Decimal("1.00")
                        alert_it.save(update_fields=["cost_price"])

            # Ensure wholesale PriceTiers on first 3 priced items if none exist
            if not PriceTier.objects.filter(shop=shop).exists() and len(priced_items) >= 3:
                for it in priced_items[:3]:
                    PriceTier.objects.create(shop=shop, item=it, min_quantity=Decimal("5"), unit_price=max(Decimal("1.00"), it.selling_price - Decimal("4.00")), label="Wholesale 5+")
                    PriceTier.objects.create(shop=shop, item=it, min_quantity=Decimal("20"), unit_price=max(Decimal("1.00"), it.selling_price - Decimal("8.00")), label="Bulk 20+")

            # 3. Suppliers, Purchase Bills (rate comparison) & Purchase Order
            if not Supplier.objects.filter(shop=shop).exists() and len(priced_items) >= 4:
                s1 = Supplier.objects.create(shop=shop, name="Kaveri Agro Wholesale", phone="+91 98401 11223", address="Koyambedu Market Block B", gst_number="33KAVRI1234A1Z9", payment_terms_days=15, notes="Morning 6 AM mandi delivery")
                s2 = Supplier.objects.create(shop=shop, name="Annapurna Mills & Traders", phone="+91 98402 33445", address="Anna Nagar Industrial Area", gst_number="33ANNAP5678B1Z2", payment_terms_days=7, notes="Weekly bill settlement")
                s3 = Supplier.objects.create(shop=shop, name="Sri Murugan Farm Fresh", phone="+91 98403 77889", address="Pollachi Highway", payment_terms_days=30)

                # Purchase bill 1 (18 days ago -> OVERDUE since terms=15) on s1 (with near-expiry batch!)
                p1_items = priced_items[:4]
                pur1 = Document.objects.create(shop=shop, supplier=s1, actor=owner, kind="purchase", number=f"PUR-{shop.pk}-101")
                p1_tot = Decimal("0.00")
                for j, it in enumerate(p1_items):
                    q = Decimal("20") if it.unit in Item.WHOLE_UNITS else Decimal("25.000")
                    c = it.cost_price if it.cost_price > 0 else Decimal("30.00")
                    exp_dt = today + timedelta(days=1 if j == 0 else (2 if j == 1 else 25))
                    uc = move(owner, it, q, "purchase", pur1.pk, cost=c, initialize=True, day=day, expiry=exp_dt)
                    lt = money(q * c)
                    Line.objects.create(document=pur1, item=it, name=it.name_en, unit=it.unit, quantity=q, price=c, unit_cost=uc, total=lt, cost_total=exact_cost(owner, it, "purchase", pur1.pk))
                    p1_tot += lt
                pur1.subtotal = p1_tot; pur1.total = p1_tot; pur1.save(update_fields=["subtotal", "total"])
                Document.objects.filter(pk=pur1.pk).update(created_at=timezone.make_aware(datetime.combine(today - timedelta(days=18), time(7, 30)), tz))
                Payment.objects.create(shop=shop, document=pur1, amount=money(p1_tot * Decimal("0.4")), day=day, method="upi", reference="Part paid", actor=owner)

                # Purchase bill 2 (3 days ago, paid) on s2 with slightly different rates for Rate Comparison
                pur2 = Document.objects.create(shop=shop, supplier=s2, actor=owner, kind="purchase", number=f"PUR-{shop.pk}-102")
                p2_tot = Decimal("0.00")
                for j, it in enumerate(priced_items[:6]):
                    q = Decimal("12") if it.unit in Item.WHOLE_UNITS else Decimal("15.000")
                    c = max(Decimal("1.00"), (it.cost_price or Decimal("30.00")) + Decimal("2.00"))
                    uc = move(owner, it, q, "purchase", pur2.pk, cost=c, initialize=True, day=day, expiry=today + timedelta(days=45))
                    lt = money(q * c)
                    Line.objects.create(document=pur2, item=it, name=it.name_en, unit=it.unit, quantity=q, price=c, unit_cost=uc, total=lt, cost_total=exact_cost(owner, it, "purchase", pur2.pk))
                    p2_tot += lt
                pur2.subtotal = p2_tot; pur2.total = p2_tot; pur2.save(update_fields=["subtotal", "total"])
                Document.objects.filter(pk=pur2.pk).update(created_at=timezone.make_aware(datetime.combine(today - timedelta(days=3), time(9, 15)), tz))
                Payment.objects.create(shop=shop, document=pur2, amount=p2_tot, day=day, method="bank", reference="Settled", actor=owner)

                # Seed remaining top priced items so inventory & labels match cleanly (leave last 2 intentionally low stock!)
                for idx_rem, it in enumerate(priced_items[6:18]):
                    if Balance.objects.filter(shop=shop, item=it, quantity__gt=0).exists():
                        continue
                    q = Decimal("2") if idx_rem >= 10 else (Decimal("18") if it.unit in Item.WHOLE_UNITS else Decimal("20.000"))
                    c = it.cost_price if it.cost_price > 0 else Decimal("25.00")
                    move(owner, it, q, "adjustment", f"seed-init-{shop.pk}-{it.pk}", cost=c, reason="Opening inventory", initialize=True, day=day, expiry=today + timedelta(days=30 if idx_rem % 2 == 0 else 2))

                # Open Purchase Order (ready for 1-tap Convert in Stock -> Suppliers)
                po = Quotation.objects.create(shop=shop, order_kind="purchase", supplier=s3, customer_name=s3.name, notes="Weekly replenishment order", status="open", actor=owner)
                po_tot = Decimal("0.00")
                for it in priced_items[:2]:
                    lt = money(Decimal("10") * (it.cost_price or Decimal("30")))
                    QuotationLine.objects.create(quotation=po, item=it, name=it.name_en, unit=it.unit, quantity=Decimal("10"), price=it.cost_price or Decimal("30"), total=lt)
                    po_tot += lt
                po.total = po_tot; po.save(update_fields=["total"])

            # Ensure near-expiry dates exist even if purchases already existed
            if StockBatch.objects.filter(shop=shop, remaining__gt=0).exists() and not StockBatch.objects.filter(shop=shop, remaining__gt=0, expiry__isnull=False).exists():
                for idx_b, b in enumerate(StockBatch.objects.filter(shop=shop, remaining__gt=0).order_by("-id")[:6]):
                    b.expiry = today + timedelta(days=(idx_b % 3) + 1)
                    b.save(update_fields=["expiry"])

            # 4. Backfill Payments for existing paid historical sale documents that have 0 payments
            unpaid_legacy_sales = Document.objects.filter(shop=shop, kind="sale", voided=False, customer__isnull=True).exclude(payments__isnull=False)
            for idx_u, doc in enumerate(unpaid_legacy_sales):
                if doc.total > 0:
                    Payment.objects.create(shop=shop, document=doc, amount=doc.total, day=doc.day, method="cash" if idx_u % 2 == 0 else "upi", reference="Counter collection", actor=owner)

            # 5. Customers (Hotel, Regular, Wholesale, Retail), Khata Aging, Advance & Loyalty + Today Sales + Quotes
            if not Customer.objects.filter(shop=shop).exists() and len(priced_items) >= 3:
                c_hotel = Customer.objects.create(shop=shop, name="Anand Bhavan Hotel", phone="+91 98760 11111", address="Main Road Junction", customer_type="hotel", credit_limit=Decimal("15000.00"), loyalty_points=65)
                c_adv = Customer.objects.create(shop=shop, name="Sri Balaji Mess", phone="+91 98760 22222", address="Temple Street", customer_type="regular", credit_limit=Decimal("10000.00"), loyalty_points=45, advance_balance=Decimal("1000.00"))
                c_ws = Customer.objects.create(shop=shop, name="Kaveri Catering", phone="+91 98760 33333", address="Gandhi Nagar", customer_type="wholesale", credit_limit=Decimal("25000.00"), loyalty_points=120)
                c_ret = Customer.objects.create(shop=shop, name="Meena Household", phone="+91 98760 44444", customer_type="retail", loyalty_points=20)
                c_blk = Customer.objects.create(shop=shop, name="Raju Fast Food (Overdue)", phone="+91 98760 55555", customer_type="retail", credit_limit=Decimal("2000.00"), credit_blocked=True)

                # Cash advance deposit record so Cashbook + Today Cash Drawer match ₹1,000 advance
                CustomerAdvance.objects.create(shop=shop, customer=c_adv, day=day, amount=Decimal("1000.00"), method="cash", reference="Advance deposit", actor=owner)

                def make_sale(cust, days_ago, hr, pay_list, items_slice, qty_each):
                    created_dt = timezone.make_aware(datetime.combine(today - timedelta(days=days_ago), time(hr, 15)), tz)
                    d = Document.objects.create(shop=shop, day=day if days_ago == 0 else None, customer=cust, actor=owner, kind="sale", source="manual")
                    sub = Decimal("0.00")
                    for it in items_slice:
                        if Balance.objects.filter(shop=shop, item=it, quantity__gte=qty_each).exists():
                            uc = move(owner, it, -qty_each, "sale", d.pk, day=day)
                            lt = money(qty_each * it.selling_price)
                            Line.objects.create(document=d, item=it, name=it.name_en, unit=it.unit, quantity=qty_each, price=it.selling_price, unit_cost=uc, total=lt, cost_total=exact_cost(owner, it, "sale", d.pk))
                            sub += lt
                    if sub <= 0:
                        d.delete(); return
                    d.subtotal = sub; d.total = sub; d.save(update_fields=["subtotal", "total"])
                    Document.objects.filter(pk=d.pk).update(created_at=created_dt)
                    for m, amt in pay_list:
                        if amt > 0:
                            Payment.objects.create(shop=shop, document=d, amount=min(amt, sub), day=day if days_ago == 0 else None, method=m, actor=owner)

                it_a = priced_items[:2]
                make_sale(c_hotel, 18, 10, [("cash", Decimal("200.00"))], it_a, Decimal("5"))   # 16-30d overdue
                make_sale(c_ws, 10, 11, [], it_a, Decimal("4"))                               # 8-15d aging
                make_sale(c_ws, 4, 16, [("upi", Decimal("100.00"))], it_a, Decimal("3"))      # 0-7d aging
                make_sale(c_blk, 35, 19, [], priced_items[:1], Decimal("3"))                  # 30+d overdue
                # Today live bills (split Cash + UPI so Today Sales / Peak Hours / Dashboard show immediately!)
                make_sale(c_ret, 0, 9, [("cash", Decimal("120.00")), ("upi", Decimal("80.00"))], priced_items[:2], Decimal("3"))

                # Open Estimate & Held Cart in Stock -> Sell
                est = Quotation.objects.create(shop=shop, order_kind="sale", status="open", customer=c_hotel, notes="Morning kitchen requirement", actor=owner)
                est_tot = Decimal("0.00")
                for it in priced_items[:2]:
                    lt = money(Decimal("6") * it.selling_price)
                    QuotationLine.objects.create(quotation=est, item=it, name=it.name_en, unit=it.unit, quantity=Decimal("6"), price=it.selling_price, total=lt)
                    est_tot += lt
                est.total = est_tot; est.save(update_fields=["total"])

                held = Quotation.objects.create(shop=shop, order_kind="sale", status="held", customer=c_ret, notes="Customer stepped aside to add greens", actor=owner)
                h_tot = Decimal("0.00")
                for it in priced_items[:1]:
                    lt = money(Decimal("2") * it.selling_price)
                    QuotationLine.objects.create(quotation=held, item=it, name=it.name_en, unit=it.unit, quantity=Decimal("2"), price=it.selling_price, total=lt)
                    h_tot += lt
                held.total = h_tot; held.save(update_fields=["total"])

            # 6. Expenses (Categories, Recurring, Bank Deposit, Owner Draw)
            if not Expense.objects.filter(shop=shop).exists():
                Expense.objects.create(id=uuid4(), shop=shop, day=day, entry_type="expense", category="rent", is_recurring=True, description="Monthly Shop Rent", amount=Decimal("4500.00"), method="bank", actor=owner)
                Expense.objects.create(id=uuid4(), shop=shop, day=day, entry_type="expense", category="transport", is_recurring=True, description="Tempo Auto & Loading", amount=Decimal("350.00"), method="cash", actor=owner)
                Expense.objects.create(id=uuid4(), shop=shop, day=day, entry_type="expense", category="packing", is_recurring=False, description="Eco Carry Bags", amount=Decimal("280.00"), method="cash", actor=owner)
                Expense.objects.create(id=uuid4(), shop=shop, day=day, entry_type="expense", category="electricity", is_recurring=False, description="EB Electricity Bill", amount=Decimal("1150.00"), method="upi", actor=owner)
                Expense.objects.create(id=uuid4(), shop=shop, day=day, entry_type="bank_deposit", category="general", is_recurring=False, description="Cash Deposited to HDFC Bank", amount=Decimal("2000.00"), method="cash", actor=owner)
                Expense.objects.create(id=uuid4(), shop=shop, day=day, entry_type="owner_draw", category="general", is_recurring=False, description="Owner Cash Withdrawal", amount=Decimal("500.00"), method="cash", actor=owner)

            # 7. Shop Checklists (Tasks), Scheduled Tomorrow Prices & Sample POS Device
            if not ShopTask.objects.filter(shop=shop).exists():
                ShopTask.objects.create(shop=shop, title="Check today's shelf price tags", detail="Print A4 tags for revised tomato & onion rates", priority="high", status="pending", assigned_to=staff, created_by=owner)
                ShopTask.objects.create(shop=shop, title="Inspect cold shelf / crates expiring soon", detail="Move near-expiry stock to front discount basket", priority="normal", status="pending", created_by=owner)
                ShopTask.objects.create(shop=shop, title="Clean weighing scale & billing counter", priority="normal", status="done", completed_by=staff or owner, completed_at=timezone.now(), created_by=owner)

            if not ScheduledPrice.objects.filter(shop=shop, status="pending").exists() and len(priced_items) >= 2:
                for it in priced_items[:2]:
                    ScheduledPrice.objects.create(
                        shop=shop, item=it, effective_date=today + timedelta(days=1), effective_time=time(6, 0),
                        cost_price=it.cost_price, regular_price=it.regular_price, selling_price=max(Decimal("1.00"), it.selling_price - Decimal("2.00")),
                        status="pending", actor=owner,
                    )

            if not Device.objects.filter(shop=shop).exists():
                Device.objects.create(shop=shop, name="Main Counter Billing", manufacturer="Generic POS", model="CSV Relay", transport="file", adapter="generic_csv", sales_enabled=False, auto_sync=False)

            if is_super and not Wastage.objects.filter(shop=shop).exists() and priced_items:
                wt = WastageType.objects.filter(is_active=True).first()
                it0 = priced_items[0]
                if wt and Balance.objects.filter(shop=shop, item=it0, quantity__gte=Decimal("1")).exists():
                    w = Wastage.objects.create(id=uuid4(), shop=shop, item=it0, wastage_type=wt, weight_kg=Decimal("1.000"), weight_source=Wastage.Source.MANUAL, cost_per_unit=it0.cost_price or Decimal("20"), total_cost=it0.cost_price or Decimal("20"), entered_by=owner, business_day=day)
                    wastage_move(owner, it0, w)

        self.stdout.write(self.style.SUCCESS(f"Filled empty sections for Shop #{shop.pk}: {shop.name}."))

    def handle(self, *args, **options):
        if options.get("fill_empty"):
            shops = list(Shop.objects.filter(closed_at__isnull=True).order_by("id")) if options.get("all_shops") else list(Shop.objects.filter(pk=options["shop_id"]))
            if not shops:
                raise CommandError("No matching shops found.")
            for s in shops:
                self._fill_shop_empty_sections(s)
            return
        shop = Shop.objects.filter(pk=options["shop_id"]).first()
        if not shop:
            raise CommandError(f"Shop {options['shop_id']} not found.")
        owner = User.objects.filter(shop=shop, role="owner", is_active=True).first()
        if not owner:
            raise CommandError("No active owner found for this shop.")

        seed_shop(shop)
        staff, created_staff = User.objects.get_or_create(
            email="staff@wastagetracker.local",
            defaults={"name": "Shop Helper", "role": "staff", "shop": shop, "is_active": True},
        )
        if created_staff:
            staff.set_password("TestStaff@2026!")
            staff.save(update_fields=["password"])

        wastage_types = list(WastageType.objects.filter(is_active=True))
        if not wastage_types:
            raise CommandError("No wastage types found; run migrations first.")

        rng = random.Random(42)
        today = timezone.localdate()
        days_count = max(1, min(30, options["days"]))

        items_map = {}
        for name_en, code, buy_p, sell_p, *_ in DEMO_PRODUCTS:
            item = Item.objects.filter(shop=shop, name_en=name_en).first()
            if not item:
                continue
            item.cost_price = buy_p
            item.selling_price = sell_p
            if not item.code:
                item.code = code
            item.save(update_fields=["cost_price", "selling_price", "code"])
            items_map[name_en] = item

        tz = timezone.get_current_timezone()
        created_days = 0
        created_sales = 0
        created_waste = 0

        with transaction.atomic():
            for offset in range(days_count - 1, -1, -1):
                day_date = today - timedelta(days=offset)
                is_today = offset == 0
                existing_day = BusinessDay.objects.filter(shop=shop, date=day_date).first()
                if existing_day:
                    if is_today and existing_day.status == "open" and not Document.objects.filter(shop=shop, day=existing_day, number=f"BILL-{day_date:%m%d}-01").exists():
                        day = existing_day
                    else:
                        continue
                else:
                    day = BusinessDay.objects.create(
                        shop=shop,
                        date=day_date,
                        status="open",
                        opening=inventory_snapshot(shop.pk),
                    )
                    created_days += 1

                # Morning stock replenishment
                for name_en, _, buy_p, _, add_qty, _, _ in DEMO_PRODUCTS:
                    item = items_map.get(name_en)
                    if not item:
                        continue
                    jitter = Decimal("1") if item.unit == "piece" else Decimal(str(round(rng.uniform(0.85, 1.15), 2)))
                    qty = (add_qty * jitter).quantize(Decimal("1") if item.unit == "piece" else Decimal("0.001"))
                    if qty > 0:
                        move(owner, item, qty, "adjustment", f"demo-in-{day_date}-{item.pk}", cost=buy_p, reason="Morning stock", initialize=True, day=day)

                # Daytime sales bill
                sale_doc = Document.objects.create(
                    shop=shop, day=day, actor=owner, kind="sale", source="manual", number=f"BILL-{day_date:%m%d}-01"
                )
                sale_total = Decimal("0.00")
                for name_en, _, _, sell_p, _, sold_base, _ in DEMO_PRODUCTS:
                    item = items_map.get(name_en)
                    if not item:
                        continue
                    jitter = Decimal(str(round(rng.uniform(0.80, 1.10), 2)))
                    sold_qty = (sold_base * jitter).quantize(Decimal("1") if item.unit == "piece" else Decimal("0.001"))
                    if sold_qty <= 0:
                        continue
                    unit_cost = move(owner, item, -sold_qty, "sale", sale_doc.pk, day=day)
                    line_total = money(sold_qty * sell_p)
                    Line.objects.create(
                        document=sale_doc,
                        item=item,
                        name=item.name_en,
                        unit=item.unit,
                        quantity=sold_qty,
                        price=sell_p,
                        unit_cost=unit_cost,
                        total=line_total,
                        cost_total=exact_cost(owner, item, "sale", sale_doc.pk),
                    )
                    sale_total += line_total
                    created_sales += 1
                sale_doc.total = sale_total
                sale_doc.save(update_fields=["total"])
                Document.objects.filter(pk=sale_doc.pk).update(
                    created_at=timezone.make_aware(datetime.combine(day_date, time(19, 30)), tz)
                )

                # Daytime / evening wastage entries (mix of owner and staff)
                sample_items = rng.sample(DEMO_PRODUCTS, k=min(6, len(DEMO_PRODUCTS)))
                for idx, (name_en, _, buy_p, _, _, _, waste_base) in enumerate(sample_items):
                    item = items_map.get(name_en)
                    if not item:
                        continue
                    w_qty = waste_base if item.unit == "piece" else (waste_base * Decimal(str(round(rng.uniform(0.7, 1.3), 2)))).quantize(Decimal("0.001"))
                    if w_qty <= 0:
                        continue
                    w_type = wastage_types[(offset + idx) % len(wastage_types)]
                    actor = staff if idx % 2 == 1 else owner
                    ts = timezone.make_aware(datetime.combine(day_date, time(10 + idx, 15)), tz)
                    w = Wastage.objects.create(
                        id=uuid4(),
                        shop=shop,
                        item=item,
                        wastage_type=w_type,
                        weight_kg=w_qty,
                        weight_source=Wastage.Source.MANUAL,
                        cost_per_unit=buy_p,
                        total_cost=money(w_qty * buy_p),
                        entered_by=actor,
                        business_day=day,
                        created_at=ts,
                    )
                    wastage_move(actor, item, w)
                    created_waste += 1

                # Close past days; leave today open so the user can test today's live workflow
                if not is_today:
                    day.refresh_from_db()
                    from retail.day_service import reconciliation
                    rec = reconciliation(day)
                    counts = [{"item_id": r["item_id"], "physical": Decimal(r["expected"]), "reason": ""} for r in rec["rows"]]
                    close_day(owner, day.pk, counts=counts, expected=rec["digest"], skip_reason="Demo history")

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {created_days} days, {created_sales} sale lines, and {created_waste} waste entries for {shop.name}."
            )
        )
