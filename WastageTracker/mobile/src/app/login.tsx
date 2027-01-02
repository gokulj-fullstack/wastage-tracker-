import { useMutation } from "@tanstack/react-query";
import { Redirect, router } from "expo-router";
import { useState } from "react";
import { Keyboard, StyleSheet, Text, View } from "react-native";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { Notice } from "@/components/Notice";
import { Screen } from "@/components/Screen";
import { useAuth } from "@/features/auth/AuthProvider";
import { ApiError, request } from "@/lib/api";
import { colors, radius, space } from "@/theme/tokens";

function errorMessage(error: unknown) {
  if (error instanceof ApiError) {
    if ([401, 403].includes(error.status))
      return "Email or password is incorrect. Please try again.";
    if (error.status === 429)
      return "Too many attempts. Wait a few minutes before trying again.";
    if (error.status === 0) return error.message;
  }
  return "Unable to sign in right now. Please try again.";
}

export default function Login() {
  const { state, signIn } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [attempted, setAttempted] = useState(false);
  const [resendMessage,setResendMessage]=useState(""),[resending,setResending]=useState(false);
  const [showMoreHelp,setShowMoreHelp]=useState(false);
  const normalizedEmail = email.trim().toLowerCase();
  const emailError = !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)
    ? "Enter a valid email address."
    : undefined;
  const passwordError = !password ? "Enter your password." : undefined;
  const mutation = useMutation({
    mutationFn: () => signIn(normalizedEmail, password),
    retry: false,
  });

  if (state.status === "ready")
    return (
      <Redirect href={state.user.role === "owner" ? "/dashboard" : "/add"} />
    );
  if (state.status !== "signedOut") return <Redirect href="/" />;

  const submit = () => {
    setAttempted(true);
    if (emailError || passwordError || mutation.isPending) return;
    Keyboard.dismiss();
    mutation.mutate();
  };

  return (
    <Screen>
      <View style={styles.brandRow}>
        <View style={styles.brandMark} accessible={false}>
          <Text style={styles.markText}>S</Text>
        </View>
        <Text style={styles.brandName}>My Shop App</Text>
      </View>
      <View style={styles.intro}>
        <Text accessibilityRole="header" style={styles.title}>
          Sign in
        </Text>
        <Text style={styles.description}>Enter your email and password to open your shop.</Text>
      </View>
      <View style={styles.form}>
        <Field
          testID="email-input"
          label="Email address"
          value={email}
          onChangeText={(value) => {
            setEmail(value);
            mutation.reset();
          }}
          error={attempted ? emailError : undefined}
          placeholder="you@example.com"
          keyboardType="email-address"
          autoCapitalize="none"
          autoCorrect={false}
          autoComplete="email"
          textContentType="emailAddress"
          editable={!mutation.isPending}
        />
        <Field
          testID="password-input"
          label="Password"
          value={password}
          onChangeText={(value) => {
            setPassword(value);
            mutation.reset();
          }}
          error={attempted ? passwordError : undefined}
          placeholder="Enter your password"
          password
          autoCapitalize="none"
          autoCorrect={false}
          autoComplete="current-password"
          textContentType="password"
          returnKeyType="go"
          onSubmitEditing={submit}
          editable={!mutation.isPending}
        />
        {!!mutation.isError && <Notice message={errorMessage(mutation.error)} />}
        <View style={styles.action}>
          <Button
            testID="sign-in-button"
            title="Sign in"
            busy={mutation.isPending}
            onPress={submit}
          />
        </View>
      </View>
      <View style={{gap:10,marginTop:16}}>
        <Button title="Start a new shop" variant="secondary" onPress={()=>router.push("/signup")}/>
        <Button title={showMoreHelp?"Hide help":"Need help signing in?"} variant="secondary" onPress={()=>setShowMoreHelp(x=>!x)}/>
        {showMoreHelp && (
          <>
            <Button title="Forgot password?" variant="secondary" onPress={()=>router.push({pathname:"/forgot-password",params:{email:normalizedEmail}})}/>
            <Button title="Send email link again" variant="secondary" busy={resending} disabled={!!emailError} onPress={()=>{setResending(true);void request<{detail:string}>("/auth/resend-verification/",{method:"POST",body:{email:normalizedEmail}}).then(v=>setResendMessage(v.detail)).catch(e=>setResendMessage(e.message)).finally(()=>setResending(false));}}/>
            {resendMessage ? <Text style={styles.help}>{resendMessage}</Text> : null}
          </>
        )}
      </View>
      <Text style={styles.help}>
        Staff helper? Ask your shop owner for your email and password.
      </Text>
    </Screen>
  );
}

const styles = StyleSheet.create({
  brandRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    marginBottom: space.xxl,
  },
  brandMark: {
    width: 44,
    height: 44,
    borderRadius: radius.field,
    backgroundColor: colors.primary,
    alignItems: "center",
    justifyContent: "center",
  },
  markText: { color: colors.white, fontSize: 24, fontWeight: "800" },
  brandName: { fontSize: 19, fontWeight: "700", color: colors.text },
  intro: { gap: space.sm, marginBottom: space.xl },
  title: {
    fontSize: 37,
    fontWeight: "800",
    letterSpacing: -1,
    color: colors.text,
  },
  description: { fontSize: 16, lineHeight: 24, color: colors.muted },
  form: { gap: 20 },
  action: { marginTop: space.sm },
  help: {
    marginTop: space.xl,
    color: colors.muted,
    fontSize: 14,
    lineHeight: 22,
    textAlign: "center",
  },
});
