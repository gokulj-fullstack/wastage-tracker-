import { ProductIcon } from "@/features/catalogue/ProductIcon";
import { Pressable, StyleSheet, Text, View } from "react-native";
import {
  Card,
  Photo,
  Muted,
  rupee,
  dateLabel,
  LinkText,
} from "@/components/Toolkit";
import { colors } from "@/theme/tokens";
import type { Entry } from "./types";
export function EntryCard({
  entry,
  onPhoto,
  onDelete,
}: {
  entry: Entry;
  onPhoto?: (uri: string) => void;
  onDelete?: () => void;
}) {
  return (
    <Card>
      <View style={s.row}>
        <ProductIcon
          name={entry.item_name}
          category={entry.item_category ?? "vegetable"}
          iconKey={entry.item_icon_key}
          photoUrl={entry.item_photo_url}
          size={52}
        />
        {entry.photo_url && (
          <Pressable
            onPress={() => onPhoto?.(entry.photo_url!)}
            accessibilityLabel="View proof photo"
          >
            <Photo
              uri={entry.photo_url}
              label={entry.item_name}
              style={{ width: 68, height: 68 }}
            />
          </Pressable>
        )}
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={s.title}>{entry.item_name}</Text>
          <Muted>{entry.type_name}</Muted>
          <Muted>
            {Number(entry.weight_kg)} {entry.unit === "piece" ? "pcs" : entry.unit} ·{" "}
            {entry.staff_name}
          </Muted>
        </View>
        <Text style={s.cost}>{rupee(entry.total_cost)}</Text>
      </View>
      <View style={s.row}>
        <Muted>{dateLabel(entry.created_at)}</Muted>
        <Text style={s.source}>
          {entry.corrected
            ? "OCR corrected"
            : entry.weight_source === "ocr_confirmed"
              ? "OCR confirmed"
              : entry.photo_url
                ? "Manual + photo"
                : "Manual"}
        </Text>
      </View>
      {entry.corrected && (
        <Muted>
          Read {entry.weight_ocr_kg} kg → confirmed {entry.weight_kg} kg
        </Muted>
      )}
      {!!onDelete && <LinkText onPress={onDelete}>Delete entry</LinkText>}
    </Card>
  );
}
const s = StyleSheet.create({
  row: {
    flexDirection: "row",
    gap: 10,
    alignItems: "center",
    justifyContent: "space-between",
  },
  title: { fontSize: 16, fontWeight: "700", color: colors.text },
  cost: { fontSize: 17, fontWeight: "800", color: colors.text },
  source: {
    fontSize: 12,
    color: colors.primary,
    fontWeight: "600",
    flexShrink: 1,
    textAlign: "right",
  },
});
