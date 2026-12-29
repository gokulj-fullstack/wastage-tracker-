# Retail upgrade test results — 2026-12-21

Tests run against the supplied latest project and upgraded copy in an isolated Linux development environment. Django test settings use an in-memory SQLite DB; no production credentials or hardware were accessed.

| Check | Result |
| --- | --- |
| Original Django baseline | PASS — 39/39 |
| Original mobile OCR/parser and guide tests | PASS — 6/6 |
| Original TypeScript check | PASS after installing archive's lockfile dependencies |
| Final Django test suite | PASS — 51/51 (39 original + 12 retail tests) |
| Final mobile unit suite | PASS — 6/6 |
| Final TypeScript check | PASS — no errors |
| Django system check | PASS — no issues |
| Migration drift | PASS — no changes detected |
| SQLite migration rehearsal from tracking 0004 | PASS — existing item name, cost and local icon retained; stock remains uninitialized |
| Android JS/Hermes export | PASS — 6.3 MB bundle; SDK expo-router export-map fallback and optional Sentry configuration warnings, no export failure |
| Physical Android APK / device behavior | NOT RUN — no native test device/build credentials |
| Physical POS/scale/printer | NOT RUN — no models, protocol docs or hardware supplied |
| PostgreSQL concurrent transactions / load | NOT RUN |
| Live Cloudinary and invoice photo OCR accuracy | NOT RUN (private local photo integration tested, existing Cloudinary tests retained) |
| Windows batch startup | NOT RUN (Linux workspace) |

## New Django integration tests

1. Item metadata update and price-history snapshot preserving icon field.
2. Multi-purchase weighted average valuation, sale, capped sale return, staff wastage replay/deletion stock reversal and product profit.
3. Cross-shop product/supplier rejection, atomic multi-line rollback, access isolation, staff owner-only restriction.
4. Payment recording, overpayment rejection, invoice/payment UUID retry and changed invoice conflict.
5. Opening stock and adjustment replay, insufficient quantity denial.
6. Category ownership and foreign category rejection.
7. Authenticated device relay, exported status, unverified confirmation rejection, changed catalogue conflict.
8. CSV preview/apply digest guard, printable invoice and Code 39 SVG label.
9. Invoice photo roundtrip and other-shop denial (local storage).
10. Unsupported direct USB sync rejection, auto queue, digest conflict and credential isolation.
11. Purchase return quantity bounds, piece quantity validation.
12. Subscription policy for new write endpoints.

Final test count includes the original 39 regression tests; application UI manual acceptance and native capture/printing still require real devices. Test success is not a claim of security certification or production readiness.

The original source needed its exact locked dependencies installed (the previously existing shared older dependency directory lacked cryptography, openpyxl, react-native-svg and expo-sharing). After installing the uploaded requirements and npm lock, the baseline and final checks passed. New dependency expo-print was installed through Expo SDK 58-compatible tooling; no paid service was added.
