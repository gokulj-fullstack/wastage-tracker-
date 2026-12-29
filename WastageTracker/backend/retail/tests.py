from uuid import uuid4
from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from accounts.models import Shop, User
from tracking.models import Item, WastageType
from .models import Supplier,Balance,Document,Movement,PriceHistory,DeviceJob
from .printing import label_html

class RetailTests(TestCase):
    def setUp(self):
        self.shop=Shop.objects.create(name="A")
        self.other=Shop.objects.create(name="B")
        self.owner=User.objects.create_user(email="owner@a.test",password="password123",shop=self.shop,name="Owner",role="owner")
        self.staff=User.objects.create_user(email="staff@a.test",password="password123",shop=self.shop,name="Staff")
        self.foreign=User.objects.create_user(email="owner@b.test",password="password123",shop=self.other,name="Other",role="owner")
        self.item=Item.objects.create(shop=self.shop,name_en="Apple",category="fruit",cost_price=10,selling_price=20,code="APPLE")
        self.item2=Item.objects.create(shop=self.shop,name_en="Pear",category="fruit",cost_price=10,selling_price=20,code="PEAR")
        self.foreign_item=Item.objects.create(shop=self.other,name_en="Other",category="fruit",cost_price=10)
        self.supplier=Supplier.objects.create(shop=self.shop,name="Vendor")
        self.foreign_supplier=Supplier.objects.create(shop=self.other,name="Other vendor")
        self.c=APIClient(); self.c.force_authenticate(self.owner)
    def post(self,path,data):
        return self.c.post("/api/retail/"+path,data,format="json")
    def invoice(self,kind="purchase",qty="10",price="10",item=None,**kw):
        data={"id":str(uuid4()),"kind":kind,"lines":[{"item_id":(item or self.item).pk,"quantity":qty,"price":price}]}
        if kind=="purchase":data["supplier_id"]=self.supplier.pk
        data.update(kw)
        return self.post("documents/",data)
    def test_baseline_existing_item_price_history(self):
        r=self.c.patch(f"/api/items/{self.item.pk}/",{"selling_price":"25","code":"A-01"},format="json")
        self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(PriceHistory.objects.get(item=self.item).selling_price,Decimal("25"))
        self.assertEqual(r.data["icon_key"],"")
    def test_purchase_sale_returns_wastage(self):
        p=self.invoice(); self.assertEqual(p.status_code,201,p.data)
        p2=self.invoice(qty="10",price="20"); self.assertEqual(p2.status_code,201,p2.data)
        self.assertEqual(Balance.objects.get(item=self.item).average_cost,Decimal("15"))
        sale=self.invoice("sale","4","30"); self.assertEqual(sale.status_code,201,sale.data)
        ret=self.invoice("sale_return","1","0",original_id=sale.data["id"]); self.assertEqual(ret.status_code,201,ret.data)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("17"))
        bad=self.invoice("sale_return","4","0",original_id=sale.data["id"]); self.assertEqual(bad.status_code,400)
        typ=WastageType.objects.first()
        self.c.force_authenticate(self.staff)
        entry={"id":str(uuid4()),"item_id":self.item.pk,"weight_kg":"2","wastage_type_id":typ.pk,"weight_source":"manual"}
        r=self.c.post("/api/wastage/",entry,format="json");self.assertEqual(r.status_code,201,r.data)
        r=self.c.post("/api/wastage/",entry,format="json");self.assertEqual(r.status_code,200)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("15"))
        self.c.force_authenticate(self.owner)
        self.assertEqual(self.c.delete("/api/wastage/"+entry["id"]+"/").status_code,204)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("17"))
        r=self.c.get("/api/retail/reports/");self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(r.data["product_profit"][0]["gross_profit"],Decimal("60"))
    def test_rollback_and_cross_shop(self):
        r=self.invoice(item=self.foreign_item);self.assertEqual(r.status_code,400)
        r=self.invoice(supplier_id=self.foreign_supplier.pk);self.assertEqual(r.status_code,400)
        r=self.invoice();self.assertEqual(r.status_code,201,r.data)
        r=self.invoice("sale",lines=[{"item_id":self.item.pk,"quantity":"2","price":"20"},{"item_id":self.item2.pk,"quantity":"2","price":"20"}])
        self.assertEqual(r.status_code,400,r.data)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("10"))
        self.assertEqual(Document.objects.count(),1)
        self.c.force_authenticate(self.foreign)
        r=self.c.get("/api/retail/documents/");self.assertEqual(r.data["count"],0)
        self.assertEqual(self.c.get("/api/retail/documents/"+str(Document.objects.first().pk)+"/").status_code,404)
        self.c.force_authenticate(self.staff)
        self.assertEqual(self.c.get("/api/retail/stock/").status_code,403)
        self.assertEqual(self.post("suppliers/",{"name":"X"}).status_code,403)
    def test_payments_and_retries(self):
        uid=str(uuid4())
        p=self.invoice(id=uid);self.assertEqual(p.status_code,201,p.data)
        self.assertEqual(self.invoice(id=uid).status_code,200)
        self.assertEqual(self.invoice(id=uid,qty="12").status_code,400)
        data={"id":str(uuid4()),"document_id":uid,"amount":"40","method":"cash"}
        self.assertEqual(self.post("payments/",data).status_code,201)
        self.assertEqual(self.post("payments/",data).status_code,200)
        self.assertEqual(self.post("payments/",{**data,"id":str(uuid4()),"amount":"61"}).status_code,400)
        self.assertEqual(self.post("expenses/",{"id":str(uuid4()),"amount":"10","description":"Freight","supplier_id":self.foreign_supplier.pk}).status_code,404)
    def test_opening_and_adjustment(self):
        d={"id":str(uuid4()),"item_id":self.item.pk,"quantity":"5","reason":"opening"}
        self.assertEqual(self.post("stock/adjust/",d).status_code,201)
        self.assertEqual(self.post("stock/adjust/",d).status_code,200)
        self.assertEqual(self.post("stock/adjust/",{**d,"id":str(uuid4()),"quantity":"-6"}).status_code,400)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("5"))
        self.assertEqual(Movement.objects.count(),1)
    def test_category_and_codes(self):
        cat=self.post("categories/",{"name":"Fresh"});self.assertEqual(cat.status_code,201)
        r=self.c.patch(f"/api/items/{self.item.pk}/",{"retail_category":cat.data["id"]},format="json");self.assertEqual(r.status_code,200)
        self.c.force_authenticate(self.foreign)
        r=self.c.patch(f"/api/items/{self.foreign_item.pk}/",{"retail_category":cat.data["id"]},format="json");self.assertEqual(r.status_code,400)
    def test_hardware_no_false_confirmation(self):
        r=self.post("devices/",{"name":"Relay","transport":"file","adapter":"generic_csv"});self.assertEqual(r.status_code,201,r.data)
        pk=r.data["id"]
        provision=self.post(f"devices/{pk}/provision/",{});self.assertEqual(provision.status_code,200)
        job=self.post(f"devices/{pk}/sync/",{});self.assertEqual(job.status_code,201,job.data)
        self.assertEqual(job.data["status"],"queued")
        agent=APIClient(); url=f"/api/retail/agent/{pk}/"; headers={"HTTP_AUTHORIZATION":"Device "+provision.data["token"]}
        self.assertEqual(agent.post(url,{},format="json").status_code,403)
        pull=agent.post(url,{},format="json",**headers);self.assertEqual(pull.status_code,200,pull.data)
        self.assertIn("APPLE",pull.data["csv"])
        ack={"job_id":job.data["id"],"digest":job.data["digest"],"status":"confirmed"}
        self.assertEqual(agent.post(url,ack,format="json",**headers).status_code,400)
        ack["status"]="exported"
        self.assertEqual(agent.post(url,ack,format="json",**headers).data["status"],"exported")
        self.assertEqual(DeviceJob.objects.get(pk=job.data["id"]).status,"exported")
        self.item.selling_price=30;self.item.save()
        retry=self.post(f"jobs/{job.data['id']}/retry/",{});self.assertEqual(retry.data["status"],"conflict")
    def test_preview_import_and_print(self):
        data={"csv":"code,name,price\nAPPLE,Apple fresh,35.00\n"}
        r=self.post("catalogue-import/",data);self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(self.post("catalogue-import/",{**data,"confirm":True,"expected":"bad"}).status_code,400)
        self.assertEqual(self.post("catalogue-import/",{**data,"confirm":True,"expected":r.data["digest"]}).status_code,200)
        self.item.refresh_from_db();self.assertEqual(self.item.selling_price,Decimal("35"))
        self.assertIn("<svg",label_html(self.item))
        doc=self.invoice(); self.assertEqual(doc.status_code,201,doc.data)
        printout=self.c.get(f"/api/retail/documents/{doc.data['id']}/printout/?width=58");self.assertEqual(printout.status_code,200,printout.data);self.assertIn("58mm",printout.data["html"])
    def test_invoice_photo_is_private(self):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from tempfile import TemporaryDirectory
        from pathlib import Path
        d=self.invoice();self.assertEqual(d.status_code,201,d.data)
        b=BytesIO(); Image.new("RGB",(32,32)).save(b,format="JPEG")
        with TemporaryDirectory() as tmp, override_settings(PRIVATE_PHOTO_ROOT=Path(tmp), DEBUG=True):
            r=self.c.post(f"/api/retail/documents/{d.data['id']}/photo/",{"photo":SimpleUploadedFile("bill.jpg",b.getvalue(),content_type="image/jpeg")},format="multipart")
            self.assertEqual(r.status_code,200,r.data)
            path=f"/api/photos/invoices/{d.data['id']}/"
            resp=self.c.get(path)
            try:
                self.assertEqual(resp.status_code,200)
            finally:
                resp.close()
            self.c.force_authenticate(self.foreign)
            self.assertEqual(self.c.get(path).status_code,404)

    def test_device_digest_mismatch_and_unverified_transport(self):
        r=self.post("devices/",{"name":"Direct","transport":"direct_usb"})
        self.assertEqual(r.status_code,201)
        self.assertEqual(self.post(f"devices/{r.data['id']}/sync/",{}).status_code,400)
        r=self.post("devices/",{"name":"File","transport":"file","auto_sync":True})
        dev=r.data["id"]
        token=self.post(f"devices/{dev}/provision/",{}).data["token"]
        agent=APIClient();url=f"/api/retail/agent/{dev}/";headers={"HTTP_AUTHORIZATION":"Device "+token}
        job=agent.post(url,{},format="json",**headers).data
        self.assertTrue(job["job"])
        result=agent.post(url,{"job_id":job["job"],"digest":"wrong","status":"exported"},format="json",**headers)
        self.assertEqual(result.data["status"],"conflict")
        self.c.force_authenticate(self.foreign)
        self.assertEqual(self.post(f"devices/{dev}/provision/",{}).status_code,404)

    def test_purchase_return_and_whole_pieces(self):
        self.item.unit="piece";self.item.save()
        self.assertEqual(self.invoice(qty="1.5").status_code,400)
        doc=self.invoice();self.assertEqual(doc.status_code,201)
        r=self.invoice("purchase_return","3","0",original_id=doc.data["id"])
        self.assertEqual(r.status_code,201,r.data)
        self.assertEqual(Balance.objects.get(item=self.item).quantity,Decimal("7"))
        self.assertEqual(self.invoice("purchase_return","8","0",original_id=doc.data["id"]).status_code,400)

    def test_subscription_enforcement_for_new_writes(self):
        from django.test import override_settings
        with override_settings(ENFORCE_SUBSCRIPTION=True):
            self.assertEqual(self.post("suppliers/",{"name":"X"}).status_code,403)
            self.assertEqual(self.invoice().status_code,403)
            self.assertEqual(self.c.get("/api/retail/stock/").status_code,200)

    def test_bulk_a4_price_labels_layout_and_counts(self):
        products=[Item.objects.create(shop=self.shop,name_en=f"Produce {i:03d}",category="vegetable",unit="kg" if i%2 else "bunch",regular_price=Decimal("60.00"),selling_price=Decimal("45.00")) for i in range(1,100)]
        all_items=[self.item]+products
        for count,expected_sheets in [(1,1),(2,1),(3,2),(4,2),(5,3),(10,5),(25,13),(100,50)]:
            payload={"labels":[{"item_id":it.pk,"style":"price_a4","copies":1} for it in all_items[:count]]}
            r=self.post("labels/",payload)
            self.assertEqual(r.status_code,200,r.data)
            self.assertEqual(r.data["total_labels"],count)
            self.assertEqual(r.data["sheets"],expected_sheets)
            html=r.data["html"]
            self.assertEqual(html.count('<section class="a4-sheet">'),expected_sheets)
            self.assertEqual(html.count('<div class="pl-card'),count)
            self.assertIn("@page{size:A4 portrait;margin:0}",html)
            self.assertIn("width:200mm;height:112.5mm",html)
            self.assertIn("cut-line",html)
            self.assertIn("print-color-adjust:exact",html)
            self.assertIn("#CEF59E",html)
            self.assertNotIn("SPECIAL OFFER",html)
        copies_resp=self.post("labels/",{"labels":[{"item_id":all_items[0].pk,"style":"price_a4","copies":3}]})
        self.assertEqual(copies_resp.status_code,200)
        self.assertEqual(copies_resp.data["total_labels"],3)
        self.assertEqual(copies_resp.data["sheets"],2)
