# Privacy policy — draft for the operator to customize before launch

Effective date: [INSERT DATE]
Operator/legal entity: [INSERT LEGAL NAME]
Contact and privacy requests: [INSERT CONTACT EMAIL AND ADDRESS]

This draft is an implementation-oriented starting point, not a completed legal policy or a compliance opinion. Verify all actual processing, retention and legal obligations before publishing.

## Data used by Wastage Tracker

Shop account names, email addresses, roles, shop catalogue, wastage quantities, types, estimated costs, live camera photos and entry timestamps are processed to provide the wastage tracking service. Staff and owners sign in with credentials. Passwords are hashed by the server; refresh tokens are stored in the device's secure storage.

Live images are used to document waste and, when requested, OCR reads only the scale-display region on-device. No product recognition or generative AI is used. The server removes image EXIF metadata when it sanitizes uploaded images. Offline entries and catalogue data can be stored in the app's private local storage until synchronized.

Shop data is scoped by the authenticated shop and role. Photos are stored in a private cloud bucket and access URLs expire. Payment is handled by Razorpay; card data is not processed by Wastage Tracker. Our server retains subscription identifiers and statuses. Monitoring may process technical error information when enabled; avoid sending personal information in diagnostic events.

## Providers and purposes

List actual hosting region/operator, managed PostgreSQL provider, AWS S3 region, Razorpay, and Sentry details used in the deployed service. [INSERT PROVIDERS, LOCATIONS AND LINKS]

## Retention and deletion

Specify actual retention periods for wastage records, photos, audit logs, offline device data, backups and subscription data. [INSERT RETENTION AND DELETION PROCESS]

## User rights, security and changes

Describe applicable access, correction, deletion, withdrawal and complaint mechanisms, security safeguards, incident response, children's data handling if relevant, and notification of policy changes. [INSERT APPLICABLE PROCEDURES]

The operator must review and publish an accurate privacy policy at a public URL and complete the Play Console data-safety declaration before release.
