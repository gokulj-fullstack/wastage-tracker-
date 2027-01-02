import { Pressable, StyleSheet, Text, View } from "react-native";
import { INDUSTRY_OPTIONS, type IndustryOption } from "@/features/industries/industryData";
import { colors } from "@/theme/tokens";

export function IndustrySelector({
  selected,
  onChange,
  options = INDUSTRY_OPTIONS,
  multiple = false,
}: {
  selected: string[];
  onChange: (next: string[]) => void;
  options?: IndustryOption[];
  multiple?: boolean;
}) {
  const toggle = (code: string) => {
    if (!multiple) {
      onChange([code]);
      return;
    }
    if (selected.includes(code)) {
      onChange(selected.filter((c) => c !== code));
    } else {
      onChange([...selected, code]);
    }
  };

  return (
    <View style={s.grid}>
      {options.map((ind) => {
        const active = selected.includes(ind.code);
        return (
          <Pressable
            key={ind.code}
            accessibilityRole="checkbox"
            accessibilityState={{ checked: active }}
            onPress={() => toggle(ind.code)}
            style={[s.card, active && s.cardActive]}
          >
            <View style={s.topRow}>
              <Text style={s.icon}>{ind.icon}</Text>
              <View style={[s.check, active && s.checkActive]}>
                {active ? <Text style={s.tick}>✓</Text> : null}
              </View>
            </View>
            <Text style={s.en} numberOfLines={2}>
              {ind.name_en}
            </Text>
            <Text style={s.ta} numberOfLines={1}>
              {ind.name_ta}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  card: {
    width: "47%",
    minWidth: 0,
    flexGrow: 1,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 14,
    padding: 12,
    gap: 4,
  },
  cardActive: {
    borderColor: colors.primary,
    borderWidth: 2,
    backgroundColor: colors.tint,
  },
  topRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  icon: { fontSize: 22 },
  check: {
    width: 22,
    height: 22,
    borderRadius: 6,
    borderWidth: 1.5,
    borderColor: colors.primary,
    backgroundColor: colors.white,
    alignItems: "center",
    justifyContent: "center",
  },
  checkActive: { backgroundColor: colors.primary },
  tick: { color: colors.white, fontWeight: "900", fontSize: 13 },
  en: { fontSize: 14, fontWeight: "700", color: colors.text, marginTop: 2 },
  ta: { fontSize: 12, color: colors.muted },
});
