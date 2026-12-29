# Production deployment and security checklist

## Configuration and service boundaries

Use an environment/secret manager, never commit real values. Production must have:
- `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` (your API hostname), `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_SSLMODE=verify-full` with trusted PostgreSQL CA configuration. Run migrations against staging first.
- `REDIS_URL` to your protected shared Redis instance, used for authentication lockout/cache. Also configure ingress/IP and account rate limits; DRF throttling is best-effort.
- HTTPS reverse proxy, valid certificates, a 9 MB request-body limit, trusted forwarded headers. Set `TRUST_HTTPS_PROXY=1` and `DRF_NUM_PROXIES` only after the proxy sanitizes headers. Defaults avoid trusting forwarded headers. Never use Django's development server in production.
- `AWS_PHOTO_BUCKET`, `AWS_REGION` and least-privilege AWS IAM role/environment credentials for only the private bucket and required object operations. Enable S3 Block Public Access, default encryption and restricted IAM/bucket policies. The API signs object URLs for five minutes only after a tenant-scoped lookup. Do not expose private photo keys in client data. A presigned URL is a short-lived bearer capability, so do not share it.
- `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_PLAN_ID`, `RAZORPAY_TOTAL_COUNT` and separate `RAZORPAY_WEBHOOK_SECRET`. Create the desired subscription plan/pricing in Razorpay. Configure subscription webhooks at `https://YOUR_API/api/billing/webhook/`, verify in Razorpay test mode before enabling live payments. Webhook raw-body HMAC is checked first and status is re-fetched from Razorpay to handle duplicates/out-of-order events. The external website is `https://YOUR_API/subscribe/`; the Android app displays subscription status only, with no purchase button, prices or external checkout link. Verify current Google Play policy at release.
- `ENFORCE_SUBSCRIPTION=1` in production (default outside DEBUG); new wastage creation requires active subscription. Development defaults to off so shops can test. This is the chosen plan gating default; adapt after operator approval if trials/grace periods are needed.
- `SENTRY_DSN` (backend) and `EXPO_PUBLIC_SENTRY_DSN` (mobile public DSN). Disable PII capture, review event scrubbing and retention. Build service credentials such as SENTRY_AUTH_TOKEN belong to CI/EAS secrets, not the app.
- Optional `AUDIT_LOG_FILE` with restricted write permissions; structured audit records are also sent to stdout. Forward to durable, access-controlled log storage and alert on photo cleanup failures. Do not store secrets or card data in logs.

The mobile app embeds only a public HTTPS API URL and optional DSN. No server secret is added to the app.

## Backups

Enable managed PostgreSQL daily automated backups and point-in-time recovery, plus a protected backup/export policy for private S3 photos. Verify both database and images during restoration. The provided local helper commands demonstrate creating a compressed DB backup and restoring to a separate test DB.

Example using PostgreSQL CLI with environment-backed authentication (do not type production passwords into shell history):

```bash
pg_dump -Fc --host "$POSTGRES_HOST" --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --file wastage-backup.dump
pg_restore --list wastage-backup.dump
# Create a separate empty restore-test database first; never restore into the live DB.
pg_restore --host "$POSTGRES_HOST" --username "$POSTGRES_USER" --dbname wastage_restore_test --exit-on-error wastage-backup.dump
```

Protect backups with encryption and access limits. Maintain and test the retention/deletion policy; a dump's existence is not proof of recoverability. Schedule `python manage.py flushexpiredtokens` daily.

## Android release

1. Use an EAS development build for ML Kit and real Android tests, see README.
2. Complete the OCR validation gate with at least 30 real scale photos. No release before testing fallback and accuracy.
3. Test with live PostgreSQL, two real shop accounts, S3 private photo access, offline retries, subscription test-mode checkout and webhooks.
4. Perform dependency vulnerability review, OWASP review, concurrent auth abuse tests, security review of shop permissions, storage, webhook replay, photos, backup/restore and errors.
5. Set your final Android package identifier, store name, developer account, reviewed privacy and terms URLs, data-safety disclosure, Android camera permissions and release signing. No card data is handled by the app or server. Obtain legal/operations review of policy drafts.
6. Configure API URL via EAS build environment and run `npx eas-cli@latest build --profile production --platform android` to create an AAB. EAS credentials, Play Console and external service accounts must be supplied by the operator. Do not upload or publish without approval.

References:
- https://developers.google.com/ml-kit/vision/text-recognition/v2/android
- https://docs.expo.dev/modules/get-started/
- https://docs.expo.dev/develop/development-builds/introduction/
- https://razorpay.com/docs/webhooks/
- https://support.google.com/googleplay/android-developer/answer/10281818
