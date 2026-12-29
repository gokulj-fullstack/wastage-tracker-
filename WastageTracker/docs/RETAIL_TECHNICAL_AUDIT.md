# Retail upgrade — audit and implementation plan

Source: user-uploaded WastageTracker.zip, SHA-256 023c4d4901f455617235ed481ff3356d8af437692ff1d2c164067f898c087b15. The upload, not the older generated source, was used. Existing application routes, native module, product icons, authentication, subscription, and Cloudinary connection design retained.

## Audit before changes

| Component | Finding / decision |
| --- | --- |
| Django/DRF | Existing accounts.Shop and User with owner/staff roles; JWT access/refresh and per-shop queryset filtering. Reuse authentication and tenant boundary; avoid global IDs in nested writes. |
| Database | Existing tracking.Item, Wastage, seed data, CloudStorageConnection and Subscription, migrations through tracking 0004. Product cost_price is the last configured unit cost. No inventory balances, purchase invoices, suppliers or sales ledger existed. Add schema without replacing records. |
| Wastage | Existing offline UUID idempotency, manual/confirmed/corrected OCR sources, proof policy, item unit validation and cost snapshots. Previously no stock mutation. Keep historical costs and add stock movements only when tracking is initialized. |
| Images | Existing encrypted per-shop Cloudinary credentials, authenticated assets, signed/private access; local development fallback. Invoice images reuse same pipeline and shop prefix. |
| Expo | Existing tab routes, authentication/cache scopes, theme components, local SVG produce icons, camera proof and native Android ML Kit. Add owner-only Retail management entry, retain existing screens and route names. |
| OCR | Existing native text recognizer accepts normalized crop. Read whole invoice text with existing recognizer, editable raw text, manual line verification. No cloud OCR service; not automatic invoice field recognition. |
| Hardware | No verified manufacturer/model or protocol supplied. Separate adapter, snapshot, job, token, acknowledgement and import functions. No claim of vendor compatibility. |
| Printing | Existing wastage exports only. Add escaped print HTML with 58/80mm layouts, Code 39 labels and Expo OS print dialog. |
| Baseline | Fresh source backend 39/39 passed; mobile 6/6 passed and typecheck passed after installing complete dependencies. Initial shared old dependency directory lacked cryptography, SVG and sharing; resolved with archive lockfile installation. |

## Implementation phases

1. Add catalogue metadata and custom shop categories; preserve built-in produce groups and add Other. Define documented product/stock rules. Migrate additively.
2. Add supplier CRUD (deactivate instead of deleting), posted invoices, expense/payment records, return validation, stock ledger and price history. Integrate existing wastage create/delete with stock ledger inside existing transaction. Add owner UI.
3. Add modular device adapter interface, generic CSV, immutable snapshots and SHA-256 digest, queue/retry/conflict states, per-device hashed token, local relay and automatic polling. Add CSV import preview/confirm. No generic adapter can confirm device application.
4. Add print layouts, reports, mobile access, regression/integration tests, migration instructions and limitations. Validate actual hardware only after model/protocol and device access are provided.

## Domain decisions

* All retail endpoints are owner-only at this stage. Staff retain existing wastage privileges. This conservative policy avoids expanding staff access to financial data without a permission matrix. Future cashier permissions should use separate action permissions and staff-specific queries.
* Tracked stock starts at first opening adjustment or purchase receipt. Existing products remain untracked until then. No historical figures are interpreted as stock.
* kg and whole pieces retained; no implicit conversions or pack breakdown. Purchase updates last purchase price; weighted average inventory valuation at four decimals; line totals rounded to paise. Sales returns restore original unit cost, supplier returns remove current valuation and original invoice price; nonnegative quantity and valuation enforced. Wastage business total continues existing user-confirmed cost behavior, while stock uses average cost. Manual adjustments require reason.
* Invoice and payment posting are immutable; returns are linked and capped against the original. Supplier invoice number unique per shop/supplier when nonblank. Refund settlement, GST, discounts, tax invoice numbering and accounting journal are not implemented; returned paid value is a credit, not proof of refund.
* Product price edits record snapshots. New invoices use client UUIDs; retries return existing record if matching, changed financial data is rejected. Generic import updates existing explicit codes only; no additions or deletions, no destructive overwrite without recent preview. Do not treat a CSV export as a vendor file format.
* PostgreSQL in production is required for row locking; SQLite is local development only. No production load claims. Native printing and OCR require a platform test, device adapters require manufacturer documentation and confirmation tests.
