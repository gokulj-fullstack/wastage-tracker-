from decimal import Decimal
from rest_framework import serializers
from .models import *
from tracking.models import ProductCategory
from tracking.photos import photo_url

class SupplierSerializer(serializers.ModelSerializer):
    balance_due=serializers.DecimalField(max_digits=16,decimal_places=2,read_only=True,default=Decimal("0.00"))
    oldest_due_days=serializers.IntegerField(read_only=True,default=0)
    open_invoices=serializers.IntegerField(read_only=True,default=0)
    overdue_amount=serializers.DecimalField(max_digits=16,decimal_places=2,read_only=True,default=Decimal("0.00"))
    class Meta:
        model=Supplier
        fields=("id","name","phone","email","address","gst_number","payment_terms_days","notes","active","balance_due","oldest_due_days","open_invoices","overdue_amount")
        read_only_fields=("id","balance_due","oldest_due_days","open_invoices","overdue_amount")

class CustomerSerializer(serializers.ModelSerializer):
    balance_due=serializers.DecimalField(max_digits=16,decimal_places=2,read_only=True,default=Decimal("0.00"))
    oldest_due_days=serializers.IntegerField(read_only=True,default=0)
    open_invoices=serializers.IntegerField(read_only=True,default=0)
    credit_limit=serializers.DecimalField(max_digits=14,decimal_places=2,min_value=Decimal("0"),required=False,default=Decimal("0"))
    class Meta:
        model=Customer
        fields=("id","name","phone","address","customer_type","credit_limit","credit_blocked","loyalty_points","advance_balance","active","created_at","balance_due","oldest_due_days","open_invoices")
        read_only_fields=("id","created_at","loyalty_points","advance_balance","balance_due","oldest_due_days","open_invoices")

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model=ProductCategory
        fields=("id","name")

class BalanceSerializer(serializers.ModelSerializer):
    name=serializers.CharField(source="item.name_en")
    unit=serializers.CharField(source="item.unit")
    category=serializers.CharField(source="item.category",read_only=True)
    icon_key=serializers.CharField(source="item.icon_key",read_only=True)
    photo_url=serializers.SerializerMethodField()
    def get_photo_url(self,obj):
        req=self.context.get("request")
        return photo_url(obj.item.photo,req,"items",obj.item_id,obj.item.photo_connection) if req else None
    class Meta:
        model=Balance
        fields=("item_id","name","unit","category","icon_key","photo_url","quantity","average_cost")

class MovementSerializer(serializers.ModelSerializer):
    name=serializers.CharField(source="item.name_en")
    category=serializers.CharField(source="item.category",read_only=True)
    icon_key=serializers.CharField(source="item.icon_key",read_only=True)
    class Meta:
        model=Movement
        exclude=("shop","actor")

class PriceSerializer(serializers.ModelSerializer):
    name=serializers.CharField(source="item.name_en")
    category=serializers.CharField(source="item.category",read_only=True)
    icon_key=serializers.CharField(source="item.icon_key",read_only=True)
    class Meta:
        model=PriceHistory
        exclude=("shop","actor")

class LineInput(serializers.Serializer):
    item_id=serializers.IntegerField(min_value=1)
    quantity=serializers.DecimalField(max_digits=12,decimal_places=3,min_value=Decimal(".001"))
    price=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal("0"))
    expiry=serializers.DateField(required=False)

class CustomerReturnInput(serializers.Serializer):
    id=serializers.UUIDField()
    item_id=serializers.IntegerField(min_value=1)
    quantity=serializers.DecimalField(max_digits=12,decimal_places=3,min_value=Decimal(".001"))
    disposition=serializers.ChoiceField(choices=["restock","waste"])
    refund_price=serializers.DecimalField(max_digits=10,decimal_places=2,min_value=Decimal("0"),required=False,allow_null=True)
    refund_method=serializers.ChoiceField(choices=["none","cash","upi","card","bank"],required=False,default="cash")
    customer_id=serializers.IntegerField(required=False,min_value=1,allow_null=True)
    wastage_type_id=serializers.IntegerField(required=False,min_value=1,allow_null=True)
    original_id=serializers.UUIDField(required=False,allow_null=True)
    notes=serializers.CharField(max_length=250,required=False,allow_blank=True,default="")

