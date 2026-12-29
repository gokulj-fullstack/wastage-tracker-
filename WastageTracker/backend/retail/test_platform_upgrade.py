from datetime import date, timedelta
from decimal import Decimal
import threading
from uuid import uuid4
from django.core.cache import cache
from django.db import connections
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from accounts.industries import VALID_INDUSTRY_CODES
from accounts.models import Shop, ShopIndustry, User
from retail.models import Balance, Customer, CustomerAdvance, Document, Movement, Payment, StockBatch, Supplier
from retail.units import convert_quantity
from tracking.models import Item, Wastage, WastageType


@override_settings(
    DEBUG=True,
    PUBLIC_SIGNUP_ENABLED=True,
    SIGNUP_REQUIRE_EMAIL=False,
    ENFORCE_SUBSCRIPTION=False,
)
class MultiIndustryPlatformTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def _signup_and_auth(self, email, shop_name, shop_types, import_items=None):
        cache.clear()
        body = {
            "shop_name": shop_name,
            "name": "Owner " + shop_name,
            "email": email,
            "phone": "+919876500000",
            "address": "Market Street",
            "password": "StrongPass!2026",
            "shop_types": shop_types,
            "seed_catalogue": False,
            "accept_legal": True,
            "legal_version": "development-draft-v1",
        }
        if import_items is not None:
            body["import_items"] = import_items
        res = self.client.post("/api/auth/signup/", body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        login = self.client.post(
            "/api/auth/login/",
            {"email": email, "password": "StrongPass!2026"},
            format="json",
        )
        self.assertEqual(login.status_code, 200, login.data)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer " + login.data["access"])
        return client, User.objects.get(email=email)

    def test_all_11_industries_metadata_and_registration(self):
        meta = self.client.get("/api/industries/?codes=vegetable_fruit,rice_provision")
        self.assertEqual(meta.status_code, 200, meta.data)
        codes = [ind["code"] for ind in meta.data["industries"]]
        self.assertEqual(set(codes), set(VALID_INDUSTRY_CODES))
        self.assertEqual(len(codes), 9)
        self.assertGreater(len(meta.data["template_items"]), 0)

        from tracking.industry_catalogues import catalogue_for_industries
        for code in VALID_INDUSTRY_CODES:
            self.assertEqual(len(catalogue_for_industries([code])), 150, code)

        for idx, code in enumerate(sorted(VALID_INDUSTRY_CODES)):
            c, user = self._signup_and_auth(
                f"ind_{idx}@example.test",
                f"Shop {code}",
                [code],
            )
            self.assertEqual(user.shop.industry_codes(), [code])
            shop_info = c.get("/api/shop/").data
            self.assertEqual(shop_info["shop_types"], [code])
            self.assertGreater(len(shop_info["personalization"]["dashboard_widgets"]), 0)

    def test_single_shop_type_locked_dedup_no_fake_data(self):
        # Registering multiple shop types on one login must be rejected
        cache.clear()
        multi_fail = self.client.post(
            "/api/auth/signup/",
            {
                "shop_name": "Two Types",
                "name": "Owner",
                "email": "two@example.test",
                "password": "StrongPass!2026",
                "shop_types": ["vegetable_fruit", "rice_provision"],
                "seed_catalogue": False,
                "accept_legal": True,
                "legal_version": "development-draft-v1",
            },
            format="json",
        )
        self.assertEqual(multi_fail.status_code, 400)

        preview = self.client.get(
            "/api/industries/?codes=dairy_bakery"
        ).data["template_items"]
        pick = [row["name_en"] for row in preview[:6]]
        c, owner = self._signup_and_auth(
            "dairy_one@example.test",
            "Dairy Corner",
            ["dairy_bakery"],
            import_items=pick,
        )
        items = Item.objects.filter(shop=owner.shop)
        self.assertEqual(items.count(), len(set(pick)))
        # Verify zero fabricated balances, buy prices, or selling prices
        self.assertEqual(Balance.objects.filter(shop=owner.shop).count(), 0)
        for it in items:
            self.assertEqual(it.cost_price, Decimal("0"))
            self.assertEqual(it.selling_price, Decimal("0"))

        # Edit an item price and record wastage
        first = items.first()
        first.cost_price = Decimal("42.50")
        first.selling_price = Decimal("55.00")
        first.regular_price = Decimal("60.00")
        first.save()
        wtype = WastageType.objects.first()
        wres = c.post(
            "/api/wastage/",
            {
                "id": str(uuid4()),
                "item_id": first.pk,
                "weight_kg": "1",
                "wastage_type_id": wtype.pk,
                "weight_source": "manual",
            },
            format="json",
        )
        self.assertEqual(wres.status_code, 201, wres.data)

        # Attempting to change shop_types after registration is rejected (403)
        switch_fail = c.patch(
            "/api/shop/",
            {"shop_types": ["rice_provision"]},
            format="json",
        )
        self.assertEqual(switch_fail.status_code, 403)
        self.assertEqual(owner.shop.industry_codes(), ["dairy_bakery"])

        # Importing templates for another shop type is also rejected (403)
        foreign_import = c.post(
            "/api/shop/import-catalogue/",
            {"shop_types": ["rice_provision"]},
            format="json",
        )
        self.assertEqual(foreign_import.status_code, 403)

        # Customizing dashboard widgets & expiry window still works without losing data
        patch = c.patch(
            "/api/shop/",
            {
                "dashboard_widgets": ["today_sales", "expiring_soon", "low_stock"],
                "expiry_alert_days": 5,
            },
            format="json",
        )
        self.assertEqual(patch.status_code, 200, patch.data)
        self.assertEqual(patch.data["shop_types"], ["dairy_bakery"])
        self.assertEqual(patch.data["personalization"]["expiry_alert_days"], 5)

        first.refresh_from_db()
        self.assertEqual(first.selling_price, Decimal("55.00"))
        self.assertEqual(Wastage.objects.filter(shop=owner.shop).count(), 1)

        # Re-importing templates for the registered shop type never duplicates or overwrites prices
        imp1 = c.post(
            "/api/shop/import-catalogue/",
            {"shop_types": ["dairy_bakery"]},
            format="json",
        )
        self.assertEqual(imp1.status_code, 200, imp1.data)
        self.assertGreater(imp1.data["imported"], 0)
        imp2 = c.post(
            "/api/shop/import-catalogue/",
            {"shop_types": ["dairy_bakery"]},
            format="json",
        )
        self.assertEqual(imp2.status_code, 200, imp2.data)
        self.assertEqual(imp2.data["imported"], 0)
        first.refresh_from_db()
        self.assertEqual(first.selling_price, Decimal("55.00"))

    def test_unit_conversions_and_stock_repacking(self):
        self.assertEqual(convert_quantity(Decimal("2.5"), "kg", "gram"), Decimal("2500.000"))
        self.assertEqual(convert_quantity(Decimal("500"), "gram", "kg"), Decimal("0.500"))
        self.assertEqual(convert_quantity(Decimal("2"), "dozen", "piece"), Decimal("24.000"))
        self.assertEqual(convert_quantity(Decimal("12"), "piece", "half_dozen"), Decimal("2.000"))
        self.assertEqual(convert_quantity(Decimal("1.5"), "litre", "ml"), Decimal("1500.000"))

        c, owner = self._signup_and_auth("units@example.test", "Rice Depot", ["rice_provision"])
        bulk_res = c.post(
            "/api/items/bulk/",
            {
                "items": [
                    {
                        "name_en": "Ponni Rice Sack",
                        "name_ta": "பொன்னி அரிசி மூட்டை",
                        "category": "grain",
                        "subcategory": "Raw Rice",
                        "unit": "sack",
                        "base_unit": "kg",
                        "conversion_factor": "25",
                        "regular_price": "1500",
                        "selling_price": "1400",
                        "min_stock_threshold": "2",
                        "tax_rate": "5",
                        "hsn_code": "1006",
                        "storage_requirement": "Dry pallet",
                    },
                    {
                        "name_en": "Ponni Rice Loose",
                        "name_ta": "பொன்னி அரிசி",
                        "category": "grain",
                        "unit": "kg",
                        "regular_price": "65",
                        "selling_price": "60",
                        "min_stock_threshold": "20",
                    },
                ]
            },
            format="json",
        )
        self.assertEqual(bulk_res.status_code, 201, bulk_res.data)
        self.assertEqual(bulk_res.data["created"], 2)
        sack_id = bulk_res.data["items"][0]["id"]
        loose_id = bulk_res.data["items"][1]["id"]

        # Add 3 sacks at ₹1250 each (= ₹50/kg)
        adj = c.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": sack_id, "quantity": "3", "unit_cost": "1250", "reason": "Opening"},
            format="json",
        )
        self.assertEqual(adj.status_code, 201, adj.data)

        # Incompatible unit conversion rejected
        bad = c.post(
            "/api/retail/stock/convert/",
            {"id": str(uuid4()), "source_item_id": loose_id, "quantity": "1", "target_unit": "litre"},
            format="json",
        )
        self.assertEqual(bad.status_code, 400)

        # Repack 2 sacks into 50 kg loose rice
        repack = c.post(
            "/api/retail/stock/convert/",
            {
                "id": str(uuid4()),
                "source_item_id": sack_id,
                "target_item_id": loose_id,
                "quantity": "2",
                "target_unit": "kg",
            },
            format="json",
        )
        self.assertEqual(repack.status_code, 201, repack.data)
        self.assertEqual(Decimal(repack.data["converted_quantity"]), Decimal("50"))
        self.assertEqual(Balance.objects.get(item_id=sack_id).quantity, Decimal("1"))
        loose_bal = Balance.objects.get(item_id=loose_id)
        self.assertEqual(loose_bal.quantity, Decimal("50"))
        self.assertEqual(loose_bal.average_cost, Decimal("50"))
        self.assertTrue(Movement.objects.filter(shop=owner.shop, kind="repack_out").exists())
        self.assertTrue(Movement.objects.filter(shop=owner.shop, kind="repack_in").exists())

    def test_insights_calculations_and_cross_shop_isolation(self):
        c_a, owner_a = self._signup_and_auth("shop_a@example.test", "Bakery A", ["dairy_bakery"])
        c_b, owner_b = self._signup_and_auth("shop_b@example.test", "Flower B", ["flower_pooja"])

        milk = Item.objects.create(
            shop=owner_a.shop,
            name_en="Fresh Milk",
            category="dairy",
            unit="litre",
            min_stock_threshold=Decimal("10"),
            cost_price=Decimal("40"),
            selling_price=Decimal("50"),
        )
        sup = Supplier.objects.create(shop=owner_a.shop, name="Dairy Farm")
        soon = (date.today() + timedelta(days=2)).isoformat()
        p_res = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sup.pk,
                "lines": [{"item_id": milk.pk, "quantity": "8", "price": "40", "expiry": soon, "batch_number": "B-01"}],
            },
            format="json",
        )
        self.assertEqual(p_res.status_code, 201, p_res.data)
        s_res = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "lines": [{"item_id": milk.pk, "quantity": "2", "price": "50"}],
            },
            format="json",
        )
        self.assertEqual(s_res.status_code, 201, s_res.data)

        ins = c_a.get("/api/retail/insights/")
        self.assertEqual(ins.status_code, 200, ins.data)
        self.assertEqual(len(ins.data["low_stock"]), 1)
        self.assertEqual(len(ins.data["expiring_soon"]), 1)
        self.assertEqual(Decimal(ins.data["today_purchases"]), Decimal("320"))
        self.assertEqual(Decimal(ins.data["today_sales"]), Decimal("100"))
        self.assertEqual(Decimal(ins.data["supplier_due"]), Decimal("320"))
        self.assertEqual(Decimal(ins.data["customer_due"]), Decimal("100"))
        self.assertEqual(Decimal(ins.data["stock_value"]), Decimal("240"))

        # Tenant isolation & staff RBAC
        ins_b = c_b.get("/api/retail/insights/").data
        self.assertEqual(len(ins_b["low_stock"]), 0)
        self.assertEqual(Decimal(ins_b["today_sales"]), Decimal("0"))
        self.assertEqual(
            c_b.patch("/api/items/" + str(milk.pk) + "/", {"selling_price": "99"}, format="json").status_code,
            404,
        )

        staff = User.objects.create_user("staff_a@example.test", "StrongPass!2026", shop=owner_a.shop, name="Staff A")
        c_staff = APIClient()
        c_staff.force_authenticate(staff)
        self.assertEqual(c_staff.get("/api/retail/insights/").status_code, 403)
        self.assertEqual(c_staff.patch("/api/shop/", {"shop_types": ["wholesale"]}, format="json").status_code, 403)
        self.assertEqual(c_staff.post("/api/items/bulk/", {"items": []}, format="json").status_code, 403)

    def test_max_two_staff_accounts_per_shop(self):
        c, owner = self._signup_and_auth("staffcap@example.test", "Staff Cap Shop", ["vegetable_fruit"])
        r1 = c.post("/api/staff/", {"name": "Helper One", "email": "h1@example.test", "password": "StrongPass!2026"}, format="json")
        self.assertEqual(r1.status_code, 201, r1.data)
        r2 = c.post("/api/staff/", {"name": "Helper Two", "email": "h2@example.test", "password": "StrongPass!2026"}, format="json")
        self.assertEqual(r2.status_code, 201, r2.data)
        r3 = c.post("/api/staff/", {"name": "Helper Three", "email": "h3@example.test", "password": "StrongPass!2026"}, format="json")
        self.assertEqual(r3.status_code, 400)
        self.assertEqual(User.objects.filter(shop=owner.shop, role="staff").count(), 2)
        # Updating or deactivating an existing staff member still works
        upd = c.patch(f"/api/staff/{r1.data['id']}/", {"is_active": False}, format="json")
        self.assertEqual(upd.status_code, 200, upd.data)

    def test_daily_price_cost_reflects_to_stock_labels_and_reports(self):
        c, owner = self._signup_and_auth("dailyprice@example.test", "Price Sync Shop", ["vegetable_fruit"])
        tomato = Item.objects.create(
            shop=owner.shop,
            name_en="Farm Tomato",
            category="vegetable",
            unit="kg",
            cost_price=Decimal("20.00"),
            regular_price=Decimal("30.00"),
            selling_price=Decimal("30.00"),
        )
        # Add 10 kg stock at ₹20/kg
        c.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": tomato.pk, "quantity": "10", "unit_cost": "20", "reason": "Opening"},
            format="json",
        )
        # Update cost_price (25), regular_price (45), selling_price (40) via Daily bulk-prices
        bp = c.post(
            "/api/retail/bulk-prices/",
            {
                "rows": [
                    {
                        "item_id": tomato.pk,
                        "expected": "30.00",
                        "price": "40.00",
                        "regular_price": "45.00",
                        "cost_price": "25.00",
                    }
                ],
                "queue_sync": False,
            },
            format="json",
        )
        self.assertEqual(bp.status_code, 200, bp.data)
        self.assertEqual(bp.data["changed"], 1)

        tomato.refresh_from_db()
        self.assertEqual(tomato.cost_price, Decimal("25.00"))
        self.assertEqual(tomato.regular_price, Decimal("45.00"))
        self.assertEqual(tomato.selling_price, Decimal("40.00"))
        bal = Balance.objects.get(item=tomato)
        self.assertEqual(bal.average_cost, Decimal("25.00"))
        self.assertEqual(StockBatch.objects.get(item=tomato).cost, Decimal("25.00"))

        # Labels reflect the updated regular & selling prices
        lbl = c.post(
            "/api/retail/labels/",
            {"labels": [{"item_id": tomato.pk, "style": "price_a4", "copies": 1}]},
            format="json",
        )
        self.assertEqual(lbl.status_code, 200, lbl.data)
        self.assertIn("45.00", lbl.data["html"])
        self.assertIn("40.00", lbl.data["html"])

        # Sell 4 kg at ₹40/kg -> Sales 160, COGS 100 (4 * 25), Profit 60
        sale = c.post(
            "/api/retail/documents/",
            {"id": str(uuid4()), "kind": "sale", "lines": [{"item_id": tomato.pk, "quantity": "4", "price": "40"}]},
            format="json",
        )
        self.assertEqual(sale.status_code, 201, sale.data)
        rep = c.get("/api/retail/reports/")
        self.assertEqual(rep.status_code, 200, rep.data)
        self.assertEqual(Decimal(rep.data["net_sales"]), Decimal("160"))
        self.assertEqual(Decimal(rep.data["total_cost"]), Decimal("100"))
        self.assertEqual(Decimal(rep.data["gross_profit"]), Decimal("60"))
        self.assertEqual(Decimal(rep.data["stock_value"]), Decimal("150"))
        self.assertEqual(Decimal(rep.data["monthly"]["net_sales"]), Decimal("160"))
        self.assertEqual(Decimal(rep.data["monthly"]["total_cost"]), Decimal("100"))
        self.assertEqual(Decimal(rep.data["monthly"]["gross_profit"]), Decimal("60"))

    def test_scheduled_prices_apply_on_effective_date_and_cancel(self):
        from datetime import datetime, time
        from retail.models import ScheduledPrice
        from retail.price_schedule import apply_due_scheduled_prices

        c, owner = self._signup_and_auth("sched@example.test", "Schedule Shop", ["vegetable_fruit"])
        onion = Item.objects.create(
            shop=owner.shop,
            name_en="Red Onion",
            category="vegetable",
            unit="kg",
            cost_price=Decimal("20.00"),
            regular_price=Decimal("30.00"),
            selling_price=Decimal("28.00"),
        )
        c.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": onion.pk, "quantity": "10", "unit_cost": "20", "reason": "Opening"},
            format="json",
        )
        tomorrow_date = date.today() + timedelta(days=1)
        tomorrow = tomorrow_date.isoformat()

        # Schedule price + cost update for tomorrow at 08:30
        sch = c.post(
            "/api/retail/bulk-prices/",
            {
                "effective_date": tomorrow,
                "effective_time": "08:30",
                "rows": [
                    {
                        "item_id": onion.pk,
                        "expected": "28.00",
                        "price": "38.00",
                        "regular_price": "42.00",
                        "cost_price": "26.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(sch.status_code, 200, sch.data)
        self.assertEqual(sch.data["scheduled"], 1)
        self.assertEqual(sch.data["effective_time"], "08:30")
        self.assertEqual(sch.data["changed"], 0)

        # Today's live prices and stock cost must remain unchanged until tomorrow 08:30
        onion.refresh_from_db()
        self.assertEqual(onion.selling_price, Decimal("28.00"))
        self.assertEqual(onion.cost_price, Decimal("20.00"))
        self.assertEqual(Balance.objects.get(item=onion).average_cost, Decimal("20.00"))

        listed = c.get("/api/retail/scheduled-prices/")
        self.assertEqual(listed.status_code, 200, listed.data)
        self.assertEqual(len(listed.data), 1)
        self.assertEqual(listed.data[0]["effective_time"], "08:30")
        sched_id = listed.data[0]["id"]

        # Cancel and re-schedule works cleanly
        self.assertEqual(c.delete(f"/api/retail/scheduled-prices/{sched_id}/").status_code, 204)
        self.assertEqual(len(c.get("/api/retail/scheduled-prices/").data), 0)

        c.post(
            "/api/retail/bulk-prices/",
            {
                "effective_date": tomorrow,
                "effective_time": "08:30",
                "rows": [
                    {
                        "item_id": onion.pk,
                        "expected": "28.00",
                        "price": "38.00",
                        "regular_price": "42.00",
                        "cost_price": "26.00",
                    }
                ],
            },
            format="json",
        )

        # Tomorrow at 07:00 AM (before 08:30) -> NOT applied yet
        self.assertEqual(apply_due_scheduled_prices(owner.shop_id, as_of=datetime.combine(tomorrow_date, time(7, 0))), 0)
        onion.refresh_from_db()
        self.assertEqual(onion.selling_price, Decimal("28.00"))

        # Tomorrow at 08:30 AM -> applied atomically across Item, Balance & StockBatch
        applied = apply_due_scheduled_prices(owner.shop_id, as_of=datetime.combine(tomorrow_date, time(8, 30)))
        self.assertEqual(applied, 1)
        onion.refresh_from_db()
        self.assertEqual(onion.selling_price, Decimal("38.00"))
        self.assertEqual(onion.regular_price, Decimal("42.00"))
        self.assertEqual(onion.cost_price, Decimal("26.00"))
        self.assertEqual(Balance.objects.get(item=onion).average_cost, Decimal("26.00"))
        self.assertEqual(StockBatch.objects.get(item=onion).cost, Decimal("26.00"))
        self.assertEqual(ScheduledPrice.objects.filter(shop=owner.shop, status="applied").count(), 1)

    def test_reports_waste_type_and_item_filters(self):
        c, owner = self._signup_and_auth("repfilter@example.test", "Report Filter Shop", ["vegetable_fruit"])
        tomato = Item.objects.create(shop=owner.shop, name_en="Tomato Filter", category="vegetable", unit="kg", cost_price=Decimal("40.00"))
        carrot = Item.objects.create(shop=owner.shop, name_en="Carrot Filter", category="vegetable", unit="kg", cost_price=Decimal("30.00"))
        types = list(WastageType.objects.all()[:2])
        self.assertGreaterEqual(len(types), 2)
        t1, t2 = types[0], types[1]

        c.post("/api/wastage/", {"id": str(uuid4()), "item_id": tomato.pk, "weight_kg": "2", "cost_per_unit": "40.00", "wastage_type_id": t1.pk, "weight_source": "manual"}, format="json")
        c.post("/api/wastage/", {"id": str(uuid4()), "item_id": carrot.pk, "weight_kg": "3", "cost_per_unit": "30.00", "wastage_type_id": t2.pk, "weight_source": "manual"}, format="json")

        all_rep = c.get("/api/retail/reports/").data
        self.assertEqual(Decimal(all_rep["wastage"]), Decimal("170"))

        t1_rep = c.get(f"/api/retail/reports/?type={t1.pk}").data
        self.assertEqual(Decimal(t1_rep["wastage"]), Decimal("80"))

        carrot_rep = c.get(f"/api/retail/reports/?item={carrot.pk}").data
        self.assertEqual(Decimal(carrot_rep["wastage"]), Decimal("90"))

    def test_five_price_label_templates_render_distinct_a4_sheets(self):
        c, owner = self._signup_and_auth("lbl5@example.test", "Label Five Shop", ["vegetable_fruit"])
        apple = Item.objects.create(
            shop=owner.shop,
            name_en="Shimla Apple",
            category="fruit",
            unit="kg",
            regular_price=Decimal("180.00"),
            selling_price=Decimal("150.00"),
        )
        templates = {
            "fresh_green": "pl-top",
            "sunset_gold": "sg-burst",
            "royal_navy": "rn-arch",
            "berry_bold": "fp-pill",
            "modern_slate": "ms-pillar",
        }
        htmls = set()
        for tpl, marker in templates.items():
            res = c.post(
                "/api/retail/labels/",
                {"template": tpl, "labels": [{"item_id": apple.pk, "style": "price_a4", "copies": 2}]},
                format="json",
            )
            self.assertEqual(res.status_code, 200, res.data)
            self.assertEqual(res.data["template"], tpl)
            self.assertEqual(res.data["sheets"], 1)
            self.assertIn(f"tpl-{tpl}", res.data["html"])
            self.assertIn(marker, res.data["html"])
            self.assertIn("Shimla Apple", res.data["html"])
            self.assertIn("180.00", res.data["html"])
            self.assertIn("150.00", res.data["html"])
            htmls.add(res.data["html"])
        self.assertEqual(len(htmls), 5)

    def test_nightly_cash_and_upi_drawer_reconciliation(self):
        c, owner = self._signup_and_auth("cashdrawer@example.test", "Cash Drawer Shop", ["kirana_general"])
        rice = Item.objects.create(shop=owner.shop, name_en="Ponni Bag", category="grain", unit="kg", cost_price=Decimal("40"), selling_price=Decimal("60"))
        sup = Supplier.objects.create(shop=owner.shop, name="Mill Co")

        # Open day with ₹500 opening cash, then adjust to ₹1000
        opened = c.post("/api/retail/day/", {"opening_cash": "500.00"}, format="json")
        self.assertEqual(opened.status_code, 200, opened.data)
        self.assertEqual(Decimal(opened.data["cash_drawer"]["opening_cash"]), Decimal("500.00"))
        patched = c.patch("/api/retail/day/", {"opening_cash": "1000.00"}, format="json")
        self.assertEqual(patched.status_code, 200, patched.data)
        self.assertEqual(Decimal(patched.data["cash_drawer"]["expected_cash"]), Decimal("1000.00"))

        # Purchase 20kg @ ₹40 = ₹800 paid ₹200 in cash via paid_method/paid_amount
        pur = c.post(
            "/api/retail/documents/",
            {"id": str(uuid4()), "kind": "purchase", "supplier_id": sup.pk, "paid_method": "cash", "paid_amount": "200.00", "lines": [{"item_id": rice.pk, "quantity": "20", "price": "40"}]},
            format="json",
        )
        self.assertEqual(pur.status_code, 201, pur.data)

        # Sales: ₹300 cash, ₹250 UPI, ₹150 credit (unpaid)
        self.assertEqual(c.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "paid_method": "cash", "lines": [{"item_id": rice.pk, "quantity": "5", "price": "60"}]}, format="json").status_code, 201)
        self.assertEqual(c.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "paid_method": "upi", "lines": [{"item_id": rice.pk, "quantity": "5", "price": "50"}]}, format="json").status_code, 201)
        self.assertEqual(c.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "paid_method": "none", "lines": [{"item_id": rice.pk, "quantity": "3", "price": "50"}]}, format="json").status_code, 201)

        # Expenses: ₹120 cash, ₹80 UPI
        self.assertEqual(c.post("/api/retail/expenses/", {"id": str(uuid4()), "description": "Tea & bags", "amount": "120.00", "method": "cash"}, format="json").status_code, 201)
        self.assertEqual(c.post("/api/retail/expenses/", {"id": str(uuid4()), "description": "Electricity", "amount": "80.00", "method": "upi"}, format="json").status_code, 201)

        day_state = c.get("/api/retail/day/").data
        cd = day_state["cash_drawer"]
        # 1000 opening + 300 cash sales - 200 cash purchase - 120 cash expense = 980.00
        self.assertEqual(Decimal(cd["cash_sales"]), Decimal("300.00"))
        self.assertEqual(Decimal(cd["upi_sales"]), Decimal("250.00"))
        self.assertEqual(Decimal(cd["cash_purchases"]), Decimal("200.00"))
        self.assertEqual(Decimal(cd["cash_expenses"]), Decimal("120.00"))
        self.assertEqual(Decimal(cd["upi_expenses"]), Decimal("80.00"))
        self.assertEqual(Decimal(cd["expected_cash"]), Decimal("980.00"))

        # Insights only counts the ₹150 credit sale as unpaid customer_due
        ins = c.get("/api/retail/insights/").data
        self.assertEqual(Decimal(ins["customer_due"]), Decimal("150.00"))
        self.assertEqual(Decimal(ins["supplier_due"]), Decimal("600.00"))

        # Close day with ₹970 actual counted (short by ₹10)
        closed = c.post(
            f"/api/retail/days/{day_state['day']}/close/",
            {
                "expected": day_state["digest"],
                "counts": [{"item_id": rice.pk, "physical": "7.000", "reason": ""}],
                "actual_cash": "970.00",
                "cash_note": "Change error",
            },
            format="json",
        )
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(Decimal(closed.data["cash_drawer"]["expected_cash"]), Decimal("980.00"))
        self.assertEqual(Decimal(closed.data["cash_drawer"]["actual_cash"]), Decimal("970.00"))
        self.assertEqual(Decimal(closed.data["cash_drawer"]["cash_difference"]), Decimal("-10.00"))

    def test_customer_khata_credit_limit_fifo_collect_and_cash_drawer_sync(self):
        c_a, owner_a = self._signup_and_auth("khatashop@example.test", "Khata Provision", ["rice_provision"])
        c_b, _ = self._signup_and_auth("khataother@example.test", "Other Shop", ["supermarket"])
        dal = Item.objects.create(shop=owner_a.shop, name_en="Toor Dal Bag", category="grain", unit="kg", cost_price=Decimal("100"), selling_price=Decimal("130"))
        c_a.post("/api/retail/stock/adjust/", {"id": str(uuid4()), "item_id": dal.pk, "quantity": "20", "unit_cost": "100", "reason": "Opening"}, format="json")

        # Create customer with ₹500 credit limit
        cust = c_a.post("/api/retail/customers/", {"name": "Anand Hotel", "phone": "+919876500011", "credit_limit": "500.00"}, format="json")
        self.assertEqual(cust.status_code, 201, cust.data)
        cid = cust.data["id"]

        # Bill 1: ₹260 credit
        b1 = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "customer_id": cid, "paid_method": "none", "lines": [{"item_id": dal.pk, "quantity": "2", "price": "130"}]}, format="json")
        self.assertEqual(b1.status_code, 201, b1.data)

        # Bill 2: ₹130 credit -> total ₹390 (under ₹500 limit)
        b2 = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "customer_id": cid, "paid_method": "none", "lines": [{"item_id": dal.pk, "quantity": "1", "price": "130"}]}, format="json")
        self.assertEqual(b2.status_code, 201, b2.data)

        # Bill 3: ₹260 credit would bring balance to ₹650 > ₹500 -> rejected!
        over = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "customer_id": cid, "paid_method": "none", "lines": [{"item_id": dal.pk, "quantity": "2", "price": "130"}]}, format="json")
        self.assertEqual(over.status_code, 400)

        # Ledger & reminder check
        led = c_a.get(f"/api/retail/customers/{cid}/ledger/")
        self.assertEqual(led.status_code, 200, led.data)
        self.assertEqual(Decimal(led.data["balance_due"]), Decimal("390.00"))
        self.assertIn("Anand Hotel", led.data["reminder_text"])
        self.assertIn("390.00", led.data["statement_html"])

        # Collect ₹300 in Cash (settles Bill 1 ₹260 + ₹40 of Bill 2 FIFO -> ₹90 due)
        col_id = str(uuid4())
        col = c_a.post(f"/api/retail/customers/{cid}/collect/", {"id": col_id, "amount": "300.00", "method": "cash", "reference": "Counter"}, format="json")
        self.assertEqual(col.status_code, 201, col.data)
        self.assertEqual(col.data["invoices_settled"], 2)
        self.assertEqual(Decimal(col.data["remaining_due"]), Decimal("90.00"))

        # Idempotent retry of the exact same collection UUID must not double-collect
        col_dup = c_a.post(f"/api/retail/customers/{cid}/collect/", {"id": col_id, "amount": "300.00", "method": "cash", "reference": "Counter"}, format="json")
        self.assertEqual(col_dup.status_code, 201)
        self.assertEqual(Decimal(col_dup.data["remaining_due"]), Decimal("90.00"))

        # Collecting more than remaining ₹90 must fail cleanly
        too_much = c_a.post(f"/api/retail/customers/{cid}/collect/", {"id": str(uuid4()), "amount": "100.00", "method": "upi"}, format="json")
        self.assertEqual(too_much.status_code, 400)

        # Cash collected automatically shows up in today's Cash Drawer expected_cash!
        day_now = c_a.get("/api/retail/day/").data
        self.assertEqual(Decimal(day_now["cash_drawer"]["cash_sales"]), Decimal("300.00"))
        self.assertEqual(Decimal(day_now["cash_drawer"]["expected_cash"]), Decimal("300.00"))

        # Multi-tenant isolation: shop B cannot read or collect shop A's customer
        self.assertEqual(c_b.get(f"/api/retail/customers/{cid}/ledger/").status_code, 404)
        self.assertEqual(c_b.post(f"/api/retail/customers/{cid}/collect/", {"id": str(uuid4()), "amount": "10.00", "method": "cash"}, format="json").status_code, 400)

    def test_margin_guard_and_dead_stock_capital_alerts(self):
        c_a, owner_a = self._signup_and_auth("marginalert@example.test", "Margin Shop", ["supermarket"])
        c_b, _ = self._signup_and_auth("marginother@example.test", "Margin Other", ["kirana_general"])

        loss_item = Item.objects.create(shop=owner_a.shop, name_en="Sunflower Oil 1L", category="grocery", unit="bottle", cost_price=Decimal("150.00"), selling_price=Decimal("140.00"))
        thin_item = Item.objects.create(shop=owner_a.shop, name_en="Sugar 1kg", category="grocery", unit="packet", cost_price=Decimal("48.00"), selling_price=Decimal("50.00"))  # 4% margin
        healthy_item = Item.objects.create(shop=owner_a.shop, name_en="Cashew 250g", category="dry_fruit", unit="packet", cost_price=Decimal("200.00"), selling_price=Decimal("260.00"))

        c_a.post("/api/retail/stock/adjust/", {"id": str(uuid4()), "item_id": loss_item.pk, "quantity": "10", "unit_cost": "150", "reason": "Opening"}, format="json")
        c_a.post("/api/retail/stock/adjust/", {"id": str(uuid4()), "item_id": healthy_item.pk, "quantity": "5", "unit_cost": "200", "reason": "Opening"}, format="json")

        # Backdate StockBatch of loss_item by 45 days to trigger 30+ day dead stock
        old_date = date.today() - timedelta(days=45)
        StockBatch.objects.filter(shop=owner_a.shop, item=loss_item).update(acquired=old_date)

        # Insights summary reflects below_cost_count=1, margin_alerts_count=2 (<5%), dead_stock=₹1500
        ins = c_a.get("/api/retail/insights/").data
        self.assertEqual(ins["below_cost_count"], 1)
        self.assertEqual(ins["margin_alerts_count"], 2)
        self.assertEqual(ins["dead_stock_count"], 1)
        self.assertEqual(Decimal(ins["dead_stock_value"]), Decimal("1500.00"))

        # Detailed endpoint filters properly
        pa = c_a.get("/api/retail/profit-alerts/?min_margin=5&dead_days=30")
        self.assertEqual(pa.status_code, 200, pa.data)
        self.assertEqual(pa.data["below_cost_count"], 1)
        self.assertEqual(pa.data["margin_alerts"][0]["name"], "Sunflower Oil 1L")
        self.assertEqual(pa.data["margin_alerts"][0]["status"], "below_cost")
        self.assertEqual(Decimal(pa.data["margin_alerts"][0]["margin_amount"]), Decimal("-10.00"))
        self.assertEqual(Decimal(pa.data["margin_alerts"][0]["suggested_price"]), Decimal("157.89"))
        self.assertEqual(pa.data["margin_alerts"][1]["name"], "Sugar 1kg")
        self.assertEqual(pa.data["margin_alerts"][1]["status"], "low_margin")
        self.assertEqual(pa.data["dead_stock"][0]["name"], "Sunflower Oil 1L")
        self.assertEqual(pa.data["dead_stock"][0]["days_unsold"], 45)
        self.assertEqual(Decimal(pa.data["dead_stock"][0]["locked_value"]), Decimal("1500.00"))

        # Tenant isolation: shop B sees 0 alerts
        pa_b = c_b.get("/api/retail/profit-alerts/").data
        self.assertEqual(pa_b["margin_alerts_count"], 0)
        self.assertEqual(pa_b["dead_stock_count"], 0)

    def test_shop_smart_navigation_and_home_focus(self):
        perishable_types = {"vegetable_fruit", "dairy_bakery", "meat_fish", "flower_pooja"}
        c_veg, _ = self._signup_and_auth("vegfocus@example.test", "Fresh Veg", ["vegetable_fruit"])
        c_rice, _ = self._signup_and_auth("ricefocus@example.test", "Rice Depot", ["rice_provision"])
        c_sup, _ = self._signup_and_auth("supfocus@example.test", "Super Mart", ["supermarket"])

        veg_me = c_veg.get("/api/auth/me/").data["personalization"]
        self.assertTrue(veg_me["perishable_focus"])
        self.assertEqual(veg_me["nav_primary_tab"], "waste")
        self.assertIn("waste", veg_me["quick_actions"])

        for client in (c_rice, c_sup):
            me = client.get("/api/auth/me/").data["personalization"]
            shop = client.get("/api/shop/").data["personalization"]
            self.assertFalse(me["perishable_focus"])
            self.assertFalse(shop["perishable_focus"])
            self.assertEqual(me["nav_primary_tab"], "khata")
            self.assertIn("khata", me["quick_actions"])
            self.assertIn("sell_pos", me["quick_actions"])

        from accounts.industries import merged_personalization
        for code in VALID_INDUSTRY_CODES:
            p = merged_personalization([code])
            expected = code in perishable_types
            self.assertEqual(p["perishable_focus"], expected, code)
            self.assertEqual(p["nav_primary_tab"], "waste" if expected else "khata", code)

    def test_near_expiry_markdown_and_batch_writeoff(self):
        c_a, owner_a = self._signup_and_auth("expirydairy@example.test", "Fresh Dairy", ["dairy_bakery"])
        c_b, _ = self._signup_and_auth("expiryother@example.test", "Other Dairy", ["dairy_bakery"])

        milk = Item.objects.create(
            shop=owner_a.shop,
            name_en="Full Cream Milk 500ml",
            category="dairy",
            unit="packet",
            cost_price=Decimal("20.00"),
            regular_price=Decimal("30.00"),
            selling_price=Decimal("30.00"),
        )
        curd = Item.objects.create(
            shop=owner_a.shop,
            name_en="Curd Cup",
            category="dairy",
            unit="piece",
            cost_price=Decimal("15.00"),
            regular_price=Decimal("25.00"),
            selling_price=Decimal("25.00"),
        )

        near_date = date.today() + timedelta(days=1)
        past_date = date.today() - timedelta(days=2)

        # Stock milk with tomorrow expiry via stock/adjust
        adj1 = c_a.post(
            "/api/retail/stock/adjust/",
            {
                "id": str(uuid4()),
                "item_id": milk.pk,
                "quantity": "10",
                "unit_cost": "20.00",
                "expiry": str(near_date),
                "reason": "Morning crate",
            },
            format="json",
        )
        self.assertEqual(adj1.status_code, 201, adj1.data)

        # Stock curd and simulate an expired batch (2 days past expiry)
        c_a.post(
            "/api/retail/stock/adjust/",
            {
                "id": str(uuid4()),
                "item_id": curd.pk,
                "quantity": "4",
                "unit_cost": "15.00",
                "expiry": str(near_date),
                "reason": "Old crate",
            },
            format="json",
        )
        curd_batch = StockBatch.objects.get(shop=owner_a.shop, item=curd)
        curd_batch.acquired = past_date - timedelta(days=3)
        curd_batch.expiry = past_date
        curd_batch.save(update_fields=["acquired", "expiry"])
        milk_batch = StockBatch.objects.get(shop=owner_a.shop, item=milk)

        # Insights + ExpiryAlerts API reflect exact at-risk totals (10*20 + 4*15 = 260)
        ins = c_a.get("/api/retail/insights/").data
        self.assertEqual(ins["expired_count"], 1)
        self.assertEqual(ins["expiring_soon_count"], 1)
        self.assertEqual(Decimal(ins["expiry_risk_value"]), Decimal("260.00"))

        ea = c_a.get("/api/retail/expiry-alerts/?days=7")
        self.assertEqual(ea.status_code, 200, ea.data)
        self.assertEqual(ea.data["expired_count"], 1)
        self.assertEqual(ea.data["expiring_soon_count"], 1)
        self.assertEqual(Decimal(ea.data["total_at_risk_value"]), Decimal("260.00"))
        near_row = next(b for b in ea.data["batches"] if b["batch_id"] == milk_batch.pk)
        # 1 day left -> 30% off ₹30 = ₹21.00
        self.assertEqual(Decimal(near_row["suggested_markdown_price"]), Decimal("21.00"))

        # Expired batch cannot be discounted for sale (must write off instead)
        bad_md = c_a.post(
            f"/api/retail/expiry-alerts/{curd_batch.pk}/markdown/",
            {"selling_price": "10.00"},
            format="json",
        )
        self.assertEqual(bad_md.status_code, 400)

        # Markdown near-expiry milk to ₹21.00 -> preserves regular_price ₹30.00
        md = c_a.post(
            f"/api/retail/expiry-alerts/{milk_batch.pk}/markdown/",
            {"selling_price": "21.00"},
            format="json",
        )
        self.assertEqual(md.status_code, 200, md.data)
        milk.refresh_from_db()
        self.assertEqual(milk.selling_price, Decimal("21.00"))
        self.assertEqual(milk.regular_price, Decimal("30.00"))

        # Write off expired curd batch idempotently -> ₹60 Wastage & 0 remaining
        wo_uid = str(uuid4())
        wo1 = c_a.post(
            f"/api/retail/expiry-alerts/{curd_batch.pk}/writeoff/",
            {"id": wo_uid},
            format="json",
        )
        self.assertEqual(wo1.status_code, 201, wo1.data)
        self.assertEqual(Decimal(wo1.data["total_cost"]), Decimal("60.00"))
        self.assertEqual(Decimal(wo1.data["batch_remaining"]), Decimal("0"))
        wo2 = c_a.post(
            f"/api/retail/expiry-alerts/{curd_batch.pk}/writeoff/",
            {"id": wo_uid},
            format="json",
        )
        self.assertEqual(wo2.status_code, 200, wo2.data)
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=curd).quantity, Decimal("0"))
        self.assertEqual(Wastage.objects.filter(shop=owner_a.shop, item=curd).count(), 1)

        # Tenant isolation: shop B cannot view, markdown, or write off shop A's batch
        self.assertEqual(c_b.get("/api/retail/expiry-alerts/").data["total_count"], 0)
        self.assertEqual(c_b.post(f"/api/retail/expiry-alerts/{milk_batch.pk}/markdown/", {"selling_price": "15.00"}, format="json").status_code, 404)
        self.assertEqual(c_b.post(f"/api/retail/expiry-alerts/{milk_batch.pk}/writeoff/", {"id": str(uuid4())}, format="json").status_code, 404)

    def test_supplier_payables_fifo_cash_drawer_and_restock_list(self):
        c_a, owner_a = self._signup_and_auth("suppay@example.test", "Provision Hub", ["rice_provision"])
        c_b, _ = self._signup_and_auth("supother@example.test", "Other Hub", ["rice_provision"])

        rice = Item.objects.create(
            shop=owner_a.shop,
            name_en="Ponni Rice 25kg",
            name_ta="பொன்னி அரிசி",
            category="grain",
            unit="bag",
            cost_price=Decimal("1200.00"),
            selling_price=Decimal("1400.00"),
            min_stock_threshold=Decimal("5.000"),
        )
        sup_res = c_a.post(
            "/api/retail/suppliers/",
            {"name": "Kaveri Mill", "phone": "+919876501111"},
            format="json",
        )
        self.assertEqual(sup_res.status_code, 201, sup_res.data)
        sid = sup_res.data["id"]

        # Two unpaid credit purchases (₹400 + ₹600 = ₹1000 due) -> 2 bags remaining <= threshold 5
        d1 = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sid,
                "number": "INV-101",
                "paid_method": "none",
                "lines": [{"item_id": rice.pk, "quantity": "1", "price": "400.00"}],
            },
            format="json",
        )
        self.assertEqual(d1.status_code, 201, d1.data)
        d2 = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sid,
                "number": "INV-102",
                "paid_method": "none",
                "lines": [{"item_id": rice.pk, "quantity": "1", "price": "600.00"}],
            },
            format="json",
        )
        self.assertEqual(d2.status_code, 201, d2.data)

        sups = c_a.get("/api/retail/suppliers/").data["results"]
        self.assertEqual(len(sups), 1)
        self.assertEqual(Decimal(sups[0]["balance_due"]), Decimal("1000.00"))
        self.assertEqual(sups[0]["open_invoices"], 2)

        led = c_a.get(f"/api/retail/suppliers/{sid}/ledger/")
        self.assertEqual(led.status_code, 200, led.data)
        self.assertEqual(Decimal(led.data["balance_due"]), Decimal("1000.00"))
        self.assertIn("Kaveri Mill", led.data["statement_html"])

        # Open day with ₹2000 cash, pay ₹650 by cash -> FIFO settles INV-101 (400) + 250 on INV-102
        c_a.patch("/api/retail/day/", {"opening_cash": "2000.00"}, format="json")
        pay_uid = str(uuid4())
        p1 = c_a.post(
            f"/api/retail/suppliers/{sid}/pay/",
            {"id": pay_uid, "amount": "650.00", "method": "cash", "reference": "CASH-1"},
            format="json",
        )
        self.assertEqual(p1.status_code, 201, p1.data)
        self.assertEqual(Decimal(p1.data["paid"]), Decimal("650.00"))
        self.assertEqual(p1.data["invoices_settled"], 2)
        self.assertEqual(Decimal(p1.data["remaining_due"]), Decimal("350.00"))

        # Idempotent retry & overpayment guard
        p_dup = c_a.post(
            f"/api/retail/suppliers/{sid}/pay/",
            {"id": pay_uid, "amount": "650.00", "method": "cash"},
            format="json",
        )
        self.assertEqual(p_dup.status_code, 201)
        self.assertEqual(Decimal(p_dup.data["remaining_due"]), Decimal("350.00"))
        too_much = c_a.post(
            f"/api/retail/suppliers/{sid}/pay/",
            {"id": str(uuid4()), "amount": "400.00", "method": "upi"},
            format="json",
        )
        self.assertEqual(too_much.status_code, 400)

        # Cash drawer deducts ₹650 cash supplier payment -> expected_cash = 1350.00
        day_now = c_a.get("/api/retail/day/").data
        self.assertEqual(Decimal(day_now["cash_drawer"]["cash_purchases"]), Decimal("650.00"))
        self.assertEqual(Decimal(day_now["cash_drawer"]["expected_cash"]), Decimal("1350.00"))

        # Auto-restock list: 2 bags in stock <= threshold 5 -> recommends (5*2 - 2) = 8 bags @ last ₹600
        rst = c_a.get("/api/retail/restock-list/")
        self.assertEqual(rst.status_code, 200, rst.data)
        self.assertEqual(rst.data["count"], 1)
        row = rst.data["items"][0]
        self.assertEqual(row["name"], "Ponni Rice 25kg")
        self.assertEqual(Decimal(row["recommended_qty"]), Decimal("8"))
        self.assertEqual(Decimal(row["unit_cost"]), Decimal("600.00"))
        self.assertEqual(Decimal(row["estimated_cost"]), Decimal("4800.00"))
        self.assertEqual(row["last_supplier_name"], "Kaveri Mill")
        self.assertIn("Ponni Rice 25kg", rst.data["whatsapp_text"])

        # Tenant isolation: shop B cannot read/pay shop A's supplier or see shop A's restock list
        self.assertEqual(c_b.get(f"/api/retail/suppliers/{sid}/ledger/").status_code, 404)
        self.assertEqual(c_b.post(f"/api/retail/suppliers/{sid}/pay/", {"id": str(uuid4()), "amount": "10.00", "method": "cash"}, format="json").status_code, 400)
        self.assertEqual(c_b.get("/api/retail/restock-list/").data["count"], 0)

    def test_business_statement_export_pnl_cash_tax_and_isolation(self):
        c_a, owner_a = self._signup_and_auth("stmt@example.test", "CA Test Mart", ["supermarket"])
        c_b, _ = self._signup_and_auth("stmtother@example.test", "Other Mart", ["supermarket"])

        oil = Item.objects.create(
            shop=owner_a.shop,
            name_en="=Oil Pack 1L",
            category="grocery",
            unit="bottle",
            cost_price=Decimal("100.00"),
            selling_price=Decimal("105.00"),
            tax_rate=Decimal("5.00"),
        )
        sup = c_a.post("/api/retail/suppliers/", {"name": "Metro Traders"}, format="json").data
        cust = c_a.post("/api/retail/customers/", {"name": "Asha Store"}, format="json").data

        # Buy 10 bottles @ ₹100 on credit (₹1000 payable)
        c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sup["id"],
                "paid_method": "none",
                "lines": [{"item_id": oil.pk, "quantity": "10", "price": "100.00"}],
            },
            format="json",
        )
        # Sell 4 bottles @ ₹105 Cash (₹420) and 2 bottles @ ₹105 Credit (₹210) -> Net Sales ₹630, COGS ₹600, Gross ₹30
        c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "paid_method": "cash",
                "lines": [{"item_id": oil.pk, "quantity": "4", "price": "105.00"}],
            },
            format="json",
        )
        c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "customer_id": cust["id"],
                "paid_method": "none",
                "lines": [{"item_id": oil.pk, "quantity": "2", "price": "105.00"}],
            },
            format="json",
        )
        # UPI expense ₹10 -> Net Profit = 30 - 10 = ₹20
        c_a.post(
            "/api/retail/expenses/",
            {"id": str(uuid4()), "description": "Electricity", "amount": "10.00", "method": "upi"},
            format="json",
        )

        st = c_a.get("/api/retail/reports/statement/")
        self.assertEqual(st.status_code, 200, st.data)
        self.assertEqual(Decimal(st.data["pnl"]["net_sales"]), Decimal("630.00"))
        self.assertEqual(Decimal(st.data["pnl"]["total_cost"]), Decimal("600.00"))
        self.assertEqual(Decimal(st.data["pnl"]["gross_profit"]), Decimal("30.00"))
        self.assertEqual(Decimal(st.data["pnl"]["expenses"]), Decimal("10.00"))
        self.assertEqual(Decimal(st.data["pnl"]["net_profit"]), Decimal("20.00"))
        self.assertEqual(Decimal(st.data["payments"]["sale_cash"]), Decimal("420.00"))
        self.assertEqual(Decimal(st.data["payments"]["sale_credit_uncollected"]), Decimal("210.00"))
        self.assertEqual(Decimal(st.data["payments"]["expense_digital"]), Decimal("10.00"))
        self.assertEqual(Decimal(st.data["receivables_due"]), Decimal("210.00"))
        self.assertEqual(Decimal(st.data["payables_due"]), Decimal("1000.00"))
        # Inclusive 5% tax on ₹630 = 630 * 5 / 105 = ₹30.00
        self.assertEqual(Decimal(st.data["tax_summary"][0]["estimated_tax"]), Decimal("30.00"))
        # Formula injection neutralized in CSV & shop/product rendered in HTML
        self.assertIn("'=Oil Pack 1L", st.data["csv"])
        self.assertIn("CA Test Mart", st.data["html"])
        self.assertIn("Profit &amp; Loss Summary", st.data["html"])

        # Tenant isolation: shop B statement shows zero sales/dues
        st_b = c_b.get("/api/retail/reports/statement/").data
        self.assertEqual(Decimal(st_b["pnl"]["net_sales"]), Decimal("0.00"))
        self.assertEqual(Decimal(st_b["receivables_due"]), Decimal("0.00"))
        self.assertEqual(Decimal(st_b["payables_due"]), Decimal("0.00"))

    def test_barcode_sku_lookup_and_tenant_isolation(self):
        c_a, owner_a = self._signup_and_auth("scan@example.test", "Kirana Scan", ["kirana_general"])
        c_b, _ = self._signup_and_auth("scanother@example.test", "Other Kirana", ["kirana_general"])

        tea = Item.objects.create(
            shop=owner_a.shop,
            name_en="Tea Dust 250g",
            category="grocery",
            unit="packet",
            code="TEA-250",
            barcode="8901058000123",
            cost_price=Decimal("90.00"),
            selling_price=Decimal("110.00"),
        )
        c_a.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": tea.pk, "quantity": "15", "unit_cost": "90.00", "reason": "Opening"},
            format="json",
        )

        # Barcode exact match returns product + current stock balance
        r_bc = c_a.get("/api/items/lookup/?q=8901058000123")
        self.assertEqual(r_bc.status_code, 200, r_bc.data)
        self.assertEqual(r_bc.data["id"], tea.pk)
        self.assertEqual(Decimal(r_bc.data["stock_quantity"]), Decimal("15"))

        # Case-insensitive SKU code match
        r_code = c_a.get("/api/items/lookup/?q=tea-250")
        self.assertEqual(r_code.status_code, 200, r_code.data)
        self.assertEqual(r_code.data["name_en"], "Tea Dust 250g")

        # Validation & not-found handling
        self.assertEqual(c_a.get("/api/items/lookup/?q=").status_code, 400)
        self.assertEqual(c_a.get("/api/items/lookup/?q=9999999999999").status_code, 404)

        # Cross-shop isolation: shop B cannot resolve shop A's barcode or code
        self.assertEqual(c_b.get("/api/items/lookup/?q=8901058000123").status_code, 404)
        self.assertEqual(c_b.get("/api/items/lookup/?q=TEA-250").status_code, 404)

    def test_partial_payment_thermal_receipt_and_sale_return(self):
        c, owner = self._signup_and_auth("receiptret@example.test", "Kaveri Mart", ["supermarket"])
        item = Item.objects.create(
            shop=owner.shop,
            name_en="Ghee 500ml",
            category="dairy",
            unit="bottle",
            cost_price=Decimal("80.00"),
            selling_price=Decimal("100.00"),
        )
        c.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": item.pk, "quantity": "10", "unit_cost": "80.00", "reason": "Opening"},
            format="json",
        )
        cust = c.post("/api/retail/customers/", {"name": "Kiran"}, format="json").data

        # Bill ₹500 (5 × ₹100), paid ₹300 cash now -> ₹200 open credit due
        sale = c.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "customer_id": cust["id"],
                "paid_method": "cash",
                "paid_amount": "300.00",
                "lines": [{"item_id": item.pk, "quantity": "5", "price": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, 201, sale.data)
        sale_id = sale.data["id"]

        pr1 = c.get(f"/api/retail/documents/{sale_id}/printout/?width=58")
        self.assertEqual(pr1.status_code, 200)
        self.assertIn("Paid: ₹300.00 (CASH)", pr1.data["html"])
        self.assertIn("Balance Due: ₹200.00", pr1.data["html"])
        self.assertIn("Customer: Kiran", pr1.data["html"])

        # Customer returns 1 bottle -> stock returns from 5 to 6, open Khata balance drops ₹200 -> ₹100
        ret = c.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale_return",
                "original_id": sale_id,
                "lines": [{"item_id": item.pk, "quantity": "1", "price": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(ret.status_code, 201, ret.data)
        self.assertEqual(Balance.objects.get(shop=owner.shop, item=item).quantity, Decimal("6"))

        ledger = c.get(f"/api/retail/customers/{cust['id']}/ledger/").data
        self.assertEqual(Decimal(ledger["balance_due"]), Decimal("100.00"))

        pr2 = c.get(f"/api/retail/documents/{sale_id}/printout/?width=80").data["html"]
        self.assertIn("Returned: ₹100.00", pr2)
        self.assertIn("Balance Due: ₹100.00", pr2)

    def test_purchase_partial_payment_cash_expense_drawer_and_return(self):
        c, owner = self._signup_and_auth("purcash@example.test", "Rice Wholesale", ["wholesale"])
        item = Item.objects.create(
            shop=owner.shop,
            name_en="Sona Masoori 25kg",
            category="grain",
            unit="bag",
            cost_price=Decimal("100.00"),
            selling_price=Decimal("130.00"),
        )
        sup = c.post("/api/retail/suppliers/", {"name": "Sri Balaji Mill"}, format="json").data
        c.post("/api/retail/day/", {"opening_cash": "1500.00"}, format="json")

        # Purchase 10 bags @ ₹100 = ₹1000, paid ₹400 cash now -> ₹600 open payable
        pur = c.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sup["id"],
                "number": "MILL-77",
                "paid_method": "cash",
                "paid_amount": "400.00",
                "lines": [{"item_id": item.pk, "quantity": "10", "price": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(pur.status_code, 201, pur.data)

        # Quick daily cash expense ₹50 (loading/coolie)
        exp = c.post(
            "/api/retail/expenses/",
            {"id": str(uuid4()), "description": "Loading wages", "amount": "50.00", "method": "cash"},
            format="json",
        )
        self.assertEqual(exp.status_code, 201, exp.data)

        day_now = c.get("/api/retail/day/").data
        self.assertEqual(Decimal(day_now["cash_drawer"]["cash_purchases"]), Decimal("400.00"))
        self.assertEqual(Decimal(day_now["cash_drawer"]["cash_expenses"]), Decimal("50.00"))
        self.assertEqual(Decimal(day_now["cash_drawer"]["expected_cash"]), Decimal("1050.00"))

        # Return 2 damaged bags to supplier -> stock 10 -> 8, payable ₹600 -> ₹400
        pret = c.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase_return",
                "original_id": pur.data["id"],
                "lines": [{"item_id": item.pk, "quantity": "2", "price": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(pret.status_code, 201, pret.data)
        self.assertEqual(Balance.objects.get(shop=owner.shop, item=item).quantity, Decimal("8"))
        sup_ledger = c.get(f"/api/retail/suppliers/{sup['id']}/ledger/").data
        self.assertEqual(Decimal(sup_ledger["balance_due"]), Decimal("400.00"))

    def test_cost_shock_margin_warnings_on_purchase_and_stock_adjust(self):
        c, owner = self._signup_and_auth("costshock@example.test", "Shock Veg", ["vegetable_fruit"])
        tomato = Item.objects.create(
            shop=owner.shop,
            name_en="Red Tomato",
            category="vegetable",
            unit="kg",
            cost_price=Decimal("30.00"),
            selling_price=Decimal("50.00"),
        )
        sup = c.post("/api/retail/suppliers/", {"name": "Koyambedu Agent"}, format="json").data

        # Stock adjust at ₹49 -> thin 2% margin (<5%) triggers immediate low_margin warning
        adj = c.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": tomato.pk, "quantity": "5", "unit_cost": "49.00", "reason": "Morning crate"},
            format="json",
        )
        self.assertEqual(adj.status_code, 201, adj.data)
        self.assertEqual(len(adj.data["margin_warnings"]), 1)
        self.assertEqual(adj.data["margin_warnings"][0]["status"], "low_margin")

        # Purchase at ₹60 -> average cost rises and triggers below_cost warning on purchase response
        pur = c.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sup["id"],
                "paid_method": "none",
                "lines": [{"item_id": tomato.pk, "quantity": "15", "price": "60.00"}],
            },
            format="json",
        )
        self.assertEqual(pur.status_code, 201, pur.data)
        self.assertEqual(len(pur.data["margin_warnings"]), 1)
        self.assertEqual(pur.data["margin_warnings"][0]["status"], "below_cost")
        suggested = pur.data["margin_warnings"][0]["suggested_price"]
        self.assertGreater(Decimal(suggested), Decimal("57.25"))

        # Raise sell price cleanly -> next purchase gives zero margin_warnings
        c.patch(f"/api/items/{tomato.pk}/", {"selling_price": "70.00"}, format="json")
        pur_ok = c.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sup["id"],
                "paid_method": "none",
                "lines": [{"item_id": tomato.pk, "quantity": "5", "price": "60.00"}],
            },
            format="json",
        )
        self.assertEqual(pur_ok.status_code, 201)
        self.assertEqual(pur_ok.data["margin_warnings"], [])

    def test_customer_quotations_and_one_tap_convert_to_sale(self):
        c_a, owner_a = self._signup_and_auth("quote@example.test", "Pooja Palace", ["flower_pooja"])
        c_b, _ = self._signup_and_auth("quoteother@example.test", "Other Pooja", ["flower_pooja"])

        garland = Item.objects.create(
            shop=owner_a.shop,
            name_en="Jasmine Garland",
            category="flower",
            unit="piece",
            cost_price=Decimal("100.00"),
            selling_price=Decimal("150.00"),
        )
        c_a.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": garland.pk, "quantity": "20", "unit_cost": "100.00", "reason": "Fresh"},
            format="json",
        )
        cust = c_a.post("/api/retail/customers/", {"name": "Temple Trust"}, format="json").data

        # Creating an estimate does NOT deduct stock or create sales
        qid = str(uuid4())
        q_res = c_a.post(
            "/api/retail/quotations/",
            {
                "id": qid,
                "customer_id": cust["id"],
                "notes": "Festival pre-order",
                "lines": [{"item_id": garland.pk, "quantity": "5", "price": "150.00"}],
            },
            format="json",
        )
        self.assertEqual(q_res.status_code, 201, q_res.data)
        self.assertEqual(Decimal(q_res.data["total"]), Decimal("750.00"))
        self.assertEqual(q_res.data["customer_display"], "Temple Trust")
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=garland).quantity, Decimal("20"))
        self.assertEqual(Decimal(c_a.get("/api/retail/insights/").data["today_sales"]), Decimal("0"))

        # Thermal printout clearly marks ESTIMATE / QUOTATION
        pr = c_a.get(f"/api/retail/quotations/{qid}/printout/?width=80")
        self.assertEqual(pr.status_code, 200)
        self.assertIn("ESTIMATE / QUOTATION", pr.data["html"])
        self.assertIn("Temple Trust", pr.data["whatsapp_text"])

        # Convert estimate idempotently into a credit sale -> deducts 5 pieces & puts ₹750 in Khata
        doc_uid = str(uuid4())
        conv1 = c_a.post(
            f"/api/retail/quotations/{qid}/convert/",
            {"document_id": doc_uid, "paid_method": "none"},
            format="json",
        )
        self.assertEqual(conv1.status_code, 201, conv1.data)
        self.assertEqual(conv1.data["quotation"]["status"], "converted")
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=garland).quantity, Decimal("15"))
        self.assertEqual(Decimal(c_a.get("/api/retail/insights/").data["customer_due"]), Decimal("750.00"))

        # Duplicate convert with same document_id is idempotent and does not deduct twice
        conv2 = c_a.post(
            f"/api/retail/quotations/{qid}/convert/",
            {"document_id": doc_uid, "paid_method": "none"},
            format="json",
        )
        self.assertEqual(conv2.status_code, 200)
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=garland).quantity, Decimal("15"))

        # Re-converting with a new document_id is blocked once already converted
        conv_bad = c_a.post(
            f"/api/retail/quotations/{qid}/convert/",
            {"document_id": str(uuid4()), "paid_method": "cash"},
            format="json",
        )
        self.assertEqual(conv_bad.status_code, 400)

        # Multi-tenant isolation
        self.assertEqual(c_b.get(f"/api/retail/quotations/{qid}/printout/").status_code, 404)
        self.assertEqual(c_b.post(f"/api/retail/quotations/{qid}/convert/", {"document_id": str(uuid4()), "paid_method": "cash"}, format="json").status_code, 404)

    def test_customer_repeat_last_bill_and_bulk_thresholds(self):
        c_a, owner_a = self._signup_and_auth("repeatbill@example.test", "Provision Pro", ["rice_provision"])
        c_b, _ = self._signup_and_auth("repeatother@example.test", "Other Shop", ["rice_provision"])

        rice = Item.objects.create(shop=owner_a.shop, name_en="Idli Rice", category="grain", unit="kg", cost_price=Decimal("40.00"), selling_price=Decimal("50.00"))
        dal = Item.objects.create(shop=owner_a.shop, name_en="Toor Dal", category="grain", unit="kg", cost_price=Decimal("100.00"), selling_price=Decimal("130.00"))
        for it in (rice, dal):
            c_a.post("/api/retail/stock/adjust/", {"id": str(uuid4()), "item_id": it.pk, "quantity": "10", "unit_cost": str(it.cost_price), "reason": "Opening"}, format="json")

        cust = c_a.post("/api/retail/customers/", {"name": "Hotel Saravana"}, format="json").data
        self.assertFalse(c_a.get(f"/api/retail/customers/{cust['id']}/last-bill/").data["found"])

        # First bill at ₹50 and ₹130
        c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "customer_id": cust["id"],
                "paid_method": "cash",
                "lines": [
                    {"item_id": rice.pk, "quantity": "4", "price": "50.00"},
                    {"item_id": dal.pk, "quantity": "2", "price": "130.00"},
                ],
            },
            format="json",
        )

        # Rice price changes today -> ₹55, Dal gets archived
        c_a.patch(f"/api/items/{rice.pk}/", {"selling_price": "55.00"}, format="json")
        dal.is_active = False
        dal.save(update_fields=["is_active"])

        lb = c_a.get(f"/api/retail/customers/{cust['id']}/last-bill/")
        self.assertEqual(lb.status_code, 200, lb.data)
        self.assertTrue(lb.data["found"])
        self.assertEqual(lb.data["skipped_inactive"], 1)
        self.assertEqual(len(lb.data["lines"]), 1)
        self.assertEqual(Decimal(lb.data["lines"][0]["price"]), Decimal("55.00"))
        self.assertTrue(lb.data["lines"][0]["price_changed"])

        # Bulk set low-stock threshold on rice -> 10 >= 6 left triggers low_stock immediately
        bt = c_a.post(
            "/api/retail/bulk-thresholds/",
            {"rows": [{"item_id": rice.pk, "min_stock_threshold": "10.000"}]},
            format="json",
        )
        self.assertEqual(bt.status_code, 200, bt.data)
        self.assertEqual(bt.data["updated"], 1)
        self.assertEqual(len(c_a.get("/api/retail/insights/").data["low_stock"]), 1)

        # Tenant isolation
        self.assertEqual(c_b.get(f"/api/retail/customers/{cust['id']}/last-bill/").status_code, 404)
        self.assertEqual(c_b.post("/api/retail/bulk-thresholds/", {"rows": [{"item_id": rice.pk, "min_stock_threshold": "5"}]}, format="json").status_code, 400)

    def test_daily_rate_board_whatsapp_and_a4_html_with_isolation(self):
        c_a, owner_a = self._signup_and_auth("rateboard@example.test", "Fresh Stall", ["vegetable_fruit"])
        c_b, _ = self._signup_and_auth("rateboardb@example.test", "Other Stall", ["vegetable_fruit"])

        Item.objects.create(
            shop=owner_a.shop,
            name_en="Country Tomato",
            name_ta="நாட்டு தக்காளி",
            category="vegetable",
            unit="kg",
            regular_price=Decimal("45.00"),
            selling_price=Decimal("38.00"),
        )
        Item.objects.create(
            shop=owner_a.shop,
            name_en="Unpriced Ginger",
            category="vegetable",
            unit="kg",
            selling_price=Decimal("0.00"),
        )

        rb = c_a.get("/api/retail/rate-board/")
        self.assertEqual(rb.status_code, 200, rb.data)
        self.assertEqual(rb.data["count"], 1)
        self.assertIn("Country Tomato", rb.data["whatsapp_text"])
        self.assertIn("நாட்டு தக்காளி", rb.data["whatsapp_text"])
        self.assertIn("₹38.00", rb.data["whatsapp_text"])
        self.assertNotIn("Unpriced Ginger", rb.data["whatsapp_text"])
        self.assertIn("Today&apos;s Rate Board", rb.data["html"])
        self.assertIn("₹45.00", rb.data["html"])

        # Shop B does not see Shop A's rate board
        rb_b = c_b.get("/api/retail/rate-board/")
        self.assertEqual(rb_b.data["count"], 0)
        self.assertNotIn("Country Tomato", rb_b.data["whatsapp_text"])

    def test_shop_activity_audit_log_filters_rbac_and_isolation(self):
        c_a, owner_a = self._signup_and_auth("auditshop@example.test", "Audit Mart", ["supermarket"])
        c_b, _ = self._signup_and_auth("auditother@example.test", "Other Audit", ["supermarket"])

        item = Item.objects.create(
            shop=owner_a.shop,
            name_en="Butter 100g",
            category="dairy",
            unit="packet",
            cost_price=Decimal("45.00"),
            selling_price=Decimal("55.00"),
        )
        c_a.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": item.pk, "quantity": "10", "unit_cost": "45.00", "reason": "Morning crate"},
            format="json",
        )
        c_a.post(
            "/api/retail/bulk-prices/",
            {"rows": [{"item_id": item.pk, "expected": "55.00", "price": "58.00"}], "queue_sync": False},
            format="json",
        )
        c_a.post(
            "/api/retail/expenses/",
            {"id": str(uuid4()), "description": "Ice pack", "amount": "20.00", "method": "cash"},
            format="json",
        )

        # Staff logs a wastage entry
        staff = User.objects.create_user("auditstaff@example.test", "StrongPass!2026", shop=owner_a.shop, name="Helper Raj")
        c_staff = APIClient()
        c_staff.force_authenticate(staff)
        wt = WastageType.objects.first()
        c_staff.post(
            "/api/wastage/",
            {"id": str(uuid4()), "item_id": item.pk, "weight_kg": "1", "wastage_type_id": wt.pk, "weight_source": "manual"},
            format="json",
        )

        # Staff cannot read the owner audit log
        self.assertEqual(c_staff.get("/api/retail/activity/").status_code, 403)

        # Owner sees all event categories and can filter by staff actor
        all_ev = c_a.get("/api/retail/activity/")
        self.assertEqual(all_ev.status_code, 200, all_ev.data)
        cats = {e["category"] for e in all_ev.data["events"]}
        self.assertTrue({"stock", "prices", "cash", "waste"}.issubset(cats))

        staff_only = c_a.get(f"/api/retail/activity/?actor_id={staff.pk}").data
        self.assertEqual(staff_only["count"], 1)
        self.assertEqual(staff_only["events"][0]["category"], "waste")
        self.assertEqual(staff_only["events"][0]["actor_name"], "Helper Raj")

        # Tenant isolation: shop B sees 0 of shop A's events
        self.assertEqual(c_b.get("/api/retail/activity/").data["count"], 0)

    def test_wholesale_price_tiers_and_isolation(self):
        c_a, owner_a = self._signup_and_auth("tier@example.test", "Wholesale King", ["wholesale"])
        c_b, _ = self._signup_and_auth("tierother@example.test", "Other Shop", ["wholesale"])

        onion = Item.objects.create(
            shop=owner_a.shop,
            name_en="Big Onion",
            category="vegetable",
            unit="kg",
            cost_price=Decimal("25.00"),
            selling_price=Decimal("40.00"),
        )
        bag = Item.objects.create(
            shop=owner_a.shop,
            name_en="Rice Bag",
            category="grain",
            unit="bag",
            cost_price=Decimal("1000.00"),
            selling_price=Decimal("1200.00"),
        )

        # Save unsorted wholesale slabs -> backend stores sorted ascending by min_quantity
        res = c_a.post(
            f"/api/retail/items/{onion.pk}/tiers/",
            {
                "tiers": [
                    {"min_quantity": "25.000", "unit_price": "30.00", "label": "Sack 25kg+"},
                    {"min_quantity": "5.000", "unit_price": "35.00", "label": "Wholesale 5kg+"},
                ]
            },
            format="json",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data), 2)
        self.assertEqual(Decimal(res.data[0]["min_quantity"]), Decimal("5"))
        self.assertEqual(Decimal(res.data[1]["unit_price"]), Decimal("30.00"))

        # Item list & lookup return price_tiers cleanly
        items = c_a.get("/api/items/").data
        onion_row = next(r for r in items if r["id"] == onion.pk)
        self.assertEqual(len(onion_row["price_tiers"]), 2)
        self.assertEqual(onion_row["price_tiers"][0]["label"], "Wholesale 5kg+")

        # Whole-unit fractional tier rejected; duplicate min_quantity rejected
        frac = c_a.post(
            f"/api/retail/items/{bag.pk}/tiers/",
            {"tiers": [{"min_quantity": "1.500", "unit_price": "1150.00"}]},
            format="json",
        )
        self.assertEqual(frac.status_code, 400)
        dup = c_a.post(
            f"/api/retail/items/{onion.pk}/tiers/",
            {"tiers": [{"min_quantity": "5", "unit_price": "35"}, {"min_quantity": "5.000", "unit_price": "34"}]},
            format="json",
        )
        self.assertEqual(dup.status_code, 400)

        # Tenant isolation: shop B gets 404 reading or editing shop A's tiers
        self.assertEqual(c_b.get(f"/api/retail/items/{onion.pk}/tiers/").status_code, 404)
        self.assertEqual(c_b.post(f"/api/retail/items/{onion.pk}/tiers/", {"tiers": []}, format="json").status_code, 404)

        # Customer repeating a 10 kg bill receives updated 5kg+ wholesale slab rate (₹35 -> e.g. updated ₹33)
        c_a.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": onion.pk, "quantity": "50", "unit_cost": "25.00", "reason": "Opening"},
            format="json",
        )
        cust = c_a.post("/api/retail/customers/", {"name": "Hotel Bulk"}, format="json").data
        c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "customer_id": cust["id"],
                "paid_method": "cash",
                "lines": [{"item_id": onion.pk, "quantity": "10.000", "price": "35.00"}],
            },
            format="json",
        )
        c_a.post(
            f"/api/retail/items/{onion.pk}/tiers/",
            {"tiers": [{"min_quantity": "5.000", "unit_price": "33.00", "label": "Wholesale 5kg+"}]},
            format="json",
        )
        lb = c_a.get(f"/api/retail/customers/{cust['id']}/last-bill/").data
        self.assertEqual(Decimal(lb["lines"][0]["price"]), Decimal("33.00"))
        self.assertTrue(lb["lines"][0]["price_changed"])

    def test_pos_discounts_split_payment_hold_cart_and_void(self):
        c_a, owner_a = self._signup_and_auth("suitepos@example.test", "Suite Mart", ["supermarket"])
        c_b, _ = self._signup_and_auth("suiteother@example.test", "Other Mart", ["supermarket"])

        apple = Item.objects.create(
            shop=owner_a.shop,
            name_en="Apple Fuji",
            category="fruit",
            unit="kg",
            cost_price=Decimal("100.00"),
            selling_price=Decimal("150.00"),
        )
        c_a.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": apple.pk, "quantity": "20", "unit_cost": "100.00", "reason": "Opening"},
            format="json",
        )
        c_a.patch(
            "/api/shop/",
            {
                "gst_number": "33ABCDE1234F1Z5",
                "receipt_footer": "Thank you for shopping!",
                "default_receipt_width": "58",
            },
            format="json",
        )

        # Hold / park cart (does not change stock)
        hold = c_a.post(
            "/api/retail/quotations/",
            {
                "id": str(uuid4()),
                "status": "held",
                "customer_name": "Counter Wait",
                "notes": "Adding more fruits",
                "lines": [{"item_id": apple.pk, "quantity": "2", "price": "150.00"}],
            },
            format="json",
        )
        self.assertEqual(hold.status_code, 201, hold.data)
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=apple).quantity, Decimal("20"))
        held_list = c_a.get("/api/retail/quotations/?status=held").data["results"]
        self.assertEqual(len(held_list), 1)

        # Sale with discount (₹20), extra_charge (₹10.40), round_off (-0.40), and split Cash + UPI
        # Subtotal 300 - 20 + 10.40 - 0.40 = 290.00
        sale = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "discount_amount": "20.00",
                "extra_charge": "10.40",
                "round_off": "-0.40",
                "notes": "Home delivery",
                "payments": [
                    {"method": "cash", "amount": "150.00"},
                    {"method": "upi", "amount": "140.00"},
                ],
                "lines": [{"item_id": apple.pk, "quantity": "2", "price": "150.00"}],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, 201, sale.data)
        self.assertEqual(Decimal(sale.data["subtotal"]), Decimal("300.00"))
        self.assertEqual(Decimal(sale.data["total"]), Decimal("290.00"))
        self.assertEqual(Decimal(sale.data["paid"]), Decimal("290.00"))
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=apple).quantity, Decimal("18"))

        # Thermal receipt renders GSTIN, footer, discount, extra charge
        prt = c_a.get(f"/api/retail/documents/{sale.data['id']}/printout/?width=58")
        self.assertEqual(prt.status_code, 200)
        self.assertIn("33ABCDE1234F1Z5", prt.data["html"])
        self.assertIn("Thank you for shopping!", prt.data["html"])
        self.assertIn("Discount", prt.data["html"])

        # Tenant B cannot void shop A's document
        self.assertEqual(c_b.post(f"/api/retail/documents/{sale.data['id']}/void/", {"reason": "x"}, format="json").status_code, 404)

        # Void open-day bill restores full stock (18 -> 20)
        vd = c_a.post(f"/api/retail/documents/{sale.data['id']}/void/", {"reason": "Wrong entry"}, format="json")
        self.assertEqual(vd.status_code, 200, vd.data)
        self.assertTrue(vd.data["voided"])
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=apple).quantity, Decimal("20"))

    def test_customer_loyalty_advance_credit_freeze_and_aging(self):
        c_a, owner_a = self._signup_and_auth("custcrm@example.test", "CRM Shop", ["kirana_general"])
        rice = Item.objects.create(
            shop=owner_a.shop,
            name_en="Rice Bag",
            category="grain",
            unit="bag",
            cost_price=Decimal("400.00"),
            selling_price=Decimal("500.00"),
        )
        c_a.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": rice.pk, "quantity": "20", "unit_cost": "400.00", "reason": "Init"},
            format="json",
        )
        c_a.patch("/api/shop/", {"loyalty_enabled": True, "loyalty_earn_per_100": 2}, format="json")

        cust = c_a.post(
            "/api/retail/customers/",
            {"name": "Anand Hotel", "phone": "+919876509999", "customer_type": "hotel", "credit_limit": "2000.00"},
            format="json",
        ).data

        # Paid ₹500 earns 5 * 2 = 10 loyalty points
        b1 = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "customer_id": cust["id"],
                "paid_method": "cash",
                "lines": [{"item_id": rice.pk, "quantity": "1", "price": "500.00"}],
            },
            format="json",
        )
        self.assertEqual(b1.status_code, 201)
        self.assertEqual(b1.data["points_earned"], 10)

        # Collect ₹300 advance deposit
        adv = c_a.post(
            f"/api/retail/customers/{cust['id']}/collect/",
            {"id": str(uuid4()), "amount": "300.00", "method": "upi", "allow_advance": True},
            format="json",
        )
        self.assertEqual(adv.status_code, 201, adv.data)
        self.assertEqual(Decimal(adv.data["advance_added"]), Decimal("300.00"))

        # Next bill uses advance + redeems 10 points (₹10 off) + remaining cash
        b2 = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "customer_id": cust["id"],
                "redeem_points": 10,
                "use_advance": True,
                "paid_method": "cash",
                "lines": [{"item_id": rice.pk, "quantity": "1", "price": "500.00"}],
            },
            format="json",
        )
        self.assertEqual(b2.status_code, 201, b2.data)
        # 500 - 10 pts discount = 490 total; 300 advance + 190 cash (NOT 490 cash!)
        self.assertEqual(Decimal(b2.data["total"]), Decimal("490.00"))
        self.assertEqual(b2.data["points_redeemed"], 10)
        cust_db = Customer.objects.get(pk=cust["id"])
        self.assertEqual(cust_db.advance_balance, Decimal("0.00"))
        self.assertEqual(Payment.objects.get(document_id=b2.data["id"], method="advance").amount, Decimal("300.00"))
        self.assertEqual(Payment.objects.get(document_id=b2.data["id"], method="cash").amount, Decimal("190.00"))

        # Voiding b2 restores customer's advance balance (300) and redeemed points
        vd2 = c_a.post(f"/api/retail/documents/{b2.data['id']}/void/", {"reason": "Cancel advance bill"}, format="json")
        self.assertEqual(vd2.status_code, 200, vd2.data)
        cust_db.refresh_from_db()
        self.assertEqual(cust_db.advance_balance, Decimal("300.00"))
        self.assertGreaterEqual(cust_db.loyalty_points, 10)

        # Freeze customer credit -> rejects credit sale
        c_a.patch(f"/api/retail/customers/{cust['id']}/", {"credit_blocked": True}, format="json")
        blocked = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "customer_id": cust["id"],
                "paid_method": "none",
                "lines": [{"item_id": rice.pk, "quantity": "1", "price": "500.00"}],
            },
            format="json",
        )
        self.assertEqual(blocked.status_code, 400)

        aging = c_a.get("/api/retail/customers/aging/")
        self.assertEqual(aging.status_code, 200)
        self.assertIn("0_7", aging.data)

    def test_suite_analytics_cashbook_po_markup_tools_and_tasks(self):
        c_a, owner_a = self._signup_and_auth("suiteall@example.test", "Super Suite", ["supermarket"])
        c_b, _ = self._signup_and_auth("suiteiso@example.test", "Other Suite", ["supermarket"])

        staff_res = c_a.post(
            "/api/staff/",
            {"name": "Cashier Sam", "email": "sam.suite@example.test", "password": "StrongPass!2026"},
            format="json",
        )
        self.assertEqual(staff_res.status_code, 201)
        staff_login = self.client.post(
            "/api/auth/login/",
            {"email": "sam.suite@example.test", "password": "StrongPass!2026"},
            format="json",
        ).data
        c_staff = APIClient()
        c_staff.credentials(HTTP_AUTHORIZATION=f"Bearer {staff_login['access']}")

        bag = Item.objects.create(
            shop=owner_a.shop,
            name_en="Ponni Bag",
            category="grain",
            unit="bag",
            base_unit="kg",
            conversion_factor=Decimal("25.000"),
            cost_price=Decimal("1000.00"),
            regular_price=Decimal("1300.00"),
            selling_price=Decimal("1250.00"),
        )
        # Auto SKU & Barcode + Loose Child SKU creation
        gen = c_a.post(f"/api/retail/items/{bag.pk}/generate-code/")
        self.assertEqual(gen.status_code, 200, gen.data)
        self.assertTrue(gen.data["code"].startswith("SKU"))
        self.assertEqual(len(gen.data["barcode"]), 13)

        loose = c_a.post(
            f"/api/retail/items/{bag.pk}/create-loose/",
            {"name_en": "Ponni Loose", "target_unit": "kg", "conversion_factor": "25", "selling_price": "55.00"},
            format="json",
        )
        self.assertEqual(loose.status_code, 201, loose.data)

        sup = c_a.post(
            "/api/retail/suppliers/",
            {"name": "Delta Mill", "gst_number": "33GST123", "payment_terms_days": 15, "notes": "Morning delivery"},
            format="json",
        ).data

        # Purchase Order (PO) does not add stock until converted
        po = c_a.post(
            "/api/retail/quotations/",
            {
                "id": str(uuid4()),
                "order_kind": "purchase",
                "supplier_id": sup["id"],
                "lines": [{"item_id": bag.pk, "quantity": "4", "price": "1000.00"}],
            },
            format="json",
        )
        self.assertEqual(po.status_code, 201, po.data)
        self.assertEqual(Balance.objects.filter(shop=owner_a.shop, item=bag).count(), 0)
        conv = c_a.post(
            f"/api/retail/quotations/{po.data['id']}/convert/",
            {"document_id": str(uuid4()), "paid_method": "cash"},
            format="json",
        )
        self.assertEqual(conv.status_code, 201, conv.data)
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=bag).quantity, Decimal("4"))

        # Sale + Bank Deposit (bank deposit must NOT inflate P&L expenses)
        c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "paid_method": "cash",
                "lines": [{"item_id": bag.pk, "quantity": "1", "price": "1250.00"}],
            },
            format="json",
        )
        c_a.post(
            "/api/retail/expenses/",
            {"id": str(uuid4()), "entry_type": "expense", "category": "rent", "is_recurring": True, "description": "Shop Rent", "amount": "200.00", "method": "cash"},
            format="json",
        )
        c_a.post(
            "/api/retail/expenses/",
            {"id": str(uuid4()), "entry_type": "bank_deposit", "description": "HDFC Deposit", "amount": "500.00", "method": "cash"},
            format="json",
        )

        cb = c_a.get("/api/retail/cashbook/")
        self.assertEqual(cb.status_code, 200, cb.data)
        self.assertEqual(Decimal(cb.data["deposits_and_draws"]), Decimal("500.00"))
        rep = c_a.get("/api/retail/reports/").data
        self.assertEqual(Decimal(rep["expenses"]), Decimal("200.00"))  # excludes 500 bank deposit

        # Analytics + Bulk Markup + Stickers + Cycle Count + Compare + CSV Exports
        an = c_a.get("/api/retail/analytics/?days=30")
        self.assertEqual(an.status_code, 200, an.data)
        self.assertGreaterEqual(an.data["health_score"]["total"], 0)
        self.assertEqual(len(an.data["hourly_sales"]), 24)
        self.assertEqual(len(an.data["weekday_sales"]), 7)

        mk_prev = c_a.post("/api/retail/bulk-markup/", {"category": "grain", "mode": "pct", "value": "10", "apply": False}, format="json")
        self.assertEqual(mk_prev.status_code, 200)
        self.assertFalse(mk_prev.data["applied"])
        mk_app = c_a.post("/api/retail/bulk-markup/", {"category": "grain", "mode": "pct", "value": "10", "apply": True}, format="json")
        self.assertTrue(mk_app.data["applied"])
        bag.refresh_from_db()
        self.assertEqual(bag.selling_price, Decimal("1375.00"))

        cc = c_a.get("/api/retail/cycle-count/")
        self.assertEqual(cc.status_code, 200)
        self.assertIn("Shelf Cycle Count Sheet", cc.data["html"])

        stk = c_a.post("/api/retail/barcode-stickers/", {"items": [{"item_id": bag.pk, "copies": 3}]}, format="json")
        self.assertEqual(stk.status_code, 200)
        self.assertEqual(stk.data["total_stickers"], 3)

        cmp_res = c_a.get("/api/retail/supplier-compare/")
        self.assertEqual(cmp_res.status_code, 200)
        self.assertEqual(len(cmp_res.data["rows"]), 1)

        for kind in ("items", "stock", "customers", "suppliers", "expenses"):
            ex = c_a.get(f"/api/retail/export/?kind={kind}")
            self.assertEqual(ex.status_code, 200, kind)
            self.assertIn("csv", ex.data)

        # Shop tasks RBAC: owner creates, staff cannot create/delete, staff CAN toggle, tenant B gets 404
        t = c_a.post("/api/retail/tasks/", {"title": "Sweep aisle", "priority": "high"}, format="json")
        self.assertEqual(t.status_code, 201, t.data)
        self.assertEqual(c_staff.post("/api/retail/tasks/", {"title": "Hack"}, format="json").status_code, 403)
        tog = c_staff.post(f"/api/retail/tasks/{t.data['id']}/toggle/", {}, format="json")
        self.assertEqual(tog.status_code, 200)
        self.assertEqual(tog.data["status"], "done")
        self.assertEqual(c_b.post(f"/api/retail/tasks/{t.data['id']}/toggle/", {}, format="json").status_code, 404)

    def test_regression_audit_edge_cases(self):
        c_a, owner_a = self._signup_and_auth("auditreg@example.test", "Audit Mart", ["supermarket"])
        it = Item.objects.create(
            shop=owner_a.shop,
            name_en="Sugar 1kg",
            category="grocery",
            unit="kg",
            cost_price=Decimal("35.00"),
            selling_price=Decimal("50.00"),
        )
        sup1 = c_a.post("/api/retail/suppliers/", {"name": "Sup One", "payment_terms_days": 10}, format="json").data
        sup2 = c_a.post("/api/retail/suppliers/", {"name": "Sup Two", "payment_terms_days": 10}, format="json").data
        cust = c_a.post("/api/retail/customers/", {"name": "Cust Audit", "customer_type": "regular"}, format="json").data

        # Non-sale document rejects sale discount/loyalty flags
        bad_pur = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sup1["id"],
                "discount_amount": "5.00",
                "paid_method": "none",
                "lines": [{"item_id": it.pk, "quantity": "10", "price": "35.00"}],
            },
            format="json",
        )
        self.assertEqual(bad_pur.status_code, 400)

        # Valid credit purchase -> stock ready (10 kg)
        p_ok = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sup1["id"],
                "paid_method": "none",
                "lines": [{"item_id": it.pk, "quantity": "10", "price": "35.00"}],
            },
            format="json",
        )
        self.assertEqual(p_ok.status_code, 201)

        # Party dues annotation accurate when sup1 has balance and sup2 has 0 bills
        sups = c_a.get("/api/retail/suppliers/").data["results"]
        s1_row = next(r for r in sups if r["id"] == sup1["id"])
        s2_row = next(r for r in sups if r["id"] == sup2["id"])
        self.assertEqual(Decimal(s1_row["balance_due"]), Decimal("350.00"))
        self.assertEqual(s1_row["open_invoices"], 1)
        self.assertEqual(Decimal(s2_row["balance_due"]), Decimal("0.00"))
        self.assertEqual(s2_row["open_invoices"], 0)

        # Grant 40 points to cust, then reject discount(40) + redeem_points(30) = 70 > subtotal(50)
        Customer.objects.filter(pk=cust["id"]).update(loyalty_points=40)
        over_disc = c_a.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "sale",
                "customer_id": cust["id"],
                "discount_amount": "40.00",
                "redeem_points": 30,
                "paid_method": "cash",
                "lines": [{"item_id": it.pk, "quantity": "1", "price": "50.00"}],
            },
            format="json",
        )
        self.assertEqual(over_disc.status_code, 400)

        # UUID idempotency rejects discount modification on replay
        uid_sale = str(uuid4())
        s_first = c_a.post(
            "/api/retail/documents/",
            {
                "id": uid_sale,
                "kind": "sale",
                "discount_amount": "5.00",
                "paid_method": "cash",
                "lines": [{"item_id": it.pk, "quantity": "1", "price": "50.00"}],
            },
            format="json",
        )
        self.assertEqual(s_first.status_code, 201)
        s_conflict = c_a.post(
            "/api/retail/documents/",
            {
                "id": uid_sale,
                "kind": "sale",
                "discount_amount": "10.00",
                "paid_method": "cash",
                "lines": [{"item_id": it.pk, "quantity": "1", "price": "50.00"}],
            },
            format="json",
        )
        self.assertEqual(s_conflict.status_code, 400)

        # Expense categories accepted cleanly
        for cat in ("general", "rent", "electricity", "wages", "transport", "packing", "maintenance", "marketing"):
            er = c_a.post(
                "/api/retail/expenses/",
                {"id": str(uuid4()), "entry_type": "expense", "category": cat, "description": f"Test {cat}", "amount": "10.00", "method": "cash"},
                format="json",
            )
            self.assertEqual(er.status_code, 201, f"{cat}: {er.data}")

    def test_mandatory_pos_advance_reconciliation_and_mysql_uniqueness(self):
        c_a, owner_a = self._signup_and_auth("mandatory1@example.test", "Mandatory One", ["supermarket"])
        c_b, _ = self._signup_and_auth("mandatory2@example.test", "Mandatory Two", ["supermarket"])

        # Whole-unit item (10 units -> purchase 10 -> 0) and fractional kg item (10 kg -> 2.750 kg -> 7.250 kg)
        pkt = Item.objects.create(shop=owner_a.shop, name_en="Biscuit Pack", category="grocery", unit="packet", code="BP1", barcode="8901001", cost_price=Decimal("80.00"), selling_price=Decimal("100.00"))
        kg_item = Item.objects.create(shop=owner_a.shop, name_en="Premium Dal", category="grain", unit="kg", code="DAL1", barcode="8901002", cost_price=Decimal("80.00"), selling_price=Decimal("100.00"))
        veg = Item.objects.create(shop=owner_a.shop, name_en="Tomato Audit", category="vegetable", unit="kg", cost_price=Decimal("20.00"), selling_price=Decimal("30.00"))

        sup = c_a.post("/api/retail/suppliers/", {"name": "Mand Sup"}, format="json").data
        cust = c_a.post("/api/retail/customers/", {"name": "Mand Cust"}, format="json").data

        # Stock = 10 pkt & 10 kg; Opening 100 kg veg
        c_a.post("/api/retail/stock/adjust/", {"id": str(uuid4()), "item_id": pkt.pk, "quantity": "10", "unit_cost": "80.00", "reason": "Init"}, format="json")
        c_a.post("/api/retail/stock/adjust/", {"id": str(uuid4()), "item_id": kg_item.pk, "quantity": "10.000", "unit_cost": "80.00", "reason": "Init"}, format="json")
        c_a.post("/api/retail/stock/adjust/", {"id": str(uuid4()), "item_id": veg.pk, "quantity": "100.000", "unit_cost": "20.00", "reason": "Opening"}, format="json")

        # Scenario 1 & 2: 10 units -> 0 left; 2.750 kg -> 7.250 kg left
        s1 = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "paid_method": "cash", "lines": [{"item_id": pkt.pk, "quantity": "10", "price": "100.00"}]}, format="json")
        self.assertEqual(s1.status_code, 201)
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=pkt).quantity, Decimal("0.000"))

        s2 = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "paid_method": "cash", "lines": [{"item_id": kg_item.pk, "quantity": "2.750", "price": "100.00"}]}, format="json")
        self.assertEqual(s2.status_code, 201)
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=kg_item).quantity, Decimal("7.250"))

        # Scenario 3: 1000 bill with 10% discount -> 900.00
        c_a.post("/api/retail/stock/adjust/", {"id": str(uuid4()), "item_id": pkt.pk, "quantity": "50", "unit_cost": "80.00", "reason": "Restock"}, format="json")
        s3 = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "discount_pct": "10.00", "paid_method": "cash", "lines": [{"item_id": pkt.pk, "quantity": "10", "price": "100.00"}]}, format="json")
        self.assertEqual(s3.status_code, 201, s3.data)
        self.assertEqual(Decimal(s3.data["subtotal"]), Decimal("1000.00"))
        self.assertEqual(Decimal(s3.data["discount_amount"]), Decimal("100.00"))
        self.assertEqual(Decimal(s3.data["total"]), Decimal("900.00"))

        # Scenario 5 & 6: Split Cash 400 + UPI 600 -> due 0; Partial 600 on 1000 -> due 400
        s5 = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "payments": [{"method": "cash", "amount": "400.00"}, {"method": "upi", "amount": "600.00"}], "lines": [{"item_id": pkt.pk, "quantity": "10", "price": "100.00"}]}, format="json")
        self.assertEqual(s5.status_code, 201, s5.data)
        self.assertEqual(Decimal(s5.data["paid"]), Decimal("1000.00"))

        s6 = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "customer_id": cust["id"], "paid_method": "cash", "paid_amount": "600.00", "lines": [{"item_id": pkt.pk, "quantity": "10", "price": "100.00"}]}, format="json")
        self.assertEqual(s6.status_code, 201, s6.data)
        cust_ledger = c_a.get(f"/api/retail/customers/{cust['id']}/ledger/").data
        self.assertEqual(Decimal(cust_ledger["balance_due"]), Decimal("400.00"))

        # Phase 6 Mandatory Advance Payment Scenario (separate customer with 0 prior due):
        adv_cust = c_a.post("/api/retail/customers/", {"name": "Advance VIP"}, format="json").data
        cb_before = c_a.get("/api/retail/cashbook/").data
        day_before = c_a.get("/api/retail/day/").data
        rep_before = c_a.get("/api/retail/reports/").data

        # Step A: Deposit 1000 cash before any purchase (and test idempotent replay!)
        adv_uid = str(uuid4())
        dep1 = c_a.post(f"/api/retail/customers/{adv_cust['id']}/collect/", {"id": adv_uid, "amount": "1000.00", "method": "cash", "allow_advance": True}, format="json")
        self.assertEqual(dep1.status_code, 201, dep1.data)
        dep2 = c_a.post(f"/api/retail/customers/{adv_cust['id']}/collect/", {"id": adv_uid, "amount": "1000.00", "method": "cash", "allow_advance": True}, format="json")
        self.assertEqual(dep2.status_code, 201, dep2.data)
        self.assertEqual(CustomerAdvance.objects.filter(shop=owner_a.shop, customer_id=adv_cust["id"]).count(), 1)
        self.assertEqual(Customer.objects.get(pk=adv_cust["id"]).advance_balance, Decimal("1000.00"))

        day_mid = c_a.get("/api/retail/day/").data
        cb_mid = c_a.get("/api/retail/cashbook/").data
        rep_mid = c_a.get("/api/retail/reports/").data
        self.assertEqual(Decimal(day_mid["cash_drawer"]["expected_cash"]) - Decimal(day_before["cash_drawer"]["expected_cash"]), Decimal("1000.00"))
        self.assertEqual(Decimal(cb_mid["cash_in"]) - Decimal(cb_before["cash_in"]), Decimal("1000.00"))
        self.assertEqual(len(cb_mid["entries"]), len(cb_before["entries"]) + 1)
        self.assertEqual(Decimal(rep_mid["totals"].get("sale", 0)), Decimal(rep_before["totals"].get("sale", 0)))  # revenue unchanged

        # Step B: Customer later buys 600 using advance -> remaining advance 400, sales +600, physical cash & cashbook unchanged!
        adv_sale = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "customer_id": adv_cust["id"], "use_advance": True, "paid_method": "cash", "lines": [{"item_id": pkt.pk, "quantity": "6", "price": "100.00"}]}, format="json")
        self.assertEqual(adv_sale.status_code, 201, adv_sale.data)
        self.assertEqual(Customer.objects.get(pk=adv_cust["id"]).advance_balance, Decimal("400.00"))

        day_after = c_a.get("/api/retail/day/").data
        cb_after = c_a.get("/api/retail/cashbook/").data
        rep_after = c_a.get("/api/retail/reports/").data
        self.assertEqual(Decimal(rep_after["totals"]["sale"]) - Decimal(rep_mid["totals"].get("sale", 0)), Decimal("600.00"))
        self.assertEqual(Decimal(day_after["cash_drawer"]["expected_cash"]), Decimal(day_mid["cash_drawer"]["expected_cash"]))  # no 2nd cash increase!
        self.assertEqual(Decimal(cb_after["cash_in"]), Decimal(cb_mid["cash_in"]))
        self.assertEqual(len(cb_after["entries"]), len(cb_mid["entries"]))  # no duplicate cashbook entry!

        # Phase 5 Inventory Reconciliation: Open 100 + Pur 50 - Sold 35 - Waste 5 = 110 kg
        c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "purchase", "supplier_id": sup["id"], "number": "DUP-INV-1", "paid_method": "none", "lines": [{"item_id": veg.pk, "quantity": "50.000", "price": "20.00"}]}, format="json")
        c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "paid_method": "cash", "lines": [{"item_id": veg.pk, "quantity": "35.000", "price": "30.00"}]}, format="json")
        wt = WastageType.objects.first() or WastageType.objects.create(name="Spoiled")
        c_a.post("/api/wastage/", {"id": str(uuid4()), "item_id": veg.pk, "wastage_type_id": wt.pk, "weight_kg": "5.000", "weight_source": "manual"}, format="json")
        self.assertEqual(Balance.objects.get(shop=owner_a.shop, item=veg).quantity, Decimal("110.000"))

        # Phase 8 MySQL Conditional Uniqueness: duplicate supplier invoice # & product code blocked in same shop, allowed in Shop B
        dup_inv = c_a.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "purchase", "supplier_id": sup["id"], "number": "DUP-INV-1", "paid_method": "none", "lines": [{"item_id": veg.pk, "quantity": "1.000", "price": "20.00"}]}, format="json")
        self.assertEqual(dup_inv.status_code, 400)
        dup_code = c_a.post("/api/items/", {"name_en": "Unique Item", "category": "grocery", "unit": "packet", "code": "BP1"}, format="json")
        self.assertEqual(dup_code.status_code, 400)
        other_shop_code = c_b.post("/api/items/", {"name_en": "Unique Item B", "category": "grocery", "unit": "packet", "code": "BP1"}, format="json")
        self.assertEqual(other_shop_code.status_code, 201)

        # Phase 10 A4 2-up Label Pagination: 5 selected labels -> 3 A4 sheets
        from retail.printing import bulk_a4_labels_html
        html_5 = bulk_a4_labels_html([{"item": pkt, "regular": pkt.regular_price, "selling": pkt.selling_price, "photo_url": None} for _ in range(5)])
        self.assertEqual(html_5.count('<section class="a4-sheet">'), 3)
        self.assertIn("width:200mm;height:112.5mm", html_5)

        # Automatic midnight rollover: unclosed past BusinessDay rolls over cleanly on next day without blocking
        from unittest.mock import patch
        from retail.models import BusinessDay, DayAudit
        prev_day = BusinessDay.objects.get(shop=owner_a.shop, status="open")
        tomorrow = prev_day.date + timedelta(days=1)
        with patch("retail.day_service.timezone.localdate", return_value=tomorrow):
            next_sale = c_a.post(
                "/api/retail/documents/",
                {"id": str(uuid4()), "kind": "sale", "paid_method": "cash", "lines": [{"item_id": pkt.pk, "quantity": "1", "price": "100.00"}]},
                format="json",
            )
            self.assertEqual(next_sale.status_code, 201, next_sale.data)
            prev_day.refresh_from_db()
            self.assertEqual(prev_day.status, "closed")
            self.assertTrue(DayAudit.objects.filter(day=prev_day, action="auto_close").exists())
            new_day = c_a.get("/api/retail/day/").data
            self.assertEqual(str(new_day["date"]), tomorrow.isoformat())
            self.assertEqual(new_day["status"], "open")

    def test_manual_customer_return_restock_and_waste(self):
        c, owner = self._signup_and_auth("returns@example.test", "Return Mart", ["vegetable_fruit"])
        tomato = Item.objects.create(
            shop=owner.shop,
            name_en="Country Tomato",
            category="vegetable",
            unit="kg",
            cost_price=Decimal("20.00"),
            selling_price=Decimal("40.00"),
        )
        sup = c.post("/api/retail/suppliers/", {"name": "Koyambedu Farm"}, format="json").data
        c.post("/api/retail/day/", {"opening_cash": "500.00"}, format="json")

        # Purchase 10 kg @ ₹20 on credit so cash drawer stays ₹500.00
        pur = c.post(
            "/api/retail/documents/",
            {
                "id": str(uuid4()),
                "kind": "purchase",
                "supplier_id": sup["id"],
                "paid_method": "none",
                "lines": [{"item_id": tomato.pk, "quantity": "10", "price": "20.00"}],
            },
            format="json",
        )
        self.assertEqual(pur.status_code, 201, pur.data)
        self.assertEqual(Balance.objects.get(shop=owner.shop, item=tomato).quantity, Decimal("10.000"))

        # 1. Customer returns 2 kg in good condition -> Restock (+2 kg shelf stock) + ₹80 cash refund
        ret1_id = str(uuid4())
        payload1 = {
            "id": ret1_id,
            "item_id": tomato.pk,
            "quantity": "2",
            "disposition": "restock",
            "refund_price": "40.00",
            "refund_method": "cash",
            "notes": "Fresh pack unopened",
        }
        ret1 = c.post("/api/retail/returns/", payload1, format="json")
        self.assertEqual(ret1.status_code, 201, ret1.data)
        self.assertEqual(ret1.data["disposition"], "restock")
        self.assertIsNone(ret1.data["wastage_id"])
        # Idempotent retry must not double-add stock
        ret1_dup = c.post("/api/retail/returns/", payload1, format="json")
        self.assertIn(ret1_dup.status_code, (200, 201))
        self.assertEqual(Balance.objects.get(shop=owner.shop, item=tomato).quantity, Decimal("12.000"))

        day_after_restock = c.get("/api/retail/day/").data
        self.assertEqual(Decimal(day_after_restock["cash_drawer"]["cash_refunds"]), Decimal("80.00"))
        self.assertEqual(Decimal(day_after_restock["cash_drawer"]["expected_cash"]), Decimal("420.00"))

        # 2. Customer returns 1 kg spoiled item -> Waste (0 net change to healthy shelf stock, recorded in Wastage)
        wt = WastageType.objects.filter(is_active=True).first() or WastageType.objects.create(name="Customer Return")
        ret2_id = str(uuid4())
        ret2 = c.post(
            "/api/retail/returns/",
            {
                "id": ret2_id,
                "item_id": tomato.pk,
                "quantity": "1",
                "disposition": "waste",
                "refund_price": "40.00",
                "refund_method": "upi",
                "wastage_type_id": wt.pk,
                "notes": "Bruised on way home",
            },
            format="json",
        )
        self.assertEqual(ret2.status_code, 201, ret2.data)
        self.assertEqual(ret2.data["disposition"], "waste")
        self.assertTrue(ret2.data["wastage_id"])
        # Healthy shelf stock stays at 12.000 kg (neither inflated to 13 nor double-deducted to 11)
        self.assertEqual(Balance.objects.get(shop=owner.shop, item=tomato).quantity, Decimal("12.000"))
        waste_row = Wastage.objects.get(pk=ret2.data["wastage_id"], shop=owner.shop)
        self.assertEqual(waste_row.weight_kg, Decimal("1.000"))
        self.assertEqual(waste_row.total_cost, Decimal("20.00"))

        # Cash drawer unchanged by UPI refund; Cashbook reflects ₹80 cash_out & ₹40 digital_out
        day_after_waste = c.get("/api/retail/day/").data
        self.assertEqual(Decimal(day_after_waste["cash_drawer"]["expected_cash"]), Decimal("420.00"))
        cb = c.get("/api/retail/cashbook/").data
        self.assertEqual(Decimal(cb["cash_out"]), Decimal("80.00"))
        self.assertEqual(Decimal(cb["digital_out"]), Decimal("40.00"))
        self.assertTrue(any("Refund" in e.get("title", "") for e in cb["entries"]))

        # Listing endpoint returns both returns with metadata
        ret_list = c.get("/api/retail/returns/")
        self.assertEqual(ret_list.status_code, 200)
        self.assertEqual(len(ret_list.data["results"]), 2)

        # Tenant isolation: another shop cannot return Shop A's item or see Shop A's returns
        c_b, _ = self._signup_and_auth("returns_b@example.test", "Other Mart", ["supermarket"])
        cross = c_b.post(
            "/api/retail/returns/",
            {"id": str(uuid4()), "item_id": tomato.pk, "quantity": "1", "disposition": "restock", "refund_price": "40.00", "refund_method": "cash"},
            format="json",
        )
        self.assertEqual(cross.status_code, 400)
        self.assertEqual(len(c_b.get("/api/retail/returns/").data["results"]), 0)

        # Voiding the spoiled customer return reverses & deletes its linked Wastage without altering shelf stock
        void_res = c.post(f"/api/retail/documents/{ret2_id}/void/", {"reason": "Entered wrong item"}, format="json")
        self.assertEqual(void_res.status_code, 200, void_res.data)
        self.assertFalse(Wastage.objects.filter(pk=ret2.data["wastage_id"]).exists())
        self.assertEqual(Balance.objects.get(shop=owner.shop, item=tomato).quantity, Decimal("12.000"))

    def test_stock_adjust_remove_correction_vs_waste(self):
        c, owner = self._signup_and_auth("adjustremove@example.test", "Adjust Mart", ["vegetable_fruit"])
        onion = Item.objects.create(
            shop=owner.shop,
            name_en="Big Onion",
            category="vegetable",
            unit="kg",
            cost_price=Decimal("30.00"),
            selling_price=Decimal("50.00"),
        )
        c.post("/api/retail/day/", {"opening_cash": "200.00"}, format="json")
        add_res = c.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": onion.pk, "quantity": "10", "unit_cost": "30.00", "reason": "Morning crate"},
            format="json",
        )
        self.assertEqual(add_res.status_code, 201, add_res.data)

        # 1. Remove 2 kg as Correction -> deducts stock (10 -> 8), creates NO Wastage record
        corr_res = c.post(
            "/api/retail/stock/adjust/",
            {"id": str(uuid4()), "item_id": onion.pk, "quantity": "-2", "disposition": "correction", "reason": "Counted short"},
            format="json",
        )
        self.assertEqual(corr_res.status_code, 201, corr_res.data)
        self.assertEqual(Balance.objects.get(shop=owner.shop, item=onion).quantity, Decimal("8.000"))
        self.assertEqual(Wastage.objects.filter(shop=owner.shop).count(), 0)

        # 2. Remove 1.5 kg as Spoiled / Waste -> deducts stock (8 -> 6.5) AND logs Wastage at batch cost (1.5 * 30 = 45.00)
        wt = WastageType.objects.filter(is_active=True).first() or WastageType.objects.create(name="Rotten")
        waste_adj_id = str(uuid4())
        waste_payload = {
            "id": waste_adj_id,
            "item_id": onion.pk,
            "quantity": "-1.5",
            "disposition": "waste",
            "wastage_type_id": wt.pk,
            "reason": wt.name,
        }
        waste_res = c.post("/api/retail/stock/adjust/", waste_payload, format="json")
        self.assertEqual(waste_res.status_code, 201, waste_res.data)
        self.assertEqual(waste_res.data["disposition"], "waste")
        self.assertEqual(waste_res.data["wastage_id"], waste_adj_id)
        # Idempotent retry must not double-deduct stock or create duplicate Wastage
        waste_dup = c.post("/api/retail/stock/adjust/", waste_payload, format="json")
        self.assertIn(waste_dup.status_code, (200, 201))
        self.assertEqual(Balance.objects.get(shop=owner.shop, item=onion).quantity, Decimal("6.500"))
        w = Wastage.objects.get(pk=waste_adj_id, shop=owner.shop)
        self.assertEqual(w.weight_kg, Decimal("1.500"))
        self.assertEqual(w.total_cost, Decimal("45.00"))


