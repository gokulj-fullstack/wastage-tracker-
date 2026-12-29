"""Accurate decimal unit conversion engine across standard and product-specific packaging units."""
from decimal import Decimal, ROUND_HALF_UP
from rest_framework.exceptions import ValidationError

STANDARD_FAMILY = {
    "kg": ("weight", Decimal("1000")),
    "gram": ("weight", Decimal("1")),
    "litre": ("volume", Decimal("1000")),
    "ml": ("volume", Decimal("1")),
    "piece": ("count", Decimal("1")),
    "half_dozen": ("count", Decimal("6")),
    "dozen": ("count", Decimal("12")),
}


def convert_quantity(qty, from_unit, to_unit, item=None):
    """
    Convert a positive decimal quantity between compatible units.
    Raises ValidationError for incompatible dimensions or missing packaging conversions.
    """
    qty = Decimal(str(qty))
    if qty <= 0:
        raise ValidationError("Quantity to convert must be greater than 0.")
    src = (from_unit or "").strip().lower()
    dst = (to_unit or "").strip().lower()
    if not src or not dst:
        raise ValidationError("Source and target units are required.")
    if src == dst:
        return qty.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    if src in STANDARD_FAMILY and dst in STANDARD_FAMILY:
        src_fam, src_factor = STANDARD_FAMILY[src]
        dst_fam, dst_factor = STANDARD_FAMILY[dst]
        if src_fam != dst_fam:
            raise ValidationError(f"Cannot convert {src} ({src_fam}) to {dst} ({dst_fam}).")
        return ((qty * src_factor) / dst_factor).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    # Product-specific packaging conversions: item.unit -> item.base_unit via item.conversion_factor
    if item and getattr(item, "base_unit", "") and Decimal(getattr(item, "conversion_factor", 0) or 0) > 0:
        item_u = item.unit.lower()
        base_u = item.base_unit.lower()
        factor = Decimal(item.conversion_factor)
        if src == item_u:
            base_qty = qty * factor
            return convert_quantity(base_qty, base_u, dst, item=None)
        if dst == item_u:
            in_base = convert_quantity(qty, src, base_u, item=None)
            return (in_base / factor).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    raise ValidationError(
        f"No valid conversion from {from_unit} to {to_unit}. Configure the product's base unit and conversion quantity first."
    )
