import { StyleSheet, Text, View } from "react-native";
import { colors, radius, space } from "@/theme/tokens";

export function Notice({ message }: { message: string }) {
  return (
    <View style={styles.box}>
      <Text accessibilityLiveRegion="polite" style={styles.message}>
        {message}
      </Text>
    </View>
  );
}
const styles = StyleSheet.create({
  box: {
    backgroundColor: colors.dangerBg,
    padding: space.md,
    borderRadius: radius.small,
  },
  message: { color: colors.danger, fontSize: 14, lineHeight: 21 },
});
