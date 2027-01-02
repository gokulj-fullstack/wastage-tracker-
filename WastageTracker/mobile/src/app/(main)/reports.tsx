import { ProductIcon } from "@/features/catalogue/ProductIcon";
import { useItems } from "@/features/catalogue/queries";
import { Redirect, useFocusEffect, useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Platform, Share, StyleSheet, Text, TextInput, View } from "react-native";
import * as Crypto from "expo-crypto";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import {
  Page,
  Card,
  Heading,
  Muted,
  Chips,
  SectionNav,
  Loading,
  Empty,
  confirmAction,
  rupee,
  errorMessage,
} from "@/components/Toolkit";
import { BulkLabelPrint } from "@/components/BulkLabelPrint";
import { Notice } from "@/components/Notice";
import { Button } from "@/components/Button";
import { downloadLabelsPdf, shareCsv } from "@/features/retail/print";
import {
  FiltersPanel,
  filterQuery,
  initialFilters,
} from "@/features/reports/Filters";
import type { Category } from "@/features/catalogue/types";
import type { Report } from "@/features/reports/types";
import type { Report as RetailReport } from "@/features/retail/types";
import { colors, radius } from "@/theme/tokens";

type ProfitAlertRow = {
  item_id: number;
  name: string;
  category: Category;
  icon_key?: string;
  photo_url?: string | null;
  unit: string;
  stock_qty: string;
  cost_price: string;
  selling_price: string;
  regular_price: string;
  margin_amount: string;
  margin_pct: string;
  suggested_price: string;
  status: "below_cost" | "low_margin";
};

type DeadStockRow = {
  item_id: number;
  name: string;
  category: Category;
  icon_key?: string;
  photo_url?: string | null;
  unit: string;
  quantity: string;
  average_cost: string;
  selling_price: string;
  regular_price: string;
  locked_value: string;
  days_unsold: number;
  last_sold: string | null;
};

type ProfitAlertsResp = {
  min_margin_pct: string;
  dead_days: number;
  margin_alerts_count: number;
  below_cost_count: number;
  margin_alerts: ProfitAlertRow[];
  dead_stock_count: number;
  dead_stock_value: string;
  dead_stock: DeadStockRow[];
};

type ExpiryBatchRow = {
  batch_id: number;
  item_id: number;
  name: string;
  category: Category;
  icon_key?: string;
  photo_url?: string | null;
  unit: string;
  acquired: string;
  expiry: string;
  days_left: number;
  status: "expired" | "expires_today" | "expiring_soon";
  remaining: string;
  batch_cost: string;
  at_risk_value: string;
  regular_price: string;
  selling_price: string;
  suggested_markdown_price: string | null;
};

type ExpiryAlertsResp = {
  days: number;
  expired_count: number;
  expiring_soon_count: number;
  total_count: number;
  expired_value: string;
  expiring_soon_value: string;
  total_at_risk_value: string;
  batches: ExpiryBatchRow[];
};

function PriceActionRow({
  label,
  value,
  onChangeText,
  buttonTitle,
  variant = "primary",
  busy,
  disabled,
  onPress,
}: {
  label: string;
  value: string;
  onChangeText: (v: string) => void;
  buttonTitle: string;
  variant?: "primary" | "secondary";
  busy?: boolean;
  disabled?: boolean;
  onPress: () => void;
}) {
  const [focused, setFocused] = useState(false);
  return (
    <View style={s.priceActionWrap}>
      <Text style={s.priceActionLabel}>{label}</Text>
      <View style={s.priceActionRow}>
        <View style={[s.priceInputBox, focused && s.priceInputFocused]}>
          <Text style={s.currencyPrefix}>₹</Text>
          <TextInput
            value={value}
            onChangeText={onChangeText}
            keyboardType="decimal-pad"
            accessibilityLabel={label}
            placeholder="0.00"
            placeholderTextColor={colors.muted}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            style={[
              s.priceInput,
              Platform.OS === "web" && ({ outlineStyle: "none", outlineWidth: 0 } as object),
            ]}
          />
        </View>
        <View style={s.priceBtnWrap}>
          <Button
            title={buttonTitle}
            variant={variant}
            busy={busy}
            disabled={disabled}
            onPress={onPress}
          />
        </View>
      </View>
    </View>
  );
}

