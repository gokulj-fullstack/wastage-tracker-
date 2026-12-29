# Scale OCR field-validation gate

The Android local Expo module calls the bundled ML Kit Latin text recognizer. The full quality photo is kept as proof; the user taps the scale display in the captured photo to select its OCR region, so different shop layouts do not need a fixed guide position. The selected box maps through the photo's contained preview to original image coordinates. Kotlin applies EXIF rotation, grayscale and contrast enhancement. TypeScript accepts one unambiguous value with an explicit `kg` unit and a maximum of 50 kg. A bare number is accepted only after the user explicitly confirms that the scale displays kilograms. `g` and other units require manual entry. The user must confirm or correct every accepted reading.

**Do not release OCR as validated until it passes the field test.** Expo Go has no local native module, so Photo mode still captures a photo and requires manual weight confirmation. EAS development build is required for actual OCR.

## Collect at least 30 real scale samples

Use actual shop scales, with produce visible in the same full photo. Include LCD and LED displays, different scale models and ambient lighting; bright glare, angled display, different decimals, and low contrast. Record the true displayed weight without inferring it from produce.

Use OCR_VALIDATION.csv. For each test record:
- physical scale type/brand and conditions;
- true displayed kg;
- raw accepted OCR kg or blank (fallback);
- exact match (yes/no), manual correction, and observed failure.

Accuracy = exact matches divided by all captured samples × 100. Missing and ambiguous readings are failures for accuracy measurement. Target >=80%. Below 80%, tune guide crop mapping and preprocessing using the collected examples and repeat. Do not add cloud or trained model alternatives without owner approval; the project currently requires on-device OCR only.

Validate native preview-to-photo alignment on the actual phone (portrait camera ratio, device-specific cropping and EXIF rotation), including the digits and the produce. The current implementation assumes a centered cover crop; this must be checked on each target Android camera device. The camera capture and Kotlin bridge have not been built or tested on hardware here. Confirm raw reading and corrected value persist separately, and manual fallback never blocks staff. Expo Camera exposes torch on Android but does not expose Android focus or exposure controls through this project's CameraView API; test autofocus behavior on device.

## Current validation status (2026-12-20)

No set of 30 physical scale photos, Android test device or EAS credentials was supplied. Exact-reading accuracy, offline native OCR, camera speed on budget phones, and post-compression digit legibility remain unmeasured. The app rechecks accepted OCR readings on the optimized proof and asks for a retake if they differ, but that is not a substitute for visual validation with real photos. The 80% target is a release gate, not a measured result. Do not treat TypeScript parser tests as evidence of native OCR accuracy.

For piece items, staff confirm the piece count manually, even in proof-photo mode. The app does not infer pieces from a kilogram display.
