# Changelog

## 2026-12-26 — 100-Feature Business Suite & Full-Stack Production Audit
- **Added (`retail.0016`, `tracking.0012`):**
  - `CustomerAdvance` model and migrations for immediate physical cash drawer & Cashbook recognition on advance deposits without inflating sales revenue or double-counting upon redemption.
  - Percentage discount support (`discount_pct` 0–100%) across `DocumentInput`, `post_document`, and `retail.tsx`.
  - Composite MySQL indexes on `Document`, `CustomerAdvance`, and `Item` + `useDeferredValue` search throttling in `items.tsx`, `khata.tsx`, and `ItemPicker.tsx`.
  - `XFrameOptionsMiddleware`, cookie/referrer production security settings, and `config/settings_mysql_test.py` for isolated real MySQL concurrency testing.
- **Fixed:**
  - Aligned `Expense.category` and `ShopTask.priority` values across mobile UI and backend models.
  - Fixed `post_document` so `use_advance=True` applies advance balance prior to Cash/UPI collection on standard sales.
  - Enforced combined `discount_amount + redeem_points <= subtotal` and rejected discount flags on non-sale documents.
  - Fixed `O(N³)` party due annotation loop, paginated `Customers.list`/`Suppliers.list` before invoice queries, and replaced slow dependent subqueries in `InsightsView` (~20.8x faster) and `_pending_party_due`.
  - Enforced MySQL conditional uniqueness inside `lock_shop` atomic transactions for purchase invoice numbers and item SKU/barcodes.
- **Previous Upgrade Included & Verified (`accounts.0005`, `retail.0015`):**
  - Full 100-feature Business Suite (`suite_views.py`, `suite.tsx`, PO workflow, Cashbook, Store Health Scorecard, Cycle Count, Code 39 stickers, Auto SKU/Barcode, Loose SKU creator, Shop Tasks RBAC, formula-safe CSV exports, GSTIN/footer/loyalty settings).
