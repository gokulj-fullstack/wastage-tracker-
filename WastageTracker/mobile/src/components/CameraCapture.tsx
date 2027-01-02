import {
  CameraView,
  useCameraPermissions,
  type CameraCapturedPicture,
} from "expo-camera";
import { useRef, useState } from "react";
import { Image, Pressable, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { Button } from "./Button";
import { Notice } from "./Notice";
import { Card, Muted } from "./Toolkit";
import { colors } from "@/theme/tokens";
import { displayRegionAt, photoPointAt, type Rect, type Size } from "@/features/wastage/guide";
import { hasScaleOcr } from "@/features/wastage/ocr";

export type GuidedCapture = { picture: CameraCapturedPicture; scaleRegion?: Rect; confirmedKg: boolean };

export function CameraCapture({
  scale,
  onCapture,
  onCancel,
}: {
  scale: boolean;
  onCapture: (capture: GuidedCapture) => void;
  onCancel: () => void;
}) {
  const [permission, requestPermission] = useCameraPermissions();
  const camera = useRef<CameraView>(null);
  const [ready, setReady] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [torch, setTorch] = useState(false),
    [previewSize, setPreviewSize] = useState<Size | null>(null),
    [previewPhoto, setPreviewPhoto] = useState<CameraCapturedPicture | null>(null),
    [scaleRegion, setScaleRegion] = useState<Rect | null>(null),
    [confirmedKg, setConfirmedKg] = useState(false),
    [wideRegion, setWideRegion] = useState(false);

  if (!permission?.granted)
    return (
      <SafeAreaView style={s.permWrap}>
        <Card>
          <Text style={s.title}>Camera access</Text>
          <Muted>
            Allow the camera to take a live proof photo. No gallery uploads are
            used.
          </Muted>
          <Button title="Allow camera" onPress={() => void requestPermission()} />
          <Button title="Cancel" variant="secondary" onPress={onCancel} />
        </Card>
      </SafeAreaView>
    );

  const shoot = async () => {
    if (!camera.current || !ready || busy) return;
    setBusy(true);
    setError("");
    try {
      const picture = await camera.current.takePictureAsync({
        quality: 0.85,
        skipProcessing: true,
      });
      if (picture) {
        setScaleRegion(
          scale && hasScaleOcr
            ? displayRegionAt(0.5, 0.55, wideRegion ? 0.82 : 0.58, wideRegion ? 0.22 : 0.15)
            : null,
        );
        setPreviewPhoto(picture);
      } else {
        setError("Could not take a photo.");
      }
    } catch {
      setError("Could not take a photo. Try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <SafeAreaView edges={["top", "bottom"]} style={s.fullScreen}>
      <View style={s.preview} onLayout={(event) => setPreviewSize(event.nativeEvent.layout)}>
        {previewPhoto ? (
          <Image source={{ uri: previewPhoto.uri }} resizeMode="contain" style={StyleSheet.absoluteFill} />
        ) : (
          <CameraView
            ref={camera}
            facing="back"
            style={StyleSheet.absoluteFill}
            enableTorch={torch}
            onCameraReady={() => setReady(true)}
            onMountError={() => setError("Camera is unavailable.")}
          />
        )}

        <View pointerEvents="none" style={s.topBanner}>
          <Text style={s.topBannerText}>
            {scale
              ? previewPhoto
                ? hasScaleOcr
                  ? "Tap the scale digits to move the yellow box."
                  : "Check the item and scale, then tap Use photo."
                : "Show the item and scale clearly"
              : "Keep the item clearly in view"}
          </Text>
        </View>

        {scale && hasScaleOcr && previewPhoto && previewSize && (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Tap scale display location"
            style={StyleSheet.absoluteFill}
            onPress={(event) => {
              const point = photoPointAt(
                { x: event.nativeEvent.locationX, y: event.nativeEvent.locationY },
                previewSize,
                { width: previewPhoto.width, height: previewPhoto.height },
              );
              if (point)
                setScaleRegion(displayRegionAt(point.x, point.y, wideRegion ? 0.82 : 0.58, wideRegion ? 0.22 : 0.15));
            }}
          >
            {scaleRegion && (() => {
              const photoScale = Math.min(previewSize.width / previewPhoto.width, previewSize.height / previewPhoto.height);
              const shownWidth = previewPhoto.width * photoScale;
              const shownHeight = previewPhoto.height * photoScale;
              return (
                <View
                  pointerEvents="none"
                  style={[
                    s.guide,
                    {
                      left: (previewSize.width - shownWidth) / 2 + scaleRegion.left * shownWidth,
                      top: (previewSize.height - shownHeight) / 2 + scaleRegion.top * shownHeight,
                      width: scaleRegion.width * shownWidth,
                      height: scaleRegion.height * shownHeight,
                    },
                  ]}
                >
                  <Text style={s.guideText}>Scale digits</Text>
                </View>
              );
            })()}
          </Pressable>
        )}

        {!previewPhoto && (
          <View style={s.overlayBar}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Cancel camera"
              onPress={onCancel}
              style={s.overlayAction}
            >
              <Text style={s.overlayActionText}>Cancel</Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Capture photo"
              onPress={() => void shoot()}
              disabled={!ready || busy}
              style={[s.shutterOuter, (!ready || busy) && { opacity: 0.5 }]}
            >
              <View style={s.shutterInner} />
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={torch ? "Turn torch off" : "Turn torch on"}
              onPress={() => setTorch((value) => !value)}
              style={[s.overlayAction, torch && s.overlayActionActive]}
            >
              <Text style={s.overlayActionText}>{torch ? "Flash On" : "Flash"}</Text>
            </Pressable>
          </View>
        )}
      </View>

      {error ? (
        <View style={{ padding: 12 }}>
          <Notice message={error} />
        </View>
      ) : null}

      {!!previewPhoto && (
        <View style={s.reviewBar}>
          {scale && hasScaleOcr && (
            <>
              <View style={s.reviewRow}>
                <Pressable
                  accessibilityRole="button"
                  onPress={() => {
                    const next = !wideRegion;
                    setWideRegion(next);
                    const cx = scaleRegion ? scaleRegion.left + scaleRegion.width / 2 : 0.5;
                    const cy = scaleRegion ? scaleRegion.top + scaleRegion.height / 2 : 0.55;
                    setScaleRegion(displayRegionAt(cx, cy, next ? 0.82 : 0.58, next ? 0.22 : 0.15));
                  }}
                  style={s.boxToggle}
                >
                  <Text style={s.boxToggleText}>
                    {wideRegion ? "Smaller display box" : "Wider display box"}
                  </Text>
                </Pressable>
                <Pressable
                  accessibilityRole="checkbox"
                  accessibilityState={{ checked: confirmedKg }}
                  onPress={() => setConfirmedKg((value) => !value)}
                  style={s.boxToggle}
                >
                  <Text style={s.boxToggleText}>{confirmedKg ? "☑" : "□"} In kg</Text>
                </Pressable>
              </View>
            </>
          )}
          <Button
            title={scale && hasScaleOcr ? "Read scale & continue" : "Use photo"}
            disabled={scale && hasScaleOcr && !scaleRegion}
            onPress={() => onCapture({ picture: previewPhoto, scaleRegion: scaleRegion ?? undefined, confirmedKg })}
          />
          <View style={s.reviewRow}>
            <View style={{ flex: 1 }}>
              <Button
                title="Retake"
                variant="secondary"
                onPress={() => {
                  setPreviewPhoto(null);
                  setScaleRegion(null);
                  setReady(false);
                }}
              />
            </View>
            <View style={{ flex: 1 }}>
              <Button title="Cancel" variant="secondary" onPress={onCancel} />
            </View>
          </View>
        </View>
      )}
    </SafeAreaView>
  );
}

const s = StyleSheet.create({
  permWrap: { flex: 1, justifyContent: "center", padding: 16, backgroundColor: colors.background },
  fullScreen: { flex: 1, backgroundColor: "#000000" },
  preview: {
    flex: 1,
    width: "100%",
    backgroundColor: "#000000",
    overflow: "hidden",
  },
  topBanner: {
    position: "absolute",
    top: 12,
    left: 16,
    right: 16,
    alignItems: "center",
  },
  topBannerText: {
    color: "#FFFFFF",
    backgroundColor: "rgba(0,0,0,0.6)",
    paddingHorizontal: 14,
    paddingVertical: 7,
    borderRadius: 999,
    fontSize: 13,
    fontWeight: "600",
    textAlign: "center",
  },
  overlayBar: {
    position: "absolute",
    left: 0,
    right: 0,
    bottom: 0,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 22,
    paddingVertical: 20,
    backgroundColor: "rgba(0,0,0,0.45)",
  },
  overlayAction: {
    minWidth: 80,
    minHeight: 44,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 999,
    backgroundColor: "rgba(255,255,255,0.2)",
    alignItems: "center",
    justifyContent: "center",
  },
  overlayActionActive: {
    backgroundColor: colors.primary,
  },
  overlayActionText: {
    color: "#FFFFFF",
    fontSize: 14,
    fontWeight: "700",
  },
  shutterOuter: {
    width: 78,
    height: 78,
    borderRadius: 39,
    borderWidth: 4,
    borderColor: "#FFFFFF",
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "rgba(255,255,255,0.22)",
  },
  shutterInner: {
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: "#FFFFFF",
  },
  reviewBar: {
    backgroundColor: colors.surface,
    padding: 14,
    gap: 10,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
  },
  reviewRow: {
    flexDirection: "row",
    gap: 10,
  },
  boxToggle: {
    flex: 1,
    minHeight: 44,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.tint,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 10,
  },
  boxToggleText: { color: colors.primary, fontWeight: "700", fontSize: 13 },
  title: { fontSize: 20, color: colors.text, fontWeight: "700" },
  guide: {
    position: "absolute",
    borderWidth: 2.5,
    borderColor: "#E8FF60",
    borderRadius: 8,
    justifyContent: "flex-end",
    alignItems: "center",
  },
  guideText: {
    fontSize: 12,
    fontWeight: "700",
    color: "#17251B",
    backgroundColor: "#E8FF60",
    paddingHorizontal: 8,
  },
});
