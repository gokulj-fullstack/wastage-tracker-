# Wastage Tracker: PROJECT.md

Paste this at the start of every AI coding session. Do not change decisions here without asking me.

## 1. What this is

A mobile app (Android first) for fruit and vegetable shops to record **wastage** and see its **cost in rupees**.
It is sold to many shops as a subscription product (multi-tenant SaaS).
It is NOT a billing app. It does not replace the shop's billing software.

Core flow for staff (target: under 15 seconds per entry):
1. Tap the item from a grid.
2. Tap one wastage type.
3. Choose how to enter the weight (two modes, both always available):
   - **Photo mode (default):** put the wasted produce on the weighing scale and take ONE photo showing both the produce and the scale display. The weight is read from the scale display. Staff confirm or correct the number.
   - **Manual mode:** type the weight directly. A photo can optionally be attached.
4. Cost = weight x the item's cost price. Save.

Owner sees: wastage cost by day, week, month; by item; by wastage type; and a photo gallery of entries.

## 2. Hard rules

- **No AI features.** Item and wastage type are always chosen manually. No product recognition from photos, no weight guessing from the produce, no generative AI.
- The ONLY recognition feature allowed: on-device text recognition (OCR) that reads the digits on the weighing-scale display in the photo. It must always be confirmed or corrected by the user, and manual weight entry must always work.
- Wastage types are **predefined and select-only**. Users never type a type. Names only, no icons.
- The photo is both the weight source and the proof. It must show the produce and the scale display clearly.
- Every record belongs to exactly one shop. A shop must never see another shop's data.
- No card data ever touches our server.

## 3. Predefined wastage types (seed data, shown as text buttons, 2-column grid)

1. Customer pressing
2. Rat bite
3. Pest / insect damage
4. Lifespan completed (rotten)
5. Transport damage
6. Supplier quality issue
7. Dropped / accidental
8. Others

## 4. Tech stack

| Part | Choice |
|---|---|
| Mobile app | React Native + Expo (TypeScript), Expo Router |
| Data fetching | TanStack Query |
| Backend | Django + Django REST Framework |
| Database | PostgreSQL (managed) |
| Photos | AWS S3, private bucket, short-lived signed URLs |
| Auth | JWT (short-lived access token, rotating refresh token), stored with expo-secure-store |
| Weight reading | On-device text recognition for the scale display (for example ML Kit via a React Native/Expo module), with a manual fallback |
| Offline | expo-sqlite pending-upload queue (entries are add-only, so no conflict logic) |
| Payments | Razorpay Subscriptions (hosted checkout, server-side verification, webhook signature check) |
| Build and release | EAS Build (.aab) to Google Play |
| Monitoring | Sentry |

## 5. Multi-tenant rules (most important)

- Tables: Shop, User (role: owner or staff), Item, WastageType, Wastage, Subscription.
- Every tenant table has `shop_id`.
- All queries go through ONE shared base queryset or mixin that filters by the logged-in user's shop. No endpoint may query without it.
- Roles:
  - **owner**: everything, reports, billing, manage items and staff.
  - **staff**: add wastage, view own recent entries only.
- Required automated tests: Shop A user cannot read, edit, or delete Shop B's items, wastage, photos, or reports (expect 403 or 404).

## 6. Data model (draft)

- `Shop`: id, name, created_at, plan_status, require_photo (bool, owner setting; if true, manual entries must also include a photo)
- `User`: id, shop_id, name, phone or email, password (Django hashing), role, is_active
- `Item`: id, shop_id, name_en, name_ta, category (vegetable, fruit, leafy), unit (kg or piece), cost_price, photo, is_active
- `WastageType`: id, name, is_active (global seed, 8 rows)
- `Wastage`: id, shop_id, item_id, wastage_type_id, weight_kg (confirmed), weight_ocr_kg (raw reading, nullable), weight_source (ocr_confirmed, ocr_corrected, manual), cost_per_unit, total_cost, photo_key (nullable, required only in photo mode or when the shop setting requires it), entered_by, created_at
  - `total_cost = weight_kg * cost_per_unit`, calculated and stored on the server, not trusted from the app
  - Flag entries where `weight_ocr_kg` differs from `weight_kg` so the owner can review them
- `Subscription`: id, shop_id, razorpay_subscription_id, status, current_period_end

## 7. Screens (build in this order)

