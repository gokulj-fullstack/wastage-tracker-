# Wastage Tracker v1 — source project

Android-first mobile SaaS for vegetable and fruit shops. Records wastage and its purchase cost in rupees; not a billing or accounting app.

`PROJECT.md` is the original specification, unchanged.

## What is implemented

- Email/password login, rotating JWT, protected shop data, owner/staff roles, account lockout.
- Bilingual starter catalogue of 126 common vegetables, fruits and greens (English/Tamil), category tabs, multilingual search, seven-day frequently used items, device/account-specific recent items and pinned favourites.
- Owner item creation, editing, unit, local icon and archive/restore; no rate is required in Items. Record prompts for today's purchase price. Initial items show local icons.
- Eight exact predefined wastage types, manual selection only, two-column text grid.
- Photo-first camera workflow: full produce/scale proof photo, scale display guide, Android bundled ML Kit local module with grayscale/contrast crop processing, strict numeric reading, mandatory user confirmation/correction. Always-available manual entry and optional/required live photo based on shop settings.
- Server-calculated decimal cost and raw/confirmed OCR values, corrected flags, local UUID idempotency, account-scoped SQLite pending upload queue, persisted proof files, offline cached catalogue, and retry/discard controls.
- Owner history and photo gallery, filters; staff view their own last seven days. Owner dashboard today, current calendar week, month; reports by day/item/type, manual-entry share and shareable report.
- Owner staff creation/disable/password reset, require-photo setting, subscription status.
- Private S3 photos with short-lived signed URLs in deployment; private authenticated local filesystem photos for debug.
- Optional per-shop Cloudinary accounts for authenticated product and proof photos, managed by owners in More → Cloud Storage. Older S3 references remain available.

## Bring Your Own Cloudinary

Set `CLOUDINARY_ENCRYPTION_KEY` on the backend to a dedicated Fernet key, separate from `DJANGO_SECRET_KEY`. Generate one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and keep it in the server secret manager. Back it up securely: losing this key makes stored Cloudinary credentials unusable. Do not put it in the app, repository, SQLite queue or client environment. Install the updated `requirements-lock.txt` and run `python manage.py migrate` before enabling the screen.

An owner enters a dedicated Cloudinary API key, secret and cloud name under **More → Cloud Storage**. The backend verifies the key with Cloudinary before encrypting and saving it. Production credential submission requires HTTPS. Staff cannot read or change connections. New photos use authenticated Cloudinary assets under `wastage-tracker/{shop_id}/products/` and `wastage-tracker/{shop_id}/wastage/`. The API returns short-lived signed download links only for records visible to the current shop and user. API secrets are never returned.

Rotating a key within the same cloud updates that connection. Connecting a different cloud deactivates the prior connection while preserving its encrypted credentials and all asset references. Disconnecting also retains existing assets and credentials for historical access; it never deletes photos. Keep old Cloudinary API keys valid until all photos associated with that connection are migrated or copied. In production, a shop needs an active Cloudinary connection for new photo uploads; existing S3 photos remain readable.

To migrate old private photos, first ensure the shop is connected, then run:

```sh
python manage.py migrate_legacy_photos --shop-id SHOP_ID
python manage.py migrate_legacy_photos --shop-id SHOP_ID --execute
python manage.py migrate_legacy_photos --shop-id SHOP_ID
```

The first command counts candidates. The second copies each source to the shop's authenticated Cloudinary namespace and changes its database reference only after Cloudinary confirms the upload. The final dry run should report zero legacy references. Originals remain in S3 or private local storage for independent verification and rollback. Back up PostgreSQL and the source bucket before running the command. Verify a sample of product and proof photos in the app before considering removal of old S3 objects; removal is deliberately outside this command.
- Razorpay external hosted checkout page, server-created subscriptions, HMAC signature verification and verified webhooks. Mobile app has status only, no external purchase UI.
- EAS Android development/APK and production/AAB config; Sentry hooks; audit logging and deployment/backup/security checklist.

