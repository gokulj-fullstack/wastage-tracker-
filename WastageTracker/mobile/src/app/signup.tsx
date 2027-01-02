import { Redirect, router } from "expo-router";
import { useEffect, useRef, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { useQuery } from "@tanstack/react-query";
import { Screen } from "@/components/Screen";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { Notice } from "@/components/Notice";
import { IndustrySelector } from "@/components/IndustrySelector";
import { ProductIcon } from "@/features/catalogue/ProductIcon";
import type { Category } from "@/features/catalogue/types";
import { useAuth } from "@/features/auth/AuthProvider";
import { baseUrl, request } from "@/lib/api";
import { colors } from "@/theme/tokens";

type TemplateItem = {
  name_en: string;
  name_ta: string;
  category: Category;
  subcategory: string;
  unit: string;
  icon_key: string;
  industry: string;
};

export default function Signup() {
  const { state, signIn } = useAuth();
  const [step, setStep] = useState(1);
  const [shop, setShop] = useState("");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [selectedIndustries, setSelectedIndustries] = useState<string[]>([]);
  const [selectedItems, setSelectedItems] = useState<string[]>([]);
  const [lastCodesKey, setLastCodesKey] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [verifiedRequired, setVerifiedRequired] = useState(false);
  const lock = useRef(false);
  const [acceptedVersion, setAcceptedVersion] = useState("");

  const codesKey = selectedIndustries.join(",");
  const templates = useQuery({
    queryKey: ["signup-industries", codesKey],
    queryFn: () =>
      request<{ template_items: TemplateItem[] }>(
        `/industries/?codes=${encodeURIComponent(codesKey)}`
      ),
    enabled: step >= 2 && selectedIndustries.length > 0,
    retry: false,
  });

  useEffect(() => {
    if (templates.data?.template_items && codesKey !== lastCodesKey) {
      setSelectedItems(templates.data.template_items.map((t) => t.name_en));
      setLastCodesKey(codesKey);
    }
  }, [templates.data, codesKey, lastCodesKey]);

  const legal = useQuery({
    queryKey: ["signup-legal"],
    queryFn: () =>
      request<{
        configured: boolean;
        version: string;
        terms_url: string;
        privacy_url: string;
        draft: boolean;
      }>("/auth/legal/"),
    retry: false,
  });
  const accepted = !!legal.data?.version && acceptedVersion === legal.data.version;
  const openPolicy = (url: string) =>
    void Linking.openURL(url.startsWith("/") ? baseUrl().replace(/\/api$/, "") + url : url).catch(
      () => setError("Could not open policy.")
    );

  if (state.status === "ready")
    return <Redirect href={state.user.role === "owner" ? "/dashboard" : "/add"} />;
  if (state.status !== "signedOut") return <Redirect href="/" />;

  const toggleItem = (itemName: string) => {
    setSelectedItems((prev) =>
      prev.includes(itemName) ? prev.filter((x) => x !== itemName) : [...prev, itemName]
    );
  };

  async function submit() {
    if (lock.current) return;
    setError("");
    if (selectedIndustries.length !== 1) {
      setError("Select one shop type for this account.");
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("Enter a valid email address.");
      return;
    }
    if (password.length < 10 || password !== confirm) {
      setError("Use at least 10 characters and matching passwords.");
      return;
    }
    if (!accepted || !legal.data?.configured) {
      setError("Review and accept the current policies.");
      return;
    }
    lock.current = true;
    setBusy(true);
    try {
      const result = await request<{ verification_required: boolean }>("/auth/signup/", {
        method: "POST",
        body: {
          shop_name: shop.trim(),
          name: name.trim(),
          email: email.trim(),
          phone: phone.trim(),
          address: address.trim(),
          password,
          shop_types: selectedIndustries,
          import_items: selectedItems,
          seed_catalogue: false,
          accept_legal: accepted,
          legal_version: legal.data.version,
        },
      });
      if (result.verification_required) {
        setVerifiedRequired(true);
        setPassword("");
        setConfirm("");
      } else {
        await signIn(email.trim(), password);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to set up your shop.");
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  const templateList = templates.data?.template_items ?? [];

  return (
    <Screen>
      <View style={s.body}>
        <Text style={s.kicker}>New shop setup</Text>
        {verifiedRequired ? (
          <>
            <Text style={s.title}>Check your email</Text>
            <Text style={s.detail}>
              Open the email we sent to {email}. Tap the link, then sign in.
            </Text>
            <Button title="Go to sign in" onPress={() => router.replace("/login")} />
          </>
        ) : (
          <>
            <View style={s.progress}>
              <View style={[s.segment, { backgroundColor: colors.primary }]} />
              <View style={[s.segment, step >= 2 && { backgroundColor: colors.primary }]} />
              <View style={[s.segment, step >= 3 && { backgroundColor: colors.primary }]} />
            </View>
            <Text style={s.kicker}>Step {step} of 3</Text>
            <Text accessibilityRole="header" style={s.title}>
              {step === 1
                ? "Your shop & category"
                : step === 2
                  ? "Starter products"
                  : "Your login"}
            </Text>
            <Text style={s.detail}>
              {step === 1
                ? "Enter shop details and pick your shop type for this subscription. Need another shop category? Subscribe with a separate login so each shop stays independent."
                : step === 2
                  ? "Pick items you want to start with. Only names and units are added — never fake stock or prices."
                  : "Pick an email and password to open your shop."}
            </Text>

            {step === 1 && (
              <>
                <Field label="Shop name" value={shop} onChangeText={setShop} maxLength={150} />
                <Field label="Your name" value={name} onChangeText={setName} maxLength={150} />
                <Field
                  label="Phone (optional)"
                  value={phone}
                  onChangeText={setPhone}
                  keyboardType="phone-pad"
                  maxLength={32}
                />
                <Field
                  label="Shop address (optional)"
                  value={address}
                  onChangeText={setAddress}
                  multiline
                  maxLength={300}
                />
                <Text style={s.label}>Shop type (1 per account · locked after signup)</Text>
                <IndustrySelector
                  multiple={false}
                  selected={selectedIndustries}
                  onChange={(next) => {
                    setError("");
                    setSelectedIndustries(next);
                  }}
                />
                {error ? <Notice message={error} /> : null}
                <Button
                  title="Next: Starter products"
                  disabled={!shop.trim() || !name.trim() || selectedIndustries.length !== 1}
                  onPress={() => {
                    setError("");
                    setStep(2);
                  }}
                />
                <Button title="Back" variant="secondary" onPress={() => router.back()} />
              </>
            )}

            {step === 2 && (
              <>
                <View style={s.rowBetween}>
                  <Text style={s.label}>
                    Selected: {selectedItems.length} of {templateList.length}
                  </Text>
                  <View style={s.miniActions}>
                    <Pressable
                      onPress={() => setSelectedItems(templateList.map((t) => t.name_en))}
                      style={s.miniBtn}
                    >
                      <Text style={s.miniBtnText}>Select all</Text>
                    </Pressable>
                    <Pressable onPress={() => setSelectedItems([])} style={s.miniBtn}>
                      <Text style={s.miniBtnText}>Clear</Text>
                    </Pressable>
                  </View>
                </View>

                {templates.isPending ? (
                  <Text style={s.detail}>Loading starter catalogue…</Text>
                ) : templates.isError ? (
                  <Notice message="Could not load templates. You can continue and add items later." />
                ) : templateList.length === 0 ? (
                  <Text style={s.detail}>
                    No starter templates for this selection. Add custom items anytime inside the app.
                  </Text>
                ) : (
                  <View style={s.itemList}>
                    {templateList.map((item) => {
                      const active = selectedItems.includes(item.name_en);
                      return (
                        <Pressable
                          key={item.name_en}
                          accessibilityRole="checkbox"
                          accessibilityState={{ checked: active }}
                          onPress={() => toggleItem(item.name_en)}
                          style={[s.itemCard, active && s.itemCardActive]}
                        >
                          <ProductIcon
                            name={item.name_en}
                            category={item.category}
                            iconKey={item.icon_key}
                            size={38}
                          />
                          <View style={{ flex: 1 }}>
                            <Text style={s.itemEn}>{item.name_en}</Text>
                            <Text style={s.itemTa}>
                              {item.name_ta ? `${item.name_ta} · ` : ""}
                              {item.unit}
                            </Text>
                          </View>
                          <View style={[s.check, active && s.checkActive]}>
                            {active ? <Text style={s.tick}>✓</Text> : null}
                          </View>
                        </Pressable>
                      );
                    })}
                  </View>
                )}

                <Button
                  title="Next: Login details"
                  onPress={() => {
                    setError("");
                    setStep(3);
                  }}
                />
                <Button title="Back" variant="secondary" onPress={() => setStep(1)} />
              </>
            )}

            {step === 3 && (
              <>
                <Field
                  label="Email"
                  value={email}
                  onChangeText={setEmail}
                  keyboardType="email-address"
                />
                <Field
                  label="Password (at least 10 characters)"
                  value={password}
                  onChangeText={setPassword}
                  password
                />
                <Field
                  label="Type password again"
                  value={confirm}
                  onChangeText={setConfirm}
                  password
                />

                {legal.data?.configured ? (
                  <View style={s.seed}>
                    <Pressable
                      accessibilityRole="checkbox"
                      accessibilityState={{ checked: accepted }}
                      onPress={() =>
                        setAcceptedVersion(accepted ? "" : legal.data!.version)
                      }
                      style={[s.check, accepted && s.checkActive]}
                    >
                      {accepted ? <Text style={s.tick}>✓</Text> : null}
                    </Pressable>
                    <View style={{ flex: 1, gap: 4 }}>
                      <Text style={s.label}>I accept the Terms and Privacy Policy</Text>
                      <View style={s.miniActions}>
                        <Text
                          style={s.link}
                          onPress={() => openPolicy(legal.data!.terms_url)}
                        >
                          Terms of Service
                        </Text>
                        <Text
                          style={s.link}
                          onPress={() => openPolicy(legal.data!.privacy_url)}
                        >
                          Privacy Policy
                        </Text>
                      </View>
                    </View>
                  </View>
                ) : (
                  <View style={{ gap: 8 }}>
                    <Notice
                      message={
                        legal.isError
                          ? "Unable to reach registration server."
                          : "Loading registration terms…"
                      }
                    />
                    {legal.isError && (
                      <Button
                        title="Retry connection"
                        variant="secondary"
                        onPress={() => void legal.refetch()}
                      />
                    )}
                  </View>
                )}

                {error ? <Notice message={error} /> : null}
                <Button title="Create my shop" busy={busy} onPress={() => void submit()} />
                <Button
                  title="Back"
                  variant="secondary"
                  disabled={busy}
                  onPress={() => setStep(2)}
                />
              </>
            )}
          </>
        )}
      </View>
    </Screen>
  );
}

const s = StyleSheet.create({
  body: { gap: 16 },
  kicker: { color: colors.primary, fontSize: 14, fontWeight: "700" },
  progress: { flexDirection: "row", gap: 6 },
  segment: { height: 5, flex: 1, borderRadius: 5, backgroundColor: colors.border },
  title: { fontSize: 28, fontWeight: "800", letterSpacing: -0.6, color: colors.text },
  detail: { color: colors.muted, lineHeight: 21, fontSize: 14 },
  seed: {
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: 14,
    backgroundColor: colors.surface,
    padding: 14,
    flexDirection: "row",
    gap: 12,
    alignItems: "center",
  },
  label: { color: colors.text, fontWeight: "700", fontSize: 15 },
  rowBetween: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  miniActions: { flexDirection: "row", gap: 10 },
  miniBtn: {
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 8,
    backgroundColor: colors.tint,
  },
  miniBtnText: { color: colors.primary, fontWeight: "700", fontSize: 13 },
  itemList: { gap: 8 },
  itemCard: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: 1,
    borderRadius: 12,
    padding: 10,
  },
  itemCardActive: { borderColor: colors.primary, backgroundColor: colors.tint },
  itemEn: { color: colors.text, fontWeight: "700", fontSize: 14 },
  itemTa: { color: colors.muted, fontSize: 12 },
  check: {
    width: 24,
    height: 24,
    borderRadius: 6,
    borderWidth: 1.5,
    borderColor: colors.primary,
    backgroundColor: colors.white,
    alignItems: "center",
    justifyContent: "center",
  },
  checkActive: { backgroundColor: colors.primary },
  tick: { color: colors.white, fontWeight: "900", fontSize: 14 },
  link: { color: colors.primary, fontWeight: "700", fontSize: 13 },
});
