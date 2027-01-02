import { ProductIcon } from "@/features/catalogue/ProductIcon";
import { Redirect, router } from "expo-router";
import { useDeferredValue, useMemo, useState } from "react";
import { FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import { useItems } from "@/features/catalogue/queries";
import { CATEGORIES } from "@/features/catalogue/types";
import { isBarcodeFirstShop } from "@/features/industries/industryData";
import { Page, Chips, Empty, Loading, Muted, TextBox, errorMessage } from "@/components/Toolkit";
import { BarcodeScannerModal } from "@/components/BarcodeScannerModal";
import { BulkLabelPrint } from "@/components/BulkLabelPrint";
import { Button } from "@/components/Button";
import { Notice } from "@/components/Notice";
import { colors } from "@/theme/tokens";

export default function Items() {
  const { state, api } = useAuth();
  const { scope } = useSync();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);
  const [category, setCategory] = useState("all");
  const [setupFilter, setSetupFilter] = useState<"all" | "unpriced" | "alerts">("all");
  const [showArchived, setShowArchived] = useState(false);
  const [printOpen, setPrintOpen] = useState(false);
  const [scanOpen, setScanOpen] = useState(false);
  const [thresholdMode, setThresholdMode] = useState(false);
  const [limits, setLimits] = useState<Record<number, string>>({});
  const [saveBusy, setSaveBusy] = useState(false);
  const [saveMsg, setSaveMsg] = useState("");
  const [saveErr, setSaveErr] = useState("");
  const items = useItems(showArchived);
  const visible = useMemo(() => {
    const q = deferredSearch.trim().toLocaleLowerCase();
    return (items.data ?? [])
      .filter((item) => showArchived || item.is_active)
      .filter((item) => category === "all" || item.category === category)
      .filter((item) => {
        if (setupFilter === "unpriced") return !(Number(item.selling_price ?? 0) > 0);
        if (setupFilter === "alerts") return Number(item.min_stock_threshold ?? 0) > 0;
        return true;
      })
      .filter((item) =>
        !q ||
        [item.name_en, item.name_ta, item.code ?? "", item.barcode ?? ""].some((v) =>
          v.toLocaleLowerCase().includes(q),
        ),
      )
      .sort((a, b) => a.name_en.localeCompare(b.name_en));
  }, [items.data, showArchived, category, setupFilter, deferredSearch]);
  if (state.status !== "ready" || state.user.role !== "owner") return <Redirect href="/add" />;
  const barcodeFirst = isBarcodeFirstShop(state.user.shop_types, state.user.personalization);
  const edit = (id: number) => router.push({ pathname: "/item-edit", params: { id: String(id) } });
  const handleBarcode = (raw: string) => {
    const val = raw.trim();
    setScanOpen(false);
    if (!val) return;
    const vl = val.toLowerCase();
    const found = (items.data ?? []).find(
      (i) => String(i.barcode ?? "").toLowerCase() === vl || String(i.code ?? "").toLowerCase() === vl,
    );
    if (found) {
      edit(found.id);
    } else {
      router.push({ pathname: "/item-edit", params: { barcode: val } });
    }
  };
  const dirtyLimits = (items.data ?? []).filter(
    (i) => i.is_active && limits[i.id] !== undefined && limits[i.id].trim() !== "",
  );
  const saveThresholds = async () => {
    setSaveErr("");
    setSaveMsg("");
    const rows = dirtyLimits.map((i) => ({
      item_id: i.id,
      min_stock_threshold: limits[i.id].trim(),
    }));
    if (rows.some((r) => !Number.isFinite(Number(r.min_stock_threshold)) || Number(r.min_stock_threshold) < 0)) {
      setSaveErr("Enter valid numbers 0 or higher for low-stock limits.");
      return;
    }
    setSaveBusy(true);
    try {
      const res = await api<{ updated: number }>("/retail/bulk-thresholds/", {
        method: "POST",
        body: { rows },
      });
      setLimits({});
      setThresholdMode(false);
      await qc.invalidateQueries({ queryKey: [scope] });
      setSaveMsg(`Saved low-stock alert limits for ${res.updated} item(s).`);
    } catch (e) {
      setSaveErr(errorMessage(e));
    } finally {
      setSaveBusy(false);
    }
  };
  return <Page title="Products" scroll={false} back>
    <FlatList data={visible} keyExtractor={(item) => String(item.id)} keyboardShouldPersistTaps="handled" contentContainerStyle={s.list}
      ListHeaderComponent={<View style={s.header}>
        {barcodeFirst ? (
          <>
            <View style={{ flexDirection: "row", gap: 8 }}>
              <View style={{ flex: 1 }}><Button title="+ Add new item" onPress={() => router.push("/item-edit")} /></View>
              <View style={{ flex: 1 }}><Button title="Scan Barcode" variant="secondary" onPress={() => setScanOpen(true)} /></View>
            </View>
            <View style={{ flexDirection: "row", gap: 8 }}>
              <View style={{ flex: 1 }}><Button title="Print Labels (A4)" variant="secondary" onPress={() => setPrintOpen(true)} /></View>
              <View style={{ flex: 1 }}><Button title={thresholdMode ? "Done Limits" : "Bulk Stock Limits"} variant="secondary" onPress={() => { setSaveErr(""); setSaveMsg(""); setThresholdMode((v) => !v); }} /></View>
            </View>
          </>
        ) : (
          <>
            <View style={{ flexDirection: "row", gap: 8 }}>
              <View style={{ flex: 1 }}><Button title="+ Add new item" onPress={() => router.push("/item-edit")} /></View>
              <View style={{ flex: 1 }}><Button title="Print Labels (A4)" variant="secondary" onPress={() => setPrintOpen(true)} /></View>
            </View>
            <View style={{ flexDirection: "row", gap: 8 }}>
              <View style={{ flex: 1 }}><Button title={thresholdMode ? "Done Limits" : "Bulk Stock Limits"} variant="secondary" onPress={() => { setSaveErr(""); setSaveMsg(""); setThresholdMode((v) => !v); }} /></View>
              <View style={{ flex: 1 }}><Button title="Scan Barcode" variant="secondary" onPress={() => setScanOpen(true)} /></View>
            </View>
          </>
        )}
        {!!saveErr && <Notice message={saveErr} />}
        {!!saveMsg && <Muted>{saveMsg}</Muted>}
        {thresholdMode && dirtyLimits.length > 0 && (
          <Button title={`Save Low-Stock Limits (${dirtyLimits.length})`} busy={saveBusy} onPress={() => void saveThresholds()} />
        )}
        <TextBox value={search} onChangeText={setSearch} placeholder="Search name, தமிழ், code or barcode" accessibilityLabel="Search items" />
        <Chips
          options={[
            { value: "all", label: "All items" },
            { value: "unpriced", label: "Missing Price (₹0)" },
            { value: "alerts", label: "Low-Stock Alert Set" },
          ]}
          value={setupFilter}
          onChange={(v) => setSetupFilter(v as "all" | "unpriced" | "alerts")}
        />
        <Chips options={[{ value: "all", label: "All" }, ...CATEGORIES]} value={category} onChange={setCategory} />
        <Button title={showArchived ? "Show active items" : "Show hidden items"} variant="secondary" onPress={() => setShowArchived((value) => !value)} />
        {!!items.isPending && <Loading />}{!!items.isError && <Notice message={errorMessage(items.error)} />}
      </View>}
      renderItem={({ item }) => <View style={s.row}>
        <Pressable accessibilityRole="button" accessibilityLabel={`Edit ${item.name_en}`} onPress={() => edit(item.id)} style={{ flex: 1, flexDirection: "row", alignItems: "center", gap: 12 }}>
          <ProductIcon name={item.name_en} category={item.category} iconKey={item.icon_key} photoUrl={item.photo_url} size={64} />
          <View style={s.details}>
            <Text style={s.name}>{item.name_en}</Text>
            {!!item.name_ta && <Text style={s.secondary}>{item.name_ta}</Text>}
            <Text style={s.price}>
              Unit: {item.unit}
              {Number(item.selling_price ?? 0) > 0 ? ` · ₹${item.selling_price}` : " · Price not set"}
              {item.barcode ? ` · [${item.barcode}]` : ""}
            </Text>
            {!item.is_active && <Text style={s.archived}>Archived · Tap to restore</Text>}
          </View>
          {!thresholdMode && <Text style={s.edit}>Edit</Text>}
        </Pressable>
        {thresholdMode && item.is_active && (
          <View style={{ width: 92 }}>
            <TextBox
              value={limits[item.id] ?? (Number(item.min_stock_threshold ?? 0) > 0 ? String(item.min_stock_threshold) : "")}
              onChangeText={(v) => setLimits((prev) => ({ ...prev, [item.id]: v }))}
              placeholder="Min"
              keyboardType="decimal-pad"
              accessibilityLabel={`Low-stock limit for ${item.name_en}`}
            />
          </View>
        )}
      </View>}
      ListEmptyComponent={!items.isPending && !items.isError ? <Empty title="No items found" detail="Try another search, filter, or scan barcode to add a new item." /> : undefined}
      refreshing={items.isFetching && !items.isPending} onRefresh={() => void items.refetch()}
    />
    <BulkLabelPrint visible={printOpen} products={(items.data ?? []).filter((i) => i.is_active)} onClose={() => setPrintOpen(false)} />
    <BarcodeScannerModal visible={scanOpen} title="Scan to Edit or Add Product" onScan={handleBarcode} onClose={() => setScanOpen(false)} />
  </Page>;
}
const s = StyleSheet.create({
  list: { padding: 16, gap: 9, paddingBottom: 36 }, header: { gap: 12, marginBottom: 7 },
  row: { flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 1, borderRadius: 14, padding: 9 },
  photo: { width: 64, height: 64, borderRadius: 9 }, details: { flex: 1, minWidth: 0, gap: 2 },
  name: { color: colors.text, fontSize: 15, fontWeight: "700" }, secondary: { color: colors.muted, fontSize: 13 },
  price: { color: colors.primary, fontSize: 13, fontWeight: "600" }, archived: { color: colors.muted, fontSize: 12 },
  edit: { color: colors.primary, fontWeight: "700", paddingHorizontal: 5 },
});
