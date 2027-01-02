import { CameraView, useCameraPermissions } from "expo-camera";
import { useEffect, useRef, useState } from "react";
import { Modal, Pressable, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { Button } from "./Button";
import { Field } from "./Field";
import { Card, Muted } from "./Toolkit";
import { colors } from "@/theme/tokens";

export function BarcodeScannerModal({
  visible,
  title = "Scan Barcode / QR",
  onScan,
  onClose,
}: {
  visible: boolean;
  title?: string;
  onScan: (value: string) => void;
  onClose: () => void;
}) {
  const [permission, requestPermission] = useCameraPermissions();
  const [torch, setTorch] = useState(false);
  const [manual, setManual] = useState("");
  const [mountErr, setMountErr] = useState("");
  const lockRef = useRef(false);

  useEffect(() => {
    if (visible) {
      lockRef.current = false;
      setManual("");
      setMountErr("");
    }
  }, [visible]);

  const submitValue = (raw: string) => {
    const clean = raw.trim();
    if (!clean || lockRef.current) return;
    lockRef.current = true;
    onScan(clean);
  };

  return (
    <Modal visible={visible} animationType="slide" onRequestClose={onClose}>
      <SafeAreaView edges={["top", "bottom"]} style={s.full}>
        <View style={s.header}>
          <Text style={s.title}>{title}</Text>
          <View style={s.headerBtns}>
            {permission?.granted && !mountErr && (
              <Pressable style={s.chipBtn} onPress={() => setTorch((t) => !t)}>
                <Text style={s.chipText}>{torch ? "Light: ON" : "Light"}</Text>
              </Pressable>
            )}
            <Pressable style={s.chipBtn} onPress={onClose}>
              <Text style={s.chipText}>Close</Text>
            </Pressable>
          </View>
        </View>

        {!permission?.granted || mountErr ? (
          <View style={s.fallback}>
            <Card>
              <Text style={s.permHeading}>
                {mountErr ? "Camera unavailable on this device" : "Allow camera to scan barcodes"}
              </Text>
              <Muted>
                Point your phone camera at any EAN/UPC/Code128 barcode, or type the barcode below.
              </Muted>
              {!mountErr && (
                <Button title="Allow camera" onPress={() => void requestPermission()} />
              )}
            </Card>
          </View>
        ) : (
          <View style={s.cameraWrap}>
            <CameraView
              facing="back"
              enableTorch={torch}
              style={StyleSheet.absoluteFill}
              barcodeScannerSettings={{
                barcodeTypes: ["ean13", "ean8", "upc_a", "upc_e", "code128", "code39", "itf14", "qr"],
              }}
              onMountError={() => setMountErr("Camera unavailable.")}
              onBarcodeScanned={(res) => {
                if (res?.data) submitValue(String(res.data));
              }}
            />
            <View pointerEvents="none" style={s.aimWrap}>
              <View style={s.aimBox} />
              <Text style={s.aimText}>Align barcode inside the green box</Text>
            </View>
          </View>
        )}

        <View style={s.manualBar}>
          <View style={{ flex: 1 }}>
            <Field
              label="Or type / USB-scan barcode"
              value={manual}
              onChangeText={setManual}
              placeholder="e.g. 8901234567890"
              returnKeyType="search"
              onSubmitEditing={() => submitValue(manual)}
            />
          </View>
          <Button
            title="Use"
            disabled={!manual.trim()}
            onPress={() => submitValue(manual)}
          />
        </View>
      </SafeAreaView>
    </Modal>
  );
}

const s = StyleSheet.create({
  full: { flex: 1, backgroundColor: "#0F172A" },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 12,
    backgroundColor: "#111827",
  },
  title: { color: "#FFFFFF", fontSize: 18, fontWeight: "800" },
  headerBtns: { flexDirection: "row", gap: 8 },
  chipBtn: {
    backgroundColor: "#1F2937",
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  chipText: { color: "#FFFFFF", fontWeight: "700", fontSize: 13 },
  cameraWrap: { flex: 1, position: "relative", overflow: "hidden" },
  aimWrap: {
    position: "absolute",
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    alignItems: "center",
    justifyContent: "center",
    gap: 12,
  },
  aimBox: {
    width: "76%",
    maxWidth: 320,
    height: 150,
    borderWidth: 3,
    borderColor: "#4ADE80",
    borderRadius: 16,
    backgroundColor: "rgba(0,0,0,0.12)",
  },
  aimText: {
    color: "#FFFFFF",
    fontWeight: "700",
    backgroundColor: "rgba(0,0,0,0.65)",
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 999,
  },
  fallback: { flex: 1, justifyContent: "center", padding: 16 },
  permHeading: { fontSize: 18, fontWeight: "800", color: colors.text },
  manualBar: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: 10,
    padding: 16,
    backgroundColor: colors.surface,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
});