class SplitPaymentInput(serializers.Serializer):
    method=serializers.ChoiceField(choices=["cash","upi","bank","card","other"])
    amount=serializers.DecimalField(max_digits=16,decimal_places=2,min_value=Decimal(".01"))
    reference=serializers.CharField(max_length=100,allow_blank=True,required=False,default="")

class DocumentInput(serializers.Serializer):
    id=serializers.UUIDField()
    kind=serializers.ChoiceField(choices=Document._meta.get_field("kind").choices)
    supplier_id=serializers.IntegerField(required=False,min_value=1)
    customer_id=serializers.IntegerField(required=False,min_value=1)
    original_id=serializers.UUIDField(required=False)
    number=serializers.CharField(max_length=100,required=False,allow_blank=True)
    lines=LineInput(many=True,max_length=100,allow_empty=False)
    ocr_text=serializers.CharField(max_length=15000,required=False,allow_blank=True)
    paid_method=serializers.ChoiceField(choices=["none","cash","upi","bank","card","other"],required=False,default="none")
    paid_amount=serializers.DecimalField(max_digits=16,decimal_places=2,required=False,min_value=Decimal("0"))
    payments=SplitPaymentInput(many=True,max_length=5,required=False)
    discount_amount=serializers.DecimalField(max_digits=16,decimal_places=2,required=False,min_value=Decimal("0"),default=Decimal("0"))
    discount_pct=serializers.DecimalField(max_digits=5,decimal_places=2,required=False,min_value=Decimal("0"),max_value=Decimal("100"),default=Decimal("0"))
    extra_charge=serializers.DecimalField(max_digits=16,decimal_places=2,required=False,min_value=Decimal("0"),default=Decimal("0"))
    round_off=serializers.DecimalField(max_digits=8,decimal_places=2,required=False,min_value=Decimal("-100"),max_value=Decimal("100"),default=Decimal("0"))
    notes=serializers.CharField(max_length=300,required=False,allow_blank=True,default="")
    redeem_points=serializers.IntegerField(min_value=0,required=False,default=0)
    use_advance=serializers.BooleanField(required=False,default=False)

class LineSerializer(serializers.ModelSerializer):
    class Meta:
        model=Line
        exclude=("document",)

class DocumentSerializer(serializers.ModelSerializer):
    lines=LineSerializer(many=True)
    supplier_name=serializers.CharField(source="supplier.name",default=None)
    customer_name=serializers.CharField(source="customer.name",default=None)
    paid=serializers.SerializerMethodField()
    returned=serializers.SerializerMethodField()
    photo_url=serializers.SerializerMethodField()
    def get_paid(self,obj):
        return str(sum((p.amount for p in obj.payments.all()),Decimal("0")))
    def get_returned(self,obj):
        return str(sum((d.total for d in obj.returns.all() if not d.voided),Decimal("0")))
    def get_photo_url(self,obj):
        return photo_url(obj.photo_key,self.context["request"],"invoices",obj.pk,obj.photo_connection)
    class Meta:
        model=Document
        fields=("id","day_id","source","voided","kind","number","supplier_id","supplier_name","customer_id","customer_name","original_id","subtotal","discount_amount","extra_charge","round_off","total","notes","points_redeemed","points_earned","paid","returned","created_at","lines","ocr_text","photo_url")

class CustomerCollectInput(serializers.Serializer):
    id=serializers.UUIDField()
    amount=serializers.DecimalField(max_digits=16,decimal_places=2,min_value=Decimal(".01"))
    method=serializers.ChoiceField(choices=["cash","upi","bank","card","other"],default="cash")
    reference=serializers.CharField(max_length=50,allow_blank=True,required=False,default="")
    allow_advance=serializers.BooleanField(required=False,default=False)

class AmountInput(serializers.Serializer):
    id=serializers.UUIDField()
    amount=serializers.DecimalField(max_digits=16,decimal_places=2,min_value=Decimal(".01"))

class PaymentInput(AmountInput):
    document_id=serializers.UUIDField()
    method=serializers.ChoiceField(choices=["cash","upi","bank","card","other"])
    reference=serializers.CharField(max_length=100,allow_blank=True,required=False)

class ExpenseInput(AmountInput):
    description=serializers.CharField(max_length=200)
    supplier_id=serializers.IntegerField(required=False,min_value=1)
    method=serializers.ChoiceField(choices=["cash","upi","bank","card","other"],required=False,default="cash")
    entry_type=serializers.ChoiceField(choices=["expense","bank_deposit","owner_draw"],required=False,default="expense")
    category=serializers.ChoiceField(choices=Expense._meta.get_field("category").choices,required=False,default="general")
    is_recurring=serializers.BooleanField(required=False,default=False)

