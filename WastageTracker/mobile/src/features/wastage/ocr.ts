import ScaleOcr from "../../../modules/scale-ocr";
import { parseScale } from "./parseScale";
import type { Rect } from "./guide";
export const hasScaleOcr = !!ScaleOcr;
export async function readScale(uri: string, guide: Rect, confirmedKg = false) {
  if (!ScaleOcr) return null; // Expo Go: always permit manual confirmation.
  try {
    const text = await ScaleOcr.readDisplay(
      uri,
      guide.left,
      guide.top,
      guide.width,
      guide.height,
    );
    return parseScale(text, confirmedKg);
  } catch {
    return null;
  }
}
