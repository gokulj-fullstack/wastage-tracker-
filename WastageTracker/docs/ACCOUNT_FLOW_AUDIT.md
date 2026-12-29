# Account, onboarding and subscription flow audit upgrade

## Implemented
- Normalized render conditions that could yield an empty string/number as a native View child, including login, signup, membership, item/staff edit and invoice/scale proof paths. Login and restored sessions share the same owner membership-state routing. A non-active owner may still choose to view/setup the workspace; existing server rules gate production transactions.
- Password recovery with email-only, rate-limited generic responses, one-hour Django reset tokens, password validation, single-use reset and session revocation. The reset form is on the HTTPS subscription website; it returns to the app through a user-clicked link. Logged-in users can change passwords with current-password confirmation. Resend verification needs email only.
- Signup records the accepted policy version and timestamp in the database. Terms/privacy links point to operator-configured HTTPS pages in production. Development uses clearly marked drafts, not a final legal policy. Existing accounts are not retroactively marked as consenting.
- Shop profile edits are scoped to the authenticated owner. Owner-only Daily and Retail shortcuts are now persistent tabs with Home, Record and More. Products, history and reports remain available in the More menu; staff keep Record, History and More, without access to owner screens.
- Account closure requires current password and exact confirmation; staff can close only themselves. Owner closure closes the entire shop, deactivates all member accounts, makes passwords unusable, revokes refresh sessions and disables device tokens. Recurring subscriptions must be terminal before closure. The request is stored for operator review. Existing retail records remain intact. List requests with `python manage.py list_account_closures`. This is **not permanent deletion or app-store compliance certification**: operator must review data retention, requests, lawful retention, backups, cloud photos and linked services and complete actual deletion where appropriate. Other disconnected phones may retain previously cached local data; reconcile/sync before closure.
- Membership management supports immediate cancel, pause and resume by explicit owner confirmation with password. Provider status is fetched before and after modification. No provider confirmation is fabricated. No automatic refunds.
- Member invoice history is scoped to the shop's mapped subscriptions, paginated 20 at a time; verified provider invoice URLs only. The payment method is not editable locally; owner must use the supported provider/support procedure.
- Mobile refreshes after returning from an opened checkout; website has explicit `wastagetracker://membership` and `wastagetracker://auth-return` links. No secret is passed through app return links, which are navigation only. Hosted checkout itself may not automatically redirect; the customer can return to the app or original website and refresh. Test registered app scheme in an installed native build. Expo Go and web deep-link behavior can differ.

## Setup and validation
Stop servers, back up database and config, extract separately, transfer your existing private environment and apply additive migrations with start.bat or manage.py migrate. No new runtime packages.

Production signup requires the existing email and payment configuration plus reviewed policy pages:
```bat
set "LEGAL_VERSION=2026-12-21-v1"
set "LEGAL_TERMS_URL=https://YOUR_DOMAIN/terms"
set "LEGAL_PRIVACY_URL=https://YOUR_DOMAIN/privacy"
```
Set your actual published document version. Do not publish provided drafts without operator review. Refer to MEMBERSHIP_ONBOARDING.md for SMTP, PUBLIC_WEB_URL and Razorpay configuration. SMTP must be configured for recovery emails; the generic acknowledgement deliberately does not guarantee email delivery. A production operator should monitor mail delivery, rate limits, and recovery support. Password reset tokens expire after one hour.

- Django 80 tests (including seven additional lifecycle and tenant isolation tests), successful.
- Mobile unit 6 tests, TypeScript, Android and web JS exports, website JS syntax, migration consistency checks.
- Mock provider/locmem email tests only. Actual SMTP, payment lifecycle, invoice rendering/links, hardware operations, physical native UI and deep-link behavior require real deployment staging. No payment was made. Browser executable was unavailable for rendered end-to-end mobile web testing.

## Razorpay private configuration update

- Local server reads the optional, git-ignored `backend/razorpay-keys.env`.
- Operator-provided file contains test-mode API credentials; monthly/yearly plan
  IDs and webhook secret are still missing. No provider request or payment made.
- Added five automated tests covering file absence, uploaded format, environment
  override, literal parsing, and malformed/duplicate settings.
- Full Django suite: 85 passed; system check clean; no model migration changes.
- Mobile source unchanged in this update. Live/test checkout and webhook delivery
  require external configuration and were not tested against Razorpay.