class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model=Payment
        exclude=("shop","actor")

class ExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model=Expense
        exclude=("shop","actor")

class AdjustmentInput(serializers.Serializer):
    id=serializers.UUIDField()
    item_id=serializers.IntegerField(min_value=1)
    quantity=serializers.DecimalField(max_digits=12,decimal_places=3)
    reason=serializers.CharField(max_length=300)
    unit_cost=serializers.DecimalField(max_digits=14,decimal_places=2,required=False,allow_null=True,min_value=Decimal("0"))
    expiry=serializers.DateField(required=False,allow_null=True)
    disposition=serializers.ChoiceField(choices=["correction","waste"],required=False,default="correction")
    wastage_type_id=serializers.IntegerField(required=False,min_value=1,allow_null=True)

class DeviceSerializer(serializers.ModelSerializer):
    adapter=serializers.ChoiceField(choices=["generic_csv"],default="generic_csv")
    class Meta:
        model=Device
        exclude=("shop","token_hash")
        read_only_fields=("last_seen",)

class JobSerializer(serializers.ModelSerializer):
    class Meta:
        model=DeviceJob
        exclude=("shop",)


class QuotationInput(serializers.Serializer):
    id=serializers.UUIDField()
    order_kind=serializers.ChoiceField(choices=["sale","purchase"],required=False,default="sale")
    status=serializers.ChoiceField(choices=["open","held"],required=False,default="open")
    customer_id=serializers.IntegerField(required=False,min_value=1,allow_null=True)
    supplier_id=serializers.IntegerField(required=False,min_value=1,allow_null=True)
    customer_name=serializers.CharField(max_length=150,required=False,allow_blank=True,default="")
    valid_until=serializers.DateField(required=False,allow_null=True)
    notes=serializers.CharField(max_length=300,required=False,allow_blank=True,default="")
    lines=LineInput(many=True,max_length=100,allow_empty=False)


class QuotationLineSerializer(serializers.ModelSerializer):
    class Meta:
        model=QuotationLine
        exclude=("quotation",)


class QuotationSerializer(serializers.ModelSerializer):
    lines=QuotationLineSerializer(many=True)
    customer_display=serializers.SerializerMethodField()
    supplier_name=serializers.CharField(source="supplier.name",default=None)
    whatsapp_text=serializers.SerializerMethodField()
    def get_customer_display(self,obj):
        if obj.order_kind=="purchase" and obj.supplier_id and obj.supplier:
            return obj.supplier.name
        if obj.customer_id and obj.customer:
            return obj.customer.name
        return obj.customer_name or "Walk-in Customer"
    def get_whatsapp_text(self,obj):
        shop_name=obj.shop.name if obj.shop_id else "Shop"
        who=self.get_customer_display(obj)
        items="\n".join(f"- {l.name}: {l.quantity} {l.unit} × ₹{l.price} = ₹{l.total}" for l in obj.lines.all())
        valid=f"\nValid until: {obj.valid_until}" if obj.valid_until else ""
        hdr="Purchase Order from" if obj.order_kind=="purchase" else "Estimate / Quote from"
        lbl="Supplier" if obj.order_kind=="purchase" else "Customer"
        return f"{hdr} {shop_name}\n{lbl}: {who}\n{items}\nTotal: ₹{obj.total}{valid}"
    class Meta:
        model=Quotation
        fields=("id","order_kind","customer_id","supplier_id","supplier_name","customer_name","customer_display","valid_until","notes","status","converted_document_id","total","created_at","lines","whatsapp_text")


class ShopTaskSerializer(serializers.ModelSerializer):
    assigned_name=serializers.CharField(source="assigned_to.name",default=None,read_only=True)
    completed_by_name=serializers.CharField(source="completed_by.name",default=None,read_only=True)
    created_by_name=serializers.CharField(source="created_by.name",default="",read_only=True)
    class Meta:
        model=ShopTask
        fields=("id","title","detail","assigned_to","assigned_name","due_date","priority","status","completed_by_name","completed_at","created_by_name","created_at")
        read_only_fields=("id","completed_by_name","completed_at","created_by_name","created_at")
