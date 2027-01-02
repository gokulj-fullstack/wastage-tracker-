import * as FileSystem from "expo-file-system/legacy";
import * as Sharing from "expo-sharing";
import { Platform } from "react-native";
import { baseUrl } from "@/lib/api";

export async function exportWastage(access: string, format: "csv" | "xlsx", month?: string) {
  const params = new URLSearchParams({ file: format });
  if (month) params.set("month", month);
  const url = `${baseUrl()}/exports/wastage/?${params}`;
  const filename = `wastage-${month || "records"}.${format}`;
  if (Platform.OS === "web") {
    const response = await fetch(url, { headers: { Authorization: `Bearer ${access}` } });
    if (!response.ok) throw new Error("Could not export wastage records.");
    const blob = await response.blob();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    return;
  }
  const target = `${FileSystem.cacheDirectory}${filename}`;
  try {
    const response = await FileSystem.downloadAsync(url, target, { headers: { Authorization: `Bearer ${access}` } });
    if (response.status !== 200) throw new Error("Could not export wastage records.");
    if (!await Sharing.isAvailableAsync()) throw new Error("Sharing is unavailable on this device.");
    await Sharing.shareAsync(target, { mimeType: format === "csv" ? "text/csv" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  } finally {
    await FileSystem.deleteAsync(target, { idempotent: true }).catch(() => {});
  }
}
