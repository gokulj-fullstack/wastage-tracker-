"""Configuration-driven multi-industry personalization definitions."""

INDUSTRIES = [
    {
        "code": "vegetable_fruit",
        "name_en": "Vegetable and Fruit Shop",
        "name_ta": "காய் & பழக் கடை",
        "icon": "🥬",
        "perishable_focus": True,
        "recommended_units": ["kg", "gram", "piece", "bunch"],
        "default_categories": ["vegetable", "fruit", "leafy"],
        "wastage_reasons": ["Customer pressing", "Lifespan completed (rotten)", "Transport damage", "Rat bite"],
        "dashboard_widgets": ["today_sales", "today_waste", "stock_value", "today_profit", "low_stock", "best_sellers"],
        "quick_actions": ["stock", "daily", "waste", "reports", "labels"],
        "automations": ["daily_prices", "opening_closing_reconciliation", "scale_ocr", "freshness_wastage"],
        "expiry_alert_days": 2,
        "label_preference": "price_a4",
        "report_shortcuts": ["shop_money", "waste_by_item"],
    },
    {
        "code": "rice_provision",
        "name_en": "Rice and Provision Shop",
        "name_ta": "அரிசி & மளிகைக் கடை",
        "icon": "🌾",
        "perishable_focus": False,
        "recommended_units": ["kg", "gram", "sack", "bag", "packet"],
        "default_categories": ["grain", "grocery", "spice"],
        "wastage_reasons": ["Pest / insect damage", "Transport damage", "Rat bite", "Lifespan completed (rotten)"],
        "dashboard_widgets": ["today_sales", "today_profit", "customer_due", "stock_value", "low_stock", "supplier_due"],
        "quick_actions": ["stock", "sell_pos", "khata", "reports", "daily"],
        "automations": ["sack_to_kg_conversion", "bulk_purchase", "reorder_alerts"],
        "expiry_alert_days": 14,
        "label_preference": "price_a4",
        "report_shortcuts": ["shop_money", "supplier_totals"],
    },
    {
        "code": "supermarket",
        "name_en": "Supermarket and Departmental Store",
        "name_ta": "சூப்பர் மார்க்கெட்",
        "icon": "🛒",
        "perishable_focus": False,
        "recommended_units": ["piece", "packet", "kg", "gram", "litre", "ml", "bottle", "box"],
        "default_categories": ["grocery", "vegetable", "fruit", "dairy", "beverage"],
        "wastage_reasons": ["Lifespan completed (rotten)", "Transport damage", "Dropped / accidental", "Others"],
        "dashboard_widgets": ["today_sales", "today_profit", "stock_value", "expiring_soon", "low_stock", "customer_due"],
        "quick_actions": ["sell_pos", "stock", "khata", "reports", "daily"],
        "automations": ["barcode_scan", "expiry_monitoring", "pos_stock_deduction", "shelf_labels"],
        "expiry_alert_days": 7,
        "label_preference": "price_a4",
        "report_shortcuts": ["shop_money", "product_profit"],
    },
    {
        "code": "kirana_general",
        "name_en": "Kirana and General Store",
        "name_ta": "மளிகை / பலசரக்கு கடை",
        "icon": "🏪",
        "perishable_focus": False,
        "recommended_units": ["packet", "piece", "kg", "gram", "bottle", "box"],
        "default_categories": ["grocery", "grain", "spice", "beverage"],
        "wastage_reasons": ["Transport damage", "Rat bite", "Lifespan completed (rotten)", "Others"],
        "dashboard_widgets": ["today_sales", "customer_due", "today_profit", "stock_value", "low_stock", "expiring_soon"],
        "quick_actions": ["sell_pos", "khata", "stock", "reports", "daily"],
        "automations": ["reorder_alerts", "expiry_monitoring", "shelf_labels"],
        "expiry_alert_days": 10,
        "label_preference": "price_a4",
        "report_shortcuts": ["shop_money", "product_profit"],
    },
    {
        "code": "dairy_bakery",
        "name_en": "Dairy, Egg and Bakery Shop",
        "name_ta": "பால், முட்டை & பேக்கரி",
        "icon": "🥛",
        "perishable_focus": True,
        "recommended_units": ["packet", "litre", "ml", "piece", "dozen", "half_dozen", "tray", "box"],
        "default_categories": ["dairy", "bakery"],
        "wastage_reasons": ["Lifespan completed (rotten)", "Transport damage", "Dropped / accidental", "Others"],
        "dashboard_widgets": ["today_sales", "expiring_soon", "today_waste", "low_stock", "stock_value", "best_sellers"],
        "quick_actions": ["daily", "stock", "waste", "reports", "labels"],
        "automations": ["near_expiry_alerts", "batch_freshness", "unsold_tracking"],
        "expiry_alert_days": 2,
        "label_preference": "price_a4",
        "report_shortcuts": ["shop_money", "waste_by_item"],
    },
    {
        "code": "dry_fruits_spices",
        "name_en": "Dry Fruits, Nuts and Spices Shop",
        "name_ta": "உலர் பழங்கள் & மசாலா",
        "icon": "🌰",
        "perishable_focus": False,
        "recommended_units": ["gram", "kg", "packet", "box"],
        "default_categories": ["dry_fruit", "spice"],
        "wastage_reasons": ["Pest / insect damage", "Lifespan completed (rotten)", "Transport damage", "Others"],
        "dashboard_widgets": ["today_sales", "today_profit", "stock_value", "customer_due", "low_stock", "best_sellers"],
        "quick_actions": ["sell_pos", "stock", "khata", "reports", "daily"],
        "automations": ["gram_selling", "bulk_to_packet_conversion", "repacking_records"],
        "expiry_alert_days": 14,
        "label_preference": "price_a4",
        "report_shortcuts": ["product_profit", "shop_money"],
    },
    {
        "code": "meat_fish",
        "name_en": "Meat and Fish Shop",
        "name_ta": "இறைச்சி & மீன் கடை",
        "icon": "🐟",
        "perishable_focus": True,
        "recommended_units": ["kg", "gram", "piece"],
        "default_categories": ["meat_fish"],
        "wastage_reasons": ["Lifespan completed (rotten)", "Others", "Transport damage", "Supplier quality issue"],
        "dashboard_widgets": ["today_sales", "today_waste", "today_profit", "stock_value", "best_sellers", "low_stock"],
        "quick_actions": ["stock", "waste", "daily", "reports", "labels"],
        "automations": ["daily_fresh_stock", "weight_selling", "spoilage_loss_tracking"],
        "expiry_alert_days": 1,
        "label_preference": "price_a4",
        "report_shortcuts": ["shop_money", "waste_by_item"],
    },
    {
        "code": "flower_pooja",
        "name_en": "Flower and Pooja Shop",
        "name_ta": "பூ & பூஜை பொருட்கள்",
        "icon": "🌸",
        "perishable_focus": True,
        "recommended_units": ["bunch", "piece", "kg", "gram", "bundle", "packet"],
        "default_categories": ["flower", "leafy"],
        "wastage_reasons": ["Lifespan completed (rotten)", "Customer pressing", "Transport damage", "Others"],
        "dashboard_widgets": ["today_sales", "today_waste", "best_sellers", "stock_value", "today_profit", "low_stock"],
        "quick_actions": ["daily", "stock", "waste", "labels", "reports"],
        "automations": ["daily_prices", "bunch_piece_conversion", "unsold_flower_wastage"],
        "expiry_alert_days": 1,
        "label_preference": "price_a4",
        "report_shortcuts": ["shop_money", "waste_by_item"],
    },
    {
        "code": "wholesale",
        "name_en": "Wholesale and Distribution Shop",
        "name_ta": "மொத்த வியாபாரக் கடை",
        "icon": "📦",
        "perishable_focus": False,
        "recommended_units": ["sack", "bag", "carton", "box", "bundle", "kg", "dozen"],
        "default_categories": ["grain", "vegetable", "fruit", "grocery"],
        "wastage_reasons": ["Transport damage", "Supplier quality issue", "Rat bite", "Lifespan completed (rotten)"],
        "dashboard_widgets": ["today_sales", "customer_due", "supplier_due", "today_profit", "today_purchases", "stock_value"],
        "quick_actions": ["sell_pos", "khata", "stock", "reports", "daily"],
        "automations": ["bulk_pricing", "invoices_and_balances", "sack_to_kg_conversion"],
        "expiry_alert_days": 7,
        "label_preference": "barcode",
        "report_shortcuts": ["supplier_totals", "shop_money"],
    },
]

