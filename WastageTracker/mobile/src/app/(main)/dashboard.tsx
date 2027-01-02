import { Redirect, router, useFocusEffect } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useRef } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import { useShop } from "@/features/catalogue/queries";
import { INDUSTRY_OPTIONS } from "@/features/industries/industryData";
import {
  Page,
  Heading,
  Muted,
  Empty,
  LinkText,
  rupee,
  errorMessage,
  todayISO,
} from "@/components/Toolkit";
import { Notice } from "@/components/Notice";
import { Button } from "@/components/Button";
import { EntryCard } from "@/features/wastage/EntryCard";
import type { Dashboard } from "@/features/reports/types";
import { colors } from "@/theme/tokens";

type InsightsSummary = {
  low_stock: { item_id: number; name: string; unit: string; quantity: string; threshold: string }[];
  expiring_soon: { batch_id: number; item_id: number; name: string; unit: string; remaining: string; expiry: string; expired: boolean }[];
  today_purchases: string;
  today_sales: string;
  today_gross_profit?: string;
  tracked_items?: number;
  stock_value: string;
  supplier_due: string;
  customer_due: string;
  best_sellers: { item_id: number; name: string; unit: string; quantity: string; revenue: string }[];
  devices: { id: number; name: string; last_seen: string | null; sales_enabled: boolean }[];
  queued_jobs: number;
  expiry_alert_days: number;
  expired_count?: number;
  expiring_soon_count?: number;
  expiry_risk_value?: string;
  margin_alerts_count?: number;
  below_cost_count?: number;
  dead_stock_count?: number;
  dead_stock_value?: string;
};

