from decimal import Decimal
from datetime import timedelta
from uuid import uuid4
from unittest.mock import patch
from django.test import TestCase
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from accounts.models import Shop,User
from tracking.models import Item,WastageType
from .models import Balance,StockBatch,Movement,Document,SalesReport,DayAudit,PriceHistory,BusinessDay,DeviceJob

class DailyTests(TestCase):
    def setUp(self):
        self.shop=Shop.objects.create(name="Fresh shop")
        self.other=Shop.objects.create(name="Other shop")
        self.owner=User.objects.create_user(email="daily@shop.test",password="password123",shop=self.shop,name="Owner",role="owner")
        self.foreign=User.objects.create_user(email="other@shop.test",password="password123",shop=self.other,name="Other",role="owner")
        self.staff=User.objects.create_user(email="staff@shop.test",password="password123",shop=self.shop,name="Staff")
        self.item=Item.objects.create(shop=self.shop,name_en="Tomato",category="vegetable",cost_price=30,selling_price=40,code="1001")
        self.other_item=Item.objects.create(shop=self.other,name_en="Other",category="fruit",cost_price=1,selling_price=2,code="1001")
        self.c=APIClient(); self.c.force_authenticate(self.owner)
        self.date=timezone.localdate()
        self.supplier=self.post("suppliers/",{"name":"Market"}).data["id"]
    def post(self,path,data):return self.c.post("/api/retail/"+path,data,format="json")
    def get(self,path):return self.c.get("/api/retail/"+path)
    def purchase(self,q,p,**extra):
        return self.post("documents/",{"id":str(uuid4()),"kind":"purchase","supplier_id":self.supplier,"lines":[{"item_id":self.item.pk,"quantity":q,"price":p,**extra}]})
    def device(self,name="Counter"):
        r=self.post("devices/",{"name":name,"transport":"file","sales_enabled":True});self.assertEqual(r.status_code,201,r.data);return r.data["id"]
    def stage(self,d,content):return self.post(f"devices/{d}/sales-report/",{"date":str(self.date),"csv":content})
    def apply(self,r):return self.post(f"sales-reports/{r['id']}/",{"preview_digest":r["preview_digest"]})
    def close(self,count,reason="",skip_reason=""):
        d=self.get("day/").data
        return self.post(f"days/{d['day']}/close/",{"expected":d["digest"],"counts":[{"item_id":self.item.pk,"physical":count,"reason":reason}],"skip_reason":skip_reason})
    def test_fifo_actual_revenue_import_idempotency(self):
        self.assertEqual(self.purchase("25","30").status_code,201)
        self.assertEqual(self.purchase("40","40").status_code,201)
        d=self.device()
        csv="code,sold_quantity,sales_revenue,discount\n1001,30,1499.99,20\n"
        stage=self.stage(d,csv);self.assertEqual(stage.status_code,200,stage.data)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("65"))
        self.assertEqual(stage.data["errors"],[])
        applied=self.apply(stage.data);self.assertEqual(applied.status_code,200,applied.data)
        self.assertEqual(applied.data["status"],"applied")
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("35"))
        self.assertEqual(self.apply(stage.data).status_code,200)
        self.assertEqual(self.stage(d,csv).data["id"],stage.data["id"])
        self.assertEqual(self.stage(d,csv.replace("1499.99","1500")).status_code,400)
        sale=Document.objects.get(kind="sale")
        self.assertEqual(sale.total,Decimal("1499.99"))
        self.assertEqual(sale.lines.get().cost_total,Decimal("950"))
        self.assertEqual(Decimal(self.get("day/").data["financials"]["gross_profit"]),Decimal("549.99"))
    def test_unknown_mapping_stale_preview_and_multiple_counters(self):
        self.purchase("20","30");a=self.device("A");b=self.device("B")
        r=self.stage(a,"code,sold_quantity,sales_revenue\nXYZ,4,200\n").data
        self.assertTrue(r["errors"]);self.assertEqual(self.apply(r).status_code,400)
        self.assertEqual(self.post(f"devices/{a}/mapping/",{"plu":"XYZ","item_id":self.item.pk}).status_code,200)
        refreshed=self.get(f"sales-reports/{r['id']}/").data
        self.assertEqual(self.apply(r).status_code,400)
        self.assertEqual(self.apply(refreshed).status_code,200)
        other=self.stage(b,"code,sold_quantity,sales_revenue\n1001,3,120\n").data
        self.assertEqual(self.apply(other).status_code,200)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("13"))
        self.assertEqual(self.get("day/").data["missing_devices"],[])
    def test_daily_close_reconciliation_and_carry_forward(self):
        self.purchase("10","30");old=self.get("day/").data
        self.assertEqual(self.close("8").status_code,400)
        self.assertEqual(self.close("8","Counted shortage").status_code,200)
        day=BusinessDay.objects.get(shop=self.shop)
        self.assertEqual(day.status,"closed");self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("8"))
        self.assertEqual(Movement.objects.filter(kind="reconciliation").count(),1)
        self.assertEqual(self.purchase("1","30").status_code,400)
        self.assertEqual(self.post(f"days/{day.pk}/close/",{"expected":old["digest"],"counts":[]}).status_code,400)
        tomorrow=self.date+timedelta(days=1)
        with patch("retail.day_service.timezone.localdate",return_value=tomorrow):
            new=self.post("day/",{});self.assertEqual(new.status_code,200,new.data)
            self.assertEqual(Decimal(new.data["rows"][0]["opening"]),Decimal("8"))
            self.assertEqual(self.post(f"days/{day.pk}/reopen/",{"reason":"old day"}).status_code,400)
    def test_reopen_audit_and_stale_count(self):
        self.purchase("10","30");original=self.get("day/").data
        self.purchase("1","40")
        stale=self.post(f"days/{original['day']}/close/",{"expected":original["digest"],"counts":[{"item_id":self.item.pk,"physical":"10","reason":"test"}]})
        self.assertEqual(stale.status_code,400)
        self.assertEqual(self.close("11").status_code,200)
        day=BusinessDay.objects.get(shop=self.shop)
        self.assertEqual(self.post(f"days/{day.pk}/reopen/",{"reason":"Owner recount"}).status_code,200)
        self.assertEqual(DayAudit.objects.filter(day=day).count(),2)
        self.assertEqual(self.close("10","Recount").status_code,200)
        self.assertEqual(DayAudit.objects.filter(day=day).count(),3)
    def test_returns_restock_and_damaged(self):
        self.purchase("10","30");d=self.device()
        r=self.stage(d,"code,sold_quantity,sales_revenue,returned_quantity,refund,restocked_quantity\n1001,6,300,2,90,1\n")
        self.assertEqual(self.apply(r.data).status_code,200)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("5"))
        ret=Document.objects.get(kind="sale_return")
        self.assertEqual(ret.total,Decimal("90"));self.assertEqual(ret.lines.get().cost_total,Decimal("30"))
        self.assertEqual(StockBatch.objects.get(item=self.item).remaining,Decimal("5"))
    def test_bulk_price_conflict_and_queue(self):
        self.purchase("10","30");d=self.device()
        r=self.post("bulk-prices/",{"rows":[{"item_id":self.item.pk,"expected":"40","price":"50"}]})
        self.assertEqual(r.status_code,200,r.data);self.assertEqual(len(r.data["queued_jobs"]),1)
        self.assertEqual(DeviceJob.objects.get(device_id=d).status,"queued")
        self.assertEqual(StockBatch.objects.get(item=self.item).cost,Decimal("30"))
        self.assertEqual(self.post("bulk-prices/",{"rows":[{"item_id":self.item.pk,"expected":"40","price":"55"}]}).status_code,400)
        self.assertEqual(PriceHistory.objects.filter(item=self.item,selling_price=50).count(),1)
        self.assertEqual(self.post("bulk-prices/",{"rows":[{"item_id":self.other_item.pk,"expected":"2","price":"3"}]}).status_code,400)
    def test_agent_file_import_no_auto_confirmation(self):
        self.purchase("10","30");d=self.device()
        token=self.post(f"devices/{d}/provision/",{}).data["token"]
        agent=APIClient();path=f"/api/retail/agent/{d}/sales/"
        payload={"date":str(self.date),"csv":"code,sold_quantity,sales_revenue\n1001,2,100\n"}
        self.assertEqual(agent.post(path,payload,format="json").status_code,403)
        r=agent.post(path,payload,format="json",HTTP_AUTHORIZATION="Device "+token)
        self.assertEqual(r.status_code,200,r.data);self.assertEqual(r.data["status"],"staged")
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("10"))
        self.assertEqual(self.close("10",skip_reason="skip").status_code,400)
        self.assertEqual(self.apply(self.get(f"sales-reports/{r.data['id']}/").data).status_code,200)
        self.assertEqual(self.close("8").status_code,200)
    def test_csv_xlsx_file_and_manual_overlap(self):
        from openpyxl import Workbook
        from io import BytesIO
        self.purchase("10","30");d=self.device()
        stream=BytesIO();w=Workbook();w.active.append(["code","sold_quantity","sales_revenue"]);w.active.append(["1001",2,99]);w.save(stream)
        r=self.c.post(f"/api/retail/devices/{d}/sales-report/",{"date":str(self.date),"file":SimpleUploadedFile("report.xlsx",stream.getvalue())},format="multipart")
        self.assertEqual(r.status_code,200,r.data)
        sale=self.post("documents/",{"id":str(uuid4()),"kind":"sale","lines":[{"item_id":self.item.pk,"quantity":"1","price":"50"}]})
        self.assertEqual(sale.status_code,201)
        self.assertEqual(self.apply(self.get(f"sales-reports/{r.data['id']}/").data).status_code,400)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("9"))
        # Voiding the manual sale allows the EOD billing-machine import to apply cleanly
        self.assertEqual(self.post(f"documents/{sale.data['id']}/void/",{"reason":"Test void"}).status_code,200)
        refreshed=self.get(f"sales-reports/{r.data['id']}/").data
        self.assertEqual(refreshed["errors"],[])
        self.assertEqual(self.apply(refreshed).status_code,200)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("8"))
    def test_tenant_and_staff_isolation(self):
        self.purchase("10","30");d=self.device()
        report=self.stage(d,"code,sold_quantity,sales_revenue\n1001,2,100\n").data
        day=self.get("day/").data["day"]
        self.c.force_authenticate(self.foreign)
        self.assertEqual(self.get(f"sales-reports/{report['id']}/").status_code,404)
        self.assertEqual(self.get(f"days/{day}/").status_code,404)
        self.assertEqual(self.post(f"devices/{d}/mapping/",{"plu":"x","item_id":self.other_item.pk}).status_code,404)
        self.c.force_authenticate(self.staff)
        self.assertEqual(self.get("day/").status_code,403)
        self.assertEqual(self.get("batches/").status_code,403)
    def test_freshness_priority(self):
        self.purchase("10","30",expiry=str(self.date+timedelta(days=5)))
        self.purchase("10","40",expiry=str(self.date+timedelta(days=1)))
        r=self.post("documents/",{"id":str(uuid4()),"kind":"sale","lines":[{"item_id":self.item.pk,"quantity":"5","price":"60"}]})
        self.assertEqual(r.status_code,201,r.data)
        self.assertEqual(Document.objects.get(kind="sale").lines.get().cost_total,Decimal("200"))
    def test_reject_replace_missing_device_gate(self):
        self.purchase("10","30");d=self.device()
        r=self.stage(d,"code,sold_quantity,sales_revenue\n1001,20,100\n").data
        self.assertTrue(r["errors"]);self.assertEqual(self.apply(r).status_code,400)
        self.assertEqual(self.post(f"sales-reports/{r['id']}/reject/",{"reason":"Incorrect file"}).status_code,200)
        self.assertEqual(self.close("10").status_code,400)
        r=self.stage(d,"code,sold_quantity,sales_revenue\n").data
        self.assertEqual(self.apply(r).status_code,200)
        self.assertEqual(self.close("10").status_code,200)

    def test_void_and_replace_applied_report(self):
        self.purchase("10","30");d=self.device()
        data=self.stage(d,"code,sold_quantity,sales_revenue,returned_quantity,refund,restocked_quantity\n1001,6,300,2,90,1\n").data
        self.assertEqual(self.apply(data).status_code,200)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("5"))
        r=self.post(f"sales-reports/{data['id']}/void/",{"reason":"Counter exported wrong totals"})
        self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("10"))
        self.assertEqual(StockBatch.objects.get(item=self.item).remaining,Decimal("10"))
        self.assertEqual(Document.objects.filter(source="machine",voided=True).count(),2)
        self.assertEqual(Decimal(self.get("day/").data["financials"]["net_sales"]),Decimal("0"))
        replacement=self.stage(d,"code,sold_quantity,sales_revenue\n1001,3,150\n")
        self.assertEqual(self.apply(replacement.data).status_code,200)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("7"))

    def test_void_blocked_after_dependent_movement(self):
        self.purchase("10","30");d=self.device()
        data=self.stage(d,"code,sold_quantity,sales_revenue\n1001,3,150\n").data
        self.assertEqual(self.apply(data).status_code,200)
        self.purchase("1","40")
        self.assertEqual(self.post(f"sales-reports/{data['id']}/void/",{"reason":"mistake"}).status_code,400)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("8"))

    def test_closed_wastage_and_batch_reversal(self):
        self.purchase("10","30");typ=WastageType.objects.first()
        self.c.force_authenticate(self.staff)
        entry={"id":str(uuid4()),"item_id":self.item.pk,"weight_kg":"2","wastage_type_id":typ.pk,"weight_source":"manual"}
        self.assertEqual(self.c.post("/api/wastage/",entry,format="json").status_code,201)
        self.c.force_authenticate(self.owner)
        self.assertEqual(self.close("8").status_code,200)
        self.assertEqual(self.c.delete("/api/wastage/"+entry["id"]+"/").status_code,400)
        day=BusinessDay.objects.get(shop=self.shop)
        self.assertEqual(self.post(f"days/{day.pk}/reopen/",{"reason":"Correct evidence"}).status_code,200)
        self.assertEqual(self.c.delete("/api/wastage/"+entry["id"]+"/").status_code,204)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("10"))
