import { useState } from "react";
import {
  Modal,
  Pressable,
  StyleSheet,
  Text,
  View,
  FlatList,
} from "react-native";
import { useItems, useTypes } from "@/features/catalogue/queries";
import { Button } from "@/components/Button";
import { Card, Chips, Label, TextBox, todayISO } from "@/components/Toolkit";
import { colors } from "@/theme/tokens";
export type Filters = {
  date_from: string;
  date_to: string;
  item: string;
  type: string;
};
export function initialFilters(): Filters {
  const to = todayISO();
  return { date_from: to.slice(0, 8) + "01", date_to: to, item: "", type: "" };
}
export function filterQuery(filters: Filters) {
  return new URLSearchParams(
    Object.entries(filters).filter(([, v]) => !!v),
  ).toString();
}
const dateOffset = (n: number) => {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0"),
  ].join("-");
};
export function FiltersPanel({
  value,
  onApply,
}: {
  value: Filters;
  onApply: (value: Filters) => void;
}) {
  const [draft, setDraft] = useState(value),
    [preset, setPreset] = useState("month"),
    [picker, setPicker] = useState<"item" | "type" | null>(null),
    [query, setQuery] = useState("");
  const items = useItems(true),
    types = useTypes();
  const options =
    picker === "item"
      ? (items.data ?? []).map((i) => ({
          value: String(i.id),
          label: i.name_en + " · " + i.name_ta,
        }))
      : (types.data ?? []).map((t) => ({ value: String(t.id), label: t.name }));
  const selectPreset = (v: string) => {
    setPreset(v);
    const to = todayISO();
    const next: Filters = {
      ...draft,
      date_from:
        v === "today"
          ? to
          : v === "week"
            ? dateOffset(-6)
            : v === "month"
              ? to.slice(0, 8) + "01"
              : draft.date_from,
      date_to: to,
    };
    setDraft(next);
    if (v !== "custom") onApply(next);
  };
  const valid =
    /^\d{4}-\d{2}-\d{2}$/.test(draft.date_from) &&
    /^\d{4}-\d{2}-\d{2}$/.test(draft.date_to) &&
    draft.date_from <= draft.date_to;
  return (
    <Card>
      <Chips
        options={[
          { value: "today", label: "Today" },
          { value: "week", label: "7 days" },
          { value: "month", label: "This month" },
          { value: "custom", label: "Dates" },
        ]}
        value={preset}
        onChange={selectPreset}
      />
      {preset === "custom" && (
        <>
          <Label>From (YYYY-MM-DD)</Label>
          <TextBox
            value={draft.date_from}
            onChangeText={(v) => setDraft((p) => ({ ...p, date_from: v }))}
          />
          <Label>To (YYYY-MM-DD)</Label>
          <TextBox
            value={draft.date_to}
            onChangeText={(v) => setDraft((p) => ({ ...p, date_to: v }))}
          />
        </>
      )}
      <View style={{ flexDirection: "row", gap: 8 }}>
        <Pressable
          style={s.filter}
          onPress={() => {
            setQuery("");
            setPicker("item");
          }}
        >
          <Text numberOfLines={1} style={s.filterText}>
            {items.data?.find((i) => String(i.id) === draft.item)?.name_en ??
              "All items"}{" "}
            ▾
          </Text>
        </Pressable>
        <Pressable
          style={s.filter}
          onPress={() => {
            setQuery("");
            setPicker("type");
          }}
        >
          <Text numberOfLines={1} style={s.filterText}>
            {types.data?.find((t) => String(t.id) === draft.type)?.name ??
              "All types"}{" "}
            ▾
          </Text>
        </Pressable>
      </View>
      <Button
        title="Show"
        onPress={() => onApply(draft)}
        disabled={!valid}
      />
      <Modal
        visible={!!picker}
        transparent
        animationType="slide"
        onRequestClose={() => setPicker(null)}
      >
        <View style={s.overlay}>
          <View style={s.modal}>
            <Text style={s.title}>
              Select {picker === "item" ? "item" : "type"}
            </Text>
            <TextBox
              placeholder="Search"
              value={query}
              onChangeText={setQuery}
            />
            <FlatList
              data={[
                { value: "", label: "All" },
                ...options.filter((o) =>
                  o.label.toLowerCase().includes(query.toLowerCase()),
                ),
              ]}
              keyExtractor={(o) => o.value}
              renderItem={({ item }) => (
                <Pressable
                  onPress={() => {
                    if (picker) {
                      const next = { ...draft, [picker]: item.value };
                      setDraft(next);
                      if (/^\d{4}-\d{2}-\d{2}$/.test(next.date_from) && /^\d{4}-\d{2}-\d{2}$/.test(next.date_to) && next.date_from <= next.date_to) {
                        onApply(next);
                      }
                    }
                    setPicker(null);
                  }}
                  style={s.option}
                >
                  <Text style={s.filterText}>{item.label}</Text>
                </Pressable>
              )}
            />
            <Button
              title="Close"
              variant="secondary"
              onPress={() => setPicker(null)}
            />
          </View>
        </View>
      </Modal>
    </Card>
  );
}
const s = StyleSheet.create({
  filter: {
    flex: 1,
    minWidth: 0,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    padding: 12,
    minHeight: 46,
    justifyContent: "center",
  },
  filterText: { color: colors.text, fontSize: 14, fontWeight: "600" },
  overlay: { flex: 1, backgroundColor: "#0008", justifyContent: "flex-end" },
  modal: {
    backgroundColor: colors.surface,
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    maxHeight: "80%",
    minHeight: "50%",
    padding: 20,
    gap: 12,
  },
  title: { fontSize: 23, fontWeight: "800", color: colors.text },
  option: {
    paddingVertical: 14,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
});
