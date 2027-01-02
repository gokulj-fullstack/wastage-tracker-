import { Redirect } from "expo-router";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";
import { Button } from "@/components/Button";
import { Screen } from "@/components/Screen";
import { Notice } from "@/components/Notice";
import { useAuth } from "@/features/auth/AuthProvider";
import { colors, space } from "@/theme/tokens";
import { useState } from "react";

export default function Index() {
  const { state, restore, signOut } = useAuth();
  const [error, setError] = useState("");
  if (state.status === "ready")
    return (
      <Redirect href={state.user.role === "owner" ? "/dashboard" : "/add"} />
    );
  if (state.status === "signedOut") return <Redirect href="/welcome" />;
  return (
    <Screen>
      <View style={styles.content}>
        <Text style={styles.title}>Wastage Tracker</Text>
        {state.status === "loading" ? (
          <ActivityIndicator
            size="large"
            color={colors.primary}
            accessibilityLabel="Loading session"
          />
        ) : (
          <>
            <Text style={styles.muted}>{state.message}</Text>
            {!!error && <Notice message={error} />}
            <Button
              title="Try again"
              onPress={() => {
                setError("");
                void restore();
              }}
            />
            <Button
              title="Sign in again"
              variant="secondary"
              onPress={() => {
                void signOut().catch(() =>
                  setError(
                    "Could not remove the saved session. Please try again.",
                  ),
                );
              }}
            />
          </>
        )}
      </View>
    </Screen>
  );
}
const styles = StyleSheet.create({
  content: { gap: space.md },
  title: {
    fontSize: 28,
    fontWeight: "800",
    color: colors.text,
    textAlign: "center",
  },
  muted: {
    fontSize: 16,
    lineHeight: 23,
    color: colors.muted,
    textAlign: "center",
  },
});
