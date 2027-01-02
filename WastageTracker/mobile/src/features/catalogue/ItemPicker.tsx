import { ProductIcon } from "./ProductIcon";
import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { useSync } from "@/features/offline/SyncProvider";
import { readCache, writeCache } from "@/features/offline/db";
import { useItems } from "./queries";
import { CATEGORIES, type Item } from "./types";
import {
  Chips,
  Empty,
  Heading,
  Loading,
  Muted,
  TextBox,
  errorMessage,
} from "@/components/Toolkit";
import { colors } from "@/theme/tokens";
import { Notice } from "@/components/Notice";
type Props = {
  onSelect: (item: Item) => void;
  selectedIds?: number[];
};
export function ItemPicker({ onSelect, selectedIds = [] }: Props) {
  const { scope } = useSync();
  const [category, setCategory] = useState("vegetable"),
    [search, setSearch] = useState(""),
    [pins, setPins] = useState<number[]>([]),
    [recent, setRecent] = useState<number[]>([]);
  const deferredSearch = useDeferredValue(search);
  const items = useItems();
  useEffect(() => {
    void readCache<number[]>(scope, "pins").then((v) => setPins(v ?? []));
    void readCache<number[]>(scope, "recent").then((v) => setRecent(v ?? []));
  }, [scope]);
  const all = items.data ?? [];
  useEffect(() => {
    if (!all.length) return;
    if (category !== "all" && !all.some((i) => i.category === category)) {
      const firstCat = CATEGORIES.find((c) => all.some((i) => i.category === c.value));
      if (firstCat) setCategory(firstCat.value);
    }
  }, [all.length]);
  const q = deferredSearch.trim().toLocaleLowerCase();
  const visible = useMemo(
    () =>
      all
        .filter((item) =>
          q
            ? [item.name_en, item.name_ta, item.code ?? "", item.barcode ?? ""].some((n) =>
                n.toLocaleLowerCase().includes(q),
              )
            : category === "all" || item.category === category,
        )
        .sort(
          (a, b) =>
            Number(pins.includes(b.id)) - Number(pins.includes(a.id)) ||
            b.frequency - a.frequency ||
            a.name_en.localeCompare(b.name_en),
        ),
    [all, q, category, pins],
  );
  const frequent = useMemo(
    () =>
      all
        .filter((i) => i.frequency > 0 && i.is_active)
        .sort((a, b) => b.frequency - a.frequency)
        .slice(0, 6),
    [all],
  );
  const picked = (item: Item) => {
    const next = [item.id, ...recent.filter((id) => id !== item.id)].slice(
      0,
      4,
    );
    setRecent(next);
    void writeCache(scope, "recent", next);
    onSelect(item);
  };
  const toggle = (item: Item) => {
    const next = pins.includes(item.id)
      ? pins.filter((id) => id !== item.id)
      : [...pins, item.id];
    setPins(next);
    void writeCache(scope, "pins", next);
  };
  const tile = (item: Item) => {
    const isSelected = selectedIds.includes(item.id);
    return (
      <View style={[s.tile, isSelected && s.tileSelected]}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={(isSelected ? "Remove " : "Select ") + item.name_en}
          onPress={() => picked(item)}
        >
          <View style={{ alignItems: "center" }}>
            <ProductIcon name={item.name_en} category={item.category} iconKey={item.icon_key} photoUrl={item.photo_url} size={88} />
          </View>
          <Text style={s.name} numberOfLines={2}>
            {item.name_en}
          </Text>
          <Text style={s.tamil} numberOfLines={1}>
            {item.name_ta || " "}
          </Text>
          <Text style={[s.price, isSelected && s.selectedLabel]}>
            {isSelected ? "✓ Selected (tap to remove)" : "Tap to pick"}
          </Text>
        </Pressable>
        <View style={s.actions}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={
              pins.includes(item.id)
                ? "Unpin " + item.name_en
                : "Pin " + item.name_en
            }
            onPress={() => toggle(item)}
            style={s.pin}
          >
            <Text style={{ fontSize: 21, color: colors.primary }}>
              {pins.includes(item.id) ? "★" : "☆"}
            </Text>
          </Pressable>
        </View>
      </View>
    );
  };
  return (
    <FlatList
      data={visible}
      numColumns={2}
      keyExtractor={(i) => String(i.id)}
      renderItem={({ item }) => tile(item)}
      columnWrapperStyle={{ gap: 10 }}
      contentContainerStyle={{ padding: 16, gap: 10, paddingBottom: 36 }}
      keyboardShouldPersistTaps="handled"
      ListHeaderComponent={
        <View style={{ gap: 14, marginBottom: 4 }}>
          <TextBox
            value={search}
            onChangeText={setSearch}
            placeholder="Search name or தமிழ்"
            accessibilityLabel="Search items"
          />
          <Chips
            options={[
              { value: "all", label: "All" },
              ...CATEGORIES.filter((c) => all.some((i) => i.category === c.value)).map((c) => ({
                value: c.value,
                label: c.label,
              })),
            ]}
            value={category}
            onChange={(v) => {
              setCategory(v);
              setSearch("");
            }}
          />
          {!q && frequent.length > 0 && (
            <>
              <Heading>Often used</Heading>
              <View style={s.row}>
                {frequent.map((i) => {
                  const isSelected = selectedIds.includes(i.id);
                  return (
                    <Pressable
                      key={i.id}
                      style={[s.quick, isSelected && s.quickSelected]}
                      onPress={() => picked(i)}
                    >
                      <ProductIcon name={i.name_en} category={i.category} iconKey={i.icon_key} photoUrl={i.photo_url} size={28} /><Text style={[s.quickText, isSelected && s.quickSelectedText]}>{isSelected ? "✓ " : ""}{i.name_en}<Text style={[s.tamil, isSelected && { color: "#E5F0E7" }]}> {i.name_ta}</Text></Text>
                    </Pressable>
                  );
                })}
              </View>
            </>
          )}
          {!q &&
            recent.some((id) =>
              all.some((i) => i.id === id && i.is_active),
            ) && (
              <>
                <Heading>Recent</Heading>
                <View style={s.row}>
                  {recent
                    .map((id) => all.find((i) => i.id === id && i.is_active))
                    .filter((i): i is Item => !!i)
                    .slice(0, 4)
                    .map((i) => {
                      const isSelected = selectedIds.includes(i.id);
                      return (
                        <Pressable
                          key={i.id}
                          style={[s.quick, isSelected && s.quickSelected]}
                          onPress={() => picked(i)}
                        >
                          <ProductIcon name={i.name_en} category={i.category} iconKey={i.icon_key} photoUrl={i.photo_url} size={28} /><Text style={[s.quickText, isSelected && s.quickSelectedText]}>{isSelected ? "✓ " : ""}{i.name_en}<Text style={[s.tamil, isSelected && { color: "#E5F0E7" }]}> {i.name_ta}</Text></Text>
                        </Pressable>
                      );
                    })}
                </View>
              </>
            )}
          {!!items.isPending && <Loading />}
          {!!items.isError && <Notice message={errorMessage(items.error)} />}
        </View>
      }
      ListEmptyComponent={
        !items.isPending && !items.isError ? (
          <Empty
            title="No items found"
            detail="Try a different name or category."
          />
        ) : undefined
      }
      refreshing={items.isFetching && !items.isPending}
      onRefresh={() => void items.refetch()}
    />
  );
}
const s = StyleSheet.create({
  tile: {
    flex: 1,
    maxWidth: "49%",
    minWidth: 0,
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: 15,
    padding: 10,
    gap: 4,
  },
  tileSelected: {
    borderColor: colors.primary,
    borderWidth: 2,
    backgroundColor: colors.tint,
  },
  selectedLabel: {
    color: colors.primary,
    fontWeight: "700",
  },
  quickSelected: {
    backgroundColor: colors.primary,
  },
  quickSelectedText: {
    color: colors.white,
  },
  name: { fontSize: 16, fontWeight: "700", color: colors.text, marginTop: 7 },
  tamil: { fontSize: 13, color: colors.muted, marginTop: 2 },
  price: {
    fontSize: 13,
    color: colors.primary,
    fontWeight: "600",
    marginTop: 6,
  },
  actions: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  pin: {
    minHeight: 40,
    minWidth: 40,
    justifyContent: "center",
    alignItems: "center",
  },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  quick: {
    flexDirection: "row", alignItems: "center", gap: 6,
    maxWidth: "100%",
    paddingHorizontal: 13,
    paddingVertical: 10,
    borderRadius: 22,
    backgroundColor: colors.tint,
  },
  quickText: { color: colors.primary, fontWeight: "600", fontSize: 13, flexShrink: 1 },
});
