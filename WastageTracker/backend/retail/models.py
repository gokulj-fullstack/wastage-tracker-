from datetime import time
from django.db import models
from django.conf import settings
from accounts.models import Shop
from tracking.models import Item, CloudStorageConnection
from uuid import uuid4

class TenantModel(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT)
    class Meta:
        abstract = True

class Supplier(TenantModel):
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    gst_number = models.CharField(max_length=24, blank=True, default="")
    payment_terms_days = models.PositiveIntegerField(default=0)
    notes = models.CharField(max_length=300, blank=True, default="")
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop","name"], name="retail_supplier_name")]

class Customer(TenantModel):
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    customer_type = models.CharField(max_length=16, default="retail", choices=[("retail","Retail"),("wholesale","Wholesale"),("hotel","Hotel/Catering"),("regular","Daily Regular")])
    credit_limit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    credit_blocked = models.BooleanField(default=False)
    loyalty_points = models.IntegerField(default=0)
    advance_balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop","name"], name="retail_customer_name")]

class Balance(TenantModel):
    item = models.OneToOneField(Item, on_delete=models.PROTECT, related_name="stock_balance")
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    average_cost = models.DecimalField(max_digits=14, decimal_places=4, default=0)
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(quantity__gte=0), name="retail_stock_nonnegative")]

class Movement(TenantModel):
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    kind = models.CharField(max_length=24)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=4)
    day = models.ForeignKey("BusinessDay", null=True, blank=True, on_delete=models.PROTECT)
    reference = models.CharField(max_length=100)
    reason = models.CharField(max_length=300, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop","item","kind","reference"], name="retail_movement_once")]
        indexes = [models.Index(fields=["shop","-created_at"]), models.Index(fields=["shop","item","-created_at"])]

class PriceHistory(TenantModel):
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2)
    selling_price = models.DecimalField(max_digits=10, decimal_places=2)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

class Document(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    kind = models.CharField(max_length=16, choices=[("purchase","Purchase"),("sale","Sale"),("purchase_return","Purchase return"),("sale_return","Sale return")])
    day = models.ForeignKey("BusinessDay", null=True, blank=True, on_delete=models.PROTECT)
    source = models.CharField(max_length=16,default="manual")
    voided = models.BooleanField(default=False)
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.PROTECT)
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.PROTECT)
    original = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="returns")
    number = models.CharField(max_length=100, blank=True)
    subtotal = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    extra_charge = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    round_off = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    notes = models.CharField(max_length=300, blank=True, default="")
    points_redeemed = models.IntegerField(default=0)
    points_earned = models.IntegerField(default=0)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    ocr_text = models.TextField(blank=True)
    photo_key = models.CharField(max_length=512, blank=True)
    photo_connection = models.ForeignKey(CloudStorageConnection, null=True, blank=True, on_delete=models.PROTECT)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop","supplier","number"], condition=models.Q(kind="purchase") & ~models.Q(number=""), name="retail_supplier_invoice_once")]
        indexes = [
            models.Index(fields=["shop","kind","-created_at"]),
            models.Index(fields=["shop","customer","kind","voided","-created_at"], name="retail_doc_cust_idx"),
            models.Index(fields=["shop","supplier","kind","voided","-created_at"], name="retail_doc_sup_idx"),
        ]

class Line(models.Model):
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="lines")
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    unit = models.CharField(max_length=16)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=4)
    total = models.DecimalField(max_digits=16, decimal_places=2)
    cost_total = models.DecimalField(max_digits=24,decimal_places=7,null=True,blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["document","item"], name="retail_document_item_once"), models.CheckConstraint(condition=models.Q(quantity__gt=0,price__gte=0,total__gte=0),name="retail_line_valid")]

class Payment(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    day = models.ForeignKey("BusinessDay",null=True,blank=True,on_delete=models.PROTECT)
    method = models.CharField(max_length=30)
    reference = models.CharField(max_length=100, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0),name="retail_payment_positive")]

class Expense(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    day = models.ForeignKey("BusinessDay",null=True,blank=True,on_delete=models.PROTECT)
    entry_type = models.CharField(max_length=16, default="expense", choices=[("expense","Expense"),("bank_deposit","Bank Deposit"),("owner_draw","Owner Draw")])
    category = models.CharField(max_length=24, default="general", choices=[("general","General"),("rent","Rent"),("electricity","Electricity"),("wages","Wages"),("transport","Transport"),("packing","Packing"),("maintenance","Maintenance"),("marketing","Marketing")])
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    method = models.CharField(max_length=16, default="cash", choices=[("cash","Cash"),("upi","UPI"),("bank","Bank"),("card","Card"),("other","Other")])
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.PROTECT)
    is_recurring = models.BooleanField(default=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0),name="retail_expense_positive")]