export default function Reports() {
  const { state, api } = useAuth(),
    { scope } = useSync(),
    qc = useQueryClient();
  const params = useLocalSearchParams<{ tab?: string }>();
  const owner = state.status === "ready" && state.user.role === "owner";
  const allItems = useItems(true);
  const findItem = (name: string) =>
    allItems.data?.find((i) => i.name_en.toLowerCase() === name.trim().toLowerCase());
  const [tab, setTab] = useState<"shop" | "alerts" | "expiry" | "waste">(
    params.tab === "alerts"
      ? "alerts"
      : params.tab === "expiry"
        ? "expiry"
        : params.tab === "waste"
          ? "waste"
          : "shop",
  );
  useEffect(() => {
    if (
      params.tab === "alerts" ||
      params.tab === "expiry" ||
      params.tab === "waste" ||
      params.tab === "shop"
    ) {
      setTab(params.tab);
    }
  }, [params.tab]);
  const [minMargin, setMinMargin] = useState("5");
  const [deadDays, setDeadDays] = useState("30");
  const [expiryDays, setExpiryDays] = useState("7");
  const [fixPrices, setFixPrices] = useState<Record<number, string>>({});
  const [expPrices, setExpPrices] = useState<Record<number, string>>({});
  const [fixBusyId, setFixBusyId] = useState<number | null>(null);
  const [expBusyId, setExpBusyId] = useState<number | null>(null);
  const [fixMsg, setFixMsg] = useState("");
  const [fixErr, setFixErr] = useState("");
  const [stmtBusy, setStmtBusy] = useState<"pdf" | "csv" | null>(null);
  const [stmtErr, setStmtErr] = useState("");
  const [showLabels, setShowLabels] = useState(false);
  const [filters, setFilters] = useState(initialFilters),
    [group, setGroup] = useState<"by_day" | "by_item" | "by_type">("by_item");
  const alertsQuery = useQuery({
    queryKey: [scope, "profit-alerts", minMargin, deadDays],
    queryFn: () =>
      api<ProfitAlertsResp>(`/retail/profit-alerts/?min_margin=${minMargin}&dead_days=${deadDays}`),
    enabled: owner,
    retry: false,
  });
  const expiryQuery = useQuery({
    queryKey: [scope, "expiry-alerts", expiryDays],
    queryFn: () =>
      api<ExpiryAlertsResp>(`/retail/expiry-alerts/?days=${expiryDays}`),
    enabled: owner,
    retry: false,
  });
  const shopQuery = useQuery({
    queryKey: [scope, "retail-reports", filters],
    queryFn: () =>
      api<RetailReport>("/retail/reports/?" + filterQuery(filters)),
    enabled: owner,
    retry: false,
  });
  const query = useQuery({
    queryKey: [scope, "reports", filters],
    queryFn: () => api<Report>("/reports/?" + filterQuery(filters)),
    enabled: owner,
    retry: false,
  });
  useFocusEffect(
    useCallback(() => {
      if (!owner) return;
      void shopQuery.refetch();
      void query.refetch();
      void alertsQuery.refetch();
      void expiryQuery.refetch();
      const timer = setInterval(() => {
        void shopQuery.refetch();
        void query.refetch();
        void alertsQuery.refetch();
        void expiryQuery.refetch();
      }, 10000);
      return () => clearInterval(timer);
    }, [owner, scope, filters, minMargin, deadDays, expiryDays]),
  );
  if (!owner) return <Redirect href="/add" />;
  const data = query.data;
  const shopData = shopQuery.data;
  const rows = data ? data[group] : [];
  const topRow = rows.length > 0 ? rows[0] : null;
  const avgCost =
    data && data.entries > 0 ? Number(data.total) / data.entries : 0;
  const photoPct =
    data && data.entries > 0
      ? Math.round((data.photos / data.entries) * 100)
      : 0;
  const ocrPct = data ? Math.max(0, 100 - data.manual_share) : 0;

  return (
    <Page title="Reports" back>
      <SectionNav
        value={tab}
        onChange={(v) => setTab(v as "shop" | "alerts" | "expiry" | "waste")}
        options={[
          { value: "shop", label: "Money" },
          { value: "alerts", label: "Alerts" },
          { value: "expiry", label: "Expiry" },
          { value: "waste", label: "Waste" },
        ]}
      />
      {tab !== "alerts" && tab !== "expiry" && <FiltersPanel value={filters} onApply={setFilters} />}
      {tab === "expiry" ? (
        expiryQuery.isPending ? (
          <Loading />
        ) : expiryQuery.isError ? (
          <>
            <Notice message={errorMessage(expiryQuery.error)} />
            <Button title="Try again" onPress={() => void expiryQuery.refetch()} />
          </>
        ) : (
          expiryQuery.data && (
            <>
              <View style={s.heroCard}>
                <Text style={s.heroLabel}>Near-Expiry &amp; Expired Stock</Text>
                <Text style={s.heroValue}>{rupee(expiryQuery.data.total_at_risk_value)}</Text>
                <Text style={s.heroSub}>
                  {expiryQuery.data.expired_count} expired ({rupee(expiryQuery.data.expired_value)}) ·{" "}
                  {expiryQuery.data.expiring_soon_count} expiring within {expiryQuery.data.days}d ({rupee(expiryQuery.data.expiring_soon_value)})
                </Text>
              </View>

              {!!fixErr && <Notice message={fixErr} />}
              {!!fixMsg && (
                <Card>
                  <Muted>{fixMsg}</Muted>
                </Card>
              )}

              <Card>
                <Heading>Check expiry window</Heading>
                <Muted>Show stock batches expiring within:</Muted>
                <Chips
                  value={expiryDays}
                  onChange={setExpiryDays}
                  options={[
                    { value: "0", label: "Expired/Today" },
                    { value: "3", label: "3 days" },
                    { value: "7", label: "7 days" },
                    { value: "14", label: "14 days" },
                    { value: "30", label: "30 days" },
                  ]}
                />
                <Button
                  title="Print Price Labels (A4)"
                  variant="secondary"
                  onPress={() => setShowLabels(true)}
                />
              </Card>

              {expiryQuery.data.batches.length === 0 ? (
                <Empty
                  title="No expiring batches"
                  detail={`No active batches expire within ${expiryDays} days. Enter expiry dates when adding stock to monitor freshness.`}
                />
              ) : (
                expiryQuery.data.batches.map((b) => {
                  const isPast = b.status === "expired";
                  const badgeBg = isPast ? "#FEE2E2" : "#FEF3C7";
                  const badgeFg = isPast ? "#991B1B" : "#92400E";
                  const badgeLabel = isPast
                    ? "EXPIRED"
                    : b.status === "expires_today"
                      ? "TODAY"
                      : `${b.days_left}d LEFT`;
                  const nextMarkdown =
                    expPrices[b.batch_id] ?? b.suggested_markdown_price ?? b.selling_price;
                  return (
                    <Card key={b.batch_id}>
                      <View style={s.row}>
                        <ProductIcon
                          name={b.name}
                          category={b.category}
                          iconKey={b.icon_key}
                          photoUrl={b.photo_url}
                          size={40}
                        />
                        <View style={{ flex: 1, minWidth: 0 }}>
                          <Heading>{b.name}</Heading>
                          <Muted>
                            {b.remaining} {b.unit} left · Exp {b.expiry} · Cost {rupee(b.batch_cost)}
                          </Muted>
                          <Muted>
                            At risk: {rupee(b.at_risk_value)} · Now selling {rupee(b.selling_price)}
                          </Muted>
                        </View>
                        <View style={[s.badge, { backgroundColor: badgeBg, flexShrink: 0 }]}>
                          <Text style={[s.badgeText, { color: badgeFg }]}>{badgeLabel}</Text>
                        </View>
                      </View>

                      {!isPast && (
                        <PriceActionRow
                          label={`Clearance price (suggested ₹${b.suggested_markdown_price ?? b.selling_price})`}
                          value={nextMarkdown}
                          onChangeText={(v) =>
                            setExpPrices((p) => ({ ...p, [b.batch_id]: v }))
                          }
                          buttonTitle="Apply Discount"
                          busy={expBusyId === b.batch_id}
                          disabled={
                            expBusyId !== null ||
                            !nextMarkdown.trim() ||
                            !Number.isFinite(Number(nextMarkdown)) ||
                            Number(nextMarkdown) <= 0
                          }
                          onPress={() => {
                            setFixErr("");
                            setFixMsg("");
                            setExpBusyId(b.batch_id);
                            void api(`/retail/expiry-alerts/${b.batch_id}/markdown/`, {
                              method: "POST",
                              body: { selling_price: nextMarkdown.trim() },
                            })
                              .then(async () => {
                                await Promise.all([expiryQuery.refetch(), alertsQuery.refetch()]);
                                void qc.invalidateQueries({ queryKey: [scope] });
                                setFixMsg(
                                  `Marked down ${b.name} to ₹${nextMarkdown.trim()} (regular ₹${b.regular_price} preserved for labels).`,
                                );
                              })
                              .catch((e) => setFixErr(errorMessage(e)))
                              .finally(() => setExpBusyId(null));
                          }}
                        />
                      )}

                      <Button
                        title={`Write off ${b.remaining} ${b.unit} as Waste`}
                        variant="secondary"
                        busy={expBusyId === b.batch_id}
                        disabled={expBusyId !== null}
                        onPress={() =>
                          confirmAction(
                            "Write off batch as waste?",
                            `Deduct ${b.remaining} ${b.unit} of ${b.name} (loss ${rupee(b.at_risk_value)}) from stock and record in Waste?`,
                            "Write off",
                            () => {
                              setFixErr("");
                              setFixMsg("");
                              setExpBusyId(b.batch_id);
                              void api(`/retail/expiry-alerts/${b.batch_id}/writeoff/`, {
                                method: "POST",
                                body: { id: Crypto.randomUUID() },
                              })
                                .then(async () => {
                                  await Promise.all([
                                    expiryQuery.refetch(),
                                    query.refetch(),
                                    shopQuery.refetch(),
                                  ]);
                                  void qc.invalidateQueries({ queryKey: [scope] });
                                  setFixMsg(
                                    `Wrote off ${b.remaining} ${b.unit} of ${b.name} (${rupee(b.at_risk_value)} recorded in Waste).`,
                                  );
                                })
                                .catch((e) => setFixErr(errorMessage(e)))
                                .finally(() => setExpBusyId(null));
                            },
                            true,
                          )
                        }
                      />
                    </Card>
                  );
                })
              )}
            </>
          )
        )
      ) : tab === "alerts" ? (
        alertsQuery.isPending ? (
          <Loading />
        ) : alertsQuery.isError ? (
          <>
            <Notice message={errorMessage(alertsQuery.error)} />
            <Button title="Try again" onPress={() => void alertsQuery.refetch()} />
          </>
        ) : (
          alertsQuery.data && (
            <>
              <View style={s.heroCard}>
                <Text style={s.heroLabel}>Profit &amp; Cash Leaks Found</Text>
                <Text style={s.heroValue}>{rupee(alertsQuery.data.dead_stock_value)}</Text>
                <Text style={s.heroSub}>
                  {alertsQuery.data.below_cost_count} selling below cost ·{" "}
                  {alertsQuery.data.margin_alerts_count} thin/low margin ·{" "}
                  {alertsQuery.data.dead_stock_count} unsold stock item(s)
                </Text>
              </View>

              {!!fixErr && <Notice message={fixErr} />}
              {!!fixMsg && (
                <Card>
                  <Muted>{fixMsg}</Muted>
                </Card>
              )}

              <Card>
                <Heading>Margin Guard</Heading>
                <Muted>Flag items where profit margin is below target.</Muted>
                <Chips
                  value={minMargin}
                  onChange={setMinMargin}
                  options={[
                    { value: "0", label: "Loss only (<0%)" },
                    { value: "5", label: "< 5%" },
                    { value: "10", label: "< 10%" },
                    { value: "15", label: "< 15%" },
                  ]}
                />
                <Button
                  title="Print Price Labels (A4)"
                  variant="secondary"
                  onPress={() => setShowLabels(true)}
                />
              </Card>

              {alertsQuery.data.margin_alerts.length === 0 ? (
                <Empty
                  title="All item margins look healthy"
                  detail={`No active products have margin below ${minMargin}%.`}
                />
              ) : (
                alertsQuery.data.margin_alerts.map((m) => {
                  const nextPrice = fixPrices[m.item_id] ?? m.suggested_price;
                  const isLoss = m.status === "below_cost";
                  return (
                    <Card key={m.item_id}>
                      <View style={s.row}>
                        <ProductIcon
                          name={m.name}
                          category={m.category}
                          iconKey={m.icon_key}
                          photoUrl={m.photo_url}
                          size={40}
                        />
                        <View style={{ flex: 1, minWidth: 0 }}>
                          <Heading>{m.name}</Heading>
                          <Muted>
                            Buy {rupee(m.cost_price)} · Sell {rupee(m.selling_price)} / {m.unit}
                          </Muted>
                        </View>
                        <View
                          style={[
                            s.badge,
                            { backgroundColor: isLoss ? "#FEE2E2" : "#FEF3C7", flexShrink: 0 },
                          ]}
                        >
                          <Text
                            style={[
                              s.badgeText,
                              { color: isLoss ? "#991B1B" : "#92400E" },
                            ]}
                          >
                            {isLoss ? "LOSS" : `${m.margin_pct}%`}
                          </Text>
                        </View>
                      </View>
                      <PriceActionRow
                        label={`New sell price (suggested ₹${m.suggested_price})`}
                        value={nextPrice}
                        onChangeText={(v) =>
                          setFixPrices((p) => ({ ...p, [m.item_id]: v }))
                        }
                        buttonTitle="Fix Price"
                        busy={fixBusyId === m.item_id}
                        disabled={
                          fixBusyId !== null ||
                          !nextPrice.trim() ||
                          !Number.isFinite(Number(nextPrice)) ||
                          Number(nextPrice) < 0
                        }
                        onPress={() => {
                          setFixErr("");
                          setFixMsg("");
                          setFixBusyId(m.item_id);
                          void api(`/items/${m.item_id}/`, {
                            method: "PATCH",
                            body: { selling_price: nextPrice.trim() },
                          })
                            .then(async () => {
                              await alertsQuery.refetch();
                              void qc.invalidateQueries({ queryKey: [scope] });
                              setFixMsg(`Updated ${m.name} sell price to ₹${nextPrice.trim()}.`);
                            })
                            .catch((e) => setFixErr(errorMessage(e)))
                            .finally(() => setFixBusyId(null));
                        }}
                      />
                    </Card>
                  );
                })
              )}

              <Card>
                <Heading>Dead Stock (Locked Capital)</Heading>
                <Muted>Items sitting in shop with no sales for at least:</Muted>
                <Chips
                  value={deadDays}
                  onChange={setDeadDays}
                  options={[
                    { value: "7", label: "7+ days" },
                    { value: "15", label: "15+ days" },
                    { value: "30", label: "30+ days" },
                    { value: "60", label: "60+ days" },
                  ]}
                />
              </Card>

              {alertsQuery.data.dead_stock.length === 0 ? (
                <Empty
                  title="No slow/dead stock"
                  detail={`All stocked items have sold or arrived within ${deadDays} days.`}
                />
              ) : (
                alertsQuery.data.dead_stock.map((d) => {
                  const nextPrice = fixPrices[d.item_id] ?? d.selling_price;
                  return (
                    <Card key={d.item_id}>
                      <View style={s.row}>
                        <ProductIcon
                          name={d.name}
                          category={d.category}
                          iconKey={d.icon_key}
                          photoUrl={d.photo_url}
                          size={40}
                        />
                        <View style={{ flex: 1, minWidth: 0 }}>
                          <Heading>{d.name}</Heading>
                          <Muted>
                            {d.quantity} {d.unit} left · {d.days_unsold}d without sale
                          </Muted>
                          <Muted>
                            {d.last_sold ? `Last sold: ${d.last_sold}` : "Never sold yet"} · Sell{" "}
                            {rupee(d.selling_price)}
                          </Muted>
                        </View>
                        <View style={{ alignItems: "flex-end", flexShrink: 0 }}>
                          <Muted>Locked</Muted>
                          <Text style={s.amount}>{rupee(d.locked_value)}</Text>
                        </View>
                      </View>
                      <PriceActionRow
                        label="Clearance sell price"
                        value={nextPrice}
                        onChangeText={(v) =>
                          setFixPrices((p) => ({ ...p, [d.item_id]: v }))
                        }
                        buttonTitle="Save Price"
                        variant="secondary"
                        busy={fixBusyId === d.item_id}
                        disabled={
                          fixBusyId !== null ||
                          !nextPrice.trim() ||
                          !Number.isFinite(Number(nextPrice)) ||
                          Number(nextPrice) < 0
                        }
                        onPress={() => {
                          setFixErr("");
                          setFixMsg("");
                          setFixBusyId(d.item_id);
                          void api(`/items/${d.item_id}/`, {
                            method: "PATCH",
                            body: { selling_price: nextPrice.trim() },
                          })
                            .then(async () => {
                              await alertsQuery.refetch();
                              void qc.invalidateQueries({ queryKey: [scope] });
                              setFixMsg(`Updated ${d.name} clearance price to ₹${nextPrice.trim()}.`);
                            })
                            .catch((e) => setFixErr(errorMessage(e)))
                            .finally(() => setFixBusyId(null));
                        }}
                      />
                    </Card>
                  );
                })
              )}
            </>
          )
        )
      ) : tab === "shop" ? (
        shopQuery.isPending ? (
          <Loading />
        ) : shopQuery.isError ? (
          <>
            <Notice message={errorMessage(shopQuery.error)} />
            <Button title="Try again" onPress={() => void shopQuery.refetch()} />
          </>
        ) : (
          shopData && (
            <>
              <View style={s.periodBadge}>
                <Text style={s.periodText}>
                  {filters.date_from}  →  {filters.date_to}
                </Text>
              </View>
              <View style={s.heroCard}>
                <Text style={s.heroLabel}>Stock value in shop right now</Text>
                <Text style={s.heroValue}>{rupee(shopData.stock_value)}</Text>
                <Text style={s.heroSub}>All items left in your shop</Text>
              </View>
              <View style={s.kpiGrid}>
                <View style={s.kpiCard}>
                  <Text style={s.kpiLabel}>Sales (Net)</Text>
                  <Text style={s.kpiValue}>{rupee(shopData.net_sales ?? shopData.totals.sale ?? 0)}</Text>
                </View>
                <View style={s.kpiCard}>
                  <Text style={s.kpiLabel}>Buy cost (COGS)</Text>
                  <Text style={s.kpiValue}>{rupee(shopData.total_cost ?? 0)}</Text>
                </View>
              </View>
              <View style={s.kpiGrid}>
                <View style={s.kpiCard}>
                  <Text style={s.kpiLabel}>Profit (Gross)</Text>
                  <Text style={s.kpiValue}>{rupee(shopData.gross_profit ?? 0)}</Text>
                </View>
                <View style={s.kpiCard}>
                  <Text style={s.kpiLabel}>Bought (Purchases)</Text>
                  <Text style={s.kpiValue}>{rupee(shopData.totals.purchase ?? 0)}</Text>
                </View>
              </View>
              <View style={s.kpiGrid}>
                <View style={s.kpiCard}>
                  <Text style={s.kpiLabel}>Shop spend</Text>
                  <Text style={s.kpiValue}>{rupee(shopData.expenses)}</Text>
                </View>
                <View style={s.kpiCard}>
                  <Text style={s.kpiLabel}>Waste</Text>
                  <Text style={s.kpiValue}>{rupee(shopData.wastage)}</Text>
                </View>
              </View>
              <Card>
                <View style={s.row}>
                  <Text style={s.label}>Net Profit (after spend &amp; waste)</Text>
                  <Text style={s.highlightAmount}>{rupee(shopData.net_profit ?? 0)}</Text>
                </View>
              </Card>
              <Card>
                <Heading>Accountant &amp; Tax Statement</Heading>
                <Muted>
                  Download Profit &amp; Loss, Cash/UPI split, customer &amp; supplier dues, and item tax-rate breakdown for {filters.date_from} → {filters.date_to}.
                </Muted>
                {!!stmtErr && <Notice message={stmtErr} />}
                <View style={{ flexDirection: "row", gap: 8 }}>
                  <View style={{ flex: 1 }}>
                    <Button
                      title="Print / Save PDF"
                      busy={stmtBusy === "pdf"}
                      disabled={stmtBusy !== null}
                      onPress={() => {
                        setStmtErr("");
                        setStmtBusy("pdf");
                        void api<{ html: string; csv: string }>(
                          "/retail/reports/statement/?" + filterQuery(filters),
                        )
                          .then((res) =>
                            downloadLabelsPdf(
                              res.html,
                              `business-statement-${filters.date_from}-to-${filters.date_to}.pdf`,
                            ),
                          )
                          .catch((e) => setStmtErr(errorMessage(e)))
                          .finally(() => setStmtBusy(null));
                      }}
                    />
                  </View>
                  <View style={{ flex: 1 }}>
                    <Button
                      title="Export CSV"
                      variant="secondary"
                      busy={stmtBusy === "csv"}
                      disabled={stmtBusy !== null}
                      onPress={() => {
                        setStmtErr("");
                        setStmtBusy("csv");
                        void api<{ html: string; csv: string }>(
                          "/retail/reports/statement/?" + filterQuery(filters),
                        )
                          .then((res) =>
                            shareCsv(
                              res.csv,
                              `${filters.date_from}-to-${filters.date_to}`,
                              "business-statement",
                            ),
                          )
                          .catch((e) => setStmtErr(errorMessage(e)))
                          .finally(() => setStmtBusy(null));
                      }}
                    />
                  </View>
                </View>
              </Card>
              {!!shopData.monthly && (
                <>
                  <Heading>This month ({shopData.monthly.month})</Heading>
                  <Card>
                    <View style={s.kpiGrid}>
                      <View style={s.kpiCard}>
                        <Text style={s.kpiLabel}>Monthly sales</Text>
                        <Text style={s.kpiValue}>{rupee(shopData.monthly.net_sales)}</Text>
                      </View>
                      <View style={s.kpiCard}>
                        <Text style={s.kpiLabel}>Monthly cost</Text>
                        <Text style={s.kpiValue}>{rupee(shopData.monthly.total_cost)}</Text>
                      </View>
                    </View>
                    <View style={[s.kpiGrid, { marginTop: 8 }]}>
                      <View style={s.kpiCard}>
                        <Text style={s.kpiLabel}>Monthly gross profit</Text>
                        <Text style={s.kpiValue}>{rupee(shopData.monthly.gross_profit)}</Text>
                      </View>
                      <View style={s.kpiCard}>
                        <Text style={s.kpiLabel}>Monthly net profit</Text>
                        <Text style={s.kpiValue}>{rupee(shopData.monthly.net_profit)}</Text>
                      </View>
                    </View>
                    <View style={{ marginTop: 8 }}>
                      <Muted>
                        From {shopData.monthly.date_from} to {shopData.monthly.date_to} · Bought {rupee(shopData.monthly.purchases)} · Waste {rupee(shopData.monthly.wastage)}
                      </Muted>
                    </View>
                  </Card>
                </>
              )}
              <Heading>Profit by item</Heading>
              {shopData.product_profit.length === 0 ? (
                <Empty title="No sales yet in these dates" />
              ) : (
                <Card>
                  {shopData.product_profit.slice(0, 15).map((p, i) => {
                    const matched = findItem(p.name);
                    return (
                      <View key={p.name + i} style={[s.listItem, i > 0 && s.listBorder]}>
                        <View style={s.row}>
                          <ProductIcon
                            name={p.name}
                            category={matched?.category ?? "vegetable"}
                            iconKey={matched?.icon_key}
                            photoUrl={matched?.photo_url}
                            size={34}
                          />
                          <Text style={s.label}>{p.name}</Text>
                          <Text style={s.amount}>{rupee(p.gross_profit)}</Text>
                        </View>
                        <Muted>
                          Sold {rupee(p.revenue)} · Buy cost {rupee(p.cogs)}
                        </Muted>
                      </View>
                    );
                  })}
                </Card>
              )}
              <Heading>By seller</Heading>
              {shopData.supplier_totals.length === 0 ? (
                <Empty title="No seller bills yet in these dates" />
              ) : (
                <Card>
                  {shopData.supplier_totals.slice(0, 15).map((row, i) => (
                    <View key={i} style={[s.listItem, i > 0 && s.listBorder]}>
                      <View style={s.row}>
                        <Text style={s.label}>{row.supplier__name || "No seller"}</Text>
                        <Text style={s.amount}>{rupee(row.total)}</Text>
                      </View>
                      <Muted>{row.kind.replace("_", " ")}</Muted>
                    </View>
                  ))}
                </Card>
              )}
            </>
          )
        )
      ) : query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <>
          <Notice message={errorMessage(query.error)} />
          <Button title="Try again" onPress={() => void query.refetch()} />
        </>
      ) : (
        data && (
          <>
            <View style={s.periodBadge}>
              <Text style={s.periodText}>
                {data.date_from}  →  {data.date_to}
              </Text>
            </View>

            <View style={s.heroCard}>
              <Text style={s.heroLabel}>Total waste money</Text>
              <Text style={s.heroValue}>{rupee(data.total)}</Text>
              <Text style={s.heroSub}>
                {data.entries} {data.entries === 1 ? "item" : "items"} saved
                in these dates
              </Text>
            </View>

            <View style={s.kpiGrid}>
              <View style={s.kpiCard}>
                <Text style={s.kpiLabel}>Average</Text>
                <Text style={s.kpiValue}>{rupee(avgCost)}</Text>
              </View>
              <View style={s.kpiCard}>
                <Text style={s.kpiLabel}>With photo</Text>
                <Text style={s.kpiValue}>
                  {data.photos}{" "}
                  <Text style={s.kpiUnit}>({photoPct}%)</Text>
                </Text>
              </View>
            </View>

            <Card>
              <View style={s.splitHeader}>
                <Heading>How added</Heading>
                <Muted>
                  {data.manual} typed · {data.entries - data.manual} photo scan
                </Muted>
              </View>
              <View style={s.splitTrack}>
                <View
                  style={[
                    s.splitManual,
                    { width: `${Math.min(100, Math.max(0, data.manual_share))}%` },
                  ]}
                />
                <View
                  style={[
                    s.splitOcr,
                    { width: `${Math.min(100, Math.max(0, ocrPct))}%` },
                  ]}
                />
              </View>
              <View style={s.legendRow}>
                <View style={s.legendItem}>
                  <View style={[s.dot, { backgroundColor: colors.primary }]} />
                  <Text style={s.legendText}>
                    Typed {data.manual_share}%
                  </Text>
                </View>
                <View style={s.legendItem}>
                  <View style={[s.dot, { backgroundColor: colors.border }]} />
                  <Text style={s.legendText}>Photo {ocrPct}%</Text>
                </View>
              </View>
            </Card>

            <View style={s.sectionHeader}>
              <Heading>See by</Heading>
              <Muted>{rows.length} {rows.length === 1 ? "line" : "lines"}</Muted>
            </View>

            <Chips
              options={[
                { value: "by_item", label: "Item" },
                { value: "by_day", label: "Day" },
                { value: "by_type", label: "Reason" },
              ]}
              value={group}
              onChange={(v) => setGroup(v as typeof group)}
            />

            {topRow && (() => {
              const matchedTop = group === "by_item" ? findItem(topRow.label) : undefined;
              return (
                <View style={s.highlight}>
                  <Text style={s.highlightLabel}>Most waste</Text>
                  <View style={s.row}>
                    {group === "by_item" && (
                      <ProductIcon
                        name={topRow.label}
                        category={matchedTop?.category ?? "vegetable"}
                        iconKey={matchedTop?.icon_key}
                        photoUrl={matchedTop?.photo_url}
                        size={36}
                      />
                    )}
                    <Text style={s.highlightName}>{topRow.label}</Text>
                    <Text style={s.highlightAmount}>{rupee(topRow.total)}</Text>
                  </View>
                  <Muted>
                    {topRow.share}% of total · {topRow.entries}{" "}
                    {topRow.entries === 1 ? "time" : "times"}
                  </Muted>
                </View>
              );
            })()}

            {rows.length === 0 ? (
              <Empty title="Nothing saved for these dates" />
            ) : (
              <Card>
                {rows.map((row, index) => {
                  const matched = group === "by_item" ? findItem(row.label) : undefined;
                  return (
                    <View
                      key={row.label}
                      style={[s.listItem, index > 0 && s.listBorder]}
                    >
                      <View style={s.row}>
                        <View style={s.rankBadge}>
                          <Text style={s.rankText}>{index + 1}</Text>
                        </View>
                        {group === "by_item" && (
                          <ProductIcon
                            name={row.label}
                            category={matched?.category ?? "vegetable"}
                            iconKey={matched?.icon_key}
                            photoUrl={matched?.photo_url}
                            size={36}
                          />
                        )}
                        <Text style={s.label}>{row.label}</Text>
                        <Text style={s.amount}>{rupee(row.total)}</Text>
                      </View>
                    <View style={s.track}>
                      <View
                        style={[
                          s.fill,
                          { width: `${Math.min(100, Math.max(0, row.share))}%` },
                        ]}
                      />
                    </View>
                      <View style={s.row}>
                        <Muted>
                          {row.entries}{" "}
                          {row.entries === 1 ? "time" : "times"}
                        </Muted>
                        <Muted>{row.share}% of total</Muted>
                      </View>
                    </View>
                  );
                })}
              </Card>
            )}

            <Button
              title="Share"
              variant="secondary"
              onPress={() =>
                void Share.share({
                  message: `Wastage Report (${data.date_from} – ${data.date_to})\nTotal: ${rupee(data.total)}\nEntries: ${data.entries} (${data.photos} with photo)\nAvg/entry: ${rupee(avgCost)}\nManual: ${data.manual_share}%\n\n${rows.map((r, i) => `${i + 1}. ${r.label}: ${rupee(r.total)} (${r.share}%)`).join("\n")}`,
                })
              }
            />
          </>
        )
      )}
      <BulkLabelPrint
        visible={showLabels}
        products={(allItems.data ?? []).filter((i) => i.is_active)}
        onClose={() => setShowLabels(false)}
      />
    </Page>
  );
}

