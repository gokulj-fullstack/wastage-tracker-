export type Rect = { left: number; top: number; width: number; height: number };
export type Size = { width: number; height: number };

export function displayRegionAt(x: number, y: number, width = 0.62, height = 0.17): Rect {
  const w = Math.min(1, Math.max(0.1, width));
  const h = Math.min(1, Math.max(0.08, height));
  return {
    left: Math.max(0, Math.min(1 - w, x - w / 2)),
    top: Math.max(0, Math.min(1 - h, y - h / 2)),
    width: w,
    height: h,
  };
}

// Image.resizeMode="contain": map a tap on the preview to original image space.
export function photoPointAt(tap: { x: number; y: number }, preview: Size, photo: Size): { x: number; y: number } | null {
  if (preview.width <= 0 || preview.height <= 0 || photo.width <= 0 || photo.height <= 0) return null;
  const scale = Math.min(preview.width / photo.width, preview.height / photo.height);
  const shownWidth = photo.width * scale;
  const shownHeight = photo.height * scale;
  const left = (preview.width - shownWidth) / 2;
  const top = (preview.height - shownHeight) / 2;
  if (tap.x < left || tap.x > left + shownWidth || tap.y < top || tap.y > top + shownHeight) return null;
  return { x: (tap.x - left) / shownWidth, y: (tap.y - top) / shownHeight };
}

// Coordinates of the alignment box in the visible camera preview.
export const SCALE_GUIDE: Rect = { left: 0.12, top: 0.65, width: 0.76, height: 0.16 };

// CameraView fills its view using a cover crop. Convert the visible guide to
// coordinates in the full, orientation-corrected capture before native OCR.
export function guideInPhoto(guide: Rect, preview: Size, photo: Size): Rect {
  if (preview.width <= 0 || preview.height <= 0 || photo.width <= 0 || photo.height <= 0)
    throw new Error("Missing camera dimensions");
  const scale = Math.max(preview.width / photo.width, preview.height / photo.height);
  const shownWidth = photo.width * scale;
  const shownHeight = photo.height * scale;
  const croppedX = (shownWidth - preview.width) / 2;
  const croppedY = (shownHeight - preview.height) / 2;
  const left = (guide.left * preview.width + croppedX) / shownWidth;
  const top = (guide.top * preview.height + croppedY) / shownHeight;
  const right = ((guide.left + guide.width) * preview.width + croppedX) / shownWidth;
  const bottom = ((guide.top + guide.height) * preview.height + croppedY) / shownHeight;
  return { left, top, width: right - left, height: bottom - top };
}
