"""Bilingual industry-specific starter product packs (150 items per shop type) loaded from starter_packs.json. No fake stock or prices."""
import json
from functools import lru_cache
from pathlib import Path

_PACKS_PATH = Path(__file__).resolve().with_name("starter_packs.json")
MAX_PER_INDUSTRY = 150


@lru_cache(maxsize=1)
def _load_packs():
    with _PACKS_PATH.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return {code: [tuple(row) for row in rows] for code, rows in data.items()}


class _PackProxy(dict):
    def _ensure(self):
        if not self:
            self.update(_load_packs())

    def get(self, key, default=None):
        self._ensure()
        return super().get(key, default)

    def __getitem__(self, key):
        self._ensure()
        return super().__getitem__(key)

    def items(self):
        self._ensure()
        return super().items()

    def keys(self):
        self._ensure()
        return super().keys()


EXTRA_INDUSTRY_CATALOGUES = _PackProxy()


def catalogue_for_industries(codes):
    """Return deduplicated template dicts for the given industry codes (150 starter items per shop type)."""
    valid = list(dict.fromkeys(codes or ["vegetable_fruit"]))
    packs = _load_packs()
    seen = set()
    rows = []

    def add_row(name_en, name_ta, category, subcategory, unit, icon_key, industry):
        key = name_en.strip().lower()
        if key in seen:
            return
        seen.add(key)
        rows.append({
            "name_en": name_en,
            "name_ta": name_ta,
            "category": category,
            "subcategory": subcategory,
            "unit": unit,
            "icon_key": icon_key,
            "industry": industry,
        })

    for code in valid:
        for row in packs.get(code, [])[:MAX_PER_INDUSTRY]:
            add_row(*row, code)
    return rows


def import_industry_catalogues(shop, codes, selected_names=None, item_model=None):
    """
    Safely import bilingual products for the chosen industries.
    Never creates duplicates and never overwrites existing items, prices, or stock.
    """
    if item_model is None:
        from .models import Item as item_model
    allowed = {n.strip().lower() for n in selected_names} if selected_names is not None else None
    existing = {n.strip().lower() for n in item_model.objects.filter(shop_id=shop.pk).values_list("name_en", flat=True)}
    to_create = []
    for row in catalogue_for_industries(codes):
        key = row["name_en"].strip().lower()
        if key in existing:
            continue
        if allowed is not None and key not in allowed:
            continue
        existing.add(key)
        to_create.append(
            item_model(
                shop_id=shop.pk,
                name_en=row["name_en"],
                name_ta=row["name_ta"],
                category=row["category"],
                subcategory=row["subcategory"],
                unit=row["unit"],
                icon_key=row["icon_key"],
                industry_tag=row["industry"],
            )
        )
    if to_create:
        item_model.objects.bulk_create(to_create, ignore_conflicts=True)
    return len(to_create)
