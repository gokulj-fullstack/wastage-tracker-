import * as FileSystem from "expo-file-system/legacy";
import * as ImageManipulator from "expo-image-manipulator";
import { Platform } from "react-native";

const MAX_UPLOAD_BYTES = 8 * 1024 * 1024;

// Run only after OCR has finished on the original capture. The returned JPEG
// has no copied EXIF metadata and remains large enough to inspect the display.
export async function optimizeProof(uri: string, width: number, height: number): Promise<string> {
  if (Platform.OS === "web") return uri;
  const longest = Math.max(width, height);
  const actions: ImageManipulator.Action[] = longest > 1600
    ? [{ resize: width >= height ? { width: 1600 } : { height: 1600 } }]
    : [];
  let result = await ImageManipulator.manipulateAsync(uri, actions, { compress: .82, format: ImageManipulator.SaveFormat.JPEG });
  let info = await FileSystem.getInfoAsync(result.uri);
  if (info.exists && info.size <= MAX_UPLOAD_BYTES) return result.uri;
  result = await ImageManipulator.manipulateAsync(uri,
    [{ resize: width >= height ? { width: Math.min(width, 1280) } : { height: Math.min(height, 1280) } }],
    { compress: .75, format: ImageManipulator.SaveFormat.JPEG });
  info = await FileSystem.getInfoAsync(result.uri);
  if (info.exists && info.size <= MAX_UPLOAD_BYTES) return result.uri;
  throw new Error("Photo is too large. Retake it with the scale display clearly visible.");
}
