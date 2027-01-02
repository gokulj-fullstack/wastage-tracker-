import { useState } from "react";
import {
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
  type TextInputProps,
} from "react-native";
import { colors, radius, space } from "@/theme/tokens";

type Props = TextInputProps & {
  label: string;
  error?: string;
  password?: boolean;
};
export function Field({ label, error, password, style, ...input }: Props) {
  const [focused, setFocused] = useState(false);
  const [visible, setVisible] = useState(false);
  return (
    <View style={styles.group}>
      <Text style={styles.label}>{label}</Text>
      <View
        style={[
          styles.frame,
          focused && styles.focused,
          !!error && styles.invalid,
        ]}
      >
        <TextInput
          {...input}
          accessibilityLabel={label}
          style={[
            styles.input,
            Platform.OS === "web" && ({ outlineStyle: "none", outlineWidth: 0 } as object),
            style,
          ]}
          placeholderTextColor={colors.muted}
          secureTextEntry={password && !visible}
          onFocus={(e) => {
            setFocused(true);
            input.onFocus?.(e);
          }}
          onBlur={(e) => {
            setFocused(false);
            input.onBlur?.(e);
          }}
        />
        {password && (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={visible ? "Hide password" : "Show password"}
            onPress={() => setVisible((current) => !current)}
            style={styles.toggle}
          >
            <Text style={styles.toggleText}>{visible ? "Hide" : "Show"}</Text>
          </Pressable>
        )}
      </View>
      {error ? (
        <Text accessibilityLiveRegion="polite" style={styles.error}>
          {error}
        </Text>
      ) : null}
    </View>
  );
}
const styles = StyleSheet.create({
  group: { gap: space.sm },
  label: { color: colors.text, fontWeight: "600", fontSize: 15 },
  frame: {
    flexDirection: "row",
    alignItems: "center",
    minHeight: 56,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.field,
    backgroundColor: colors.surface,
    paddingHorizontal: 14,
  },
  focused: {
    borderColor: colors.primary,
    borderWidth: 2,
    paddingHorizontal: 13,
  },
  invalid: { borderColor: colors.danger },
  input: {
    flex: 1,
    minWidth: 0,
    fontSize: 17,
    color: colors.text,
    minHeight: 54,
    paddingVertical: 12,
  },
  toggle: {
    minHeight: 48,
    minWidth: 50,
    alignItems: "center",
    justifyContent: "center",
  },
  toggleText: { fontSize: 14, fontWeight: "700", color: colors.primary },
  error: { fontSize: 14, color: colors.danger },
});