class Device(TenantModel):
    name = models.CharField(max_length=100)
    manufacturer = models.CharField(max_length=100, blank=True)
    model = models.CharField(max_length=100, blank=True)
    transport = models.CharField(max_length=20, choices=[(x,x) for x in ["file","computer_usb","direct_usb","internet"]])
    adapter = models.CharField(max_length=50, default="generic_csv")
    token_hash = models.CharField(max_length=64, blank=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    auto_sync = models.BooleanField(default=False)
    sales_enabled = models.BooleanField(default=False)

class DeviceJob(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    device = models.ForeignKey(Device, on_delete=models.PROTECT)
    payload = models.JSONField()
    digest = models.CharField(max_length=64)
    status = models.CharField(max_length=24, default="queued")
    attempts = models.PositiveIntegerField(default=0)
    detail = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        indexes = [models.Index(fields=["shop","device","status"])]

class BusinessDay(TenantModel):
    date = models.DateField()
    status = models.CharField(max_length=8,default="open",choices=[("open","Open"),("closed","Closed")])
    opening = models.JSONField(default=dict)
    closing = models.JSONField(default=dict)
    opening_cash = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    closing_cash_expected = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    closing_cash_actual = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True,blank=True)
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["shop","date"],name="retail_business_day_once"),
                     models.UniqueConstraint(fields=["shop"],condition=models.Q(status="open"),name="retail_one_open_day")]

class DayAudit(TenantModel):
    day=models.ForeignKey(BusinessDay,on_delete=models.PROTECT,related_name="audit_events")
    action=models.CharField(max_length=20)
    reason=models.CharField(max_length=300,blank=True)
    snapshot=models.JSONField(default=dict)
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)

class StockBatch(TenantModel):
    item=models.ForeignKey(Item,on_delete=models.PROTECT)
    acquired=models.DateField()
    mfg_date=models.DateField(null=True,blank=True)
    expiry=models.DateField(null=True,blank=True)
    batch_number=models.CharField(max_length=64,blank=True,default="")
    source=models.CharField(max_length=24)
    reference=models.CharField(max_length=100)
    initial=models.DecimalField(max_digits=14,decimal_places=3)
    remaining=models.DecimalField(max_digits=14,decimal_places=3)
    cost=models.DecimalField(max_digits=14,decimal_places=4)
    class Meta:
        indexes=[models.Index(fields=["shop","item","acquired","id"]), models.Index(fields=["shop","expiry"], name="retail_stoc_shop_ex_idx")]
        constraints=[models.CheckConstraint(condition=models.Q(remaining__gte=0,initial__gte=0,cost__gte=0),name="retail_batch_nonnegative")]

class BatchAllocation(models.Model):
    movement=models.ForeignKey(Movement,on_delete=models.PROTECT,related_name="allocations")
    batch=models.ForeignKey(StockBatch,on_delete=models.PROTECT)
    quantity=models.DecimalField(max_digits=14,decimal_places=3)
    restored_from=models.ForeignKey("self",null=True,blank=True,on_delete=models.PROTECT,related_name="restorations")
    class Meta:
        constraints=[models.CheckConstraint(condition=~models.Q(quantity=0),name="retail_batch_allocation_nonzero")]

class DeviceProduct(TenantModel):
    device=models.ForeignKey(Device,on_delete=models.PROTECT)
    plu=models.CharField(max_length=64)
    item=models.ForeignKey(Item,on_delete=models.PROTECT)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["device","plu"],name="retail_device_plu_once"),
                     models.UniqueConstraint(fields=["device","item"],name="retail_device_item_once")]

class SalesReport(TenantModel):
    id=models.UUIDField(primary_key=True,default=uuid4,editable=False)
    device=models.ForeignKey(Device,on_delete=models.PROTECT)
    day=models.ForeignKey(BusinessDay,on_delete=models.PROTECT)
    digest=models.CharField(max_length=64)
    rows=models.JSONField()
    status=models.CharField(max_length=12,default="staged",choices=[("staged","Staged"),("applied","Applied"),("rejected","Rejected"),("voided","Voided")])
    applied_preview=models.JSONField(default=dict)
    applied_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT)
    applied_at=models.DateTimeField(null=True,blank=True)
    sale=models.ForeignKey(Document,null=True,blank=True,on_delete=models.PROTECT,related_name="imported_sales")
    returns=models.ForeignKey(Document,null=True,blank=True,on_delete=models.PROTECT,related_name="imported_returns")
    reason=models.CharField(max_length=300,blank=True)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["device","day"],condition=models.Q(status__in=["staged","applied"]),name="retail_daily_report_once")]
        indexes=[models.Index(fields=["shop","day","status"])]


