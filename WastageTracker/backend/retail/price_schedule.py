"""Atomic application of immediate and scheduled product prices."""
from datetime import date, datetime, time
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from tracking.models import Item
from .models import Balance, PriceHistory, ScheduledPrice, StockBatch
from .day_service import lock_shop


def apply_price_update(shop_id, item, selling_price, regular_price=None, cost_price=None, actor=None):
    """Apply a product price/cost update atomically to Item, open stock batches, Balance, and PriceHistory."""
    next_reg = regular_price if regular_price is not None else item.regular_price
    cost_changed = cost_price is not None and item.cost_price != cost_price
    if item.selling_price == selling_price and item.regular_price == next_reg and not cost_changed:
        return False

    fields = ["selling_price", "regular_price"]
    item.selling_price = selling_price
    item.regular_price = next_reg
    if cost_changed:
        item.cost_price = cost_price
        fields.append("cost_price")
    item.save(update_fields=fields)

    if cost_changed:
        StockBatch.objects.filter(shop_id=shop_id, item=item, remaining__gt=0).update(cost=cost_price)
        Balance.objects.filter(shop_id=shop_id, item=item).update(average_cost=cost_price)

    if actor is not None:
        PriceHistory.objects.create(
            shop_id=shop_id,
            item=item,
            purchase_price=item.cost_price,
            selling_price=item.selling_price,
            actor=actor,
        )
    return True


def _cutoff(as_of=None):
    if isinstance(as_of, datetime):
        dt = timezone.localtime(as_of) if timezone.is_aware(as_of) else as_of
        return dt.date(), dt.time()
    if isinstance(as_of, date):
        return as_of, time(23, 59, 59)
    dt = timezone.localtime()
    return dt.date(), dt.time()


def apply_due_scheduled_prices(shop_id, as_of=None):
    """Apply any pending scheduled prices whose effective_date & effective_time <= as_of."""
    now_date, now_time = _cutoff(as_of)
    due_filter = Q(effective_date__lt=now_date) | Q(effective_date=now_date, effective_time__lte=now_time)
    if not ScheduledPrice.objects.filter(due_filter, shop_id=shop_id, status="pending").exists():
        return 0

    applied = 0
    with transaction.atomic():
        lock_shop(shop_id)
        due = list(
            ScheduledPrice.objects.select_for_update()
            .filter(due_filter, shop_id=shop_id, status="pending")
            .order_by("effective_date", "effective_time", "id")
        )
        if not due:
            return 0
        item_ids = list({row.item_id for row in due})
        items = {
            i.pk: i
            for i in Item.objects.select_for_update().filter(shop_id=shop_id, pk__in=item_ids)
        }
        now = timezone.now()
        for row in due:
            item = items.get(row.item_id)
            if item and item.is_active:
                apply_price_update(
                    shop_id,
                    item,
                    selling_price=row.selling_price,
                    regular_price=row.regular_price,
                    cost_price=row.cost_price,
                    actor=row.actor,
                )
            row.status = "applied"
            row.applied_at = now
            row.save(update_fields=["status", "applied_at"])
            applied += 1
    return applied
