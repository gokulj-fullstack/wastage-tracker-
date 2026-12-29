# Verification results

## Scale workflow update, 2026-12-20

- Backend isolated test suite: 37 tests passed, including authoritative shop purchase price, owner-only shop-scoped photo counts, CSV and Excel exports, and staff denial.
- Mobile TypeScript check passed. Four parser/guide tests passed. The OCR parser now requires an explicit `kg` unit; an ambiguous or unitless reading falls back to manual entry.
- Camera capture now provides produce and scale guides, torch, full-photo review and retake. The scale guide is mapped from a measured preview to the capture before OCR. Proof optimization runs after OCR, removes copied metadata, limits dimensions and verifies that an accepted OCR reading remains readable after optimization.
- No real Android device, EAS build credentials or 30-photo scale test set was available. Native OCR accuracy, camera crop alignment, budget-device speed, offline SQLite and photo synchronization, Cloudinary/S3 integration, and post-compression legibility have not been validated on hardware. The 80% exact-read goal and 15-second flow target remain unmeasured.
- Photo retention is not automated; existing proof photos remain. There is no owner retention setting yet. Storage account quota information is not returned because provider-specific quota access is not configured.
- Excel export requires `openpyxl` from the updated backend requirements. Mobile export sharing requires `expo-sharing`. Rebuild the Android development client after dependency or native module changes.

## Passed in the development workspace

- Django test suite: 28/28 tests passed. Independent, isolated SQLite test database. Tenant isolation for items, direct wastage read/edit/delete, proof-photo endpoints, cross-shop report/dashboard requests and billing. Staff role and own-recent restrictions. Owner/staff account security, server-side decimal costs, required proof, EXIF stripping, gallery filtering, idempotency, piece quantity, subscription gating, verified Razorpay signature/webhook logic, and private S3 URL issuance (provider mocked).
- Migration drift check: no changes detected.
- TypeScript app check: passed.
- Expo SDK dependency compatibility check: passed.
- OCR numeric parser: 2 test groups passed (exact numeric input, rejection of ambiguous/invalid/out-of-range readings).
- Expo Android JS/Hermes export: succeeded. Expo prebuild configuration check and Android module autolink discovery: confirmed.
- Mobile browser smoke test at 390px with actual Django API running on a disposable SQLite test database: owner login, real catalogue, manual wastage entry at 1.25 kg × ₹40/kg = ₹50.00, dashboard, report manual share and history synchronized. Simulated failed upload held in the web preview queue, retry synchronized once, new total ₹110.00. Staff login hid owner tabs. No browser page errors. Visually reviewed dashboard, confirm entry and report screens.

## Still required before production

- Live PostgreSQL and shared Redis integration, concurrent abuse/load and actual managed backup/restore.
- Native Android Gradle/EAS development build and physical device testing: camera permission, full-photo/crop alignment, native ML Kit code, 30+ real scale photos, 80% exact reading threshold, offline SQLite and persistent local proof files across app restarts. Browser queue smoke test uses transient web memory and does not prove native SQLite/file behavior.
- Actual AWS private bucket integration, signed URL expiry and deletion/orphan cleanup; actual Razorpay test-mode hosted payment and verified webhook delivery; Sentry configuration and redaction review.
- Production HTTPS, final credentials, billing/pricing decisions, operator legal/privacy policy review, Android signing/Play release. No APK/AAB was built in the workspace and nothing was deployed or published.

The deliberate defaults (email login, green brand, India time zone, price unset, piece quantities manually entered, production active-plan gate, price snapshot at synchronization) are described in README. The initial catalogue has no fabricated photos: owners can capture actual item photos.
