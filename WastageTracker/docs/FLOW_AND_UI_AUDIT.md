# Retail flow and usability release

## Daily shop workflow

1. **Home → Daily shop operations:** open the business day (or continue its existing day). The dashboard reads current business status from the shop-scoped endpoint.
2. **Receive stock:** choose a supplier or create one inline; select a product by name/code/unit; enter verified purchase quantity and unit price. Optionally capture the invoice, review OCR text and post. Posting stock is separate from proof upload; failed proof uploads retain their original invoice target.
3. **Daily prices:** search and edit selling prices. Purchase batch costs remain unchanged. Concurrent changes require a reset/review of drafts. Save queues enabled catalogue jobs, not confirmed device changes.
4. **Record:** staff or owners capture the scale/produce and confirm weight or use manual entry. This remains the existing offline-capable wastage workflow. Product catalogue icons are bundled locally; proofs remain subject to shop Cloudinary configuration.
5. **Counter sales:** enable a registered device, choose a counter and import its actual CSV/XLSX totals or paste CSV. A received report opens for review; unmatched PLUs need explicit mapping to that counter. Confirm only reviewed totals; stock and revenue are applied once.
6. **Close day:** confirm every physical count (or explicitly confirm it matches expected); explain discrepancies and missing counter reports. Resolve offline pending entries on the current phone and confirm other staff phones have uploaded. Refreshing a changed reconciliation invalidates counts. Close and export. The next day brings forward the verified balance.
7. **Reports / payments:** use the separate payment and history tabs and the retail reports section. Owner can view and record payments from invoice history or invoke printing. Native print dialog is not delivery confirmation.

## Improvements and design decisions

- Retained green/light palette, bundled produce icons, existing access roles and original wastage screens.
- Six dashboard quick actions plus shop-day status, original wastage trend and metrics.
- Visible wrapping navigation, bounded content width, keyboard-aware iOS scrolling, larger controls, tab fades and history-aware navigation.
- Purchase/sale entry, payments and history separated; invoice type or module cannot silently discard entered rows/proof drafts.
- Business dates use India timezone. Price history shows product names.
- Freshness gates on retail writes, explicit initial daily loading/error state, price expected values captured on edit; count drafts invalidated on changed server digest.
- Pending proof is linked to its posted invoice. Retry checks existing invoice photo first.
- No additional paid services or runtime packages.

## Validation (local QA, isolated SQLite)

- Django: 66 tests passed, including a new JWT-authenticated owner/staff/counter full-day test. Test covers initial day, supplier, purchase, payment, price queue, device-token sales staging, owner confirmation, other-shop denial, staff denial of retail endpoints, wastage, closing stale rejection, final CSV export, and next-day carry-forward. It verifies stock 20 - 7 - 2 = 11, gross profit ₹140, wastage ₹60, and actual net sales ₹350.
- Migration consistency: no model changes detected.
- TypeScript: passed. Mobile automated unit tests: 6/6 (existing OCR parser and crop geometry tests).
- Android JS/Hermes export: passed for the flow and layout changes. This is not a compiled Android APK or a native-runtime test.
- Browser smoke setup: started disposable Django + Expo web; browser could not launch because Chromium executable was missing and browser download was denied. Visual review is source/design review, not rendered-screen or touch acceptance.

## Remaining manual QA (not certified)

- On Android and iOS: navigate all pages at narrow width, keyboard open, large fonts, and system reduced-motion settings. Check animations, back navigation and direct links. Test proof camera/OCR with actual scale photos (native development build; Expo Go offers manual fallback), real Cloudinary shop credentials, offline staff queue from multiple phones and actual printer dialog.
- Generic CSV/file relay is the available adapter; do not mark compatibility or sync success until real manufacturer/model integration and verified device confirmation exist. Confirm model formats, readback, interruptions, and actual daily exports on real hardware.
- Other phones may have local unsynced entries; server cannot know their unuploaded state. Shop owner must check them before closing. App drafts are session-local; do not quit with unposted invoice or unretried proof. Loading still depends on shop connectivity for retail data; original wastage queue supports offline.
- PostgreSQL concurrent load and release-build performance still require deployment staging. No production database or live billing/cloud credentials were used.

## Upgrade

Stop the running project. Back up the database, private photos, local environment files and current source. Extract the new ZIP into a separate folder; transfer your own existing backend environment, SQLite database (if used) or PostgreSQL configuration, and mobile API URL. Never replace an existing DB with a sample. See README.md and DAILY_OPERATIONS.md. Run the existing start.bat (installs dependencies and applies migrations), or activate your backend environment, run python manage.py migrate, then npm ci in mobile. Rebuild native development app if needed for OCR and validate above before production.
