# Production Deployment Guide

1. **Database Preparation (MySQL 8):**
   - Create dedicated least-privilege MySQL user (`CREATE USER 'wt_app'@'...' IDENTIFIED BY '...'; GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX, ALTER ON veg.* TO ...` — avoid `root` in production).
   - Ensure `utf8mb4` character set and `InnoDB` engine (`veg` database).
2. **Required Environment Variables (`DJANGO_DEBUG=0`):**
   - `DJANGO_SECRET_KEY` (50+ random characters)
   - `DJANGO_ALLOWED_HOSTS` (comma-separated domain names)
   - `DB_ENGINE=mysql`, `DB_HOST`, `DB_PORT`, `DB_NAME=veg`, `DB_USER`, `DB_PASSWORD`
   - `REDIS_URL` (required when `DEBUG=0` for atomic lockout counters)
   - `TRUST_HTTPS_PROXY=1`, `PUBLIC_WEB_URL=https://your-domain`
   - `ENFORCE_SUBSCRIPTION=1`, `PUBLIC_SIGNUP_ENABLED=1` (with `SIGNUP_REQUIRE_EMAIL=1` and SMTP env vars `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`)
   - `LEGAL_VERSION`, `LEGAL_TERMS_URL`, `LEGAL_PRIVACY_URL`
   - Razorpay production credentials (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, plan IDs)
   - Mobile build: set `EXPO_PUBLIC_API_URL=https://your-domain/api`
3. **Pre-Flight Commands:**
   - `python manage.py check --deploy`
   - `python manage.py migrate`
   - Run full test suite against an isolated test DB (never live `veg`).
4. **Local Development Startup:**
   - Double-click `start.bat` (auto-loads `.local_env.bat`, verifies MySQL, backs up `veg`, runs `migrate`, starts Django `:8000` and Expo `:8081`).
   - Run `stop.bat` to stop tracked dev servers cleanly.
