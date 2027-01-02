export type Category =
  | "vegetable"
  | "fruit"
  | "leafy"
  | "grain"
  | "dairy"
  | "bakery"
  | "dry_fruit"
  | "spice"
  | "meat_fish"
  | "flower"
  | "grocery"
  | "beverage"
  | "other";
export type ProductUnit =
  | "kg"
  | "gram"
  | "litre"
  | "ml"
  | "piece"
  | "bunch"
  | "packet"
  | "dozen"
  | "half_dozen"
  | "box"
  | "carton"
  | "bag"
  | "sack"
  | "bottle"
  | "tray"
  | "bundle"
  | "custom";
export const PRODUCT_UNITS: { value: ProductUnit; label: string }[] = [
  { value: "kg", label: "Kilogram (kg)" },
  { value: "gram", label: "Gram" },
  { value: "litre", label: "Litre" },
  { value: "ml", label: "Millilitre" },
  { value: "piece", label: "Piece" },
  { value: "bunch", label: "Bunch" },
  { value: "packet", label: "Packet" },
  { value: "dozen", label: "Dozen (12)" },
  { value: "half_dozen", label: "Half dozen (6)" },
  { value: "box", label: "Box" },
  { value: "carton", label: "Carton" },
  { value: "bag", label: "Bag" },
  { value: "sack", label: "Sack" },
  { value: "bottle", label: "Bottle" },
  { value: "tray", label: "Tray" },
  { value: "bundle", label: "Bundle" },
  { value: "custom", label: "Custom unit" },
];
export const isWholeUnit = (u: string) =>
  ["piece", "bunch", "packet", "dozen", "half_dozen", "box", "carton", "bag", "sack", "bottle", "tray", "bundle"].includes(u);
export type PriceTier = {
  id?: number;
  min_quantity: string;
  unit_price: string;
  label: string;
};
export type Item = {
  id: number;
  name_en: string;
  name_ta: string;
  category: Category;
  subcategory?: string;
  code?: string;
  barcode?: string;
  unit: ProductUnit;
  custom_unit_name?: string;
  base_unit?: string;
  conversion_factor?: string;
  cost_price: string;
  regular_price?: string;
  selling_price?: string;
  min_stock_threshold?: string;
  tax_rate?: string;
  hsn_code?: string;
  storage_requirement?: string;
  industry_tag?: string;
  photo_url: string | null;
  icon_key?: string;
  price_tiers?: PriceTier[];
  is_active: boolean;
  frequency: number;
};
export function tierUnitPrice(item: Item, qty: number): { price: string; tierLabel?: string } {
  const base = item.selling_price ?? "0";
  const tiers = item.price_tiers ?? [];
  if (!tiers.length || !Number.isFinite(qty) || qty <= 0) return { price: base };
  let best: PriceTier | null = null;
  for (const t of tiers) {
    const mq = Number(t.min_quantity);
    if (Number.isFinite(mq) && mq > 0 && qty >= mq) {
      if (!best || mq > Number(best.min_quantity)) best = t;
    }
  }
  return best
    ? { price: best.unit_price, tierLabel: best.label || `${best.min_quantity}+` }
    : { price: base };
}
export type WastageType = { id: number; name: string };
export type Shop = {
  id: number;
  name: string;
  require_photo: boolean;
  plan_status: string;
  phone?: string;
  address?: string;
  gst_number?: string;
  receipt_footer?: string;
  shop_types?: string[];
  personalization?: import("@/features/auth/types").ShopPersonalization;
};
export const CATEGORIES: { value: Category; label: string }[] = [
  { value: "vegetable", label: "Vegetables" },
  { value: "fruit", label: "Fruits" },
  { value: "leafy", label: "Leafy" },
  { value: "grain", label: "Grains & Pulses" },
  { value: "grocery", label: "Groceries" },
  { value: "dairy", label: "Dairy & Eggs" },
  { value: "bakery", label: "Bakery" },
  { value: "dry_fruit", label: "Dry Fruits" },
  { value: "spice", label: "Spices" },
  { value: "meat_fish", label: "Meat & Fish" },
  { value: "flower", label: "Flowers & Pooja" },
  { value: "beverage", label: "Beverages" },
  { value: "other", label: "Other" },
];