@override_settings(
    DEBUG=True,
    PUBLIC_SIGNUP_ENABLED=True,
    SIGNUP_REQUIRE_EMAIL=False,
    ENFORCE_SUBSCRIPTION=False,
)
class ConcurrentBillingTests(TransactionTestCase):
    def test_concurrent_last_unit_sale_and_duplicate_product_code(self):
        cache.clear()
        client = APIClient()
        client.post(
            "/api/auth/signup/",
            {
                "shop_name": "Concurrent Shop",
                "name": "Owner",
                "email": "conc@example.test",
                "password": "StrongPass!2026",
                "shop_types": ["supermarket"],
                "seed_catalogue": False,
                "accept_legal": True,
                "legal_version": "development-draft-v1",
            },
            format="json",
        )
        token = client.post("/api/auth/login/", {"email": "conc@example.test", "password": "StrongPass!2026"}, format="json").data["access"]
        shop = Shop.objects.get(name="Concurrent Shop")
        it = Item.objects.create(shop=shop, name_en="Last Box", category="grocery", unit="box", cost_price=Decimal("50.00"), selling_price=Decimal("80.00"))
        auth_client = APIClient()
        auth_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        auth_client.post("/api/retail/stock/adjust/", {"id": str(uuid4()), "item_id": it.pk, "quantity": "1", "unit_cost": "50.00", "reason": "One left"}, format="json")

        from django.db import connection
        if connection.vendor == "sqlite":
            # In-memory SQLite serializes writes globally; verify back-to-back strict stock guard + run real threads on MySQL test runner
            r1 = auth_client.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "paid_method": "cash", "lines": [{"item_id": it.pk, "quantity": "1", "price": "80.00"}]}, format="json")
            r2 = auth_client.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "paid_method": "cash", "lines": [{"item_id": it.pk, "quantity": "1", "price": "80.00"}]}, format="json")
            self.assertEqual([r1.status_code, r2.status_code], [201, 400])
        else:
            barrier = threading.Barrier(2)
            results = []

            def buy():
                connections.close_all()
                c = APIClient()
                c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
                try:
                    barrier.wait(timeout=5)
                    r = c.post("/api/retail/documents/", {"id": str(uuid4()), "kind": "sale", "paid_method": "cash", "lines": [{"item_id": it.pk, "quantity": "1", "price": "80.00"}]}, format="json")
                    results.append(r.status_code)
                finally:
                    connections.close_all()

            t1 = threading.Thread(target=buy)
            t2 = threading.Thread(target=buy)
            t1.start(); t2.start()
            t1.join(); t2.join()
            self.assertEqual(sorted(results), [201, 400], f"Expected 1 win and 1 insufficient-stock failure, got {results}")
        self.assertEqual(Balance.objects.get(shop=shop, item=it).quantity, Decimal("0.000"))

        # Concurrent duplicate item code creation under MySQL lock_shop
        if connection.vendor != "sqlite":
            c_barrier = threading.Barrier(2)
            c_results = []

            def make_item(idx):
                connections.close_all()
                c = APIClient()
                c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
                try:
                    c_barrier.wait(timeout=5)
                    r = c.post("/api/items/", {"name_en": f"Conc Item {idx}", "category": "grocery", "unit": "packet", "code": "RACE-01"}, format="json")
                    c_results.append(r.status_code)
                finally:
                    connections.close_all()

            ct1 = threading.Thread(target=make_item, args=(1,))
            ct2 = threading.Thread(target=make_item, args=(2,))
            ct1.start(); ct2.start()
            ct1.join(); ct2.join()
            self.assertEqual(sorted(c_results), [201, 400], f"Expected 1 win and 1 duplicate code rejection, got {c_results}")



