import { useEffect, useRef, useState } from "react";
import { Switch, View } from "react-native";
import { Redirect, router } from "expo-router";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import { useShop } from "@/features/catalogue/queries";
import { Page, Card, Heading, Label, Chips, Muted, errorMessage } from "@/components/Toolkit";
import { Field } from "@/components/Field";
import { Button } from "@/components/Button";
import { Notice } from "@/components/Notice";

export default function Account() {
  const { state, api, signOut, refreshIdentity } = useAuth();
  const { scope, pending } = useSync();
  const shop = useShop();
  const qc = useQueryClient();

  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [gstNumber, setGstNumber] = useState("");
  const [receiptFooter, setReceiptFooter] = useState("");
  const [receiptWidth, setReceiptWidth] = useState<"58" | "80">("80");
  const [loyaltyEnabled, setLoyaltyEnabled] = useState(false);
  const [loyaltyEarn, setLoyaltyEarn] = useState("1");
  const [wasteBudget, setWasteBudget] = useState("3.00");

  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [closurePassword, setClosurePassword] = useState("");
  const [closure, setClosure] = useState("");
  const [showClose, setShowClose] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const lock = useRef(false);

  useEffect(() => {
    if (shop.data) {
      setName(shop.data.name);
      setPhone(shop.data.phone ?? "");
      setAddress(shop.data.address ?? "");
      setGstNumber(shop.data.gst_number ?? "");
      setReceiptFooter(shop.data.receipt_footer ?? "");
      setReceiptWidth(shop.data.personalization?.default_receipt_width === "58" ? "58" : "80");
      setLoyaltyEnabled(!!shop.data.personalization?.loyalty_enabled);
      setLoyaltyEarn(String(shop.data.personalization?.loyalty_earn_per_100 ?? 1));
      setWasteBudget(String(shop.data.personalization?.monthly_waste_pct_limit ?? "3.00"));
    }
  }, [shop.data]);

  if (state.status !== "ready") return <Redirect href="/" />;
  const owner = state.user.role === "owner";
  const phrase = owner ? "CLOSE SHOP" : "CLOSE ACCOUNT";

  async function run(fn: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setMessage("");
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  return (
    <Page title={owner ? "Shop info & account" : "Password & account"} back>
      <Card>
        <Heading>{state.user.name}</Heading>
        <Muted>
          {state.user.email} · {owner ? "Owner" : "Staff"}
        </Muted>
      </Card>

      {!!owner && (
        <>
          <Card>
            <Heading>Shop profile</Heading>
            <Field label="Shop name" value={name} onChangeText={setName} />
            <Field
              label="Phone (optional)"
              value={phone}
              onChangeText={setPhone}
              keyboardType="phone-pad"
            />
            <Field
              label="Address (optional)"
              value={address}
              onChangeText={setAddress}
              multiline
            />
            <Field
              label="GSTIN / Tax ID (printed on receipts, optional)"
              value={gstNumber}
              onChangeText={setGstNumber}
              placeholder="e.g. 33AABCU9603R1ZM"
            />
            <Field
              label="Receipt footer note (optional)"
              value={receiptFooter}
              onChangeText={setReceiptFooter}
              placeholder="e.g. Thank you! Goods once sold cannot be returned."
            />
            <Label>Default thermal receipt roll width</Label>
            <Chips
              value={receiptWidth}
              onChange={(v) => setReceiptWidth(v as "58" | "80")}
              options={[
                { value: "80", label: "80mm roll" },
                { value: "58", label: "58mm roll" },
              ]}
            />
            <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", paddingVertical: 6 }}>
              <View style={{ flex: 1, paddingRight: 10 }}>
                <Label>Customer loyalty points</Label>
                <Muted>Automatically award points to linked customers on bills.</Muted>
              </View>
              <Switch value={loyaltyEnabled} onValueChange={setLoyaltyEnabled} />
            </View>
            {loyaltyEnabled && (
              <Field
                label="Points earned per ₹100 spent"
                value={loyaltyEarn}
                onChangeText={setLoyaltyEarn}
                keyboardType="number-pad"
              />
            )}
            <Field
              label="Monthly waste alert target (% of sales)"
              value={wasteBudget}
              onChangeText={setWasteBudget}
              keyboardType="decimal-pad"
            />
            <Button
              title="Save shop details"
              busy={busy}
              disabled={!name.trim() || !shop.data}
              onPress={() =>
                void run(async () => {
                  const earnInt = Math.max(0, Math.min(50, Number.parseInt(loyaltyEarn || "1", 10) || 1));
                  const budgetNum = Number(wasteBudget || "3");
                  if (!Number.isFinite(budgetNum) || budgetNum < 0 || budgetNum > 100) {
                    throw new Error("Waste alert target must be between 0% and 100%.");
                  }
                  await api("/shop/", {
                    method: "PATCH",
                    body: {
                      name: name.trim(),
                      phone: phone.trim(),
                      address: address.trim(),
                      gst_number: gstNumber.trim(),
                      receipt_footer: receiptFooter.trim(),
                      default_receipt_width: receiptWidth,
                      loyalty_enabled: loyaltyEnabled,
                      loyalty_earn_per_100: earnInt,
                      monthly_waste_pct_limit: budgetNum.toFixed(2),
                    },
                  });
                  await refreshIdentity();
                  await qc.invalidateQueries({ queryKey: [scope, "shop"] });
                  setMessage("Shop profile saved.");
                })
              }
            />
          </Card>
        </>
      )}

      <Card>
        <Heading>Change password</Heading>
        <Field
          label="Current password"
          value={current}
          onChangeText={setCurrent}
          password
        />
        <Field
          label="New password"
          value={password}
          onChangeText={setPassword}
          password
        />
        <Field
          label="Confirm new password"
          value={confirm}
          onChangeText={setConfirm}
          password
        />
        <Muted>Changing your password signs out all sessions.</Muted>
        <Button
          title="Change password and sign out"
          busy={busy}
          disabled={!current || password.length < 10 || password !== confirm}
          onPress={() =>
            void run(async () => {
              await api("/auth/change-password/", {
                method: "POST",
                body: { current_password: current, password },
              });
              await signOut();
              router.replace("/login");
            })
          }
        />
      </Card>

      <Card>
        <Heading>Account closure / data deletion request</Heading>
        <Muted>
          {owner
            ? "Closes access for every member and connected device in this shop. Cancel membership first. Export and sync your records before proceeding."
            : "Closes your account only; the shop’s business history remains."}{" "}
          Historical data is retained for operator review; this isn't an immediate permanent deletion.
        </Muted>
        {!showClose ? (
          <Button
            title="Review closure"
            variant="secondary"
            onPress={() => setShowClose(true)}
          />
        ) : (
          <>
            <Field
              label="Current password"
              value={closurePassword}
              onChangeText={setClosurePassword}
              password
            />
            <Field
              label={"Type " + phrase + " to confirm"}
              value={closure}
              onChangeText={setClosure}
            />
            {pending.length > 0 ? (
              <Notice message="Sync or discard this phone’s pending entries before closing." />
            ) : null}
            <Button
              title="Confirm deactivation and request deletion"
              busy={busy}
              disabled={closure !== phrase || !closurePassword || pending.length > 0}
              onPress={() =>
                void run(async () => {
                  await api("/auth/close-account/", {
                    method: "POST",
                    body: { password: closurePassword, confirmation: closure },
                  });
                  await signOut();
                  router.replace("/welcome");
                })
              }
            />
            <Button
              title="Keep account"
              variant="secondary"
              onPress={() => {
                setShowClose(false);
                setClosure("");
                setClosurePassword("");
              }}
            />
          </>
        )}
      </Card>
      {message ? <Notice message={message} /> : null}
      {error ? <Notice message={error} /> : null}
    </Page>
  );
}
