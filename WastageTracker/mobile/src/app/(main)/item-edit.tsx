import { ProductIcon, ICON_CHOICES, iconForProduct } from "@/features/catalogue/ProductIcon";
import { autoTamilName } from "@/features/catalogue/tamilName";
import { Redirect, router, useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { Platform, Pressable, Text, View } from "react-native";
import * as Crypto from "expo-crypto";
import * as DocumentPicker from "expo-document-picker";
import { CameraCapture } from "@/components/CameraCapture";
import { BarcodeScannerModal } from "@/components/BarcodeScannerModal";
import { optimizeProof } from "@/features/wastage/optimizeProof";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import { useItems, useShop } from "@/features/catalogue/queries";
import { isRepackShop } from "@/features/industries/industryData";
import {
  CATEGORIES,
  PRODUCT_UNITS,
  isWholeUnit,
  type Category,
  type Item,
  type PriceTier,
  type ProductUnit,
} from "@/features/catalogue/types";
import {
  Page,
  Card,
  Heading,
  Label,
  Chips,
  Loading,
  Muted,
  rupee,
  errorMessage,
  confirmAction,
} from "@/components/Toolkit";
import { Field } from "@/components/Field";
import { Button } from "@/components/Button";
import { Notice } from "@/components/Notice";

export default function EditItem() {
  const { id, barcode: initBarcode } = useLocalSearchParams<{ id?: string; barcode?: string }>();
  const { state, api } = useAuth();
  const { scope } = useSync();
  const qc = useQueryClient();
  const items = useItems(true);
  const shop = useShop();
  const existing = items.data?.find((i) => String(i.id) === id);

  const [name, setName] = useState("");
  const [tamil, setTamil] = useState("");
  const [tamilManual, setTamilManual] = useState(false);
  const [category, setCategory] = useState<Category>("vegetable");
  const [unit, setUnit] = useState<ProductUnit>("kg");
  const [customUnitName, setCustomUnitName] = useState("");
  const [active, setActive] = useState(true);
  const [iconKey, setIconKey] = useState<string>("");
  const [photoUri, setPhotoUri] = useState<string>("");
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoName, setPhotoName] = useState<string>("item.jpg");
  const [cameraOpen, setCameraOpen] = useState(false);
  const [barcodeScanOpen, setBarcodeScanOpen] = useState(false);
  const [regularPrice, setRegularPrice] = useState("");
  const [sellingPrice, setSellingPrice] = useState("");
  const [openingQty, setOpeningQty] = useState("");
  const [openingPrice, setOpeningPrice] = useState("");

  // Collapsible universal/advanced product fields
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [code, setCode] = useState("");
  const [barcode, setBarcode] = useState("");
  const [subcategory, setSubcategory] = useState("");
  const [minStock, setMinStock] = useState("");
  const [baseUnit, setBaseUnit] = useState("");
  const [conversionFactor, setConversionFactor] = useState("");
  const [taxRate, setTaxRate] = useState("");
  const [hsnCode, setHsnCode] = useState("");
  const [storageReq, setStorageReq] = useState("");
  const [priceTiers, setPriceTiers] = useState<PriceTier[]>([]);

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [looseOpen, setLooseOpen] = useState(false);
  const [looseName, setLooseName] = useState("");
  const [looseUnit, setLooseUnit] = useState<ProductUnit>("kg");
  const [looseFactor, setLooseFactor] = useState("25");
  const [loosePrice, setLoosePrice] = useState("");

  useEffect(() => {
    setIconKey(existing?.icon_key ?? "");
    setPhotoUri("");
    setPhotoFile(null);
    setError("");
    if (existing) {
      setName(existing.name_en);
      setTamil(existing.name_ta);
      setTamilManual(!!existing.name_ta.trim());
      setCategory(existing.category);
      setUnit(existing.unit);
      setCustomUnitName(existing.custom_unit_name ?? "");
      setActive(existing.is_active);
      setRegularPrice(
        Number(existing.regular_price) > 0
          ? String(existing.regular_price)
          : Number(existing.selling_price) > 0
            ? String(existing.selling_price)
            : ""
      );
      setSellingPrice(
        Number(existing.selling_price) > 0 ? String(existing.selling_price) : ""
      );
      setCode(existing.code ?? "");
      setBarcode(existing.barcode ?? "");
      setSubcategory(existing.subcategory ?? "");
      setMinStock(
        Number(existing.min_stock_threshold ?? 0) > 0
          ? String(existing.min_stock_threshold)
          : ""
      );
      setBaseUnit(existing.base_unit ?? "");
      setConversionFactor(
        Number(existing.conversion_factor ?? 0) > 1
          ? String(existing.conversion_factor)
          : ""
      );
      setTaxRate(Number(existing.tax_rate ?? 0) > 0 ? String(existing.tax_rate) : "");
      setHsnCode(existing.hsn_code ?? "");
      setStorageReq(existing.storage_requirement ?? "");
      setPriceTiers(existing.price_tiers?.map((t) => ({ min_quantity: t.min_quantity, unit_price: t.unit_price, label: t.label })) ?? []);
      if (existing.price_tiers?.length) setShowAdvanced(true);
    } else {
      const defCat = (shop.data?.personalization?.default_categories?.[0] ?? "vegetable") as Category;
      const defUnit = (shop.data?.personalization?.recommended_units?.[0] ?? "kg") as ProductUnit;
      setName("");
      setTamil("");
      setTamilManual(false);
      setCategory(defCat);
      setUnit(defUnit);
      setCustomUnitName("");
      setActive(true);
      setRegularPrice("");
      setSellingPrice("");
      setOpeningQty("");
      setOpeningPrice("");
      setCode("");
      setBarcode(initBarcode ?? "");
      if (initBarcode) setShowAdvanced(true);
      setSubcategory("");
      setMinStock("");
      setBaseUnit("");
      setConversionFactor("");
      setTaxRate("");
      setHsnCode("");
      setStorageReq("");
      setPriceTiers([]);
    }
  }, [id, existing?.id, initBarcode]);

  useEffect(() => {
    if (!id && !name && shop.data?.personalization) {
      if (shop.data.personalization.default_categories?.[0]) {
        setCategory(shop.data.personalization.default_categories[0] as Category);
      }
      if (shop.data.personalization.recommended_units?.[0]) {
        setUnit(shop.data.personalization.recommended_units[0] as ProductUnit);
      }
    }
  }, [id, shop.data?.personalization?.primary_type]);

  if (state.status !== "ready" || state.user.role !== "owner")
    return <Redirect href="/add" />;

  const save = async () => {
    if (!name.trim()) {
      setError("Enter an item name.");
      return;
    }
    if (unit === "custom" && !customUnitName.trim()) {
      setError("Enter your custom unit name (for example: tin, plate, jar).");
      return;
    }
    const qtyTrim = openingQty.trim();
    const priceTrim = openingPrice.trim();
    if (!id && qtyTrim) {
      const q = Number(qtyTrim);
      if (!Number.isFinite(q) || q <= 0 || (isWholeUnit(unit) && !Number.isInteger(q))) {
        setError(
          isWholeUnit(unit)
            ? `Opening stock must be a whole number (1, 2, 3…) for ${unit}.`
            : "Opening stock must be greater than 0."
        );
        return;
      }
      if (priceTrim && (!Number.isFinite(Number(priceTrim)) || Number(priceTrim) < 0)) {
        setError("Enter a valid buy price.");
        return;
      }
    }
    const regTrim = regularPrice.trim();
    const discTrim = sellingPrice.trim();
    if (regTrim && (!Number.isFinite(Number(regTrim)) || Number(regTrim) < 0)) {
      setError("Enter a valid regular price.");
      return;
    }
    if (discTrim && (!Number.isFinite(Number(discTrim)) || Number(discTrim) < 0)) {
      setError("Enter a valid discount price.");
      return;
    }
    const finalReg = regTrim || discTrim || "0";
    const finalDisc = discTrim || regTrim || "0";
    setBusy(true);
    setError("");
    try {
      const obj: Record<string, unknown> = {
        name_en: name.trim(),
        name_ta: tamil.trim(),
        category,
        unit,
        custom_unit_name: unit === "custom" ? customUnitName.trim() : "",
        is_active: active,
        icon_key: iconKey,
        regular_price: finalReg,
        selling_price: finalDisc,
        code: code.trim(),
        barcode: barcode.trim(),
        subcategory: subcategory.trim(),
        min_stock_threshold: minStock.trim() || "0",
        base_unit: baseUnit.trim(),
        conversion_factor: conversionFactor.trim() || "1",
        tax_rate: taxRate.trim() || "0",
        hsn_code: hsnCode.trim(),
        storage_requirement: storageReq.trim(),
      };
      let body: Record<string, unknown> | FormData = obj;
      if (photoUri) {
        const form = new FormData();
        for (const [k, v] of Object.entries(obj)) {
          form.append(k, typeof v === "boolean" ? (v ? "true" : "false") : String(v ?? ""));
        }
        if (Platform.OS === "web") {
          const blob = photoFile ?? (await (await fetch(photoUri)).blob());
          form.append("image", blob, photoName || "item.jpg");
        } else {
          form.append("image", {
            uri: photoUri,
            name: photoName || "item.jpg",
            type: "image/jpeg",
          } as unknown as Blob);
        }
        body = form;
      }
      const validTiers = priceTiers.filter((t) => t.min_quantity.trim() || t.unit_price.trim());
      for (const t of validTiers) {
        const mq = Number(t.min_quantity);
        const up = Number(t.unit_price);
        if (!Number.isFinite(mq) || mq <= 0) {
          setError("Wholesale slab minimum quantity must be greater than 0.");
          return;
        }
        if (isWholeUnit(unit) && !Number.isInteger(mq)) {
          setError(`Use a whole number for wholesale ${unit} slab quantity.`);
          return;
        }
        if (!Number.isFinite(up) || up < 0) {
          setError("Wholesale slab rate must be 0 or higher.");
          return;
        }
      }
      const created = await api<Item>(id ? "/items/" + id + "/?inactive=1" : "/items/", {
        method: id ? "PATCH" : "POST",
        body,
      });
      if (id || validTiers.length > 0) {
        await api(`/retail/items/${created.id}/tiers/`, {
          method: "POST",
          body: {
            tiers: validTiers.map((t) => ({
              min_quantity: t.min_quantity.trim(),
              unit_price: t.unit_price.trim(),
              label: t.label.trim(),
            })),
          },
        });
      }
      if (!id && qtyTrim) {
        await api("/retail/stock/adjust/", {
          method: "POST",
          body: {
            id: Crypto.randomUUID(),
            item_id: created.id,
            quantity: qtyTrim,
            reason: "Opening stock",
            ...(priceTrim ? { unit_cost: priceTrim } : {}),
          },
        });
      }
      await qc.invalidateQueries({ queryKey: [scope] });
      router.back();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const archive = () =>
    confirmAction("Archive item?", "Past wastage records remain in reports.", "Archive", () => {
      setBusy(true);
      void api("/items/" + id + "/", { method: "DELETE" })
        .then(() => qc.invalidateQueries({ queryKey: [scope] }))
        .then(() => router.back())
        .catch((e) => setError(errorMessage(e)))
        .finally(() => setBusy(false));
    }, true);

  const pickProductImage = async () => {
    const res = await DocumentPicker.getDocumentAsync({
      type: ["image/*"],
      copyToCacheDirectory: true,
    });
    if (res.canceled || !res.assets?.length) return;
    const asset = res.assets[0];
    setPhotoUri(asset.uri);
    setPhotoFile(asset.file ?? null);
    setPhotoName(asset.name || "item.jpg");
  };

  if (cameraOpen) {
    return (
      <CameraCapture
        scale={false}
        onCapture={(cap) => {
          setCameraOpen(false);
          void optimizeProof(cap.picture.uri, cap.picture.width, cap.picture.height)
            .then((uri) => {
              setPhotoUri(uri);
              setPhotoFile(null);
              setPhotoName("item.jpg");
            })
            .catch(() => setError("Could not capture product photo."));
        }}
        onCancel={() => setCameraOpen(false)}
      />
    );
  }

  return (
    <Page title={id ? "Edit item" : "Add item"} back>
      {id && items.isPending ? (
        <Loading />
      ) : (
        <>
          <Card>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
              <ProductIcon
                name={name || "Product"}
                category={category}
                iconKey={iconKey}
                photoUrl={photoUri || existing?.photo_url}
                size={88}
              />
              <View style={{ flex: 1, gap: 8 }}>
                <Button title="Choose product image" variant="secondary" onPress={() => void pickProductImage()} />
                <Button title="Take product photo" variant="secondary" onPress={() => setCameraOpen(true)} />
                {!!photoUri && (
                  <Button
                    title="Clear chosen image"
                    variant="secondary"
                    onPress={() => {
                      setPhotoUri("");
                      setPhotoFile(null);
                    }}
                  />
                )}
              </View>
            </View>
            <Muted>If there is no matching icon, pick or snap an image above and it will be used as the product icon everywhere.</Muted>
            <Label>Or pick an icon group</Label>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
              {ICON_CHOICES.map((key) => (
                <Pressable
                  key={key}
                  accessibilityRole="button"
                  accessibilityState={{
                    selected: iconForProduct(name, category, iconKey) === key,
                  }}
                  onPress={() => setIconKey(key)}
                  style={{
                    padding: 5,
                    borderWidth: iconKey === key ? 2 : 1,
                    borderColor: iconKey === key ? "#397C5A" : "#D2DDD0",
                    borderRadius: 12,
                    alignItems: "center",
                  }}
                >
                  <ProductIcon name="" category={category} iconKey={key} preferIconKey size={44} />
                  <Text style={{ fontSize: 11 }}>{key}</Text>
                </Pressable>
              ))}
            </View>
          </Card>
          <Card>
            <Field
              label="English name"
              value={name}
              onChangeText={(v) => {
                setName(v);
                if (!tamilManual) setTamil(autoTamilName(v));
              }}
            />
            <Field
              label="Tamil name (auto-filled, editable)"
              value={tamil}
              onChangeText={(v) => {
                setTamil(v);
                setTamilManual(v.trim().length > 0);
              }}
            />
            <Label>Category</Label>
            <Chips
              options={CATEGORIES.map((c) => ({
                value: c.value,
                label: c.label,
              }))}
              value={category}
              onChange={(v) => setCategory(v as Category)}
            />
            <Label>Unit</Label>
            <Chips
              options={PRODUCT_UNITS}
              value={unit}
              onChange={(v) => setUnit(v as ProductUnit)}
            />
            {unit === "custom" && (
              <Field
                label="Custom unit name (e.g. tin, jar, plate)"
                value={customUnitName}
                onChangeText={setCustomUnitName}
              />
            )}
            <Field
              label={`Regular rate for 1 ${unit === "custom" && customUnitName ? customUnitName : unit} (₹)`}
              value={regularPrice}
              onChangeText={setRegularPrice}
              keyboardType="decimal-pad"
              placeholder="e.g. 50"
            />
            <Field
              label={`Discount / Sell price for 1 ${unit === "custom" && customUnitName ? customUnitName : unit} (₹)`}
              value={sellingPrice}
              onChangeText={setSellingPrice}
              keyboardType="decimal-pad"
              placeholder="Same as regular if no offer"
            />
            {Number(regularPrice || 0) > Number(sellingPrice || regularPrice || 0) && (
              <Muted>
                Customer saves: ₹
                {(Number(regularPrice) - Number(sellingPrice)).toFixed(2)} per {unit}
              </Muted>
            )}
            {(() => {
              const costRef = Number(openingPrice || existing?.cost_price || 0);
              const sellRef = Number(sellingPrice || regularPrice || 0);
              if (!(costRef > 0 && sellRef > 0)) return null;
              const diff = sellRef - costRef;
              const pct = (diff / sellRef) * 100;
              return (
                <Muted>
                  Margin check: Cost {rupee(costRef)} → Sell {rupee(sellRef)} ·{" "}
                  {diff >= 0 ? `Profit +${rupee(diff)} (${pct.toFixed(1)}%)` : `Loss ${rupee(diff)}`}
                </Muted>
              );
            })()}
            {!id && (
              <>
                <Field
                  label={`Opening stock in ${unit} (optional)`}
                  value={openingQty}
                  onChangeText={setOpeningQty}
                  keyboardType="decimal-pad"
                  placeholder="Leave blank if 0"
                />
                {!!openingQty.trim() && (
                  <Field
                    label={`Buy price for 1 ${unit} (₹, optional)`}
                    value={openingPrice}
                    onChangeText={setOpeningPrice}
                    keyboardType="decimal-pad"
                    placeholder="e.g. 40"
                  />
                )}
              </>
            )}

            <Button
              title={
                showAdvanced
                  ? "Hide extra options"
                  : "More options (barcode, alert limit, packing, GST)"
              }
              variant="secondary"
              onPress={() => setShowAdvanced((s) => !s)}
            />
            {showAdvanced && (
              <View style={{ gap: 10 }}>
                <Field label="Subcategory (optional)" value={subcategory} onChangeText={setSubcategory} />
                <Field label="Product code (optional)" value={code} onChangeText={setCode} />
                <Field label="Barcode (optional)" value={barcode} onChangeText={setBarcode} />
                <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
                  <Button
                    title="Scan Barcode"
                    variant="secondary"
                    onPress={() => setBarcodeScanOpen(true)}
                  />
                  {!!existing && (
                    <Button
                      title="Auto-Generate SKU & Barcode"
                      variant="secondary"
                      disabled={busy}
                      onPress={() => {
                        setBusy(true);
                        setError("");
                        void api<{ code: string; barcode: string }>(`/retail/items/${existing.id}/generate-code/`, { method: "POST" })
                          .then((res) => {
                            setCode(res.code);
                            setBarcode(res.barcode);
                            setMessage(`Generated SKU ${res.code} and barcode ${res.barcode}.`);
                            void qc.invalidateQueries({ queryKey: [scope, "items"] });
                          })
                          .catch((e) => setError(errorMessage(e)))
                          .finally(() => setBusy(false));
                      }}
                    />
                  )}
                </View>
                <Field
                  label={`Low-stock alert limit in ${unit} (optional)`}
                  value={minStock}
                  onChangeText={setMinStock}
                  keyboardType="decimal-pad"
                  placeholder="e.g. 5"
                />
                <Label>Inside 1 {unit} (optional, for unpacking)</Label>
                <Chips
                  options={[{ value: "", label: "None" }, { value: "kg", label: "kg" }, { value: "gram", label: "gram" }, { value: "litre", label: "litre" }, { value: "ml", label: "ml" }, { value: "piece", label: "piece" }]}
                  value={baseUnit}
                  onChange={setBaseUnit}
                />
                {!!baseUnit && (
                  <Field
                    label={`1 ${unit} equals how many ${baseUnit}?`}
                    value={conversionFactor}
                    onChangeText={setConversionFactor}
                    keyboardType="decimal-pad"
                    placeholder="e.g. 50 for 50kg sack"
                  />
                )}
                <Field
                  label="Tax / GST % (optional)"
                  value={taxRate}
                  onChangeText={setTaxRate}
                  keyboardType="decimal-pad"
                  placeholder="e.g. 5"
                />
                <Field label="HSN code (optional)" value={hsnCode} onChangeText={setHsnCode} />
                <Field
                  label="Storage note (optional)"
                  value={storageReq}
                  onChangeText={setStorageReq}
                  placeholder="e.g. Keep chilled 4°C / Dry place"
                />
                <Label>Wholesale / Bulk Price Slabs (optional)</Label>
                <Muted>Automatically lower the rate when customers buy larger quantities.</Muted>
                {priceTiers.map((tier, idx) => (
                  <View key={idx} style={{ gap: 6, padding: 10, borderWidth: 1, borderColor: "#D2DDD0", borderRadius: 12 }}>
                    <View style={{ flexDirection: "row", gap: 8 }}>
                      <View style={{ flex: 1 }}>
                        <Field
                          label={`Min qty (${unit})`}
                          value={tier.min_quantity}
                          onChangeText={(v) =>
                            setPriceTiers((p) => p.map((x, i) => (i === idx ? { ...x, min_quantity: v } : x)))
                          }
                          keyboardType="decimal-pad"
                        />
                      </View>
                      <View style={{ flex: 1 }}>
                        <Field
                          label="Rate (₹)"
                          value={tier.unit_price}
                          onChangeText={(v) =>
                            setPriceTiers((p) => p.map((x, i) => (i === idx ? { ...x, unit_price: v } : x)))
                          }
                          keyboardType="decimal-pad"
                        />
                      </View>
                    </View>
                    <View style={{ flexDirection: "row", gap: 8, alignItems: "flex-end" }}>
                      <View style={{ flex: 1 }}>
                        <Field
                          label="Label (optional)"
                          value={tier.label}
                          onChangeText={(v) =>
                            setPriceTiers((p) => p.map((x, i) => (i === idx ? { ...x, label: v } : x)))
                          }
                          placeholder="e.g. Wholesale 5+"
                        />
                      </View>
                      <Button
                        title="Remove"
                        variant="secondary"
                        onPress={() => setPriceTiers((p) => p.filter((_, i) => i !== idx))}
                      />
                    </View>
                  </View>
                ))}
                <Button
                  title="+ Add wholesale price slab"
                  variant="secondary"
                  onPress={() =>
                    setPriceTiers((p) => [...p, { min_quantity: "", unit_price: "", label: "" }])
                  }
                />
              </View>
            )}

            {existing && !existing.is_active && (
              <Button
                title={active ? "Restore on save" : "Restore item"}
                variant="secondary"
                onPress={() => setActive(true)}
              />
            )}
            {!!message && (
              <Card>
                <Muted>{message}</Muted>
              </Card>
            )}
            {error ? <Notice message={error} /> : null}
            <Button title="Save item" onPress={() => void save()} busy={busy} />
            {!!existing && (isRepackShop(state.status === "ready" ? state.user.shop_types : undefined, shop.data?.personalization ?? (state.status === "ready" ? state.user.personalization : undefined)) || ["sack", "bag", "carton", "box", "bundle", "tray", "dozen"].includes(unit)) && (
              <Card>
                <Button
                  title={looseOpen ? "Hide Loose / Child SKU Creator" : "1-Tap Create Loose / Child SKU (e.g. Sack → Loose kg)"}
                  variant="secondary"
                  onPress={() => {
                    if (!looseOpen && existing) {
                      setLooseName(`${existing.name_en} (Loose)`);
                      setLooseUnit((existing.base_unit as ProductUnit) || "kg");
                      setLooseFactor(Number(existing.conversion_factor ?? 0) > 1 ? String(existing.conversion_factor) : "25");
                      const f = Number(existing.conversion_factor ?? 0) > 1 ? Number(existing.conversion_factor) : 25;
                      const est = Number(existing.selling_price ?? 0) > 0 ? (Number(existing.selling_price) / f).toFixed(2) : "";
                      setLoosePrice(est);
                    }
                    setLooseOpen((o) => !o);
                  }}
                />
                {looseOpen && (
                  <View style={{ gap: 8, marginTop: 8 }}>
                    <Muted>Creates a child loose product linked for instant 1-tap unpacking.</Muted>
                    <Field label="Loose product name" value={looseName} onChangeText={setLooseName} />
                    <Label>Target unit</Label>
                    <Chips
                      value={looseUnit}
                      onChange={(v) => setLooseUnit(v as ProductUnit)}
                      options={PRODUCT_UNITS.slice(0, 6)}
                    />
                    <Field
                      label={`How many ${looseUnit} inside 1 ${unit}?`}
                      value={looseFactor}
                      onChangeText={setLooseFactor}
                      keyboardType="decimal-pad"
                    />
                    <Field
                      label={`Loose sell price per ${looseUnit} (₹)`}
                      value={loosePrice}
                      onChangeText={setLoosePrice}
                      keyboardType="decimal-pad"
                    />
                    <Button
                      title="Create Loose SKU"
                      busy={busy}
                      onPress={() => {
                        setBusy(true);
                        setError("");
                        void api<{ id: number; name_en: string; unit: string; selling_price: string }>(
                          `/retail/items/${existing.id}/create-loose/`,
                          {
                            method: "POST",
                            body: {
                              name_en: looseName.trim(),
                              target_unit: looseUnit,
                              conversion_factor: looseFactor.trim() || "1",
                              selling_price: loosePrice.trim() || "0",
                            },
                          },
                        )
                          .then(async (res) => {
                            setLooseOpen(false);
                            setMessage(`Created loose SKU: ${res.name_en} (${res.unit} @ ₹${res.selling_price}).`);
                            await qc.invalidateQueries({ queryKey: [scope, "items"] });
                          })
                          .catch((e) => setError(errorMessage(e)))
                          .finally(() => setBusy(false));
                      }}
                    />
                  </View>
                )}
              </Card>
            )}
            {existing?.is_active && (
              <Button
                title="Archive item"
                variant="secondary"
                onPress={archive}
                disabled={busy}
              />
            )}
          </Card>
        </>
      )}
      <BarcodeScannerModal
        visible={barcodeScanOpen}
        title="Scan Product Barcode"
        onScan={(val) => {
          setBarcode(val);
          setBarcodeScanOpen(false);
        }}
        onClose={() => setBarcodeScanOpen(false)}
      />
    </Page>
  );
}
