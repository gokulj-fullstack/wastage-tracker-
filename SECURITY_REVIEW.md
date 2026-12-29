# Security Review

## Controls Verified
1. **Authentication & JWT Lifecycle (`accounts/views.py`, `config/settings.py`)**
   - Stateless JWT authentication with `ACCESS_TOKEN_LIFETIME = 10 min`, `REFRESH_TOKEN_LIFETIME = 7 days`, `ROTATE_REFRESH_TOKENS = True`, `BLACKLIST_AFTER_ROTATION = True`, `CHECK_REVOKE_TOKEN = True`.
   - Brute-force lockout (`MAX_FAILURES = 5`, `LOCKOUT_SECONDS = 300`) keyed by SHA-256 of email.
   - Logout explicitly verifies `refresh["user_id"] == request.user.pk` before blacklisting (Shop A cannot revoke Shop B's token) and clears client secure token store + React Query cache.
2. **Multi-Tenant Data Isolation & RBAC (`common/tenancy.py`, `retail/views.py`, `suite_views.py`)**
   - All tenant models use `ShopScopedQuerysetMixin` / explicit `shop_id=request.user.shop_id`.
   - Foreign resource access returns `404 Not Found` (`DocumentVoidView`, `ShopTasksViewSet`, `Customers`, `Suppliers`, `Items`, `Wastage`, `ExpiryAlerts`, `Quotations`).
   - Owner-only endpoints use `OwnerOnly`; staff permissions enforced strictly on wastage entry, item lookup/list, and `ShopTasksViewSet.toggle`.
3. **Production Settings & Hardening (`config/settings.py`)**
   - Secrets (`DJANGO_SECRET_KEY`, DB credentials, Razorpay keys) read strictly from environment / untracked local files — zero hardcoded credentials in source.
   - `XFrameOptionsMiddleware` added alongside `SecurityMiddleware`, `SECURE_SSL_REDIRECT = not DEBUG`, `SECURE_HSTS_SECONDS = 31536000` (non-debug), `SECURE_CONTENT_TYPE_NOSNIFF = True`, `SECURE_REFERRER_POLICY = "same-origin"`, `SESSION_COOKIE_SECURE = not DEBUG`, `CSRF_COOKIE_SECURE = not DEBUG`, `X_FRAME_OPTIONS = "DENY"`.
   - Cleaned duplicate `EMAIL_HOST` / `DEFAULT_FROM_EMAIL` declarations.
4. **Input Validation, Uploads & CSV Injection**
   - All monetary calculations use `Decimal` inside `transaction.atomic()` + `lock_shop()`.
   - Formula injection prevented on all CSV exports via `_safe_csv_cell` (`=`, `+`, `-`, `@`, `\t`, `\r` prefix escaping).
   - `manage.py check --deploy` executed cleanly (`RC=0`); two expected warnings remain: `security.W003` (`CsrfViewMiddleware` intentionally omitted for stateless JWT Bearer mobile APIs) and `security.W021` (`SECURE_HSTS_PRELOAD` optional before domain preload enrollment).

## Production Blockers / Pre-Launch Checklist
- Set `DJANGO_DEBUG=0`, `REDIS_URL`, `ENFORCE_SUBSCRIPTION=1`, `SIGNUP_REQUIRE_EMAIL=1`, SMTP credentials, and HTTPS reverse proxy before exposing publicly.
- Replace MySQL `root` user with a least-privilege application DB user for production.
