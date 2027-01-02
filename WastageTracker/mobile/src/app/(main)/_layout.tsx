import { Redirect, Tabs } from "expo-router";
import { Text, type ColorValue } from "react-native";
import { useAuth } from "@/features/auth/AuthProvider";
import { SyncProvider } from "@/features/offline/SyncProvider";
import { colors } from "@/theme/tokens";
const symbol =
  (value: string) => (props: { color: ColorValue; size: number }) => (
    <Text
      style={{
        color: props.color ?? colors.muted,
        fontSize: props.size,
        fontWeight: "700",
      }}
    >
      {value}
    </Text>
  );
export default function MainLayout() {
  const { state } = useAuth();
  if (state.status !== "ready") return <Redirect href="/" />;
  const owner = state.user.role === "owner";
  return (
    <SyncProvider key={state.user.shop_id + "_" + state.user.id}>
      <Tabs
        backBehavior="history"
        screenOptions={{
          headerShown: false,
          animation: "fade",
          popToTopOnBlur: true,
          tabBarHideOnKeyboard: true,
          tabBarActiveTintColor: colors.primary,
          tabBarInactiveTintColor: colors.muted,
          tabBarLabelStyle: { fontSize: 11, fontWeight: "600" },
          tabBarStyle: {
            backgroundColor: colors.surface,
            borderTopColor: colors.border,
            minHeight: 60,
          },
        }}
      >
        <Tabs.Screen
          name="dashboard"
          options={{
            title: "Home",
            tabBarIcon: symbol("⌂"),
            href: owner ? "/dashboard" : null,
          }}
        />
        <Tabs.Screen
          name="retail"
          options={{
            title: "Stock",
            tabBarIcon: symbol("▦"),
            href: owner ? "/retail" : null,
          }}
        />
        <Tabs.Screen
          name="daily"
          options={{
            title: "Daily",
            tabBarIcon: symbol("☀"),
            href: owner ? "/daily" : null,
          }}
        />
        <Tabs.Screen
          name="add"
          options={{
            title: "Waste",
            tabBarIcon: symbol("+"),
            href: "/add",
          }}
        />
        <Tabs.Screen
          name="history"
          options={{
            title: "Past",
            tabBarIcon: symbol("◷"),
            href: owner ? null : "/history",
          }}
        />
        <Tabs.Screen
          name="items"
          options={{ title: "Items", tabBarIcon: symbol("▦"), href: null }}
        />
        <Tabs.Screen
          name="reports"
          options={{
            title: "Reports",
            tabBarIcon: symbol("▥"),
            href: null,
          }}
        />
        <Tabs.Screen
          name="settings"
          options={{ title: "More", tabBarIcon: symbol("⋯") }}
        />
        {["item-edit", "staff", "activity", "billing", "cloud-storage", "account", "suite"].map((name) => (
          <Tabs.Screen key={name} name={name} options={{ href: null }} />
        ))}
      </Tabs>
    </SyncProvider>
  );
}
