import { useMemo, useState } from "react";
import { FlatList, Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useAuth } from "@/features/auth/AuthProvider";
import { CATEGORIES } from "@/features/catalogue/types";
import { ProductIcon } from "@/features/catalogue/ProductIcon";
import { downloadLabelsPdf, printHtml } from "@/features/retail/print";
import { Button } from "./Button";
import { Notice } from "./Notice";
import { LABEL_TEMPLATES, PriceLabel, type LabelTemplateId, type PriceLabelData } from "./PriceLabel";
import { Card, Chips, Heading, LinkText, Muted, Page, TextBox, errorMessage, rupee } from "./Toolkit";
import { colors } from "@/theme/tokens";

type Props = {
  visible: boolean;
  products: PriceLabelData[];
  onClose: () => void;
};

type SelectedEntry = {
  product: PriceLabelData;
  copies: number;
};

export function BulkLabelPrint({ visible, products, onClose }: Props) {
  const { state, api } = useAuth();
  const insets = useSafeAreaInsets();
  const userId = state.status === "ready" ? state.user.id : undefined;

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [selected, setSelected] = useState<Record<number, number>>({});
  const [step, setStep] = useState<"select" | "preview">("select");
  const [template, setTemplate] = useState<LabelTemplateId>("fresh_green");
  const [showTemplates, setShowTemplates] = useState(false);
  const [showCategories, setShowCategories] = useState(false);
  const [pageIdx, setPageIdx] = useState(0);
  const [a4Width, setA4Width] = useState(320);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const filtered = useMemo(() => {
    const q = search.trim().toLocaleLowerCase();
    return products
      .filter((p) => category === "all" || p.category === category)
      .filter((p) => !q || `${p.name_en} ${p.name_ta ?? ""}`.toLocaleLowerCase().includes(q));
  }, [products, category, search]);

  const selectedEntries: SelectedEntry[] = useMemo(
    () =>
      products
        .filter((p) => (selected[p.id] ?? 0) > 0)
        .map((p) => ({ product: p, copies: selected[p.id] })),
    [products, selected],
  );

  const expandedLabels: PriceLabelData[] = useMemo(() => {
    const out: PriceLabelData[] = [];
    for (const entry of selectedEntries) {
      for (let i = 0; i < entry.copies; i += 1) out.push(entry.product);
    }
    return out;
  }, [selectedEntries]);

  const sheets: [PriceLabelData, PriceLabelData | null][] = useMemo(() => {
    const pairs: [PriceLabelData, PriceLabelData | null][] = [];
    for (let i = 0; i < expandedLabels.length; i += 2) {
      pairs.push([expandedLabels[i], expandedLabels[i + 1] ?? null]);
    }
    return pairs;
  }, [expandedLabels]);

  const selectedCount = selectedEntries.length;
  const totalLabels = expandedLabels.length;
  const totalSheets = sheets.length;

  const toggleProduct = (id: number) => {
    setError("");
    setSelected((prev) => {
      if (prev[id]) {
        const next = { ...prev };
        delete next[id];
        return next;
      }
      return { ...prev, [id]: 1 };
    });
  };

  const setCopies = (id: number, nextCopies: number) => {
    const clamped = Math.max(1, Math.min(50, Math.floor(nextCopies)));
    setSelected((prev) => ({ ...prev, [id]: clamped }));
  };

  const selectAllFiltered = () => {
    setError("");
    setSelected((prev) => {
      const next = { ...prev };
      for (const p of filtered) {
        if (!next[p.id]) next[p.id] = 1;
      }
      return next;
    });
  };

  const clearSelection = () => {
    setError("");
    setSelected({});
  };

  const fetchPrintableHtml = async () => {
    const payload = selectedEntries.map(({ product, copies }) => ({
      item_id: product.id,
      style: "price_a4",
      copies,
      regular: Number(product.regular_price ?? 0) > 0 ? product.regular_price : product.selling_price ?? "0",
      selling: product.selling_price ?? "0",
    }));
    const res = await api<{ html: string; total_labels: number; sheets: number }>(
      "/retail/labels/",
      { method: "POST", body: { template, labels: payload } },
      userId,
    );
    return res.html;
  };

  const handlePrint = async () => {
    if (busy || !selectedEntries.length) return;
    setBusy(true);
    setError("");
    try {
      const html = await fetchPrintableHtml();
      await printHtml(html);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (busy || !selectedEntries.length) return;
    setBusy(true);
    setError("");
    try {
      const html = await fetchPrintableHtml();
      await downloadLabelsPdf(html, `price-labels-${totalSheets}-sheets.pdf`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const openPreview = () => {
    if (!selectedEntries.length) return;
    setError("");
    setPageIdx(0);
    setStep("preview");
  };

  const closeAll = () => {
    setStep("select");
    setError("");
    onClose();
  };

  const activeSheet = sheets[Math.min(pageIdx, Math.max(0, sheets.length - 1))];
  const activeTplIdx = Math.max(0, LABEL_TEMPLATES.findIndex((t) => t.id === template));
  const activeTpl = LABEL_TEMPLATES[activeTplIdx] ?? LABEL_TEMPLATES[0];
  const activeCatLabel = category === "all" ? "All" : (CATEGORIES.find((c) => c.value === category)?.label ?? category);

  const templatePicker = (
    <View style={s.tplWrap}>
      <Pressable
        accessibilityRole="button"
        onPress={() => setShowTemplates((v) => !v)}
        style={s.tplToggle}
      >
        <View style={s.tplSwatches}>
          <View style={[s.tplDot, { backgroundColor: activeTpl.dark }]} />
          <View style={[s.tplDot, { backgroundColor: activeTpl.curBg, borderWidth: 1, borderColor: activeTpl.border }]} />
        </View>
        <View style={{ flex: 1, minWidth: 0 }}>
          <Text style={s.tplTitle}>Template: {activeTplIdx + 1}. {activeTpl.name}</Text>
          <Text style={s.tplSub}>{activeTpl.subtitle}</Text>
        </View>
        <Text style={s.toggleLink}>{showTemplates ? "Hide ▴" : "Change ▾"}</Text>
      </Pressable>
      {showTemplates && (
        <View style={s.tplRow}>
          {LABEL_TEMPLATES.map((tpl, idx) => {
            const active = template === tpl.id;
            const activeTint =
              tpl.id === "royal_navy" ? "#DBEAFE" : tpl.id === "modern_slate" ? "#CCFBF1" : tpl.curBg;
            return (
              <Pressable
                key={tpl.id}
                accessibilityRole="button"
                accessibilityState={{ selected: active }}
                onPress={() => {
                  setTemplate(tpl.id);
                  setShowTemplates(false);
                }}
                style={[s.tplChip, active && { borderColor: tpl.border, borderWidth: 2, backgroundColor: activeTint }]}
              >
                <View style={s.tplSwatches}>
                  <View style={[s.tplDot, { backgroundColor: tpl.dark }]} />
                  <View style={[s.tplDot, { backgroundColor: tpl.curBg, borderWidth: 1, borderColor: tpl.border }]} />
                </View>
                <View style={{ flexShrink: 1 }}>
                  <Text style={[s.tplName, { color: tpl.dark }]}>{idx + 1}. {tpl.name}</Text>
                  <Text style={s.tplSub}>{tpl.subtitle}</Text>
                </View>
              </Pressable>
            );
          })}
        </View>
      )}
    </View>
  );

  return (
    <Modal visible={visible} animationType="slide" onRequestClose={closeAll}>
      {step === "select" ? (
        <Page
          title="Print Price Labels"
          scroll={false}
          right={<LinkText onPress={closeAll}>Close</LinkText>}
        >
          <FlatList
            style={{ flex: 1 }}
            data={filtered}
            keyExtractor={(item) => String(item.id)}
            contentContainerStyle={s.list}
            keyboardShouldPersistTaps="handled"
            ListHeaderComponent={
              <View style={s.topControls}>
                {templatePicker}
                <TextBox
                  value={search}
                  onChangeText={setSearch}
                  placeholder="Search products (English or தமிழ்)"
                  accessibilityLabel="Search products to print"
                />
                <Pressable
                  accessibilityRole="button"
                  onPress={() => setShowCategories((v) => !v)}
                  style={s.catToggle}
                >
                  <Text style={s.catToggleText}>Category: {activeCatLabel}</Text>
                  <Text style={s.toggleLink}>{showCategories ? "Hide ▴" : "Filter ▾"}</Text>
                </Pressable>
                {showCategories && (
                  <Chips
                    options={[{ value: "all", label: "All" }, ...CATEGORIES]}
                    value={category}
                    onChange={(v) => {
                      setCategory(v);
                      setShowCategories(false);
                    }}
                  />
                )}
                <View style={s.rowGap}>
                  <View style={{ flex: 1 }}>
                    <Button title={`Select All (${filtered.length})`} variant="secondary" onPress={selectAllFiltered} />
                  </View>
                  <View style={{ flex: 1 }}>
                    <Button title="Clear Selection" variant="secondary" disabled={!selectedCount} onPress={clearSelection} />
                  </View>
                </View>
                <View style={s.summaryBar}>
                  <Text style={s.summaryText}>
                    Selected: {selectedCount} {selectedCount === 1 ? "product" : "products"} · {totalLabels} labels · {totalSheets} A4 {totalSheets === 1 ? "sheet" : "sheets"}
                  </Text>
                </View>
                {!!error && <Notice message={error} />}
              </View>
            }
            renderItem={({ item }) => {
              const copies = selected[item.id] ?? 0;
              const isChecked = copies > 0;
              const reg = Number(item.regular_price ?? 0) > 0 ? item.regular_price : item.selling_price;
              return (
                <View style={[s.itemRow, isChecked && s.itemRowActive]}>
                  <Pressable
                    accessibilityRole="checkbox"
                    accessibilityState={{ checked: isChecked }}
                    onPress={() => toggleProduct(item.id)}
                    style={s.itemCheckArea}
                  >
                    <View style={[s.checkbox, isChecked && s.checkboxChecked]}>
                      {isChecked ? <Text style={s.checkboxTick}>✓</Text> : null}
                    </View>
                    <ProductIcon name={item.name_en} category={item.category} iconKey={item.icon_key} photoUrl={item.photo_url} size={42} />
                    <View style={{ flex: 1, minWidth: 0 }}>
                      <Text style={s.itemName}>
                        {item.name_en}
                      </Text>
                      <Muted>
                        Reg {rupee(reg ?? 0)} · Sell {rupee(item.selling_price ?? 0)} / {item.unit}
                      </Muted>
                    </View>
                  </Pressable>
                  {isChecked && (
                    <View style={s.copiesRow}>
                      <Text style={s.copiesLabel}>Copies:</Text>
                      <Pressable
                        accessibilityRole="button"
                        accessibilityLabel={`Decrease copies for ${item.name_en}`}
                        onPress={() => setCopies(item.id, copies - 1)}
                        style={s.stepBtn}
                      >
                        <Text style={s.stepBtnText}>−</Text>
                      </Pressable>
                      <Text style={s.copiesVal}>{copies}</Text>
                      <Pressable
                        accessibilityRole="button"
                        accessibilityLabel={`Increase copies for ${item.name_en}`}
                        onPress={() => setCopies(item.id, copies + 1)}
                        style={s.stepBtn}
                      >
                        <Text style={s.stepBtnText}>+</Text>
                      </Pressable>
                    </View>
                  )}
                </View>
              );
            }}
          />

          <View style={[s.footer, { paddingBottom: Math.max(16, insets.bottom + 10) }]}>
            <Button
              title={
                selectedCount
                  ? `Preview & Print (${totalLabels} labels · ${totalSheets} A4)`
                  : "Select products to preview & print"
              }
              disabled={!selectedCount}
              onPress={openPreview}
            />
          </View>
        </Page>
      ) : (
        <Page
          title="A4 Print Preview"
          scroll={false}
          right={<LinkText onPress={() => setStep("select")}>Back</LinkText>}
        >
          <ScrollView style={{ flex: 1 }} contentContainerStyle={s.previewScroll}>
            <Card>
              <Heading>Print Summary</Heading>
              <Muted>
                Selected products: {selectedCount} · Total labels (with copies): {totalLabels} · A4 sheets required: {totalSheets} (2 labels per A4 portrait sheet)
              </Muted>
            </Card>

            {templatePicker}

            {!!error && <Notice message={error} />}

            {totalSheets > 1 && (
              <View style={s.pager}>
                <View style={{ flex: 1 }}>
                  <Button
                    title="‹ Prev"
                    variant="secondary"
                    disabled={pageIdx === 0}
                    onPress={() => setPageIdx((p) => Math.max(0, p - 1))}
                  />
                </View>
                <Text style={s.pageLabel}>
                  Sheet {pageIdx + 1} of {totalSheets}
                </Text>
                <View style={{ flex: 1 }}>
                  <Button
                    title="Next ›"
                    variant="secondary"
                    disabled={pageIdx >= totalSheets - 1}
                    onPress={() => setPageIdx((p) => Math.min(totalSheets - 1, p + 1))}
                  />
                </View>
              </View>
            )}

            {activeSheet && (() => {
              const a4H = Math.round((a4Width * 297) / 210);
              const halfH = Math.max(170, Math.floor((a4H - 42) / 2));
              return (
                <View
                  onLayout={(e) => {
                    const w = Math.round(e.nativeEvent.layout.width);
                    if (w > 180 && Math.abs(w - a4Width) > 2) setA4Width(w);
                  }}
                  style={[s.a4Frame, { minHeight: a4H }]}
                >
                  <View style={[s.a4Half, { minHeight: halfH }]}>
                    <PriceLabel product={activeSheet[0]} template={template} compact />
                  </View>
                  <View style={s.cutLineWrap}>
                    <View style={s.cutLine} />
                    <Text style={s.cutText}>✂ Cut here</Text>
                    <View style={s.cutLine} />
                  </View>
                  <View style={[s.a4Half, { minHeight: halfH }]}>
                    {activeSheet[1] ? (
                      <PriceLabel product={activeSheet[1]} template={template} compact />
                    ) : (
                      <View style={s.blankHalf}>
                        <Muted>Blank half (odd number of labels)</Muted>
                      </View>
                    )}
                  </View>
                </View>
              );
            })()}
          </ScrollView>

          <View style={[s.previewFooter, { paddingBottom: Math.max(14, insets.bottom + 10) }]}>
            <View style={s.rowGap}>
              <View style={{ flex: 1 }}>
                <Button title="Print" busy={busy} onPress={() => void handlePrint()} />
              </View>
              <View style={{ flex: 1 }}>
                <Button title="Download PDF" variant="secondary" busy={busy} onPress={() => void handleDownloadPdf()} />
              </View>
            </View>
            <Button title="Cancel" variant="secondary" disabled={busy} onPress={() => setStep("select")} />
          </View>
        </Page>
      )}
    </Modal>
  );
}

const s = StyleSheet.create({
  topControls: { gap: 10, paddingBottom: 6 },
  tplWrap: { gap: 8 },
  tplToggle: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  catToggle: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  catToggleText: { fontSize: 13, fontWeight: "700", color: colors.text, flexShrink: 1 },
  toggleLink: { fontSize: 13, fontWeight: "800", color: colors.primary, flexShrink: 0 },
  tplTitle: { fontSize: 13, fontWeight: "800", color: colors.text },
  tplRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, paddingVertical: 2 },
  tplChip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingHorizontal: 10,
    paddingVertical: 7,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    maxWidth: "100%",
  },
  tplSwatches: { flexDirection: "row", gap: 3, alignItems: "center" },
  tplDot: { width: 12, height: 12, borderRadius: 6 },
  tplName: { fontSize: 13, fontWeight: "800" },
  tplSub: { fontSize: 11, color: colors.muted },
  rowGap: { flexDirection: "row", gap: 10 },
  summaryBar: {
    backgroundColor: colors.tint,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: colors.border,
  },
  summaryText: { color: colors.primary, fontWeight: "700", fontSize: 13 },
  list: { padding: 16, gap: 10, paddingBottom: 24 },
  itemRow: {
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 14,
    padding: 12,
    gap: 10,
  },
  itemRowActive: { borderColor: colors.primary, borderWidth: 2, backgroundColor: colors.tint },
  itemCheckArea: { flexDirection: "row", alignItems: "center", gap: 10 },
  checkbox: {
    width: 24,
    height: 24,
    borderRadius: 6,
    borderWidth: 2,
    borderColor: colors.primary,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.white,
  },
  checkboxChecked: { backgroundColor: colors.primary },
  checkboxTick: { color: colors.white, fontWeight: "900", fontSize: 14 },
  itemName: { fontSize: 16, fontWeight: "700", color: colors.text },
  copiesRow: { flexDirection: "row", alignItems: "center", gap: 10, paddingLeft: 34 },
  copiesLabel: { fontSize: 13, fontWeight: "700", color: colors.text },
  stepBtn: {
    width: 34,
    height: 34,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    alignItems: "center",
    justifyContent: "center",
  },
  stepBtnText: { fontSize: 18, fontWeight: "800", color: colors.primary },
  copiesVal: { minWidth: 24, textAlign: "center", fontSize: 15, fontWeight: "800", color: colors.text },
  footer: {
    padding: 16,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    backgroundColor: colors.surface,
  },
  previewScroll: { padding: 16, gap: 14, paddingBottom: 24, maxWidth: 640, width: "100%", alignSelf: "center" },
  pager: { flexDirection: "row", alignItems: "center", gap: 10 },
  pageLabel: { fontWeight: "800", fontSize: 14, color: colors.text, textAlign: "center", minWidth: 100 },
  a4Frame: {
    width: "100%",
    backgroundColor: "#FFFFFF",
    borderWidth: 1,
    borderColor: "#B7C9BA",
    borderRadius: 8,
    padding: 10,
    justifyContent: "space-between",
    shadowColor: "#000",
    shadowOpacity: 0.08,
    shadowRadius: 8,
  },
  a4Half: { width: "100%", justifyContent: "center", alignItems: "center", paddingVertical: 4 },
  cutLineWrap: { flexDirection: "row", alignItems: "center", gap: 6, marginVertical: 2 },
  cutLine: { flex: 1, borderBottomWidth: 1.5, borderStyle: "dashed", borderColor: "#7A947E" },
  cutText: { fontSize: 10, color: "#657D6A", fontWeight: "700" },
  blankHalf: {
    width: "100%",
    aspectRatio: 16 / 9,
    borderWidth: 1,
    borderStyle: "dashed",
    borderColor: "#D2DDD0",
    borderRadius: 8,
    alignItems: "center",
    justifyContent: "center",
  },
  previewFooter: {
    padding: 14,
    gap: 8,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    backgroundColor: colors.surface,
  },
});