**Release is not yet validated.** Automated checks use SQLite, not a live managed PostgreSQL database. Android JS/Hermes export is not a native build/APK. The native ML Kit module must be built in EAS and tested on real scale photos, private AWS and Razorpay credentials are required, and policies must be reviewed before distribution.

## Structure

```
WastageTracker/
  PROJECT.md                      # unchanged brief
  README.md                       # this guide
  compose.yaml                    # local PostgreSQL
  docs/                           # deployment, OCR validation, policy drafts
  backend/
    accounts/                     # shop identity, JWT, login
    common/tenancy.py             # shared tenant queryset filter
    tracking/                     # items, types, wastage, reports, staff, photo and billing APIs
    config/                       # environment-driven settings
    requirements-lock.txt
    manage.py
  mobile/
    src/app/(main)/               # app screens and tab navigation
    src/components/               # buttons, inputs, camera, cards, screen layout
    src/features/                 # auth, catalogue, offline, wastage, reports
    modules/scale-ocr/            # Android Kotlin / ML Kit local Expo module
    assets/                       # original app icon
    tests/                        # strict OCR numeric parser tests
    package-lock.json
    eas.json
```

## Run locally on a real Android phone (Windows)

### Quick start (SQLite, no Docker/PostgreSQL needed)

From the outer project folder (`WastageTracker_Full_Project`), run:

```powershell
.\start.bat
```

On first run, `start.bat` creates `WastageTracker\backend\.local_env.bat` with `DJANGO_DEBUG=1` and `DJANGO_LOCAL_SQLITE=1` (SQLite is used **only** when both are set; production always uses PostgreSQL), installs backend/mobile dependencies, runs migrations, seeds the catalogue for any existing shops, and starts both the Django backend and Expo Go. After installing the Android development build, use `start.bat dev` to connect it to Metro and enable native scale OCR.

To stop both servers, run `.\stop.bat` from the project folder. Startup records the backend and Expo process IDs in `.runtime\servers.json`; shutdown stops those process trees and stops Docker Compose only if this startup launched it. If startup used local SQLite, Docker is left alone. A stale process ID is checked against its start time before termination.

Create your first shop owner account (which also seeds the 126-item bilingual catalogue):

```powershell
cd WastageTracker\backend
cmd /c "call .local_env.bat && .venv\Scripts\python.exe manage.py create_shop_user --shop-name ""Fresh Market"" --role owner --name ""Shop Owner"" --email owner@example.com"
```

### 1. Start PostgreSQL (optional local / required production)

Install Node.js 22.13+ LTS, Python 3.12+, Git and PostgreSQL. The mobile app uses Expo SDK 58. If you have Docker Desktop, open PowerShell in the extracted folder:

```powershell
$env:POSTGRES_DB = "wastage"
$env:POSTGRES_USER = "wastage"
$env:POSTGRES_PASSWORD = Read-Host "Set a LOCAL database password"
docker compose up -d
```

Alternatively create the database and user directly in your local PostgreSQL server; set matching values. Docker publishes the database only to the machine loopback interface.

### 2. Start the backend

Use the same terminal with the database environment variables:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:DJANGO_DEBUG = "1"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1,YOUR_COMPUTER_LAN_IP"
$env:POSTGRES_HOST = "127.0.0.1"
$env:POSTGRES_PORT = "5432"
$env:POSTGRES_SSLMODE = "disable"
python manage.py migrate
python manage.py create_shop_user --shop-name "Fresh Market" --role owner --name "Shop Owner" --email owner@example.com
python manage.py runserver 0.0.0.0:8000
```

Replace YOUR_COMPUTER_LAN_IP with the IP from `ipconfig`, e.g. 192.168.1.25. Use the password prompt and keep the same local secret across restarts when testing refresh. The command creates the shop with the bilingual catalogue; migrations seed the eight predefined types. For an existing shop, run `python manage.py seed_catalogue --shop-id YOUR_SHOP_ID` (doesn't overwrite edits).

LAN HTTP is for local debug only on trusted Wi-Fi. Do not expose the development server publicly. With DEBUG on, photos are sanitized and saved to the backend's private local directory; app requests still require JWT and tenant authorization. Subscription enforcement is off for development.

### 3. Start the app in Expo Go (manual and camera testing)

Open another PowerShell terminal in the project root:

```powershell
cd mobile
npm ci
Copy-Item .env.example .env
```

Set `EXPO_PUBLIC_API_URL=http://YOUR_COMPUTER_LAN_IP:8000/api` in mobile/.env. For a production app this must be HTTPS; all other secrets stay on the backend. Run:

