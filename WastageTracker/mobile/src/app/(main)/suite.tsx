import { useCallback, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { Redirect, useFocusEffect } from "expo-router";
import { useAuth } from "@/features/auth/AuthProvider";
import { printHtml, shareCsv } from "@/features/retail/print";
import { CATEGORIES, type Category } from "@/features/catalogue/types";
import type { Product, ShopTask } from "@/features/retail/types";
import { BarcodeScannerModal } from "@/components/BarcodeScannerModal";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { Notice } from "@/components/Notice";
import {
  Page,
  Card,
  Heading,
  Chips,
  Loading,
  Muted,
  SectionNav,
  TextBox,
  rupee,
  errorMessage,
} from "@/components/Toolkit";
import { colors } from "@/theme/tokens";

type AnalyticsPayload = {
  days: number;
  health_score: {
    total: number;
    margin_score: number;
    stock_score: number;
    waste_score: number;
    credit_score: number;
    waste_pct: string;
    waste_limit_pct: string;
  };
  summary: {
    total_bills: number;
    avg_basket: string;
    sales_this_7d: string;
    sales_prev_7d: string;
    sales_growth_7d_pct: string | null;
    break_even_daily_sales: string;
    working_capital: string;
    zero_stock_count: number;
    active_items_count: number;
  };
  hourly_sales: { hour: number; bills: number; sales: string }[];
  weekday_sales: { day: string; bills: number; sales: string }[];
  top_by_net_profit: {
    item_id: number;
    name: string;
    category: string;
    unit: string;
    qty_sold: string;
    revenue: string;
    gross_profit: string;
    waste_cost: string;
    true_net_profit: string;
  }[];
  category_breakdown: { category: string; revenue: string; gross_profit: string; waste: string; stock_value: string }[];
  velocity: {
    item_id: number;
    name: string;
    unit: string;
    stock_qty: string;
    avg_daily_sale: string;
    days_left: number | null;
    suggested_daily_stock: string;
    velocity: "fast" | "slow" | "idle";
  }[];
  wastage_analytics: {
    entries: number;
    total_cost: string;
    photo_compliance_pct: number;
    ocr_usage_pct: number;
    by_reason: { reason: string; total: string }[];
    by_staff: { name: string; entries: number; total: string }[];
  };
};

type SupplierCompareRow = {
  item_id: number;
  item_name: string;
  unit: string;
  supplier_name: string;
  last_rate: string;
  last_date: string;
};

type MarkupPreview = {
  applied: boolean;
  changed: number;
  preview_count: number;
  changes: { item_id: number; name: string; old_price: string; new_price: string; below_cost: boolean }[];
};

export default function BusinessSuite() {
  const { state, api } = useAuth();
  const ready = state.status === "ready";
  const owner = ready && state.user.role === "owner";
  const uid = ready ? state.user.id : undefined;

  const [tab, setTab] = useState(owner ? "Analytics" : "Tasks");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  // Analytics state
  const [analytics, setAnalytics] = useState<AnalyticsPayload | null>(null);

  // Pricing / Stickers / Compare state
  const [priceQuery, setPriceQuery] = useState("");
  const [checkedItem, setCheckedItem] = useState<Product | null>(null);
  const [scanOpen, setScanOpen] = useState(false);
  const [markupCat, setMarkupCat] = useState<Category>("grocery");
  const [markupMode, setMarkupMode] = useState<"pct" | "flat">("pct");
  const [markupVal, setMarkupVal] = useState("5");
  const [markupRes, setMarkupRes] = useState<MarkupPreview | null>(null);
  const [supCompare, setSupCompare] = useState<SupplierCompareRow[]>([]);
  const [itemsList, setItemsList] = useState<Product[]>([]);
  const [stickerCopies, setStickerCopies] = useState<Record<number, string>>({});

  // Tasks state (Owner & Staff)
  const [tasks, setTasks] = useState<ShopTask[]>([]);
  const [newTaskTitle, setNewTaskTitle] = useState("");
  const [newTaskDetail, setNewTaskDetail] = useState("");
  const [newTaskPriority, setNewTaskPriority] = useState<"normal" | "high">("normal");

  const call = <T,>(path: string, body?: object, method: "POST" | "GET" = "POST") =>
    api<T>("/retail/" + path, body ? { method, body } : { method }, uid);

  const run = async (fn: () => Promise<void>, ok?: string) => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await fn();
      if (ok) setMessage(ok);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const loadTab = useCallback(
    async (targetTab: string) => {
      if (!ready) return;
      if (targetTab === "Analytics" && owner) {
        setAnalytics(await api<AnalyticsPayload>("/retail/analytics/?days=30", undefined, uid));
      } else if (targetTab === "Tools" && owner) {
        const [its, cmp] = await Promise.all([
          api<Product[]>("/items/", undefined, uid),
          api<{ rows: SupplierCompareRow[] }>("/retail/supplier-compare/", undefined, uid),
        ]);
        setItemsList(its.filter((i) => i.is_active));
        setSupCompare(cmp.rows);
      } else if (targetTab === "Tasks") {
        const res = await api<{ results?: ShopTask[] } | ShopTask[]>("/retail/tasks/", undefined, uid);
        setTasks(Array.isArray(res) ? res : (res.results ?? []));
      }
    },
    [ready, owner, uid, api],
  );

  useFocusEffect(
    useCallback(() => {
      void run(() => loadTab(tab));
    }, [tab, loadTab]),
  );

  if (!ready) return <Redirect href="/" />;

  const tabOptions = owner
    ? [
        { value: "Analytics", label: "Scorecard" },
        { value: "Tools", label: "Pricing & Labels" },
        { value: "Tasks", label: "Tasks & Export" },
      ]
    : [{ value: "Tasks", label: "Checklist & Price" }];

  const lookupItem = async (raw: string) => {
    const q = raw.trim();
    if (!q) return;
    await run(async () => {
      const found = await api<Product>(`/items/lookup/?q=${encodeURIComponent(q)}`, undefined, uid);
      setCheckedItem(found);
    });
  };

  return (
    <Page title="Business Suite" back>
      <SectionNav value={tab} onChange={setTab} options={tabOptions} />
      {!!error && <Notice message={error} />}
      {!!message && (
        <Card>
          <Muted>{message}</Muted>
        </Card>
      )}

      {(tab === "Tools" || !owner) && (
        <Card>
          <Heading>Quick Price &amp; Barcode Checker</Heading>
          <View style={{ flexDirection: "row", gap: 8, alignItems: "flex-end" }}>
            <View style={{ flex: 1 }}>
              <Field
                label="Scan barcode, SKU, or product name"
                value={priceQuery}
                onChangeText={setPriceQuery}
                returnKeyType="search"
                onSubmitEditing={() => void lookupItem(priceQuery)}
              />
            </View>
            <View style={{ minWidth: 84, flexShrink: 0 }}>
              <Button title="Check" onPress={() => void lookupItem(priceQuery)} busy={busy} />
            </View>
            <View style={{ minWidth: 80, flexShrink: 0 }}>
              <Button title="Scan" variant="secondary" onPress={() => setScanOpen(true)} />
            </View>
          </View>
          {!!checkedItem && (
            <View style={{ paddingTop: 6, gap: 4 }}>
              <Heading>
                {checkedItem.name_en} ({checkedItem.unit})
              </Heading>
              <Muted>
                Sell {rupee(checkedItem.selling_price)} · Regular {rupee(checkedItem.regular_price ?? checkedItem.selling_price)}
                {checkedItem.barcode ? ` · Barcode ${checkedItem.barcode}` : ""}
              </Muted>
              {!!checkedItem.price_tiers?.length && (
                <Muted>
                  Bulk rates: {checkedItem.price_tiers.map((t) => `${t.min_quantity}+ @ ${rupee(t.unit_price)}`).join(", ")}
                </Muted>
              )}
            </View>
          )}
        </Card>
      )}

      {owner && tab === "Analytics" && (
        <>
          {!analytics && busy ? (
            <Loading />
          ) : (
            analytics && (
              <>
                <View style={s.hero}>
                  <Text style={s.heroLabel}>30-Day Store Health Scorecard</Text>
                  <Text style={s.heroValue}>{analytics.health_score.total} / 100</Text>
                  <Text style={s.heroSub}>
                    7d Sales {rupee(analytics.summary.sales_this_7d)}
                    {analytics.summary.sales_growth_7d_pct !== null
                      ? ` (${Number(analytics.summary.sales_growth_7d_pct) >= 0 ? "+" : ""}${analytics.summary.sales_growth_7d_pct}% vs prior 7d)`
                      : ""}
                  </Text>
                  <Text style={[s.heroSub, { opacity: 0.85, marginTop: 2 }]}>
                    Scores profit margins, in-stock availability, waste control, and credit collection.
                  </Text>
                </View>

                <Card>
                  <Heading>Working Capital &amp; Score Pillars</Heading>
                  <Muted>
                    Margin {analytics.health_score.margin_score}/25 · Stock {analytics.health_score.stock_score}/25 · Waste{" "}
                    {analytics.health_score.waste_score}/25 · Credit {analytics.health_score.credit_score}/25
                  </Muted>
                  <Muted>
                    Bills: {analytics.summary.total_bills} · Avg Basket: {rupee(analytics.summary.avg_basket)} · Daily Break-Even:{" "}
                    {rupee(analytics.summary.break_even_daily_sales)}
                  </Muted>
                  <Muted>
                    Working capital: {rupee(analytics.summary.working_capital)} · Out of stock: {analytics.summary.zero_stock_count} /{" "}
                    {analytics.summary.active_items_count} SKUs
                  </Muted>
                </Card>

                <Card>
                  <Heading>
                    Waste Control · {analytics.health_score.waste_pct}% of sales
                  </Heading>
                  <Muted>
                    Target limit: {analytics.health_score.waste_limit_pct}% · Total cost: {rupee(analytics.wastage_analytics.total_cost)} · Photo{" "}
                    {analytics.wastage_analytics.photo_compliance_pct}% · Scale OCR {analytics.wastage_analytics.ocr_usage_pct}%
                  </Muted>
                  {analytics.wastage_analytics.by_reason.slice(0, 5).map((r) => (
                    <Muted key={r.reason}>
                      • {r.reason}: {rupee(r.total)}
                    </Muted>
                  ))}
                  {analytics.wastage_analytics.by_staff.length > 0 && (
                    <Muted>
                      By team: {analytics.wastage_analytics.by_staff.map((x) => `${x.name} (${x.entries}): ${rupee(x.total)}`).join(" · ")}
                    </Muted>
                  )}
                </Card>

                <Card>
                  <Heading>Peak Hours &amp; Weekday Pattern</Heading>
                  {analytics.hourly_sales
                    .filter((h) => Number(h.sales) > 0)
                    .sort((a, b) => Number(b.sales) - Number(a.sales))
                    .slice(0, 6)
                    .map((h) => (
                      <Muted key={h.hour}>
                        {String(h.hour).padStart(2, "0")}:00–{String((h.hour + 1) % 24).padStart(2, "0")}:00: {rupee(h.sales)} ({h.bills} bills)
                      </Muted>
                    ))}
                  <Muted>
                    Weekdays: {analytics.weekday_sales.map((w) => `${w.day} ${rupee(w.sales)}`).join(" · ")}
                  </Muted>
                </Card>

                <Card>
                  <Heading>Top Items by True Net Profit (Profit - Waste)</Heading>
                  {analytics.top_by_net_profit.slice(0, 8).map((it) => (
                    <Muted key={it.item_id}>
                      {it.name}: Net {rupee(it.true_net_profit)} (Rev {rupee(it.revenue)} · Waste {rupee(it.waste_cost)})
                    </Muted>
                  ))}
                </Card>

                <Card>
                  <Heading>Category Stock Valuation &amp; Revenue</Heading>
                  {analytics.category_breakdown.map((c) => (
                    <Muted key={c.category}>
                      {c.category}: Rev {rupee(c.revenue)} · Stock Value {rupee(c.stock_value)}
                    </Muted>
                  ))}
                </Card>

                <Card>
                  <Heading>Stock Velocity &amp; Days Left</Heading>
                  {analytics.velocity.slice(0, 12).map((v) => (
                    <Muted key={v.item_id}>
                      [{v.velocity.toUpperCase()}] {v.name}: {v.stock_qty} {v.unit} left · {v.avg_daily_sale}/day
                      {v.days_left !== null ? ` (~${v.days_left}d cover)` : ""}
                    </Muted>
                  ))}
                </Card>
              </>
            )
          )}
        </>
      )}

      {owner && tab === "Tools" && (
        <>
          <Card>
            <Heading>Bulk Category Rate Update</Heading>
            <Muted>Adjust selling prices across a whole category by % or flat ₹ with live preview first.</Muted>
            <Chips
              value={markupCat}
              onChange={(v) => {
                setMarkupCat(v as Category);
                setMarkupRes(null);
              }}
              options={CATEGORIES.map((c) => ({ value: c.value, label: c.label }))}
            />
            <Chips
              value={markupMode}
              onChange={(v) => {
                setMarkupMode(v as "pct" | "flat");
                setMarkupRes(null);
              }}
              options={[
                { value: "pct", label: "% Change (+ or -)" },
                { value: "flat", label: "Flat ₹ Change (+ or -)" },
              ]}
            />
            <Field label={markupMode === "pct" ? "Percentage (e.g. 5 or -10)" : "Flat amount ₹ (e.g. 2 or -5)"} value={markupVal} onChangeText={setMarkupVal} keyboardType="numbers-and-punctuation" />
            <View style={{ flexDirection: "row", gap: 8 }}>
              <View style={{ flex: 1 }}>
                <Button
                  title="Preview Rates"
                  variant="secondary"
                  busy={busy}
                  onPress={() =>
                    void run(async () => {
                      if (!markupVal.trim() || !Number.isFinite(Number(markupVal))) {
                        throw new Error("Enter a valid percentage or ₹ amount.");
                      }
                      const res = await call<MarkupPreview>("bulk-markup/", {
                        category: markupCat,
                        mode: markupMode,
                        value: markupVal.trim(),
                        apply: false,
                      });
                      setMarkupRes(res);
                    })
                  }
                />
              </View>
              <View style={{ flex: 1 }}>
                <Button
                  title="Apply Now"
                  busy={busy}
                  disabled={!markupRes || markupRes.preview_count === 0}
                  onPress={() =>
                    void run(async () => {
                      const res = await call<MarkupPreview>("bulk-markup/", {
                        category: markupCat,
                        mode: markupMode,
                        value: markupVal.trim(),
                        apply: true,
                      });
                      setMarkupRes(res);
                    }, "Category prices updated!")
                  }
                />
              </View>
            </View>
            {!!markupRes && (
              <View style={{ gap: 3, marginTop: 6 }}>
                <Muted>
                  {markupRes.preview_count} product(s) matched{markupRes.applied ? ` (${markupRes.changed} APPLIED ✓)` : " (Preview)"}
                </Muted>
                {markupRes.changes.slice(0, 8).map((p) => (
                  <Muted key={p.item_id}>
                    {p.name}: {rupee(p.old_price)} → {rupee(p.new_price)}
                    {p.below_cost ? " (BELOW COST!)" : ""}
                  </Muted>
                ))}
              </View>
            )}
          </Card>

          <Card>
            <Heading>Printable A4 Cycle Count Sheet</Heading>
            <Muted>Print a blank physical stock count sheet for staff to verify shelf quantities.</Muted>
            <Button
              title="Print Cycle Count Worksheet"
              busy={busy}
              onPress={() =>
                void run(async () => {
                  const res = await api<{ html: string; count: number }>("/retail/cycle-count/", undefined, uid);
                  await printHtml(res.html);
                }, "Cycle count sheet sent to print!")
              }
            />
          </Card>

          <Card>
            <Heading>Multi-Up Barcode Stickers (Code 39)</Heading>
            <Muted>Type sticker copies next to items with SKU/barcode and print compact self-adhesive labels.</Muted>
            {itemsList.slice(0, 10).map((it) => (
              <View key={it.id} style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                <View style={{ flex: 1 }}>
                  <Muted>
                    {it.name_en} · {rupee(it.selling_price ?? 0)} ({it.barcode || it.code || `SKU-${it.id}`})
                  </Muted>
                </View>
                <View style={{ width: 72 }}>
                  <TextBox
                    placeholder="0"
                    keyboardType="number-pad"
                    value={stickerCopies[it.id] ?? ""}
                    onChangeText={(v) => setStickerCopies((p) => ({ ...p, [it.id]: v }))}
                  />
                </View>
              </View>
            ))}
            <Button
              title="Print Barcode Stickers"
              busy={busy}
              onPress={() =>
                void run(async () => {
                  const payload = Object.entries(stickerCopies)
                    .map(([k, v]) => ({ item_id: Number(k), copies: Number.parseInt(v || "0", 10) || 0 }))
                    .filter((x) => x.copies > 0);
                  const fallback = payload.length ? payload : itemsList.slice(0, 4).map((i) => ({ item_id: i.id, copies: 2 }));
                  if (!fallback.length) throw new Error("No active products to print stickers for.");
                  const res = await call<{ html: string; total_stickers: number }>("barcode-stickers/", { items: fallback });
                  await printHtml(res.html);
                }, "Barcode sticker sheet ready!")
              }
            />
          </Card>

          <Card>
            <Heading>Supplier Purchase Rate Comparison ({supCompare.length})</Heading>
            {supCompare.length === 0 ? (
              <Muted>No supplier purchase bill history yet.</Muted>
            ) : (
              supCompare.slice(0, 15).map((r, i) => (
                <Muted key={`${r.item_id}-${r.supplier_name}-${i}`}>
                  {r.item_name} ({r.supplier_name}): Last {rupee(r.last_rate)}/{r.unit} on {r.last_date}
                </Muted>
              ))
            )}
          </Card>
        </>
      )}

      {tab === "Tasks" && (
        <>
          <Card>
            <Heading>Shop Checklist &amp; Backups</Heading>
            <Muted>Tick off daily opening/closing tasks shared with staff, or export Excel/CSV spreadsheets.</Muted>
          </Card>
          {owner && (
            <Card>
              <Heading>Assign Daily Store Task</Heading>
              <Field label="Task title (e.g. Clean chiller, Check expiry)" value={newTaskTitle} onChangeText={setNewTaskTitle} />
              <Field label="Details / instruction (optional)" value={newTaskDetail} onChangeText={setNewTaskDetail} />
              <Chips
                value={newTaskPriority}
                onChange={(v) => setNewTaskPriority(v as "normal" | "high")}
                options={[
                  { value: "normal", label: "Normal" },
                  { value: "high", label: "High Priority" },
                ]}
              />
              <Button
                title="Add Task"
                busy={busy}
                disabled={!newTaskTitle.trim()}
                onPress={() =>
                  void run(async () => {
                    await call("tasks/", {
                      title: newTaskTitle.trim(),
                      detail: newTaskDetail.trim(),
                      priority: newTaskPriority,
                    });
                    setNewTaskTitle("");
                    setNewTaskDetail("");
                    await loadTab("Tasks");
                  }, "Task added!")
                }
              />
            </Card>
          )}

          <Card>
            <Heading>Store Operations Checklist ({tasks.filter((t) => t.status !== "done").length} open)</Heading>
            {tasks.length === 0 ? (
              <Muted>No daily tasks assigned yet.</Muted>
            ) : (
              tasks.map((t) => {
                const isDone = t.status === "done";
                return (
                  <View key={t.id} style={s.taskRow}>
                    <View style={{ flex: 1, minWidth: 0 }}>
                      <Text style={[s.taskTitle, isDone && s.taskDone]}>
                        [{t.priority.toUpperCase()}] {t.title}
                      </Text>
                      <Muted>
                        {t.detail ? `${t.detail} · ` : ""}
                        {t.assigned_name ? `For: ${t.assigned_name} · ` : ""}
                        {isDone ? `Done by ${t.completed_by_name || "Team"}` : "Pending"}
                      </Muted>
                    </View>
                    <Button
                      title={isDone ? "Reopen" : "Mark Done"}
                      variant={isDone ? "secondary" : "primary"}
                      compact
                      onPress={() =>
                        void run(async () => {
                          await call(`tasks/${t.id}/toggle/`, {});
                          await loadTab("Tasks");
                        })
                      }
                    />
                  </View>
                );
              })
            )}
          </Card>

          {owner && (
            <Card>
              <Heading>Safe Spreadsheet Data Exports (CSV)</Heading>
              <Muted>Download backups anytime for Excel, Tally, or accountant filing.</Muted>
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
                {(["items", "stock", "customers", "suppliers", "expenses"] as const).map((k) => (
                  <Button
                    key={k}
                    title={`Export ${k.toUpperCase()}`}
                    variant="secondary"
                    compact
                    busy={busy}
                    onPress={() =>
                      void run(async () => {
                        const res = await api<{ csv: string }>(`/retail/export/?kind=${k}`, undefined, uid);
                        await shareCsv(res.csv, `shop-${k}`);
                      }, `${k.toUpperCase()} CSV ready.`)
                    }
                  />
                ))}
              </View>
            </Card>
          )}
        </>
      )}

      <BarcodeScannerModal
        visible={scanOpen}
        title="Scan Barcode to Check Price"
        onScan={(val) => {
          setScanOpen(false);
          setPriceQuery(val);
          void lookupItem(val);
        }}
        onClose={() => setScanOpen(false)}
      />
    </Page>
  );
}

const s = StyleSheet.create({
  hero: {
    backgroundColor: colors.primary,
    borderRadius: 20,
    padding: 18,
    gap: 4,
  },
  heroLabel: { color: "#E5F0E7", fontSize: 13, fontWeight: "600" },
  heroValue: { color: colors.white, fontSize: 32, fontWeight: "800" },
  heroSub: { color: "#E5F0E7", fontSize: 13, fontWeight: "600" },
  taskRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
    paddingVertical: 8,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
  taskTitle: { fontSize: 14, fontWeight: "700", color: colors.text },
  taskDone: { textDecorationLine: "line-through", color: colors.muted },
});