const s = StyleSheet.create({
  periodBadge: {
    alignSelf: "flex-start",
    backgroundColor: colors.tint,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 999,
  },
  periodText: { fontSize: 13, fontWeight: "600", color: colors.primary },
  heroCard: {
    backgroundColor: colors.primary,
    borderRadius: 18,
    padding: 18,
    gap: 4,
  },
  heroLabel: {
    fontSize: 13,
    fontWeight: "600",
    color: "rgba(255,255,255,0.85)",
  },
  heroValue: { fontSize: 32, fontWeight: "800", color: "#FFFFFF" },
  heroSub: { fontSize: 13, color: "rgba(255,255,255,0.8)" },
  kpiGrid: { flexDirection: "row", gap: 10 },
  kpiCard: {
    flex: 1,
    minWidth: 0,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 16,
    padding: 14,
    gap: 4,
  },
  kpiLabel: { fontSize: 12, fontWeight: "600", color: colors.muted },
  kpiValue: { fontSize: 19, fontWeight: "800", color: colors.text },
  kpiUnit: { fontSize: 13, fontWeight: "600", color: colors.muted },
  splitHeader: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 8,
  },
  splitTrack: {
    height: 10,
    borderRadius: 10,
    overflow: "hidden",
    flexDirection: "row",
    backgroundColor: colors.tint,
  },
  splitManual: { height: 10, backgroundColor: colors.primary },
  splitOcr: { height: 10, backgroundColor: colors.border },
  legendRow: { flexDirection: "row", gap: 16 },
  legendItem: { flexDirection: "row", alignItems: "center", gap: 6 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  legendText: { fontSize: 13, fontWeight: "600", color: colors.text },
  sectionHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginTop: 4,
  },
  highlight: {
    backgroundColor: colors.tint,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 16,
    padding: 14,
    gap: 4,
  },
  highlightLabel: {
    fontSize: 11,
    fontWeight: "700",
    color: colors.primary,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
  highlightName: {
    fontSize: 16,
    fontWeight: "700",
    color: colors.text,
    flex: 1,
    minWidth: 0,
  },
  highlightAmount: { fontSize: 16, fontWeight: "800", color: colors.primary },
  listItem: { gap: 7, paddingVertical: 8 },
  listBorder: {
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingTop: 12,
  },
  rankBadge: {
    width: 24,
    height: 24,
    borderRadius: 12,
    backgroundColor: colors.tint,
    alignItems: "center",
    justifyContent: "center",
  },
  rankText: { fontSize: 12, fontWeight: "700", color: colors.primary },
  track: {
    height: 8,
    borderRadius: 8,
    overflow: "hidden",
    backgroundColor: colors.tint,
  },
  fill: { height: 8, backgroundColor: colors.primary, borderRadius: 8 },
  row: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 10,
  },
  label: { color: colors.text, fontWeight: "600", flex: 1, minWidth: 0, fontSize: 15 },
  amount: { color: colors.text, fontWeight: "700", fontSize: 15 },
  badge: { paddingHorizontal: 8, paddingVertical: 4, borderRadius: 8 },
  badgeText: { fontSize: 12, fontWeight: "800" },
  priceActionWrap: { gap: 6, marginTop: 2 },
  priceActionLabel: { color: colors.text, fontWeight: "600", fontSize: 14 },
  priceActionRow: { flexDirection: "row", gap: 8, alignItems: "stretch" },
  priceInputBox: {
    flex: 1,
    minWidth: 0,
    flexDirection: "row",
    alignItems: "center",
    minHeight: 56,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.field,
    backgroundColor: colors.surface,
    paddingHorizontal: 12,
    gap: 4,
  },
  priceInputFocused: {
    borderColor: colors.primary,
    borderWidth: 2,
    paddingHorizontal: 11,
  },
  currencyPrefix: { fontSize: 16, fontWeight: "700", color: colors.muted },
  priceInput: {
    flex: 1,
    minWidth: 0,
    fontSize: 17,
    fontWeight: "600",
    color: colors.text,
    minHeight: 52,
    paddingVertical: 10,
  },
  priceBtnWrap: { flexShrink: 0, minWidth: 112, justifyContent: "center" },
});
