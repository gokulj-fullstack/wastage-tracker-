# Daily Shop — stock, prices and billing machine reconciliation

This update extends the previously delivered Retail Upgrade, rather than replacing the original application. It keeps existing authentication, owner/staff boundaries, catalogue icons, Cloudinary, wastage OCR, offline wastage queue and retail modules.

## Upgrade safely

Stop the old servers. Back up the database, existing `.local_env.bat`, Django secret, Cloudinary encryption key and any private local development photos. Extract the new project into a separate directory. Restore only your local configuration and database into the matching paths. Use the same database mode. Do not distribute credentials or databases. On a new installation, the existing root start.bat creates local SQLite config and installs dependencies.

For an existing installation, run the migrations before starting. From the extracted root:

```powershell
cd .\WastageTracker\backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
cmd /c "call .local_env.bat && .venv\Scripts\python.exe manage.py migrate --plan"
cmd /c "call .local_env.bat && .venv\Scripts\python.exe manage.py migrate"
cd ..\mobile
npm ci
npm run typecheck
npm test
cd ..\..
.\start.bat
```

For a fresh project without the local environment file, run start.bat first. If using a native Android development build, rebuild it after adding the SDK-compatible expo-document-picker package. Existing Expo Go/manual OCR fallback continues to work. The document picker and print dialog require actual mobile runtime validation.

Migrations: retail 0003 (business day, batch ledger, PLU mapping, report staging); 0004 (convert previous balances); 0005 (daily expenses/payment and report preview snapshot); 0006 (audited voided machine reports); tracking 0007 (wastage business day). Existing historical invoices/wastage are not recalculated. A nonzero prior Balance becomes a single legacy-cost opening batch at its recorded weighted average cost. Original detailed purchase lots cannot be reconstructed reliably from that balance. Upgrade between business days to avoid splitting one day's pre-upgrade and post-upgrade reports. Restore backup if rolling back after posting new transactions.

## Owner workflow

Open **Home → Daily shop operations**. The existing **Retail management** page remains available.

1. **Overview** — open the business day. Opening stock is current carried-forward stock, not a new duplicate inventory receipt. The day remains open until it is explicitly closed. Open the next business day when ready; a past day must close before ordinary next-day stock movements.
2. **Receive purchases** — visit existing Purchases and select supplier, item, quantity, actual unit purchase price and optional estimated expiry date. Each line creates a batch; product cost_price remains the last configured purchase rate. Existing stock is not repriced.
3. **Prices** — search products and edit multiple selling prices. Save all changes transactionally. Stale expected prices cause the whole update to fail so the owner can review again. New file/computer-relay catalogue jobs are queued; none is falsely confirmed. Product history and historical bills are unchanged.
4. **Machine sales** — configure each counter under Devices, enable daily sales reports, and match PLU codes. Import a CSV/XLSX file or paste CSV. Review staged rows, unknown mappings, quantities, actual revenues, return quantities and predicted stock; resolve issues and press Confirm & post. Sales update stock once, not after merely receiving a file. Multiple independent counters can each submit one complete daily summary. A header-only report represents confirmed zero sales from a counter.
5. **Batches** — view remaining lots and their unit acquisition costs, adjust estimated expiry dates. For known expiry dates use earliest expiry first (FEFO); otherwise oldest receipts first (FIFO). Estimated expiry is advisory: physical freshness always requires checking. Sale returns restore the original batch allocation when known; supplier returns first use the original purchase batch if it exists. Legacy historical returns without lot allocations use a documented fallback.
6. **Closing** — review missing sales-enabled counters, physically count every tracked product, explain differences, and confirm closing. A staged unresolved report blocks close. An owner can explicitly explain missing counter reports, not silently ignore them. Stock differences post as reconciliation adjustments, never as automatically inferred wastage. The latest preview digest protects against intervening transactions. Closed day displays final counts and variance. Export CSV from the closing/history page.
7. **History** — prior closed day snapshots retain opening, received, sold, returned, wastage, expected, physically counted, differences and reasons. Daily financial results display net sales, exact allocated costs, gross profit, wastage inventory cost (plus untracked wastage), recorded expenses and operating estimate. Reconciliation variance is shown separately in the final snapshot. This estimate is not a formal accounting or GST report.

## Inbound sales CSV/XLSX format

Use the provided examples/machine-sales-example.csv only as an illustrative fixture; never upload it to a live shop. Replace codes and quantities with real exports.