1. Login
2. Items list (preloaded master list of 100 to 150 common items, English and Tamil names, owner edits the cost price)
3. Add Wastage
4. Wastage list and photo gallery (filter by date, item, type)
5. Dashboard (today, week, month wastage cost)
6. Reports (by day, item, type)
7. Billing (subscription status)

Item picker UX: photo grid, tabs (Vegetables, Fruits, Leafy), a "frequently used" row (counted from the last 7 days), recent chips, pinned favourites, and search in English and Tamil.
Add Wastage UX: pick item, pick type, then two big buttons: "Take photo of scale" and "Enter weight manually".
- Photo mode: camera screen with a framing guide (produce + scale display in view), then a confirm screen showing the photo and the detected weight in a large editable field.
- Manual mode: number pad for the weight, with an optional "Add photo" button (compulsory if `require_photo` is on).
- Reports: show a filter and a share figure for manual entries, so the owner can see how many entries were not photo-verified.

## 8. Calculations

- Wastage cost = weight (kg) x cost per kg
- Totals by day, week, month
- Totals and percentage share by item and by wastage type

## 9. Security checklist

- HTTPS only
- Login rate limiting and lockout
- Validate all input on the server
- Check upload type and size; strip EXIF location data from photos
- Photo must be taken live in the app (no gallery upload), to make reusing old photos harder
- Secrets only in environment variables, never in the app or Git
- Daily database backups, restore tested
- Audit log of create and delete actions
- Keep dependencies updated; OWASP Top 10 review before launch
- Privacy policy and terms of service before Play Store release

## 10. Payments rules

- Never store card numbers. Only Razorpay IDs and plan status.
- Create subscriptions and confirm payment on the server.
- Verify the Razorpay webhook signature before changing a shop's plan.
- Google Play policy: before adding any in-app purchase UI, check the current Play Payments policy. Default plan: sell on the website, keep the app login-only with no prices or buy buttons.

## 11. Working rules for the AI

- Build one screen at a time, in the order in section 7.
- Do not change the data model or wastage types without asking.
- Never add an endpoint without the tenant filter and a cross-shop test.
- Never put keys in code.
- Keep the code simple and readable. Explain any new library before adding it.
- After each step, tell me how to test it on a real phone with Expo Go, and I commit to Git.

## 12. Out of scope for the first version

Billing and GST invoices, any AI feature other than scale-display OCR, Bluetooth scale integration (consider later as the most accurate option), purchase entry, closing stock count, WhatsApp summary, multiple shops per owner, iOS release.

## 13. OCR implementation notes (scale display)

Decision: OCR reads the weight from the scale display in the photo. The user always confirms or corrects it.

- Use **on-device** text recognition first (works offline, free). Example: Google ML Kit text recognition through a React Native module. Check the module is currently maintained before choosing it.
- This needs native code, so it will NOT run in Expo Go. Use an **EAS development build** for testing.
- Camera screen shows a **guide box**. The user aligns the scale display inside it. Run OCR only on that cropped area, not the whole photo. This greatly improves accuracy.
- Pre-process the crop before OCR: grayscale and contrast boost.
- Parse the result with strict rules: keep digits and one decimal point, accept formats like 1.250 or 0.85, reject anything else.
- Sanity checks: weight must be above 0 and below a sensible maximum for the item (for example 50 kg). If it fails, show an empty field for manual entry.
- Confirm screen: show the photo, the detected value in a large editable field, and the confirm button. Store both `weight_ocr_kg` and `weight_kg`.
- Show a short tip on the camera screen: zero the scale with the tray or bag on it (tare), avoid glare, hold the phone straight.
- If the user taps "Enter manually", or OCR fails and they type the weight, set `weight_source = manual`.
- Fallback plan if on-device accuracy is poor: (1) a cloud OCR API (needs network and has a cost), or (2) train a small digit model on photos from real shop scales. Decide only after testing.

### OCR test plan (do this before building other features)

1. Collect 30 or more photos of real shop scales (LCD, LED, different brands, different lighting, with produce in the tray).
2. Run OCR on the guide-box crop and compare with the true weight.
3. Target: at least 80% exactly right. Below that, improve cropping and pre-processing, or switch to the fallback plan.
4. Record failure patterns (glare, decimal point missed, digit 1 vs 7) and fix them one by one.
