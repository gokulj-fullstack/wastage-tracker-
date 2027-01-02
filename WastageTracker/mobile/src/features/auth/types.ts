export type ShopPersonalization = {
  shop_types: string[];
  primary_type: string;
  perishable_focus?: boolean;
  nav_primary_tab?: "waste" | "khata";
  default_categories?: string[];
  dashboard_widgets: string[];
  quick_actions: string[];
  recommended_units: string[];
  recommended_wastage_reasons: string[];
  automations: string[];
  expiry_alert_days: number;
  label_preference: "price_a4" | "barcode";
  default_receipt_width?: "58" | "80";
  loyalty_enabled?: boolean;
  loyalty_earn_per_100?: number;
  monthly_waste_pct_limit?: string;
  report_shortcuts: string[];
};

export type User = {
  id: number;
  name: string;
  email: string;
  role: "owner" | "staff";
  shop_id: number;
  shop_name: string;
  require_photo: boolean;
  plan_status?: string;
  shop_types?: string[];
  personalization?: ShopPersonalization;
};
export type TokenPair = { access: string; refresh: string };
export type LoginResult = TokenPair & { user: User };
