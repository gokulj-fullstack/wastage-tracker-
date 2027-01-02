import { ActivityIndicator, Pressable, StyleSheet, Text } from "react-native";
import Animated, { useAnimatedStyle, useReducedMotion, useSharedValue, withSpring } from "react-native-reanimated";
import { colors, radius } from "@/theme/tokens";

type Props = {
  title: string;
  onPress: () => void;
  busy?: boolean;
  disabled?: boolean;
  variant?: "primary" | "secondary";
  compact?: boolean;
  testID?: string;
};

export function Button({
  title,
  onPress,
  busy,
  disabled,
  variant = "primary",
  compact = false,
  testID,
}: Props) {
  const secondary = variant === "secondary";
  const reducedMotion = useReducedMotion();
  const scale = useSharedValue(1);
  const animated = useAnimatedStyle(() => ({ transform: [{ scale: scale.value }] }));
  return (
    <Animated.View style={[animated, compact && styles.compactWrap]}><Pressable
      accessibilityRole="button"
      accessibilityLabel={title}
      accessibilityState={{ disabled: !!disabled || !!busy, busy: !!busy }}
      testID={testID}
      onPress={onPress}
      onPressIn={() => { if (!reducedMotion) scale.value = withSpring(0.97, { damping: 20, stiffness: 400 }); }}
      onPressOut={() => { scale.value = withSpring(1, { damping: 20, stiffness: 400 }); }}
      disabled={disabled || busy}
      style={({ pressed }) => [
        styles.button,
        compact && styles.compactButton,
        secondary && styles.secondary,
        pressed && !secondary && styles.pressed,
        pressed && secondary && styles.secondaryPressed,
        (disabled || busy) && styles.disabled,
      ]}
    >
      {!!busy && <ActivityIndicator size="small" color={secondary ? colors.primary : colors.white} />}
      {(
        <Text style={[styles.title, compact && styles.compactTitle, secondary && styles.secondaryTitle]}>
          {title}
        </Text>
      )}
    </Pressable></Animated.View>
  );
}
const styles = StyleSheet.create({
  button: {
    minHeight: 56,
    width: "100%",
    backgroundColor: colors.primary,
    borderRadius: radius.field,
    justifyContent: "center",
    alignItems: "center",
    padding: 14,
    flexDirection:"row", gap:8, flexWrap:"wrap",
  },
  pressed: { backgroundColor: colors.primaryPressed },
  disabled: { opacity: 0.68 },
  secondary: {
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  secondaryPressed: { backgroundColor: colors.tint },
  title: { fontSize: 16, textAlign:"center", fontWeight: "700", color: colors.white },
  compactWrap: { alignSelf: "flex-start", flexShrink: 0 },
  compactButton: { minHeight: 40, width: undefined, paddingHorizontal: 14, paddingVertical: 8 },
  compactTitle: { fontSize: 14 },
  secondaryTitle: { color: colors.primary },
});
