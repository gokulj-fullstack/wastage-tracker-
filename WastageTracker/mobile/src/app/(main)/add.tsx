import { ProductIcon } from "@/features/catalogue/ProductIcon";
import { useEffect, useState, useRef, useCallback } from "react";
import { useFocusEffect, useLocalSearchParams } from "expo-router";
import { Platform, StyleSheet, Text, Pressable, View } from "react-native";
import Animated, { FadeInDown, FadeOutUp, useReducedMotion } from "react-native-reanimated";
import * as Crypto from "expo-crypto";
import * as ImageManipulator from "expo-image-manipulator";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import { readCache, writeCache } from "@/features/offline/db";
import { useItems, useTypes, useShop } from "@/features/catalogue/queries";
import { isWholeUnit, type Item, type WastageType } from "@/features/catalogue/types";
import { ItemPicker } from "@/features/catalogue/ItemPicker";
import { hasScaleOcr, readScale } from "@/features/wastage/ocr";
import { optimizeProof } from "@/features/wastage/optimizeProof";
import type { Source } from "@/features/wastage/types";
import { CameraCapture, type GuidedCapture } from "@/components/CameraCapture";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { Notice } from "@/components/Notice";
import {
  Page,
  Card,
  Heading,
  Muted,
  Value,
  Photo,
  Loading,
  LinkText,
  rupee,
  errorMessage,
} from "@/components/Toolkit";
import { colors } from "@/theme/tokens";