export default function DashboardPage() {
  const { state, api } = useAuth();
  const { scope, pending } = useSync();
  const owner = state.status === "ready" && state.user.role === "owner";

  const shop = useShop();

  const query = useQuery({
    queryKey: [scope, "dashboard"],
    queryFn: () => api<Dashboard>("/dashboard/"),
    enabled: owner,
    retry: false,
  });

  const insights = useQuery({
    queryKey: [scope, "retail-insights"],
    queryFn: () => api<InsightsSummary>("/retail/insights/"),
    enabled: owner,
    retry: false,
  });

  const shopTypes =
    shop.data?.shop_types ??
    (state.status === "ready" ? state.user.shop_types : undefined) ??
    ["vegetable_fruit"];
  const personalization =
    shop.data?.personalization ??
    (state.status === "ready" ? state.user.personalization : undefined);

  const focusedOnce = useRef(false);
  useFocusEffect(
    useCallback(() => {
      if (!owner) return;
      if (focusedOnce.current) {
        if (!query.isFetching) void query.refetch();
        if (!insights.isFetching) void insights.refetch();
      } else {
        focusedOnce.current = true;
      }
      const timer = setInterval(() => {
        if (!query.isFetching) void query.refetch();
        if (!insights.isFetching) void insights.refetch();
      }, 10000);
      return () => clearInterval(timer);
    }, [owner, scope])
  );

  if (!owner) return <Redirect href="/add" />;

  const shopName = state.status === "ready" ? state.user.shop_name : "My Shop";
  const primaryInd = INDUSTRY_OPTIONS.find((i) => i.code === shopTypes[0]);

  const rawWidgets = (
    personalization?.dashboard_widgets ??
    ["today_sales", "today_profit", "stock_value", "today_waste"]
  ).filter((w) => w !== "daily_status" && w !== "customer_due");
  const fallbackWidgets = ["today_sales", "today_profit", "stock_value", "today_waste"];
  const activeWidgets = [
    ...rawWidgets,
    ...fallbackWidgets.filter((w) => !rawWidgets.includes(w)),
  ].slice(0, 4);

  const actionCatalog: Record<string, { icon: string; label: string; detail: string; go: () => void }> = {
    stock: {
      icon: "▦",
      label: "Add Stock",
      detail: "Add goods & print labels",
      go: () => router.push({ pathname: "/retail", params: { section: "Inventory" } }),
    },
    sell_pos: {
      icon: "₹",
      label: "Billing Sync",
      detail: "EOD machine sync & future POS",
      go: () => router.push({ pathname: "/retail", params: { section: "Sales" } }),
    },
    daily: {
      icon: "☀",
      label: "Daily Rates",
      detail: "Set prices & close day",
      go: () => router.push("/daily"),
    },
    waste: {
      icon: "+",
      label: "Waste",
      detail: "Note spoiled items",
      go: () => router.navigate("/add"),
    },
    reports: {
      icon: "▥",
      label: "Reports",
      detail: "Profit, expiry & alerts",
      go: () => router.navigate("/reports"),
    },
    labels: {
      icon: "▤",
      label: "Price Labels",
      detail: "Print A4 shelf tags",
      go: () => router.push({ pathname: "/retail", params: { section: "Inventory" } }),
    },
    unit_convert: {
      icon: "▦",
      label: "Repack",
      detail: "Sack / box conversions",
      go: () => router.push({ pathname: "/retail", params: { section: "Inventory" } }),
    },
  };

  const defaultOrder = ["stock", "daily", "waste", "reports"];
  const rawActions = (personalization?.quick_actions ?? defaultOrder).filter((k) => k !== "khata");
  const actionKeys: string[] = [];
  for (const k of [...rawActions, ...defaultOrder]) {
    if (actionCatalog[k] && !actionKeys.includes(k)) {
      actionKeys.push(k);
    }
    if (actionKeys.length === 4) break;
  }
  const actionItems = actionKeys.map((k) => actionCatalog[k]);

  const renderWidget = (key: string) => {
    const insLoading = insights.isPending || insights.isError;
    switch (key) {
      case "today_sales":
        return {
          title: "Today's sales",
          value: insLoading ? "—" : rupee(insights.data?.today_sales ?? 0),
          sub: "Money from bills",
        };
      case "today_profit":
        return {
          title: "Today's profit",
          value: insLoading ? "—" : rupee(insights.data?.today_gross_profit ?? 0),
          sub: "Sales minus buy cost",
        };
      case "today_purchases":
        return {
          title: "Stock bought",
          value: insLoading ? "—" : rupee(insights.data?.today_purchases ?? 0),
          sub: "New stock today",
        };
      case "stock_value":
        return {
          title: "Stock value",
          value: insLoading ? "—" : rupee(insights.data?.stock_value ?? 0),
          sub: `${insights.data?.tracked_items ?? 0} items in stock`,
        };
      case "today_waste":
        return {
          title: "Today's waste",
          value: query.isPending || query.isError ? "—" : rupee(query.data?.today.total ?? 0),
          sub: query.data ? `${query.data.today.entries} saved` : "Loading…",
        };
      case "expiring_soon":
        return {
          title: "Expiring soon",
          value: insLoading ? "—" : String(insights.data?.expiring_soon.length ?? 0),
          sub: `Check within ${insights.data?.expiry_alert_days ?? 3} days`,
        };
      case "low_stock":
        return {
          title: "Running low",
          value: insLoading ? "—" : String(insights.data?.low_stock.length ?? 0),
          sub: "Buy more soon",
        };
      case "supplier_due":
        return {
          title: "To pay suppliers",
          value: insLoading ? "—" : rupee(insights.data?.supplier_due ?? 0),
          sub: "Pending supplier bills",
        };
      case "customer_due":
        return {
          title: "To collect",
          value: insLoading ? "—" : rupee(insights.data?.customer_due ?? 0),
          sub: "Pending customer bills",
        };
      case "device_sync":
        return {
          title: "Billing machine",
          value: insLoading ? "—" : `${insights.data?.devices.length ?? 0} connected`,
          sub: insLoading ? "Checking…" : `${insights.data?.queued_jobs ?? 0} waiting`,
        };
      case "best_sellers": {
        const top = insights.data?.best_sellers?.[0];
        return {
          title: "Top selling",
          value: insLoading ? "—" : top ? top.name : "None yet",
          sub: top ? `${top.quantity} ${top.unit} · ${rupee(top.revenue)}` : "No sales today",
        };
      }
      default:
        return null;
    }
  };

  const lowCount = insights.data?.low_stock.length ?? 0;
  const expCount = insights.data?.expiring_soon.length ?? 0;
  const lossCount = insights.data?.below_cost_count ?? 0;
  const marginCount = insights.data?.margin_alerts_count ?? 0;
  const deadCount = insights.data?.dead_stock_count ?? 0;

  return (
    <Page title="Home">
      <View style={s.hero}>
        <Text style={s.heroLabel}>
          {todayISO()}
          {primaryInd ? ` · ${primaryInd.icon} ${primaryInd.name_en}` : ""}
        </Text>
        <Text style={s.heroValue}>{shopName}</Text>
        <Text style={s.heroLabel}>
          Tap a box below to start.
        </Text>
      </View>

      {pending.length > 0 && (
        <Pressable style={s.pending} onPress={() => router.push("/settings")}>
          <Text style={s.pendingText}>
            {pending.length} saved on phone · Tap to upload
          </Text>
        </Pressable>
      )}

      {lowCount > 0 && (
        <Pressable
          style={s.alertBanner}
          onPress={() => router.push({ pathname: "/retail", params: { section: "Suppliers" } })}
        >
          <Text style={s.alertTitle}>
            Low stock: {lowCount} item(s) need restock
          </Text>
          <Text style={s.alertSub}>Tap for auto-restock list &amp; supplier order</Text>
        </Pressable>
      )}

      {expCount > 0 && (
        <Pressable
          style={[
            s.alertBanner,
            (insights.data?.expired_count ?? 0) > 0 && { backgroundColor: "#FEF2F2", borderColor: "#FCA5A5" },
          ]}
          onPress={() => router.push({ pathname: "/reports", params: { tab: "expiry" } })}
        >
          <Text style={[s.alertTitle, (insights.data?.expired_count ?? 0) > 0 && { color: "#991B1B" }]}>
            {(insights.data?.expired_count ?? 0) > 0
              ? `${insights.data?.expired_count} expired batch(es)`
              : `${expCount} batch(es) expiring soon`}
            {` · ${rupee(insights.data?.expiry_risk_value ?? 0)} at risk`}
          </Text>
          <Text style={[s.alertSub, (insights.data?.expired_count ?? 0) > 0 && { color: "#B91C1C" }]}>
            Tap to discount or write off in Reports → Expiry
          </Text>
        </Pressable>
      )}

      {(lossCount > 0 || marginCount > 0 || deadCount > 0) && (
        <Pressable
          style={[s.alertBanner, lossCount > 0 && { backgroundColor: "#FEF2F2", borderColor: "#FCA5A5" }]}
          onPress={() => router.push({ pathname: "/reports", params: { tab: "alerts" } })}
        >
          <Text style={[s.alertTitle, lossCount > 0 && { color: "#991B1B" }]}>
            {lossCount > 0 ? `${lossCount} item(s) selling at a loss` : `${marginCount} low-margin item(s)`}
            {deadCount > 0 ? ` · ${deadCount} dead stock (${rupee(insights.data?.dead_stock_value ?? 0)})` : ""}
          </Text>
          <Text style={[s.alertSub, lossCount > 0 && { color: "#B91C1C" }]}>
            Tap to fix prices in Reports → Margin &amp; Dead
          </Text>
        </Pressable>
      )}

      {(query.isError || insights.isError) && (
        <>
          <Notice message={errorMessage(query.error ?? insights.error)} />
          <Button
            title="Try again"
            onPress={() => {
              void query.refetch();
              void insights.refetch();
            }}
          />
        </>
      )}

      <Heading>What do you want to do?</Heading>
      <View style={s.quickRow}>
        <Pressable style={s.quickChip} onPress={() => router.push("/suite")}>
          <Text style={s.quickChipText}>Store Health &amp; Extra Tools →</Text>
        </Pressable>
      </View>
      <View style={s.gridContainer}>
        {[0, 2].map((startIdx) => (
          <View key={startIdx} style={s.gridRow}>
            {actionItems.slice(startIdx, startIdx + 2).map((a, offset) => (
              <ActionTile
                key={a.label}
                icon={a.icon}
                label={a.label}
                detail={a.detail}
                onPress={a.go}
                index={startIdx + offset}
              />
            ))}
          </View>
        ))}
      </View>

      <Heading>Today in your shop</Heading>
      <View style={s.gridContainer}>
        {[0, 2].map((startIdx) => {
          const pair = activeWidgets
            .slice(startIdx, startIdx + 2)
            .map((wKey) => ({ key: wKey, card: renderWidget(wKey) }))
            .filter((x): x is { key: string; card: NonNullable<ReturnType<typeof renderWidget>> } => !!x.card);
          if (!pair.length) return null;
          return (
            <View key={startIdx} style={s.gridRow}>
              {pair.map(({ key, card }) => (
                <View key={key} style={s.statTile}>
                  <Text style={s.statTitle} numberOfLines={1}>{card.title}</Text>
                  <Text style={s.statValue} numberOfLines={1} adjustsFontSizeToFit>{card.value}</Text>
                  <Text style={s.statSub} numberOfLines={1}>{card.sub}</Text>
                </View>
              ))}
              {pair.length === 1 && <View style={{ flex: 1 }} />}
            </View>
          );
        })}
      </View>

      <View style={s.row}>
        <Heading>Recent waste</Heading>
        <LinkText onPress={() => router.navigate("/history")}>See all</LinkText>
      </View>
      {query.isPending ? (
        <View style={s.skeleton} />
      ) : query.data?.recent.length ? (
        query.data.recent.slice(0, 3).map((e) => <EntryCard key={e.id} entry={e} />)
      ) : (
        <Empty
          title="No waste added yet"
          detail="Tap Waste above if any item gets spoiled."
        />
      )}
    </Page>
  );
}

