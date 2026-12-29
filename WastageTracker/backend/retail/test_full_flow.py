"""Connected owner/staff/device workflow with real JWT login, isolated test data."""
from decimal import Decimal
from datetime import timedelta
from uuid import uuid4
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import Shop, User
from tracking.models import Item, WastageType
from .models import Balance, DeviceJob

class ConnectedWorkflowTests(TestCase):
    def login(self, email):
        c = APIClient()
        r = c.post("/api/auth/login/", {"email": email, "password": "TestOnly123!"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        c.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
        return c

    def test_connected_day_from_purchase_to_next_open(self):
        shop = Shop.objects.create(name="Connected workflow shop")
        other = Shop.objects.create(name="Different shop")
        for role, email, tenant in [("owner","flow-owner@qa.test",shop),("staff","flow-staff@qa.test",shop),("owner","flow-other@qa.test",other)]:
            User.objects.create_user(email=email,password="TestOnly123!",shop=tenant,name=role,role=role)
        owner = self.login("flow-owner@qa.test")
        staff = self.login("flow-staff@qa.test")
        foreign = self.login("flow-other@qa.test")
        def post(path, data, status=200, client=owner):
            r=client.post("/api/retail/"+path,data,format="json")
            self.assertEqual(r.status_code,status,r.data)
            return r.data
        item=Item.objects.create(shop=shop,name_en="Tomato",category="vegetable",unit="kg",cost_price=30,selling_price=40,code="1001")
        today=timezone.localdate()
        day=post("day/",{})
        supplier=post("suppliers/",{"name":"Market"},201)
        purchase=post("documents/",{"id":str(uuid4()),"kind":"purchase","supplier_id":supplier["id"],"lines":[{"item_id":item.pk,"quantity":"20","price":"30"}]},201)
        post("payments/",{"id":str(uuid4()),"document_id":purchase["id"],"amount":"300","method":"cash"},201)
        device=post("devices/",{"name":"Counter A","transport":"file","sales_enabled":True},201)
        post("bulk-prices/",{"rows":[{"item_id":item.pk,"expected":"40","price":"50"}],"queue_sync":True})
        self.assertEqual(DeviceJob.objects.get(device_id=device["id"]).status,"queued")
        token=post(f"devices/{device['id']}/provision/",{})["token"]
        agent=APIClient()
        r=agent.post(f"/api/retail/agent/{device['id']}/sales/",{"date":str(today),"csv":"code,sold_quantity,sales_revenue\n1001,7,350\n"},format="json",HTTP_AUTHORIZATION="Device "+token)
        self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(r.data["status"],"staged")
        self.assertEqual(Balance.objects.get(item=item).quantity,Decimal("20"))
        report=owner.get(f"/api/retail/sales-reports/{r.data['id']}/").data
        post(f"sales-reports/{report['id']}/",{"preview_digest":report["preview_digest"]})
        self.assertEqual(foreign.get(f"/api/retail/sales-reports/{report['id']}/").status_code,404)
        self.assertEqual(staff.get("/api/retail/day/").status_code,403)
        waste=staff.post("/api/wastage/",{"id":str(uuid4()),"item_id":item.pk,"wastage_type_id":WastageType.objects.first().pk,"weight_kg":"2","weight_source":"manual"},format="json")
        self.assertEqual(waste.status_code,201,waste.data)
        latest=owner.get("/api/retail/day/").data
        self.assertEqual(Decimal(latest["rows"][0]["expected"]),Decimal("11"))
        self.assertEqual(Decimal(latest["financials"]["net_sales"]),Decimal("350"))
        self.assertEqual(Decimal(latest["financials"]["gross_profit"]),Decimal("140"))
        self.assertEqual(Decimal(latest["financials"]["wastage_cost"]),Decimal("60"))
        post(f"days/{day['day']}/close/",{"expected":day["digest"],"counts":[{"item_id":item.pk,"physical":"11"}]},400)
        closed=post(f"days/{day['day']}/close/",{"expected":latest["digest"],"counts":[{"item_id":item.pk,"physical":"11"}]})
        self.assertEqual(closed["status"],"closed")
        self.assertEqual(owner.get(f"/api/retail/days/{day['day']}/export/").status_code,200)
        self.assertEqual(foreign.get(f"/api/retail/days/{day['day']}/export/").status_code,404)
        with patch("retail.day_service.timezone.localdate",return_value=today+timedelta(days=1)):
            next_day=post("day/",{})
            self.assertEqual(Decimal(next_day["rows"][0]["opening"]),Decimal("11"))
        self.assertEqual(Balance.objects.get(item=item).quantity,Decimal("11"))
