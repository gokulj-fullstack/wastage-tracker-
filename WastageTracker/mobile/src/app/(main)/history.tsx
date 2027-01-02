import { useCallback, useState } from "react";
import { Modal, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import {
  Page,
  Card,
  SectionNav,
  Empty,
  Heading,
  Loading,
  Muted,
  Photo,
  rupee,
  errorMessage,
  confirmAction,
} from "@/components/Toolkit";
import { Notice } from "@/components/Notice";
import { Button } from "@/components/Button";
import {
  FiltersPanel,
  filterQuery,
  initialFilters,
} from "@/features/reports/Filters";
import { EntryCard } from "@/features/wastage/EntryCard";
import type { Entry, Page as PageData } from "@/features/wastage/types";
import { colors } from "@/theme/tokens";
export default function History() {
  const { state, api } = useAuth(),
    { scope } = useSync(),
    qc = useQueryClient();
  const [filters, setFilters] = useState(initialFilters),
    [mode, setMode] = useState("list"),
    [showFilters, setShowFilters] = useState(false),
    [photo, setPhoto] = useState<string | null>(null),
    [error, setError] = useState("");
  const query = useInfiniteQuery({
    queryKey: [scope, "history", filters, mode],
    initialPageParam: 1,
    queryFn: ({ pageParam }) =>
      api<PageData<Entry>>(
        "/wastage/?" +
          filterQuery(filters) +
          "&page=" +
          pageParam +
          (mode === "gallery" ? "&photo=1" : ""),
      ),
    getNextPageParam: (last, all) => (last.next ? all.length + 1 : undefined),
    retry: false,
  });
  const entries = query.data?.pages.flatMap((p) => p.results) ?? [];
  useFocusEffect(
    useCallback(() => {
      void query.refetch();
      const timer = setInterval(() => {
        void query.refetch();
      }, 10000);
      return () => clearInterval(timer);
    }, [scope, filters, mode]),
  );
  const owner = state.status === "ready" && state.user.role === "owner";
  const remove = (entry: Entry) =>
    confirmAction(
      "Delete wastage?",
      "This removes the entry and its cost from reports.",
      "Delete",
      () => {
        void api("/wastage/" + entry.id + "/", { method: "DELETE" })
          .then(() => qc.invalidateQueries({ queryKey: [scope] }))
          .catch((e) => setError(errorMessage(e)));
      },
      true,
    );
  return (
    <Page title="Past waste" back>
      <SectionNav
        options={[
          { label: "List", value: "list" },
          { label: "Photos", value: "gallery" },
        ]}
        value={mode}
        onChange={setMode}
      />
      <Button
        title={showFilters ? "Hide filter" : "Filter dates"}
        variant="secondary"
        onPress={() => setShowFilters((v) => !v)}
      />
      {showFilters && (
        <FiltersPanel
          value={filters}
          onApply={(v) => {
            setFilters(v);
            setShowFilters(false);
          }}
        />
      )}
      <Muted>
        {filters.date_from} – {filters.date_to}
        {!owner ? " · Your recent entries only" : ""}
      </Muted>
      {!!error && <Notice message={error} />}
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <>
          <Notice message={errorMessage(query.error)} />
          <Button title="Retry" onPress={() => void query.refetch()} />
        </>
      ) : entries.length === 0 ? (
        <Empty
          title="No wastage recorded"
          detail="Try another date or record a new entry."
        />
      ) : mode === "list" ? (
        entries.map((entry) => (
          <EntryCard
            key={entry.id}
            entry={entry}
            onPhoto={setPhoto}
            onDelete={owner ? () => remove(entry) : undefined}
          />
        ))
      ) : (
        <View style={s.grid}>
          {entries
            .filter((e) => e.photo_url)
            .map((e) => (
              <Pressable
                key={e.id}
                onPress={() => setPhoto(e.photo_url)}
                style={s.tile}
              >
                <Photo
                  uri={e.photo_url}
                  label={e.item_name}
                  style={{ height: 125 }}
                />
                <Text style={s.name}>{e.item_name}</Text>
                <Muted>{rupee(e.total_cost)}</Muted>
              </Pressable>
            ))}
        </View>
      )}
      {query.hasNextPage && (
        <Button
          title="Load more"
          variant="secondary"
          busy={query.isFetchingNextPage}
          onPress={() => void query.fetchNextPage()}
        />
      )}
      <Modal
        visible={!!photo}
        onRequestClose={() => setPhoto(null)}
        transparent
      >
        <View style={s.overlay}>
          <View
            style={{
              padding: 20,
              gap: 16,
              width: "100%",
              maxWidth: 600,
              alignSelf: "center",
            }}
          >
            <Photo
              uri={photo}
              label="Wastage proof"
              fit="contain"
              style={{ height: 420 }}
            />
            <Button title="Close photo" onPress={() => setPhoto(null)} />
          </View>
        </View>
      </Modal>
    </Page>
  );
}
const s = StyleSheet.create({
  filter: { backgroundColor: colors.tint, padding: 13, borderRadius: 12 },
  filterText: { color: colors.primary, fontWeight: "700" },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  tile: {
    width: "48.5%",
    padding: 10,
    gap: 6,
    backgroundColor: colors.surface,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.border,
  },
  name: { fontWeight: "700", color: colors.text, fontSize: 15 },
  overlay: { flex: 1, backgroundColor: "#000B", justifyContent: "center" },
});