function ActionTile({
  icon,
  label,
  detail,
  onPress,
}: {
  icon: string;
  label: string;
  detail: string;
  onPress: () => void;
  index: number;
}) {
  return (
    <View style={{ flex: 1 }}>
      <Pressable
        accessibilityRole="button"
        onPress={onPress}
        style={({ pressed }) => [s.action, pressed && { opacity: 0.9, transform: [{ scale: 0.98 }] }]}
      >
        <View style={s.iconBadge}>
          <Text style={s.actionIcon}>{icon}</Text>
        </View>
        <Heading>{label}</Heading>
        <Muted>{detail}</Muted>
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  hero: {
    backgroundColor: colors.primary,
    borderRadius: 22,
    padding: 20,
    gap: 8,
  },
  heroLabel: { color: "#E5F0E7", fontSize: 14, fontWeight: "600" },
  heroBadge: { color: "#FFFFFF", fontSize: 13, fontWeight: "700", opacity: 0.92 },
  heroValue: {
    color: colors.white,
    fontSize: 28,
    fontWeight: "800",
    letterSpacing: -0.5,
  },
  pending: { backgroundColor: colors.tint, borderRadius: 12, padding: 14 },
  pendingText: { color: colors.primary, fontWeight: "700" },
  alertBanner: {
    backgroundColor: "#FFF5EA",
    borderColor: "#E8B778",
    borderWidth: 1,
    borderRadius: 12,
    padding: 12,
    gap: 2,
  },
  alertTitle: { color: "#8C4A08", fontWeight: "800", fontSize: 14 },
  alertSub: { color: "#A25E18", fontSize: 12 },
  gridContainer: { gap: 10 },
  gridRow: { flexDirection: "row", gap: 10 },
  action: {
    width: "100%",
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: 18,
    padding: 16,
    gap: 6,
    height: 140,
    justifyContent: "space-between",
  },
  iconBadge: {
    width: 44,
    height: 44,
    borderRadius: 12,
    backgroundColor: colors.tint,
    alignItems: "center",
    justifyContent: "center",
  },
  actionIcon: { fontSize: 22, fontWeight: "800", color: colors.primary },
  statTile: {
    flex: 1,
    minWidth: 0,
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: 16,
    padding: 14,
    minHeight: 108,
    justifyContent: "space-between",
  },
  statTitle: { color: colors.muted, fontSize: 13, fontWeight: "600" },
  statValue: { color: colors.text, fontSize: 22, fontWeight: "800" },
  statSub: { color: colors.muted, fontSize: 12 },
  skeleton: {
    height: 92,
    backgroundColor: colors.tint,
    borderRadius: 16,
  },
  row: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  quickRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 6 },
  quickChip: {
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 10,
    backgroundColor: colors.tint,
  },
  quickChipText: { color: colors.primary, fontWeight: "700", fontSize: 13 },
});
