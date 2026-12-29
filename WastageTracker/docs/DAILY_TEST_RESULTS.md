# Daily operations — validation results

Baseline: previous Retail Upgrade suite 51 backend tests, six mobile scale/guide tests. Accounting tests were updated intentionally from weighted-average outgoing costs to FIFO/FEFO: the original sale/return regression now expects ₹60 gross profit instead of ₹45 under weighted averaging. No original functionality tests were dropped.

Final backend tests: 65 passing (51 previous + 14 new daily operations cases). New test coverage:
- FIFO batch costs, exact machine revenue, stock deduction, normalized idempotent report retries and conflicting report rejection.
- Unknown PLU mapping, stale previews and two independent counters.
- All-product physical counting, variance reason checks, stock carry-forward, close lock and historical reopen denial.
- Reopen audit snapshots and stale close preview rejection.
- Same-day returns including restocked vs damaged quantities.
- Bulk price expected-value guard, snapshot queuing, unchanged historical batch cost and tenant scope.
- Agent token scopes, inbound staging, no auto-post, staged closing gate.
- XLSX import and manual sales overlap protection.
- Other-shop and staff isolation.
- FEFO when estimated expiry is available.
- Reject/replace staged report, missing counter report gate and zero-sales header.
- Safe applied-report void, exact reversal, corrected report and dependent-movement denial.
- Closed-day wastage deletion denied; authorized reopening restores original allocation.

Other checks:
- Mobile unit tests: 6/6 passed.
- TypeScript check: passed.
- Migration drift / Django check: passed.
- Previous release SQLite migration rehearsal: quantity 14.500, historical recorded average ₹21.2500 and local icon preserved in opening batch. No artificial business day created.
- Android JS/Hermes export: passed for daily screen; native APK/phone runtime not tested.
- Actual vendor/scale/printer protocol, production PostgreSQL concurrency/load, live Cloudinary, physical OCR accuracy and Windows startup: not verified. Generic file relay and owner review are tested via Django API; no physical device compatibility claim.