```powershell
npx expo start --go
```

Use Expo Go matching SDK 58, scan the QR code on your Android phone connected to the same Wi-Fi. If required, get a matching Android version from https://expo.dev/go. Approve the camera permission when recording.

**First sign-in:** sign in as the owner you created. Items manages product names, category, unit and icon; a saved rate is optional. Owner and staff enter today's purchase price when recording wastage. The app starts caching the catalogue and types for offline use. Go to More → Manage staff to create a staff account.

### 4. Native OCR (EAS development build)

Expo Go does not contain the project's local native ML Kit module. Photo mode still works with manual confirmation. For OCR, install an EAS Android development build containing the scale module, then use:

```powershell
cd mobile
npx eas-cli@latest login
npx eas-cli@latest build --profile development --platform android
npx expo start --dev-client
```

Configure the EAS project and install the development APK on the Android device when the build finishes. Keep your development API accessible from the phone. Capture both the produce and scale, tap the scale digits in the photo, confirm the kg unit if it is not printed in the display, then confirm or correct the reading. Follow docs/OCR_VALIDATION.md with 30+ real scale photos and the CSV log; target 80% exact readings. No product recognition or cloud OCR is used.

## Test flows

1. Owner signs in; add or edit a product and create a staff account if needed.
2. Record 1.25 kg at ₹40/kg manually. Review estimate and confirm: server stores ₹50.00. Check history, dashboard and reports.
3. Enable require-photo in More; manual entry must attach a live photo. In native OCR build capture scale image; test a correct and corrected reading, and unreadable-image fallback. Review gallery.
4. Once the catalogue has loaded online, disconnect Wi-Fi; record a wastage. It enters the account-local queue; app remains usable with cached catalogue. Reconnect, tap More → Sync now, verify exactly one server entry. Pending photo files remain in the app private directory until upload; failed messages appear in More. Rejected data must be reviewed and re-entered or discarded.
5. Sign out and sign in as staff: see only their own recent entries; no item price editing, other staff access, owner reports or subscription UI. Login as another shop owner: other shop data unavailable.
6. Owner report filters by date, item and type, manual share, by day/item/type. Delete an entry if necessary; this removes its cost from the reports.
7. For subscription testing use Razorpay test-mode credential and plan configuration (docs/DEPLOYMENT.md). Visit the external `/subscribe/` page on your API server (not inside the app). The site redirects only to provider-hosted checkout. Confirm signed webhook changes the mapped shop status; Android displays status only. Do not enable live billing during local tests.

## Automated tests

```powershell
cd backend
python manage.py test --settings=config.settings_test
python manage.py makemigrations --check --dry-run --settings=config.settings_test
cd ../mobile
npm ci
npm run typecheck
npm test
npx expo install --check
npx expo export --platform android
```

The backend test environment uses an isolated in-memory SQLite database. Tests cover authentication, tenant data endpoints, staff/owner roles, server-side decimal costs, idempotent retries, mandatory photos, OCR flags, piece-unit validation, image sanitization, reports, subscription enforcement and webhook verification. Mobile tests cover the strict number parser. The JavaScript/Hermes export validates bundling, not native Gradle/ML Kit runtime.

## Important design choices / limits