INDUSTRY_MAP = {entry["code"]: entry for entry in INDUSTRIES}
VALID_INDUSTRY_CODES = frozenset(INDUSTRY_MAP)

ALL_DASHBOARD_WIDGETS = [
    "today_sales",
    "today_profit",
    "today_purchases",
    "stock_value",
    "today_waste",
    "expiring_soon",
    "low_stock",
    "supplier_due",
    "customer_due",
    "daily_status",
    "device_sync",
    "best_sellers",
]


def merged_personalization(codes):
    """Merge multi-industry personalization deterministically, preserving priority order."""
    valid = [c for c in codes if c in INDUSTRY_MAP] or ["vegetable_fruit"]
    seen_w, widgets = set(), []
    seen_q, quick = set(), []
    seen_u, units = set(), []
    seen_a, autos = set(), []
    min_expiry = 30
    for code in valid:
        cfg = INDUSTRY_MAP[code]
        for w in cfg["dashboard_widgets"]:
            if w not in seen_w:
                seen_w.add(w)
                widgets.append(w)
        for q in cfg["quick_actions"]:
            if q not in seen_q:
                seen_q.add(q)
                quick.append(q)
        for u in cfg["recommended_units"]:
            if u not in seen_u:
                seen_u.add(u)
                units.append(u)
        for a in cfg["automations"]:
            if a not in seen_a:
                seen_a.add(a)
                autos.append(a)
        min_expiry = min(min_expiry, cfg["expiry_alert_days"])
    primary = INDUSTRY_MAP[valid[0]]
    perishable_focus = any(INDUSTRY_MAP[c].get("perishable_focus", True) for c in valid)
    return {
        "shop_types": valid,
        "primary_type": valid[0],
        "perishable_focus": perishable_focus,
        "nav_primary_tab": "waste" if perishable_focus else "khata",
        "default_categories": primary["default_categories"],
        "dashboard_widgets": widgets,
        "quick_actions": quick,
        "recommended_units": units,
        "recommended_wastage_reasons": primary["wastage_reasons"],
        "automations": autos,
        "expiry_alert_days": min_expiry,
        "label_preference": primary["label_preference"],
        "report_shortcuts": primary["report_shortcuts"],
    }
