# Feature Verification Matrix

Statuses follow strict evidence standards:
- `PASSED — AUTOMATED TEST`: Verified directly by executable Django / Node / TypeScript tests.
- `FIXED AND RETESTED`: Bug identified during audit, fixed, and verified by regression tests.
- `REVIEWED — CODE ONLY`: Source code verified; interactive UI click-through blocked by Chrome DevTools MCP (`DevToolsActivePort` missing).
- `HARDWARE TEST REQUIRED`: Requires physical POS counter hardware (thermal printer, barcode scanner, weighing scale, USB PC).

| Module / Feature | Status | Evidence |
| --- | --- | --- |
| Multi-industry shop registration & 1-shop-type isolation (11 categories) | `PASSED — AUTOMATED TEST` | `test_platform_upgrade.py` (`test_all_11_industries_metadata_and_registration`, locked after registration) |
| Industry bilingual starter catalogues & duplicate prevention | `PASSED — AUTOMATED TEST` | `test_multi_industry_catalogue_dedup_no_fake_data_and_safe_switch` |
| POS flat & percentage discounts, extra charge, round-off, notes | `FIXED AND RETESTED` | `test_pos_discounts_split_payment_hold_cart_and_void`, `test_mandatory_pos_advance_reconciliation_and_mysql_uniqueness` |
| Split payments (Cash + UPI) & partial credit billing | `PASSED — AUTOMATED TEST` | Scenario 5 & 6 verified (`1000 = 400 cash + 600 upi`; partial `600` -> `400` due) |
| Hold / Park cart & Resume without early stock deduction | `PASSED — AUTOMATED TEST` | `test_pos_discounts_split_payment_hold_cart_and_void` |
| Open-day invoice void + atomic batch/loyalty/advance reversal | `FIXED AND RETESTED` | `void_document` tested in `test_pos_discounts_split_payment_hold_cart_and_void` & `test_customer_loyalty_advance_credit_freeze_and_aging` |
| Customer advance deposit (`₹1,000` cash -> Drawer + Cashbook -> `₹600` purchase -> `₹400` left, no 2nd cash count) | `FIXED AND RETESTED` | `CustomerAdvance` model (`0016`) + `test_mandatory_pos_advance_reconciliation_and_mysql_uniqueness` |
| Customer Khata aging (`0_7`, `8_15`, `16_30`, `30_plus`), credit freeze & loyalty points | `FIXED AND RETESTED` | `Customers.aging`, `credit_blocked`, `loyalty_enabled` tests |
| Repeat Customer's Last Bill with live price/tier refresh | `PASSED — AUTOMATED TEST` | `test_wholesale_price_tiers_and_isolation` |
| Suppliers, GSTIN, credit terms, overdue calc, PO create & convert | `FIXED AND RETESTED` | `test_suite_analytics_cashbook_po_markup_tools_and_tasks` |
| Inventory units (17 units), FEFO batches, expiry markdown/writeoff & repack | `PASSED — AUTOMATED TEST` | `test_unit_conversions_and_stock_repacking`, `ExpiryAlerts` tests |
| Opening + Purchase - Sold - Wastage reconciliation (`100+50-35-5=110 kg`) | `PASSED — AUTOMATED TEST` | `test_mandatory_pos_advance_reconciliation_and_mysql_uniqueness` |
| Cashbook, structured expense categories, bank deposits & owner draws | `FIXED AND RETESTED` | P&L profit excludes deposits/draws; all 8 expense categories tested |
| Store Health Scorecard (0–100), peak hours/weekdays, velocity & true net profit | `PASSED — AUTOMATED TEST` | `AnalyticsSuiteView` tests (`test_suite_analytics_cashbook_po_markup_tools_and_tasks`) |
| Bulk category markup preview/apply, Auto SKU/Barcode, 1-tap Loose SKU | `FIXED AND RETESTED` | `test_suite_analytics_cashbook_po_markup_tools_and_tasks` |
| Two-up A4 price labels (5 templates, 5 products -> 3 sheets), Code 39 stickers, Cycle count | `PASSED — AUTOMATED TEST` | `bulk_a4_labels_html`, `CycleCountSheetView`, `BarcodeStickersView` tests |
| Owner & Staff Daily Tasks Checklist (RBAC + multi-tenant isolation) | `FIXED AND RETESTED` | `ShopTasksViewSet` tested for Owner, Staff, and foreign tenant 404 |
| Concurrent billing (stock=1 race) & duplicate code race on MySQL 8 InnoDB | `PASSED — AUTOMATED TEST` | `ConcurrentBillingTests` on `settings_mysql_test` (`[201, 400]`) |
| Formula-safe CSV exports (`items`, `stock`, `customers`, `suppliers`, `expenses`) | `PASSED — AUTOMATED TEST` | `DataExportView` tested across all 5 export kinds |
| Mobile TypeScript types & offline scale/camera utilities | `PASSED — AUTOMATED TEST` | `npx tsc --noEmit` (`RC=0`) & `npm test` (`6/6` passed) |
| Interactive Expo Web browser click-through (desktop & `390x844` mobile) | `BLOCKED` | Chrome DevTools MCP could not connect (`DevToolsActivePort` missing); needs user Chrome remote debugging active |
| Physical 58/80mm thermal printer, USB barcode scanner, USB scale, local PC sync | `HARDWARE TEST REQUIRED` | Software adapters, CSV exports & receipt HTML verified; hardware requires physical devices |
