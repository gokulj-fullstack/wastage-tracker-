export type IndustryOption = {
  code: string;
  name_en: string;
  name_ta: string;
  icon: string;
  perishableFocus: boolean;
};

export const INDUSTRY_OPTIONS: IndustryOption[] = [
  { code: "vegetable_fruit", name_en: "Vegetable & Fruit Shop", name_ta: "காய் & பழக் கடை", icon: "🥬", perishableFocus: true },
  { code: "rice_provision", name_en: "Rice & Provision Shop", name_ta: "அரிசி & மளிகைக் கடை", icon: "🌾", perishableFocus: false },
  { code: "supermarket", name_en: "Supermarket / Dept Store", name_ta: "சூப்பர் மார்க்கெட்", icon: "🛒", perishableFocus: false },
  { code: "kirana_general", name_en: "Kirana & General Store", name_ta: "மளிகை / பலசரக்கு கடை", icon: "🏪", perishableFocus: false },
  { code: "dairy_bakery", name_en: "Dairy, Egg & Bakery", name_ta: "பால், முட்டை & பேக்கரி", icon: "🥛", perishableFocus: true },
  { code: "dry_fruits_spices", name_en: "Dry Fruits & Spices", name_ta: "உலர் பழங்கள் & மசாலா", icon: "🌰", perishableFocus: false },
  { code: "meat_fish", name_en: "Meat & Fish Shop", name_ta: "இறைச்சி & மீன் கடை", icon: "🐟", perishableFocus: true },
  { code: "flower_pooja", name_en: "Flower & Pooja Shop", name_ta: "பூ & பூஜை பொருட்கள்", icon: "🌸", perishableFocus: true },
  { code: "wholesale", name_en: "Wholesale & Distribution", name_ta: "மொத்த வியாபாரக் கடை", icon: "📦", perishableFocus: false },
];

export function isShopPerishableFocus(
  shopTypes?: string[],
  personalization?: { perishable_focus?: boolean } | null,
): boolean {
  if (typeof personalization?.perishable_focus === "boolean") {
    return personalization.perishable_focus;
  }
  const codes = shopTypes?.length ? shopTypes : ["vegetable_fruit"];
  return codes.some((code) => INDUSTRY_OPTIONS.find((o) => o.code === code)?.perishableFocus ?? true);
}

const BARCODE_FIRST_INDUSTRIES = new Set([
  "supermarket",
  "kirana_general",
  "dairy_bakery",
  "dry_fruits_spices",
  "wholesale",
]);

export function isBarcodeFirstShop(
  shopTypes?: string[],
  personalization?: { automations?: string[]; label_preference?: string } | null,
): boolean {
  if (personalization?.automations?.includes("barcode_scan")) return true;
  if (personalization?.label_preference === "barcode") return true;
  const codes = shopTypes?.length ? shopTypes : [];
  return codes.some((code) => BARCODE_FIRST_INDUSTRIES.has(code));
}

const REPACK_INDUSTRIES = new Set([
  "rice_provision",
  "supermarket",
  "kirana_general",
  "dairy_bakery",
  "dry_fruits_spices",
  "wholesale",
]);

export function isRepackShop(
  shopTypes?: string[],
  personalization?: { automations?: string[] } | null,
): boolean {
  const autos = personalization?.automations ?? [];
  if (
    autos.some((a) =>
      ["sack_to_kg_conversion", "bulk_to_packet_conversion", "repacking_records"].includes(a),
    )
  ) {
    return true;
  }
  const codes = shopTypes?.length ? shopTypes : [];
  return codes.some((code) => REPACK_INDUSTRIES.has(code));
}

export const WIDGET_LABELS: Record<string, { title: string; subtitle: string }> = {
  today_sales: { title: "Today sales", subtitle: "Money from bills" },
  today_profit: { title: "Today profit", subtitle: "Sales minus buy cost" },
  today_purchases: { title: "Today purchases", subtitle: "New stock bills" },
  stock_value: { title: "Stock value", subtitle: "Items in shop" },
  today_waste: { title: "Today waste", subtitle: "Spoiled or lost" },
  expiring_soon: { title: "Expiring soon", subtitle: "Check freshness" },
  low_stock: { title: "Low stock", subtitle: "Need restock" },
  supplier_due: { title: "Supplier due", subtitle: "Pending bills to pay" },
  customer_due: { title: "Customer due", subtitle: "Pending bills to collect" },
  daily_status: { title: "Daily closing", subtitle: "Shop open / closed" },
  device_sync: { title: "POS & devices", subtitle: "Sync & pending jobs" },
  best_sellers: { title: "Best sellers", subtitle: "Top items today" },
};
