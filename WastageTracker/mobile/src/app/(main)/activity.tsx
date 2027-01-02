import { useCallback, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { Redirect, useFocusEffect } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import {
  Page,
  Card,
  Heading,
  Muted,
  Chips,
  Loading,
  Empty,
  errorMessage,
} from "@/components/Toolkit";
import { Field } from "@/components/Field";
import { Button } from "@/components/Button";
import { Notice } from "@/components/Notice";
import { colors } from "@/theme/tokens";

type ActivityEvent = {
  id: string;
  category: "prices" | "stock" | "day" | "waste" | "cash";
  title: string;
  detail: string;
  actor_id: number | null;
  actor_name: string;
  actor_role: string;
  timestamp: string;
};

type ActivityResp = {
  count: number;
  actors: { id: number; name: string; role: string }[];
  events: ActivityEvent[];
};

const CAT_BADGE: Record<ActivityEvent["category"], { label: string; bg: string; fg: string }> = {
  prices: { label: "PRICE", bg: "#DBEAFE", fg: "#1E40AF" },
  stock: { label: "STOCK", bg: "#DCFCE7", fg: "#166534" },
  day: { label: "DAY", bg: "#FEF3C7", fg: "#92400E" },
  waste: { label: "WASTE", bg: "#FEE2E2", fg: "#991B1B" },
  cash: { label: "CASH/RET", bg: "#F3E8FF", fg: "#6B21A8" },
};

export default function ActivityScreen() {
  const { state, api } = useAuth();
  const { scope } = useSync();
  const owner = state.status === "ready" && state.user.role === "owner";
  const [category, setCategory] = useState("all");
  const [actorId, setActorId] = useState("");
  const [search, setSearch] = useState("");

  const query = useQuery({
    queryKey: [scope, "shop-activity", category, actorId],
    queryFn: () => {
      const qs = new URLSearchParams({ category });
      if (actorId) qs.set("actor_id", actorId);
      return api<ActivityResp>(`/retail/activity/?${qs.toString()}`);
    },
    enabled: owner,
    retry: false,
  });

  useFocusEffect(
    useCallback(() => {
      if (owner) void query.refetch();
    }, [owner, scope, category, actorId]),
  );

  if (!owner) return <Redirect href="/add" />;

  const q = search.trim().toLowerCase();
  const visible = (query.data?.events ?? []).filter(
    (e) =>
      !q ||
      e.title.toLowerCase().includes(q) ||
      e.detail.toLowerCase().includes(q) ||
      e.actor_name.toLowerCase().includes(q),
  );

  return (
    <Page title="Activity Log" back>
      <Card>
        <Heading>Shop Audit &amp; Activity Feed</Heading>
        <Muted>
          See every price update, stock adjustment, waste entry, day close/reopen, return, and shop spend.
        </Muted>
        <Chips
          value={category}
          onChange={setCategory}
          options={[
            { value: "all", label: "All" },
            { value: "prices", label: "Prices" },
            { value: "stock", label: "Stock" },
            { value: "day", label: "Day Close" },
            { value: "waste", label: "Waste" },
            { value: "cash", label: "Cash & Returns" },
          ]}
        />
        {!!query.data?.actors?.length && (
          <>
            <Muted>Filter by Owner / Staff</Muted>
            <Chips
              value={actorId}
              onChange={setActorId}
              options={[
                { value: "", label: "Everyone" },
                ...query.data.actors.map((a) => ({
                  value: String(a.id),
                  label: `${a.name} (${a.role})`,
                })),
              ]}
            />
          </>
        )}
        <Field
          label="Search activity"
          value={search}
          onChangeText={setSearch}
          placeholder="Item, reason, or staff name"
        />
        <Button
          title="Refresh"
          variant="secondary"
          busy={query.isFetching}
          onPress={() => void query.refetch()}
        />
      </Card>

      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <Notice message={errorMessage(query.error)} />
      ) : visible.length === 0 ? (
        <Empty title="No matching activity" detail="Try another filter or date." />
      ) : (
        visible.map((ev) => {
          const badge = CAT_BADGE[ev.category] ?? CAT_BADGE.stock;
          return (
            <Card key={ev.id}>
              <View style={s.row}>
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Heading>{ev.title}</Heading>
                  <Muted>{ev.detail}</Muted>
                </View>
                <View style={[s.badge, { backgroundColor: badge.bg }]}>
                  <Text style={[s.badgeText, { color: badge.fg }]}>{badge.label}</Text>
                </View>
              </View>
              <Text style={s.meta}>
                {ev.actor_name} ({ev.actor_role}) · {new Date(ev.timestamp).toLocaleString()}
              </Text>
            </Card>
          );
        })
      )}
    </Page>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", alignItems: "flex-start", gap: 8 },
  badge: { paddingHorizontal: 8, paddingVertical: 4, borderRadius: 8, flexShrink: 0 },
  badgeText: { fontSize: 11, fontWeight: "800" },
  meta: { fontSize: 12, color: colors.muted, fontWeight: "600" },
});