- Email login (per brief phone *or* email), India reporting timezone, week begins Monday. A piece-unit item uses the quantity field named weight_kg in the draft model to store a whole piece count, manually confirmed; no guessed conversion.
- Offline entries preserve a validated capture timestamp (up to 30 days old). Owner and staff enter today's purchase price with each recording; the server saves that price with the entry and calculates the total using decimal arithmetic. Older clients without an entered price can still use a positive legacy catalogue price. UUIDs prevent duplicate upload. Device caches, favourites and pending entries are keyed by shop/account. Web preview uses transient memory only; native Android uses SQLite.
- Native OCR code and camera framing are provisioned, not claimed accurate until real-device validation. Manual mode works regardless of OCR. Capturing in-app prevents gallery selection but cannot cryptographically prove a scene is original.
- Catalogue prices are unset and real item photos are captured by the shop; seed photos were not fabricated. No public account registration is added.
- Billing supports one configurable Razorpay plan and the external hosted checkout. Production gates new wastage on active status; historical reports and account settings remain accessible. Real pricing/trial/refund decisions belong to operator. No card data is sent to our server.
- Android package identifier, policy drafts, storage retention, service accounts, real device testing and deployment configuration remain to be finalized. No iOS release, purchase entry, billing invoices, Bluetooth integrations or additional AI.

## Deployment

Read docs/DEPLOYMENT.md. Configure managed PostgreSQL, Redis, S3, Razorpay, Sentry, HTTPS, durable audit logs, backups and release settings. Review provider test-mode flows and policies before launching. Run production EAS build only after device/QA/approval.

Git commit after testing:

```powershell
git init
git add .
git commit -m "feat: implement Android-first wastage tracker"
```

### Offline product icons

The mobile catalogue uses bundled SVG shapes through `react-native-svg`; `ProductIcon.tsx` renders them and `productIconMap.ts` maps all 126 seeded English product names to an icon style. Custom products use a category fallback. Owners can select an icon in Add/Edit item; the selection is stored as `Item.icon_key` and validated by the backend. Catalogue photo uploads are no longer offered in the app. Existing catalogue photo references and cloud storage remain in the database pending explicit owner approval for removal. Proof photographs for wastage remain unchanged, including live camera capture, scale OCR, and configured cloud storage.

Install mobile dependencies with `npm install`. Apply the additive database migration with `python manage.py migrate` after configuring the backend environment. The migration adds one optional, shop-scoped item field and does not alter photos or historical wastage records.

Validation: `npm run typecheck` passed. Physical Android checks still needed: SVG rendering, rapid catalogue scrolling, icon selection persistence, and proof camera/OCR/upload.

## Retail management upgrade

Open Home → **Retail management** as a shop owner. See [Retail upgrade instructions](docs/RETAIL_UPGRADE.md), [technical audit](docs/RETAIL_TECHNICAL_AUDIT.md), and [retail test results](docs/RETAIL_TEST_RESULTS.md). The generic CSV adapter and sync agent are not verified physical device integrations. Never infer successful device application from file export.

## Daily shop operations

Home → **Daily shop operations** brings together opening/closing stock, FIFO/FEFO receipt batches, bulk prices, inbound machine sales, physical counts and daily closing history. For setup, report schema, safe upgrade and test details see [Daily Operations](docs/DAILY_OPERATIONS.md) and [Daily test results](docs/DAILY_TEST_RESULTS.md). The earlier retail upgrade documentation describes the previous weighted-average version; the daily upgrade supersedes its costing and inbound-sales limitations.

## Daily flow and usability release

Home now provides current business-day status and shortcuts to receiving stock, prices, wastage, machine sales, inventory and closing. Purchase and sales tools have separate entry, payment and history views. See [flow and UI audit](docs/FLOW_AND_UI_AUDIT.md) for the connected workflow, upgrade guidance, test results and remaining physical-device checks.

## Shop onboarding and monthly/yearly membership

New owners can create a shop directly from the welcome screen; staff continue to use existing owner-created accounts. See [Membership onboarding and configuration](docs/MEMBERSHIP_ONBOARDING.md) for private Razorpay plan/SMTP setup, upgrading and test limitations.

## Account flow and billing audit upgrade

See [Account flow audit](docs/ACCOUNT_FLOW_AUDIT.md) for password recovery, profile changes, versioned policy consent, closure requests, provider membership actions, invoices, return links, navigation and operator configuration. Production registration requires reviewed policy URLs and a version.
