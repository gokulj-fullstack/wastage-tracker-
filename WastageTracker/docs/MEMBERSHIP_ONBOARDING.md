# Shop onboarding and membership

## Workflow

- Signed-out mobile users see the introduction and can choose Create my shop or sign in.
- Step 1: shop name, owner name, optional phone/address and optional starter produce catalogue.
- Step 2: owner email and password, password confirmation. Signup creates a new tenant and an owner account in a transaction; it never accepts a supplied shop ID, role or plan status.
- Production email verification must finish before login. A resend option is provided with the owner's email/password; inactive non-signup accounts cannot be reactivated through it. Development skips email verification by default.
- Step 3: choose configured monthly or yearly membership and continue to the website. Login again with the same owner account; the chosen plan is preselected, and the owner explicitly confirms checkout. The website redirects only to approved HTTPS Razorpay hosts. The app does not collect payment card or UPI credentials.
- Return to the app and refresh membership status. Provider fetch or signed webhook controls activation. Created, authenticated, pending, halted, paused, expired and cancelled states do not grant active status. An existing non-terminal subscription is resumed rather than creating a competing plan. Staff have no billing access.
- The original owner/staff login, existing data, local product icons, Cloudinary, OCR, retail and daily closing flows remain. Existing shops can still view their records and set up catalogue; production transaction gates are unchanged.

## Configuration (no real credentials included)

Back up the database and your backend local configuration. Apply the two additive migrations using start.bat or manage.py migrate with your normal environment.

Create monthly and yearly INR plans in your Razorpay account, with frequency interval 1 and your own prices. Keep the generated plan IDs and use test-mode credentials before live mode. Actual displayed prices come from provider plan data in minor currency units; never from the phone or a client-provided amount. The existing RAZORPAY_PLAN_ID remains the legacy monthly fallback.

Example Windows backend .local_env.bat values (replace ALL placeholders in your private environment, do not commit this configuration):
```bat
set "RAZORPAY_KEY_ID=YOUR_TEST_KEY_ID"
set "RAZORPAY_KEY_SECRET=YOUR_TEST_SECRET"
set "RAZORPAY_MONTHLY_PLAN_ID=YOUR_MONTHLY_PLAN_ID"
set "RAZORPAY_YEARLY_PLAN_ID=YOUR_YEARLY_PLAN_ID"
set "RAZORPAY_TOTAL_COUNT=12"
set "RAZORPAY_YEARLY_TOTAL_COUNT=3"
set "RAZORPAY_WEBHOOK_SECRET=YOUR_WEBHOOK_SECRET"
```
Cycle counts are configurable: the examples above schedule 12 monthly or 3 yearly billing cycles, not an unlimited subscription. They do not set a price. Existing subscriptions are not changed when adding new plan IDs; manage changes/cancellations in the provider dashboard, then refresh. Configure webhook POST /api/billing/webhook/ with the provider secret; keep HTTPS and production permissions. Use signed, canonical provider state; no approval is inferred from a redirect. Configure the production public origin and SMTP:
```bat
set "PUBLIC_SIGNUP_ENABLED=1"
set "PUBLIC_WEB_URL=https://YOUR_DOMAIN"
set "EMAIL_HOST=YOUR_SMTP_HOST"
set "EMAIL_PORT=587"
set "EMAIL_HOST_USER=YOUR_SMTP_LOGIN"
set "EMAIL_HOST_PASSWORD=YOUR_SMTP_PASSWORD"
set "EMAIL_USE_TLS=1"
set "DEFAULT_FROM_EMAIL=YOUR_VERIFIED_SENDER"
set "ENFORCE_SUBSCRIPTION=1"
```
Public signup is disabled by default in production until provisioning is configured. Email validation is mandatory in production and requires real SMTP. In DEBUG development signup is enabled and manual local operations remain possible without a subscription; optional SIGNUP_REQUIRE_EMAIL=1 tests SMTP. /subscribe/ and the API root serve the membership website. Reverse proxy must apply additional production registration/login rate limits; the app also throttles signup.

## Validation