Required headers:

```csv
code,sold_quantity,sales_revenue
1001,30.000,1499.99
```

Optional columns: returned_quantity, refund, restocked_quantity, discount.
- code: explicit shop item code or device-specific PLU. Set XLSX cells to text to preserve leading zeros. One row per product code in one counter's full-day report.
- sold_quantity: gross units sold, kg or whole pieces matching product unit.
- sales_revenue: actual revenue after discount but before refunds; do not use catalogue prices to reconstruct revenue. discount is informational and not deducted twice.
- returned_quantity/refund: only same-day returns against that report's sold quantity/revenue. restocked_quantity <= returned_quantity; damaged returns do not add stock.
- For prior-day returns, transaction-level correction needs original invoice/return records; aggregated daily import rejects out-of-day returns. Gross sales must fit available stock before restoring returns; if intra-day return timing makes this impossible, review source transactions rather than inventing quantity.

CSV files are limited to 500 KB of text, uploaded files to 1 MB and XLSX decompressed size to 10 MB; maximum 2,000 product rows. XLSX uses first worksheet, header row, values only (formulas rejected). The generic schema is deliberately not a claim of any manufacturer's native export format. A shop must normalize its native export to this format or implement a verified adapter. Reports are authenticated and shop-scoped.

Repeated identical reports return the same staged/applied record. Changing an already staged report requires rejection with reason first; changing an applied report requires an authorized void when safe. Manual sale/return and aggregated counter sales for the same business day may overlap, so mixed posting is blocked. This conservative policy prevents double deduction; use one sales source per day. Multiple machine devices are supported, each representing a distinct counter; registering the same physical counter twice can bypass identification and must be avoided.

## Generic automatic file relay

Existing outbound CSV file relay still works. The new optional incoming folder watches completed sales files named sales-YYYY-MM-DD.csv; use one matching folder and device token per physical counter. Producer should place completed reports via rename (do not stream partially written files into the polled folder). The relay uses the existing scoped token and HTTPS endpoint, retries failed transfers, and stages incoming sales. On server confirmation, identical reports do not deduct twice. **Staging does not mean device synchronization succeeded or stock was posted. Owner must review/confirm.**

```powershell
$secure = Read-Host "Device token" -AsSecureString
$env:WASTAGE_DEVICE_TOKEN = [System.Net.NetworkCredential]::new("", $secure).Password
python .\scripts\retail-sync-agent.py --api "https://YOUR-SERVER/api" --device 1 --folder "E:\Catalogue" --sales-folder "E:\Sales" --interval 30
Remove-Item Env:WASTAGE_DEVICE_TOKEN
```

Start the day before the report arrives. Local testing supports loopback HTTP with --allow-local-http. No vendor-specific USB serial/HID, LAN protocol or internet API is implemented without device documentation. Generic agents poll folders/HTTPS; they do not independently read a physical machine. Native-form report files must be converted first. The relay stages a changed file only when no conflicting active report exists. If rejected or voided, save a corrected file (or restart agent to retry identical content). Never treat an outbound export or incoming report upload as a hardware acknowledgement.

## Authorized corrections and limitations

- Reopen only the latest closed business day, with a recorded reason, before correcting counts or deleting tracked wastage from that day. Old close snapshots retained in DayAudit. If a subsequent business day exists, earlier days stay locked. A past reopened day supports reconciliation and safe report void/replacement; ordinary new purchases/sales are today-only.
- Void a machine summary only when the original business day is open, no later affected-product movement exists, and no outside dependent payment/return exists. Reverses exact batch allocations, marks summarized documents voided, retains report and audit; a corrected report can then be imported. More complex historic corrections require controlled accounting reconciliation and are not automated. Count adjustments are separately tracked.
- Legacy wastage capture timestamp remains preserved. New tracked records are posted to the current open business day, not silently assigned to an earlier closed day. Late/offline conflicts require owner review. Legacy shops without business-day usage retain their untracked wastage records.
- Owner-only daily financial and device operations; staff retain existing wastage flow. New operations are online, no paid API. App lists cap daily history at 366 days, batches at 5,000 entries, physical count at 5,000 products. Larger-scale, PostgreSQL concurrent transactions and native UI acceptance still need validation.
- Real manufacturer synchronization, direct USB, physical thermal printing, hardware receipt evidence, real scale/receipt OCR accuracy, production security/load and Windows startup were not tested here.
