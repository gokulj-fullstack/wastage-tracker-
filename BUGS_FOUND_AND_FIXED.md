# Bugs Found and Fixed During Independent Audit

1. **Workflow Validator False Error (`run_workflow` `sys.exit`)**
   - *Symptom:* Previous validation workflows reported `workflow interpreter exited unexpectedly` even when checks returned `0`.
   - *Root Cause:* Calling `sys.exit(...)` inside `run_workflow` Python scripts abnormally terminates the workflow runner.
   - *Fix & Verification:* Removed `sys.exit(...)` calls cleanly; raised `RuntimeError` only on genuine non-zero exit codes. Verified clean workflow completion across test, migration, and benchmark runs.

2. **Expense Category Validation Mismatch (`400 Bad Request` in UI)**
   - *Location:* `WastageTracker/mobile/src/app/(main)/retail.tsx`, `WastageTracker/mobile/src/app/(main)/suite.tsx`, `WastageTracker/backend/retail/models.py`
   - *Symptom:* Submitting an expense or bank deposit/owner draw failed because UI defaulted to `"other"` and offered `"salary"`, `"utilities"`, `"bags"`, whereas backend choices are `("general", "rent", "electricity", "wages", "transport", "packing", "maintenance", "marketing")`.
   - *Fix & Verification:* Updated Expenses and Cashbook UI category values to match exact backend choices. Regression-tested all 8 categories in `test_regression_audit_edge_cases`.

3. **ShopTask Priority Mismatch (`"low"` vs `"normal"`/`"high"`)**
   - *Location:* `WastageTracker/mobile/src/app/(main)/suite.tsx`, `WastageTracker/mobile/src/features/retail/types.ts`
   - *Symptom:* Creating a task with `"low"` priority failed validation (`400`) because `ShopTask` only accepts `"normal"` and `"high"`.
   - *Fix & Verification:* Aligned TypeScript interface and UI priority chips to `"normal" | "high"`.

4. **Customer Advance Balance Bypassed During Cash/UPI Checkout**
   - *Location:* `WastageTracker/backend/retail/services.py` (`post_document`)
   - *Symptom:* Checking `"Use advance"` while payment method stayed `"cash"` (with `paid_amount` left blank) charged 100% to Cash first (`adv_used = ₹0`), leaving the customer's advance untouched.
   - *Fix & Verification:* Applied `advance_balance` **before** computing remaining Cash/UPI when `use_advance=True` and `paid_amount is None` (verified ₹490 bill with ₹300 advance deducts ₹300 advance + ₹190 cash, and voiding restores ₹300 advance).

5. **Customer Advance Deposit Missing from Physical Cash Drawer & Cashbook**
   - *Location:* `WastageTracker/backend/retail/models.py`, `services.py`, `day_service.py`, `suite_views.py`, `views.py`
   - *Symptom:* Depositing advance money when customer balance was `₹0` only updated `Customer.advance_balance` without creating a `Payment`/`CustomerAdvance` ledger row, while spending advance later accidentally rolled `"advance"` into `card_bank_sales` in `_cash_drawer_summary` and `BusinessStatementView`.
   - *Fix & Verification:* Added normalized `CustomerAdvance` model (`retail.0016`) created inside `_settle_party_dues` on excess advance deposits; updated `_cash_drawer_summary`, `CashbookView`, and `BusinessStatementView` to track incoming advance deposits (`cash_advances`, `Cashbook`), exclude `method="advance"` from second-time cash counting, and verify retry idempotency (`test_mandatory_pos_advance_reconciliation_and_mysql_uniqueness`).

6. **Percent Discounts & Discount + Points Overflow Validation**
   - *Location:* `WastageTracker/backend/retail/serializers.py`, `services.py`, `retail.tsx`
   - *Symptom:* `discount_amount + redeem_points > subtotal` bypassed rejection when each term individually was `<= subtotal`, and non-sale documents did not reject sale discount flags. Percentage discount mode (`%`) was missing from POS billing.
   - *Fix & Verification:* Added `discount_pct` (`0–100%`) support on `DocumentInput`, `services.py`, and `%` / `₹` toggle in `retail.tsx`; enforced combined `discount_amount + redeem_points <= subtotal` and rejected discount flags on purchase/return documents.

7. **O(N³) Customer/Supplier Due Annotation & Correlated SQL Subquery Slowdowns**
   - *Location:* `WastageTracker/backend/retail/views.py` (`_annotate_party_dues`, `_open_party_docs`, `_pending_party_due`, `InsightsView`, `Customers.list`, `Suppliers.list`)
   - *Symptom:* `for party in parties:` was indented inside `for d in docs:`, and MySQL correlated `OuterRef`/`IN (SELECT ... OR ...)` queries caused `InsightsView` (`20.5s`) and paginated `Customers.list` (`2.78s`) latency spikes.
   - *Fix & Verification:* Fixed loop indentation, paginated `Customers.list`/`Suppliers.list` **before** fetching open invoices, flattened open-balance lookups to indexed aggregations, and materialized today's `doc_ids` in `InsightsView`. Verified ~20.8x faster `InsightsView` (`984.9ms` at conc=5) and ~9.9x faster customer search (`281.9ms` at conc=5).

8. **MySQL Conditional Unique Constraints & Transaction Serialization**
   - *Location:* `WastageTracker/backend/retail/services.py`, `tracking/serializers.py`, `retail/suite_views.py`
   - *Symptom:* MySQL 8 ignores Django conditional partial `UniqueConstraint` (`models.W036`), creating a race window for duplicate purchase invoice numbers and duplicate non-empty `code`/`barcode`.
   - *Fix & Verification:* Added explicit duplicate checks inside `lock_shop` atomic transactions (`post_document`, `ItemSerializer.create`/`update`, `AutoSkuBarcodeView`) and verified with real multi-threaded MySQL 8 `ConcurrentBillingTests`.

9. **Documents Replay Conflict Check & Default Receipt Width Sync**
   - *Location:* `WastageTracker/backend/retail/views.py`, `mobile/src/app/(main)/retail.tsx`, `suite.tsx`
   - *Fix:* Included `discount_amount`, `extra_charge`, and `round_off` in `Documents.create` UUID conflict check; synced shop `default_receipt_width` (`58`/`80`mm) cleanly via `useEffect`; replaced empty `<Field label="" />` in barcode sticker rows with `<TextBox />` and added client-side numeric guard on bulk category markup.