- 73 Django tests pass, including 7 new onboarding and membership tests (new tenant ownership and isolation, duplicate/weak-password rollback, disabled provisioning, email verification, email failure rollback, configured yearly checkout and canonical status, staff restrictions).
- 6 mobile tests pass. TypeScript and Android JS bundle checked.
- Website JS syntax checked. Provider plan/status/checkout tests use mocks and do not charge money. Email tests use in-memory mail. Actual SMTP, live/test Razorpay checkout and mobile device visual/touch testing require the operator's own credentials/device.
- No new runtime dependency or paid AI service. Payment processor transaction costs and SMTP/hosting costs depend on your provider. Before distribution validate mobile app store payment rules, merchant onboarding, terms/refunds, privacy notices, recurring payment and account recovery policy. This is not a production certification. Provider outages or lost provider responses can require manual reconciliation; never automatically create another subscription without checking the provider dashboard.

## Private Razorpay configuration file (Windows / local development)

The backend now reads `backend/razorpay-keys.env` on startup. Copy your original
Razorpay keys file there; do not copy it into the mobile application or commit it.
The distributed ZIP includes only `razorpay-keys.env.example`, not your credentials.
Explicit environment variables still override the local file. The file is parsed
as data, never executed as a batch script.

After extracting the package, open PowerShell in the folder containing start.bat:

```powershell
Copy-Item "$HOME\Downloads\razorpay-keys.env" ".\WastageTracker\backend\razorpay-keys.env"
.\start.bat
```

Use your actual download location if different. Preserve existing local databases
and private configuration when upgrading an existing installation. To configure
both membership options, add your own matching-mode monthly and yearly plan IDs
and webhook secret to the private file, using the names in the example file.
The supplied API key ID and secret alone cannot define membership prices.
Restart the backend after any changes.

To check which settings are present (without contacting Razorpay or displaying
secrets), use the backend's existing local environment:

```powershell
cd WastageTracker\backend
cmd /c 'call .local_env.bat && .venv\Scripts\python.exe manage.py check_razorpay_config'
```

This checks presence, not whether the provider accepts the credentials or plans.
Do not enable live checkout until test-mode checkout and signed webhook handling
have been verified end to end. Keep live deployment secrets in your server's
secret manager or protected environment, rather than in a distributed file.

## Automatic test-mode plan provisioning

From the ZIP root, after copying your valid test credentials to
`WastageTracker/backend/razorpay-keys.env`, run:

```powershell
.\setup-test-payments.bat
.\start.bat
```

The setup script requests INR 99/month and INR 999/year sample plans in Razorpay
test mode. Override those sample prices before creating plans, e.g.
`setup-test-payments.bat --monthly 199 --yearly 1999`. It refuses live keys,
looks for existing matching plans, validates provider responses, and writes only
confirmed plan IDs and a local webhook secret to the private file. Run one
setup process at a time. A previously configured plan with a different price
is not automatically replaced. It does not create subscriptions or charges.
Register the webhook using the local secret in the test dashboard separately.

The supplied credentials received HTTP 401 on an authenticated read request
from the workspace; real plans have not been created. If the same error occurs
locally, generate a fresh test key pair. All 88 Django tests passed, including
three new mocked setup tests. No paid dependencies added.

## Payment flow re-audit

Run `setup-test-payments.bat --check-only` for a read-only check of test API
access and configured plan IDs. No local file or remote plan is modified.
The exact command returned HTTP 401 in the workspace; the response did not
contain the usual structured provider error object, so the source of the
authentication failure is unconfirmed. No actual plans or test payments were
created. Try the command on your own network with your valid test keys.

Checkout now validates the selected plan even when an older client omits the
plan field, permits immediate replacement of a provider-confirmed terminal
subscription, and only returns approved HTTPS checkout links. The app and the
website label test-mode plans. Development accepts test payment keys only;
non-debug deployment accepts live keys only. Keep test and production databases
and secrets separate. For testing enforced access locally, set
`ENFORCE_SUBSCRIPTION=1` in the existing backend `.local_env.bat` and restart.
No migrations required. Do not switch test credentials to live in an existing
test database.

Re-audit results: 94 Django tests passed (mocked provider), six mobile unit
tests passed, TypeScript clean, checkout JavaScript syntax clean, no migration
changes. Actual provider checkout, webhook delivery and mobile device testing
remain outstanding. A dropped subscription-create response still requires
provider reconciliation before retry; PostgreSQL is recommended for production
concurrency, not local SQLite.
