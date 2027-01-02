import { useEffect, useState, type ReactNode } from "react";
import {
  ActivityIndicator,
  Alert,
  Image,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  type TextInputProps,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import Animated, {
  FadeInDown,
  LinearTransition,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withSpring,
} from "react-native-reanimated";
import { router } from "expo-router";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import { baseUrl } from "@/lib/api";
import { colors, radius, space } from "@/theme/tokens";
export const rupee = (value: string | number) =>
  "₹" +
  Number(value || 0).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
export const dateLabel = (value: string) =>
  new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
export const todayISO = () => {
  const parts = new Intl.DateTimeFormat("en-CA", {timeZone:"Asia/Kolkata",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());
  const part = (type: string) => parts.find(p=>p.type===type)?.value;
  return [part("year"),part("month"),part("day")].join("-");
};
export const errorMessage = (e: unknown) =>
  e instanceof Error ? e.message : "Something went wrong.";
export function confirmAction(
  title: string,
  message: string,
  confirmLabel: string,
  onConfirm: () => void,
  destructive = false,
) {
  if (Platform.OS === "web") {
    if (typeof window === "undefined" || window.confirm(`${title}\n\n${message}`)) {
      onConfirm();
    }
    return;
  }
  Alert.alert(title, message, [
    { text: "Cancel", style: "cancel" },
    {
      text: confirmLabel,
      style: destructive ? "destructive" : "default",
      onPress: onConfirm,
    },
  ]);
}
export function Page({
  title,
  children,
  scroll = true,
  back = false,
  right,
}: {
  title: string;
  children: ReactNode;
  scroll?: boolean;
  back?: boolean;
  right?: ReactNode;
}) {
  const { state } = useAuth();
  const { pending, syncing } = useSync();
  return (
    <SafeAreaView edges={["top", "left", "right"]} style={s.page}>
      <View style={s.header}>
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={s.shop} numberOfLines={1}>
            {state.status === "ready"
              ? state.user.shop_name
              : "Wastage Tracker"}
          </Text>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
            {back && (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Back"
                onPress={() => router.canGoBack() ? router.back() : router.replace(state.status === "ready" && state.user.role === "owner" ? "/dashboard" : "/add")}
                hitSlop={12}
              >
                <Text style={s.back}>‹</Text>
              </Pressable>
            )}
            <Text accessibilityRole="header" style={s.title}>
              {title}
            </Text>
          </View>
        </View>
        {right ?? null}
      </View>
      {(pending.length > 0 || (state.status === "ready" && state.offline)) && (
        <Pressable style={s.sync} onPress={() => router.push("/settings")}>
              <Text style={s.syncText}>
            {syncing
              ? "Uploading saved items…"
              : pending.length
                ? `${pending.length} waiting to upload • tap`
                : "No internet • saved items ready"}
          </Text>
        </Pressable>
      )}
      {scroll ? (
        <KeyboardAvoidingView style={{flex:1}} behavior={Platform.OS === "ios" ? "padding" : undefined}><ScrollView
          keyboardShouldPersistTaps="handled"
          contentContainerStyle={s.content}
        >
          {children}
        </ScrollView></KeyboardAvoidingView>
      ) : (
        <View style={{ flex: 1 }}>{children}</View>
      )}
    </SafeAreaView>
  );
}
export function Card({ children }: { children: ReactNode }) {
  const reduced = useReducedMotion();
  return (
    <Animated.View
      entering={reduced ? undefined : FadeInDown.duration(220).springify().damping(20).stiffness(240)}
      layout={reduced ? undefined : LinearTransition.springify().damping(22).stiffness(220)}
      style={s.card}
    >
      {children}
    </Animated.View>
  );
}
export function Heading({ children }: { children: ReactNode }) {
  return <Text style={s.heading}>{children}</Text>;
}
export function Muted({ children }: { children: ReactNode }) {
  return <Text style={s.muted}>{children}</Text>;
}
export function Label({ children }: { children: ReactNode }) {
  return <Text style={s.label}>{children}</Text>;
}
export function Value({ children }: { children: ReactNode }) {
  return <Text style={s.value}>{children}</Text>;
}
function SpringChip({
  label,
  selected,
  onPress,
}: {
  label: string;
  selected: boolean;
  onPress: () => void;
}) {
  const reduced = useReducedMotion();
  const scale = useSharedValue(1);
  const anim = useAnimatedStyle(() => ({ transform: [{ scale: scale.value }] }));
  return (
    <Animated.View style={anim}>
      <Pressable
        onPress={onPress}
        onPressIn={() => {
          if (!reduced) scale.value = withSpring(0.95, { damping: 18, stiffness: 360 });
        }}
        onPressOut={() => {
          scale.value = withSpring(1, { damping: 18, stiffness: 360 });
        }}
        accessibilityRole="button"
        accessibilityState={{ selected }}
        style={[s.chip, selected && s.selected]}
      >
        <Text style={[s.chipText, selected && s.selectedText]}>{label}</Text>
      </Pressable>
    </Animated.View>
  );
}
export function Chips({
  options,
  value,
  onChange,
}: {
  options: { value: string; label: string }[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <View style={s.chips}>
      {options.map((o) => (
        <SpringChip
          key={o.value}
          label={o.label}
          selected={o.value === value}
          onPress={() => onChange(o.value)}
        />
      ))}
    </View>
  );
}
function SegTab({
  label,
  active,
  onPress,
}: {
  label: string;
  active: boolean;
  onPress: () => void;
}) {
  const reduced = useReducedMotion();
  const scale = useSharedValue(1);
  const anim = useAnimatedStyle(() => ({ transform: [{ scale: scale.value }], flex: 1, minWidth: 0 }));
  return (
    <Animated.View style={anim}>
      <Pressable
        accessibilityRole="tab"
        accessibilityState={{ selected: active }}
        onPress={onPress}
        onPressIn={() => {
          if (!reduced) scale.value = withSpring(0.96, { damping: 20, stiffness: 380 });
        }}
        onPressOut={() => {
          scale.value = withSpring(1, { damping: 20, stiffness: 380 });
        }}
        style={[s.segItem, active && s.segActive]}
      >
        <Text
          numberOfLines={1}
          adjustsFontSizeToFit
          minimumFontScale={0.75}
          style={[s.segText, active && s.segTextActive]}
        >
          {label}
        </Text>
      </Pressable>
    </Animated.View>
  );
}
export function SectionNav({options,value,onChange}:{options:{value:string;label:string}[];value:string;onChange:(value:string)=>void}) {
  return (
    <View style={s.segBar}>
      {options.map((o) => (
        <SegTab
          key={o.value}
          label={o.label}
          active={value === o.value}
          onPress={() => onChange(o.value)}
        />
      ))}
    </View>
  );
}
export function TextBox(props: TextInputProps) {
  return (
    <TextInput
      {...props}
      style={[
        s.input,
        Platform.OS === "web" && ({ outlineStyle: "none", outlineWidth: 0 } as object),
        props.style,
      ]}
      placeholderTextColor={colors.muted}
    />
  );
}
export function Empty({ title, detail }: { title: string; detail?: string }) {
  return (
    <Card>
      <Text style={s.heading}>{title}</Text>
      {!!detail && <Muted>{detail}</Muted>}
    </Card>
  );
}
export function Loading() {
  return (
    <ActivityIndicator
      color={colors.primary}
      size="large"
      style={{ padding: 32 }}
    />
  );
}
export function LinkText({
  children,
  onPress,
}: {
  children: ReactNode;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={{ minHeight: 40, justifyContent: "center" }}
    >
      <Text style={s.link}>{children}</Text>
    </Pressable>
  );
}
export function Photo({
  uri,
  label,
  style,
  fit = "cover",
}: {
  uri: string | null | undefined;
  label: string;
  style?: object;
  fit?: "cover" | "contain";
}) {
  const { access } = useAuth();
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [uri, access]);
  let headers: Record<string, string> | undefined;
  try {
    if (uri && access && uri.startsWith(baseUrl() + "/photos/"))
      headers = { Authorization: "Bearer " + access };
  } catch {}
  return (
    <View style={[s.photo, style]}>
      {uri && !failed ? (
        <Image
          onError={() => setFailed(true)}
          accessibilityLabel={label}
          source={{ uri, ...(headers ? { headers } : {}) }}
          resizeMode={fit}
          style={StyleSheet.absoluteFill}
        />
      ) : (
        <Text style={s.placeholder}>{label.slice(0, 2).toUpperCase()}</Text>
      )}
    </View>
  );
}
const s = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.background },
  header: {
    paddingHorizontal: 20,
    paddingTop: 12,
    paddingBottom: 16,
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
  },
  shop: { color: colors.muted, fontSize: 13, fontWeight: "600" },
  title: {
    fontSize: 29,
    fontWeight: "800",
    color: colors.text,
    letterSpacing: -0.7,
    flexShrink: 1,
  },
  settings: {
    backgroundColor: colors.tint,
    borderRadius: 12,
    minHeight: 44,
    paddingHorizontal: 15,
    justifyContent: "center",
  },
  settingsText: { color: colors.primary, fontWeight: "700", fontSize: 14 },
  back: {
    fontSize: 32,
    fontWeight: "700",
    color: colors.primary,
    lineHeight: 32,
  },
  sync: {
    paddingVertical: 8,
    paddingHorizontal: 20,
    backgroundColor: colors.tint,
  },
  syncText: { color: colors.primary, fontWeight: "600", fontSize: 13 },
  content: { padding: 16, paddingBottom: 32, gap: 16, width:"100%", maxWidth:760, alignSelf:"center" },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.card,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 16,
    gap: 12,
  },
  heading: { fontSize: 18, fontWeight: "700", color: colors.text },
  muted: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  label: { fontSize: 14, fontWeight: "600", color: colors.text },
  value: { fontSize: 27, fontWeight: "800", color: colors.text },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8, paddingVertical: 3, alignItems: "center" },
  chip: {
    borderRadius: 22,
    minHeight: 40,
    paddingHorizontal: 14,
    paddingVertical: 8,
    maxWidth: "100%",
    justifyContent: "center",
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  selected: { backgroundColor: colors.primary, borderColor: colors.primary },
  segBar: {
    flexDirection: "row",
    backgroundColor: colors.tint,
    borderRadius: 14,
    padding: 4,
    gap: 4,
    borderWidth: 1,
    borderColor: colors.border,
  },
  segItem: {
    flex: 1,
    minWidth: 0,
    minHeight: 44,
    borderRadius: 10,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 4,
  },
  segActive: {
    backgroundColor: colors.primary,
  },
  segText: {
    fontSize: 14,
    fontWeight: "600",
    color: colors.text,
    textAlign: "center",
  },
  segTextActive: {
    color: colors.white,
    fontWeight: "700",
  },
  chipText: { fontWeight: "600", fontSize: 14, color: colors.text, flexShrink: 1 },
  selectedText: { color: colors.white },
  input: {
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    minHeight: 49,
    paddingHorizontal: 14,
    paddingVertical: 10,
    fontSize: 16,
    color: colors.text,
  },
  photo: {
    backgroundColor: colors.tint,
    borderRadius: 12,
    height: 104,
    justifyContent: "center",
    alignItems: "center",
    overflow: "hidden",
  },
  placeholder: { fontSize: 25, fontWeight: "800", color: colors.primary },
  link: { color: colors.primary, fontSize: 14, fontWeight: "700" },
});