type Phase = "type" | "mode" | "camera" | "confirm";
export default function AddWastage() {
  const reducedMotion = useReducedMotion();
  const { item: param, nonce } = useLocalSearchParams<{
    item?: string;
    nonce?: string;
  }>();
  const { state } = useAuth();
  const { save, scope } = useSync();
  const [lastEntry, setLastEntry] = useState<{ itemId: number; typeId: number } | null>(null);
  const items = useItems(),
    types = useTypes(),
    shop = useShop();
  const [item, setItem] = useState<Item>(),
    [type, setType] = useState<WastageType>(),
    [phase, setPhase] = useState<Phase>("type"),
    [mode, setMode] = useState<"photo" | "manual">("photo");
  const [photo, setPhoto] = useState<string>(),
    [scalePreview, setScalePreview] = useState<string>(),
    [weight, setWeight] = useState(""),
    [weightUnit, setWeightUnit] = useState<"kg" | "g">("kg"),
    [price, setPrice] = useState(""),
    [raw, setRaw] = useState<string | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState("");
  const consumed = useRef("");
  useEffect(() => {
    if (scope) void readCache<{ itemId: number; typeId: number }>(scope, "lastEntry").then(setLastEntry);
  }, [scope]);
  const repeatLast = () => {
    const previousItem = items.data?.find((i) => i.id === lastEntry?.itemId && i.is_active);
    const previousType = types.data?.find((t) => t.id === lastEntry?.typeId);
    if (!previousItem || !previousType) return;
    select(previousItem);
    setType(previousType);
    setPhase("mode");
  };
  const select = (it: Item) => {
    setItem(it);
    setType(undefined);
    setPhase("type");
    setPhoto(undefined);
    setScalePreview(undefined);
    setRaw(null);
    setWeight("");
    setPrice("");
    setNotice("");
    setError("");
  };
  useEffect(() => {
    if (param && (nonce ?? param) !== consumed.current && items.data) {
      const it = items.data.find((i) => String(i.id) === param);
      if (it) {
        consumed.current = nonce ?? param;
        select(it);
      }
    }
  }, [param, nonce, items.data]);
  const reset = () => {
    setItem(undefined);
    setType(undefined);
    setPhoto(undefined);
    setScalePreview(undefined);
    setWeight("");
    setPrice("");
    setRaw(null);
    setPhase("type");
    setError("");
  };
  useFocusEffect(
    useCallback(() => {
      return () => {
        reset();
        setNotice("");
      };
    }, []),
  );
  const requirePhoto =
    shop.data?.require_photo ??
    (state.status === "ready" && state.user.require_photo);
  const begin = (next: "photo" | "manual") => {
    setMode(next);
    setPhoto(undefined);
    setScalePreview(undefined);
    setRaw(null);
    setWeight("");
    setError("");
    setPhase(next === "photo" ? "camera" : "confirm");
  };
  const capture = async ({ picture, scaleRegion, confirmedKg }: GuidedCapture) => {
    const uri = picture.uri;
    setPhoto(uri);
    setScalePreview(undefined);
    setPhase("confirm");
    setError("");
    setBusy(true);
    try {
    const optimized = await optimizeProof(uri, picture.width, picture.height);
    if (mode === "photo" && item?.unit === "kg") {
      if (scaleRegion) {
        const maxDim = Math.max(picture.width, picture.height);
        const factor = Platform.OS !== "web" && maxDim > 1600 ? 1600 / maxDim : 1;
        const optW = Math.round(picture.width * factor);
        const optH = Math.round(picture.height * factor);
        const crop = {
          originX: Math.max(0, Math.round(optW * scaleRegion.left)),
          originY: Math.max(0, Math.round(optH * scaleRegion.top)),
          width: Math.max(1, Math.min(optW - Math.round(optW * scaleRegion.left), Math.floor(optW * scaleRegion.width))),
          height: Math.max(1, Math.min(optH - Math.round(optH * scaleRegion.top), Math.floor(optH * scaleRegion.height))),
        };
        void ImageManipulator.manipulateAsync(optimized, [{ crop }], { compress: 0.85 })
          .then((result) => setScalePreview(result.uri)).catch(() => {});
      }
      const value = scaleRegion ? await readScale(optimized, scaleRegion, confirmedKg) : null;
      setRaw(value);
      setWeight(value ?? "");
    }
    setPhoto(optimized);
    } catch (e) {
      setPhoto(undefined);
      setError(errorMessage(e));
    } finally { setBusy(false); }
  };
  const switchWeightUnit = (next: "kg" | "g") => {
    if (next === weightUnit) return;
    if (weight && /^\d+(?:\.\d{1,3})?$/.test(weight)) {
      const n = Number(weight);
      if (next === "g") setWeight(String(Math.round(n * 1000)));
      else setWeight((n / 1000).toFixed(3).replace(/\.?0+$/, ""));
    }
    setWeightUnit(next);
  };
  const rawNumber = Number(weight),
    wholeUnit = item ? isWholeUnit(item.unit) : false,
    smallUnit = item?.unit === "gram" || item?.unit === "ml" || (item?.unit === "kg" && weightUnit === "g"),
    quantity =
      item?.unit === "kg" && weightUnit === "g" ? rawNumber / 1000 : rawNumber,
    valid =
      !!weight &&
      (wholeUnit
        ? /^\d+$/.test(weight) && rawNumber >= 1 && rawNumber <= 1000
        : smallUnit
          ? /^\d+$/.test(weight) && rawNumber >= 1 && rawNumber <= 50000
          : /^\d+(?:\.\d{1,3})?$/.test(weight) &&
            rawNumber > 0 &&
            rawNumber <= 50),
    priceValue = Number(price),
    validPrice =
      !!price && /^\d+(?:\.\d{1,2})?$/.test(price) && priceValue > 0;
  const submit = async () => {
    if (!item || !type) return;
    if (!valid) {
      setError(
        wholeUnit
          ? `Enter 1–1000 whole ${item.unit}s.`
          : smallUnit
            ? `Enter a quantity between 1 and 50000 ${item.unit === "kg" ? "grams" : item.unit}.`
            : `Enter a quantity between 0.001 and 50 ${item.unit}.`,
      );
      return;
    }
    if (!validPrice) {
      setError("Enter a valid price per " + item.unit + " (greater than 0).");
      return;
    }
    if ((mode === "photo" || requirePhoto) && !photo) {
      setError("Take a live photo before saving.");
      return;
    }
    setBusy(true);
    setError("");
    const source: Source = raw
      ? Number(raw) === quantity
        ? "ocr_confirmed"
        : "ocr_corrected"
      : "manual";
    try {
      const result = await save({
        id: Crypto.randomUUID(),
        item_id: item.id,
        wastage_type_id: type.id,
        weight_kg: quantity.toFixed(wholeUnit || smallUnit ? 0 : 3),
        cost_per_unit: priceValue.toFixed(2),
        weight_ocr_kg: raw ?? undefined,
        weight_source: source,
        created_at: new Date().toISOString(),
        photoUri: photo,
        itemName: item.name_en,
        typeName: type.name,
        estimate: (quantity * priceValue).toFixed(2),
      });
      const last = { itemId: item.id, typeId: type.id };
      setLastEntry(last);
      if (scope) await writeCache(scope, "lastEntry", last);
      reset();
      setNotice(
        result === "saved"
          ? "Saved!"
          : result === "queued"
            ? "Saved on phone. It will upload when internet comes."
            : "Saved on phone, could not upload. Check in More.",
      );
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  if (!item)
    return (
      <Page title="Add waste" scroll={false}>
        {!!notice && (
          <Animated.View entering={reducedMotion ? undefined : FadeInDown.duration(180)} style={{ paddingHorizontal: 16, paddingVertical: 8 }}>
            <Text style={s.success}>{notice}</Text>
          </Animated.View>
        )}
        {!!lastEntry && !!items.data?.some((i) => i.id === lastEntry.itemId && i.is_active) && !!types.data?.some((t) => t.id === lastEntry.typeId) && (
          <View style={{ paddingHorizontal: 16, paddingTop: 8, gap: 8 }}>
            <Button title="Repeat last item" onPress={repeatLast} variant="secondary" />
            {!!notice && <Button title="Add another" onPress={() => setNotice("")} />}
          </View>
        )}
        <ItemPicker onSelect={select} />
      </Page>
    );
  if (phase === "camera")
    return (
      <CameraCapture
        scale={mode === "photo"}
        onCapture={(p) => void capture(p)}
        onCancel={() => setPhase(mode === "manual" ? "confirm" : "mode")}
      />
    );
  return (
    <Page title="Add waste">
      <Card>
        <View style={s.selectedRow}>
          <ProductIcon name={item.name_en} category={item.category} iconKey={item.icon_key} photoUrl={item.photo_url} size={58} />
          <View style={{ flex: 1, gap: 3 }}>
            <Heading>{item.name_en}</Heading>
            <Muted>
              {item.name_ta} · {item.unit}
            </Muted>
            {!!type && (
              <View style={s.reasonBadge}>
                <Text style={s.reasonText}>Reason: {type.name}</Text>
              </View>
            )}
          </View>
          <LinkText onPress={reset}>Change</LinkText>
        </View>
      </Card>
      {phase === "type" && (
        <Animated.View entering={reducedMotion ? undefined : FadeInDown.duration(180)} exiting={reducedMotion ? undefined : FadeOutUp.duration(120)} style={s.step}>
          <Heading>Why is it waste?</Heading>
          {types.isPending ? (
            <Loading />
          ) : types.isError ? (
            <Notice message={errorMessage(types.error)} />
          ) : (
            <View style={s.typeGrid}>
              {types.data?.map((t) => (
                <Pressable
                  key={t.id}
                  accessibilityRole="button"
                  onPress={() => {
                    setType(t);
                    setPhase("mode");
                  }}
                  style={s.typeButton}
                >
                  <Text style={s.typeText}>{t.name}</Text>
                </Pressable>
              ))}
            </View>
          )}
        </Animated.View>
      )}
      {phase === "mode" && (
        <Animated.View entering={reducedMotion ? undefined : FadeInDown.duration(180)} exiting={reducedMotion ? undefined : FadeOutUp.duration(120)} style={s.step}>
          <Heading>
            How to enter {wholeUnit ? `count (${item.unit})` : "weight"}?
          </Heading>
          <Card>
            <Button
              title="Take photo"
              onPress={() => begin("photo")}
            />
            <Muted>
              {wholeUnit
                ? `Click a photo, then type how many ${item.unit}s.`
                : "Click a photo of the item on the scale."}
            </Muted>
            <Button
              title="Type weight"
              variant="secondary"
              onPress={() => begin("manual")}
            />
            <Muted>
              {requirePhoto
                ? "Your shop needs a photo."
                : "Fastest way — add photo only if you want."}
            </Muted>
          </Card>
          <LinkText
            onPress={() => {
              setType(undefined);
              setPhase("type");
            }}
          >
            Change reason
          </LinkText>
        </Animated.View>
      )}
      {phase === "confirm" && (
        <Animated.View entering={reducedMotion ? undefined : FadeInDown.duration(180)} style={s.step}><Card>
          {photo && (
            <Photo
              uri={photo}
              label="Captured proof"
              fit="contain"
              style={{ height: 280 }}
            />
          )}
          {!!scalePreview && <Photo uri={scalePreview} label="Scale display close-up" fit="contain" style={{ height: 140 }} />}
          {busy && mode === "photo" && (
            <Muted>Reading the scale display…</Muted>
          )}
          {!busy && mode === "photo" && (
            <Muted>
              {wholeUnit
                ? `Confirm the ${item.unit} count manually.`
                : !hasScaleOcr
                ? "Automatic scale reading needs the Android development build. Enter weight manually in Expo Go."
                : raw
                ? "Detected " +
                  Number(raw).toFixed(3) +
                  " kg. Confirm or correct below."
                : "Scale reading unclear. Retake the photo or enter weight manually."}
            </Muted>
          )}
          {raw && valid && quantity !== Number(raw) && <Muted>Detected {raw} kg · Confirmed {quantity.toFixed(3)} kg</Muted>}
          <Field
            label={`Price for 1 ${item.unit} (₹)`}
            value={price}
            onChangeText={setPrice}
            keyboardType="decimal-pad"
            placeholder="e.g. 40"
            editable={!busy}
            style={{ fontSize: 25, fontWeight: "700" }}
          />
          {item.unit === "kg" && (
            <View style={s.unitRow}>
              {(["kg", "g"] as const).map((u) => (
                <Pressable
                  key={u}
                  accessibilityRole="button"
                  onPress={() => switchWeightUnit(u)}
                  style={[s.unitBtn, weightUnit === u && s.unitBtnActive]}
                >
                  <Text
                    style={[s.unitText, weightUnit === u && s.unitTextActive]}
                  >
                    {u === "kg" ? "Kilograms (kg)" : "Grams (g)"}
                  </Text>
                </Pressable>
              ))}
            </View>
          )}
          <Field
            label={
              wholeUnit
                ? `How many ${item.unit}s?`
                : item.unit === "gram" || weightUnit === "g"
                  ? "Weight (grams)"
                  : "Weight (kg)"
            }
            value={weight}
            onChangeText={setWeight}
            keyboardType={
              wholeUnit || item.unit === "gram" || weightUnit === "g"
                ? "number-pad"
                : "decimal-pad"
            }
            placeholder={
              wholeUnit
                ? "0"
                : item.unit === "gram" || weightUnit === "g"
                  ? "e.g. 250"
                  : "0.000"
            }
            editable={!busy}
            style={{ fontSize: 25, fontWeight: "700" }}
          />
          {item.unit === "kg" && (
            <View style={s.quickRow}>
              {[100, 250, 500, 750, 1000].map((g) => (
                <Pressable
                  key={g}
                  accessibilityRole="button"
                  onPress={() => {
                    if (weightUnit === "g") setWeight(String(g));
                    else setWeight((g / 1000).toFixed(3).replace(/\.?0+$/, ""));
                  }}
                  style={s.quickChip}
                >
                  <Text style={s.quickText}>{g === 1000 ? "1 kg" : `${g}g`}</Text>
                </Pressable>
              ))}
            </View>
          )}
          <View style={s.estimate}>
            <Muted>Money lost</Muted>
            <Value>
              {rupee(valid && validPrice ? quantity * priceValue : 0)}
            </Value>
          </View>
          <Button
            title={
              photo
                ? "Retake photo"
                : "Add photo" + (requirePhoto ? " (needed)" : " (optional)")
            }
            variant="secondary"
            onPress={() => setPhase("camera")}
            disabled={busy}
          />
          {!!error && <Notice message={error} />}
          <Button
            title="Save"
            busy={busy}
            onPress={() => void submit()}
          />
          <LinkText onPress={() => setPhase("mode")}>
            Back
          </LinkText>
        </Card></Animated.View>
      )}
    </Page>
  );
}
const s = StyleSheet.create({
  reasonBadge: {
    alignSelf: "flex-start",
    backgroundColor: colors.tint,
    borderColor: colors.primary,
    borderWidth: 1,
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 4,
    marginTop: 2,
  },
  reasonText: {
    color: colors.primary,
    fontSize: 13,
    fontWeight: "700",
  },
  step: { gap: 16 },
  selectedRow: { flexDirection: "row", alignItems: "center", gap: 12 },
  typeGrid: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  typeButton: {
    width: "48.5%",
    minHeight: 82,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 16,
    backgroundColor: colors.surface,
    padding: 13,
    alignItems: "center",
    justifyContent: "center",
  },
  typeText: {
    fontSize: 15,
    fontWeight: "600",
    color: colors.text,
    textAlign: "center",
  },
  estimate: {
    backgroundColor: colors.tint,
    borderRadius: 14,
    padding: 14,
    gap: 5,
  },
  unitRow: { flexDirection: "row", gap: 8 },
  unitBtn: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    alignItems: "center",
  },
  unitBtnActive: {
    borderColor: colors.primary,
    backgroundColor: colors.tint,
  },
  unitText: { fontSize: 14, fontWeight: "600", color: colors.text },
  unitTextActive: { color: colors.primary },
  quickRow: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  quickChip: {
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  quickText: { fontSize: 13, fontWeight: "600", color: colors.text },
  success: { color: colors.primary, fontWeight: "600", lineHeight: 20 },
});
