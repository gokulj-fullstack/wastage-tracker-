# Upgrade instructions — Wastage Tracker retail edition

## 1. Back up your current installation

1. Run the old project's `stop.bat`.
2. Copy the entire existing project to a backup location. Preserve the existing SQLite database or take a PostgreSQL backup, the existing backend `.local_env.bat`, Cloudinary encryption key and Django secret, and any private development photo directory. Never upload these to a shared ZIP.
3. Extract the new ZIP into a new folder. The root contains start.bat, stop.bat, scripts and WastageTracker.
4. Copy only your local configuration/database/private development photos into the corresponding new backend folder, keeping the same Django secret and Cloudinary key. Do not migrate a live database without a tested backup. Do not replace secrets with default values. Keep your current backend database mode (SQLite for local, PostgreSQL for production).
5. If deploying production, rehearse the upgrade against a copy of the database first.

## 2. Install dependencies and migrate (Windows PowerShell)

From the extracted root:

```powershell
cd .\WastageTracker\backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
```

The included start.bat creates local configuration when absent, installs dependencies, and runs migrations. For existing environments keep the original config. To run an explicit migration using your existing local environment:

```powershell
cmd /c "call .local_env.bat && .venv\Scripts\python.exe manage.py migrate --plan"
cmd /c "call .local_env.bat && .venv\Scripts\python.exe manage.py migrate"
cd ..\mobile
npm ci
npm run typecheck
npm test
cd ..\..
.\start.bat
```

For new installations with no .local_env.bat, run start.bat first. It defaults to local SQLite. For native invoice/scale OCR and printer testing, rebuild the Android development client after adding expo-print (see existing README and EAS config), then run `start.bat dev`. Expo Go is not proof of native OCR availability.

Migrations: tracking 0005 (code, barcode, selling price, categories), tracking 0006 (Other group), retail 0001 (new tables) and 0002 (positive amount constraints). Existing data is preserved. Legacy stock is not auto-populated. Avoid reversing migrations after posting retail transactions; restore from the backup if rollback is required.

## 3. Use the application

Owner: open **Home → Retail management** or More → Retail management.
- **Suppliers:** create/edit/activate/deactivate; supplier IDs stay attached to purchase history.
- **Inventory:** use Items for product and local icon entry; select it in Retail to set code, barcode, category, selling price and purchase price. Opening stock: positive adjustment with reason (e.g. counted opening stock). Other category supports non-produce. Existing purchases and stock keep their units.
- **Purchases / Sales:** add product lines, quantity and price; post once. Purchase invoice photo uses on-device OCR text when the native module is available; verify each line manually. Photo upload is separately retriable after posting; in production each shop needs its Cloudinary connection. Returns select original invoice and products, then enter quantity. Record payment manually; no payment gateway charge is performed. View history and select 58mm/80mm print.
- **Expenses:** record separate operating/freight expenses; do not double-count a posted invoice total.
- **Devices:** register device, choose file/computer USB relay, queue sync. Export CSV or provision an agent token for a computer. Direct USB and internet manufacturer protocol selections can be recorded but cannot queue without adapter implementation. Paste generic CSV with explicit product codes and preview before confirming changes.
- **Reports:** choose dates (up to 366 days), view purchase/sales/returns, current stock value, wastage, expenses, product gross profit, supplier totals. Stock position is current, not historical as-of report date. Gross profit excludes shop operating expenses, wastage, taxes and freight.
- **Staff:** existing Record and History flows stay available, owner-only retail management is enforced by API, not simply hidden.

## 4. Generic CSV local sync agent (optional; no paid API)

Use a shop owner account to create a device with **file** or **computer_usb** transport. Provision token (copy securely, available once) and queue sync. Set the token in the computer environment, for example via a password manager or PowerShell prompt, then launch the included script from the root. Do not put the token in a shared script, terminal recording or source control.

```powershell
$secure = Read-Host "Device token" -AsSecureString
$env:WASTAGE_DEVICE_TOKEN = [System.Net.NetworkCredential]::new("", $secure).Password
python .\scripts\retail-sync-agent.py --api "https://YOUR-SERVER/api" --device 1 --folder "E:\Transfer" --interval 30
Remove-Item Env:WASTAGE_DEVICE_TOKEN
```

Replace device ID with the UI's device ID, folder with an existing folder on the computer or pen drive. For local debugging only, use `--api http://127.0.0.1:8000/api --allow-local-http`. Use HTTPS in all remote deployments. A generic relay writes a CSV safely using a temp file and atomic rename. Status **exported** only means the relay wrote the file. The generic CSV cannot verify what a physical machine did. Manual Download/Share does not change status. To rotate the agent token, provision a new one.

Queued jobs contain catalogue snapshot and digest; changes after queue result in conflict detection during polling or retry. Create a new job for an updated catalogue. Auto-sync queues changed snapshots when the connected relay polls; no independent server scheduler. Vendor adapters must implement actual device-specific communication and evidence verification using the adapter interface in retail/adapters.py. Device name/manufacturer/model registration alone does not establish compatibility.

## 5. Run tests

```powershell
cd .\WastageTracker\backend
.venv\Scripts\python.exe manage.py test --settings=config.settings_test
.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings_test
cd ..\mobile
npm run typecheck
npm test
npx expo export --platform android
```

## 6. Known limitations / next validation

- Exact POS, weighing scale and printer manufacturers, firmware, protocol and test hardware are not provided. No direct phone USB serial/HID driver, manufacturer cloud API, or device ACK is implemented. Agent file writes are not physical sync. Generic Code 39 labels are supported; other barcode symbologies and actual scanner compatibility need testing. OS print delivery is not a hardware receipt.
- Invoice OCR exposes editable full-image text, not an automatically matched supplier/items/quantity table. Tamil OCR, accuracy, real invoices, camera and native Android build not validated. Existing scale OCR unchanged; validation dataset still required.
- New retail workflows are online only. Existing offline wastage behavior retained. Network timeouts after posting require checking history; persistent draft recovery on app restart is not implemented. The owner-only role policy can be expanded to approved cashier/purchase-manager roles later.
- No refund settlement, GST invoice compliance, customer accounts, cash drawer, reconciliation, payment processor, unit packs/conversion, advanced accounting, supplier credit ledger or full warehouse/location support. No real-time physical scale or POS sale import. Barcode labels use Code 39, not EAN/UPC encoding.
- Stock/report queries use indexes, transactions and grouped DB aggregates. Existing product API unchanged and returns all active items; retail screens fetch paginated lists with a 100-page cap. Production PostgreSQL concurrency, large dataset performance, mobile integration/visual behavior, security penetration testing, real Cloudinary account, printing and hardware need acceptance testing before production.
- No new paid API dependency. Cloudinary storage/free quota, hosting, hardware and build service costs still depend on usage and plan.