class ScheduledPrice(TenantModel):
    item=models.ForeignKey(Item,on_delete=models.CASCADE)
    effective_date=models.DateField()
    effective_time=models.TimeField(default=time(0,0))
    cost_price=models.DecimalField(max_digits=10,decimal_places=2,null=True,blank=True)
    regular_price=models.DecimalField(max_digits=10,decimal_places=2,null=True,blank=True)
    selling_price=models.DecimalField(max_digits=10,decimal_places=2)
    status=models.CharField(max_length=12,default="pending",choices=[("pending","Pending"),("applied","Applied"),("cancelled","Cancelled")])
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    applied_at=models.DateTimeField(null=True,blank=True)
    class Meta:
        indexes=[models.Index(fields=["shop","status","effective_date"],name="retail_sche_shop_id_st_idx")]


class Quotation(TenantModel):
    id=models.UUIDField(primary_key=True,default=uuid4,editable=False)
    order_kind=models.CharField(max_length=16,default="sale",choices=[("sale","Customer Estimate"),("purchase","Purchase Order")])
    customer=models.ForeignKey(Customer,null=True,blank=True,on_delete=models.PROTECT)
    supplier=models.ForeignKey(Supplier,null=True,blank=True,on_delete=models.PROTECT)
    customer_name=models.CharField(max_length=150,blank=True,default="")
    valid_until=models.DateField(null=True,blank=True)
    notes=models.CharField(max_length=300,blank=True,default="")
    status=models.CharField(max_length=16,default="open",choices=[("open","Open"),("held","Held"),("converted","Converted"),("cancelled","Cancelled")])
    converted_document=models.ForeignKey(Document,null=True,blank=True,on_delete=models.PROTECT)
    total=models.DecimalField(max_digits=16,decimal_places=2,default=0)
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes=[models.Index(fields=["shop","status","-created_at"],name="retail_quot_shop_st_idx")]


class QuotationLine(models.Model):
    quotation=models.ForeignKey(Quotation,on_delete=models.CASCADE,related_name="lines")
    item=models.ForeignKey(Item,on_delete=models.PROTECT)
    name=models.CharField(max_length=100)
    unit=models.CharField(max_length=16)
    quantity=models.DecimalField(max_digits=12,decimal_places=3)
    price=models.DecimalField(max_digits=10,decimal_places=2)
    total=models.DecimalField(max_digits=16,decimal_places=2)
    class Meta:
        constraints=[
            models.UniqueConstraint(fields=["quotation","item"],name="retail_quote_item_once"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0,price__gte=0,total__gte=0),name="retail_quote_line_valid"),
        ]


class PriceTier(TenantModel):
    item=models.ForeignKey(Item,on_delete=models.CASCADE,related_name="price_tiers")
    min_quantity=models.DecimalField(max_digits=12,decimal_places=3)
    unit_price=models.DecimalField(max_digits=10,decimal_places=2)
    label=models.CharField(max_length=60,blank=True,default="")
    class Meta:
        ordering=["min_quantity","id"]
        constraints=[
            models.UniqueConstraint(fields=["item","min_quantity"],name="retail_item_min_qty_tier"),
            models.CheckConstraint(condition=models.Q(min_quantity__gt=0,unit_price__gte=0),name="retail_price_tier_valid"),
        ]


class ShopTask(TenantModel):
    title=models.CharField(max_length=160)
    detail=models.CharField(max_length=300,blank=True,default="")
    assigned_to=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT,related_name="assigned_tasks")
    due_date=models.DateField(null=True,blank=True)
    priority=models.CharField(max_length=10,default="normal",choices=[("normal","Normal"),("high","High")])
    status=models.CharField(max_length=12,default="pending",choices=[("pending","Pending"),("done","Done")])
    completed_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT,related_name="completed_tasks")
    completed_at=models.DateTimeField(null=True,blank=True)
    created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="created_tasks")
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["status","-priority","due_date","-created_at"]
        indexes=[models.Index(fields=["shop","status","-created_at"],name="retail_task_shop_st_idx")]


class CustomerAdvance(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="advances")
    day = models.ForeignKey("BusinessDay", null=True, blank=True, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=16, default="cash", choices=[("cash","Cash"),("upi","UPI"),("bank","Bank"),("card","Card"),("other","Other")])
    reference = models.CharField(max_length=100, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="retail_cust_advance_positive")]
        indexes = [
            models.Index(fields=["shop", "-created_at"], name="retail_adv_shop_dt_idx"),
            models.Index(fields=["shop", "customer", "-created_at"], name="retail_adv_cust_dt_idx"),
        ]
