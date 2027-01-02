import { router } from "expo-router";
import { useState } from "react";
import { View } from "react-native";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import {
  Page,
  Card,
  Heading,
  Muted,
  LinkText,
  rupee,
  errorMessage,
  confirmAction,
} from "@/components/Toolkit";
import { Button } from "@/components/Button";
import { Notice } from "@/components/Notice";
import { colors } from "@/theme/tokens";
export default function Settings() {
  const { state, signOut } = useAuth();
  const { pending, sync, syncing, retry, discard } = useSync();
  const [error, setError] = useState("");
  if (state.status !== "ready") return null;
  const owner = state.user.role === "owner";
  const remove = (id: string) =>
    confirmAction(
      "Discard pending entry?",
      "The unsynced record will be removed from this device.",
      "Discard",
      () => void discard(id),
      true,
    );
  return (
    <Page title="More" back>
      <Card>
        <Heading>{state.user.name}</Heading>
        <Muted>
          {state.user.email} · {owner ? "Owner" : "Staff"}
        </Muted>
        <Muted>{state.user.shop_name}</Muted>
      </Card>
      {owner ? (
        <>
          <Card>
            <Heading>1. Daily Shop Work</Heading>
      <Button title="Customer Return (Restock / Waste)" variant="secondary" onPress={() => router.push({ pathname: "/retail", params: { section: "Returns" } })} />
            <Muted>Add morning stock, set rates, sync end-of-day sales from your billing machine, or note waste.</Muted>
            <Button title="Add or Check Stock" onPress={() => router.push({ pathname: "/retail", params: { section: "Inventory" } })} />
            <Button title="Daily Prices & Close Day" variant="secondary" onPress={() => router.push("/daily")} />
            <Button title="End-of-Day Billing Machine Sync" variant="secondary" onPress={() => router.push({ pathname: "/daily", params: { step: "sales" } })} />
            <Button title="Record Waste / Spoilage" variant="secondary" onPress={() => router.push("/add")} />
          </Card>

          <Card>
            <Heading>2. Suppliers &amp; Expenses</Heading>
            <Muted>Track wholesaler purchase bills, shop spend, or optional in-app billing.</Muted>
            <Button title="Suppliers & Purchase Bills" variant="secondary" onPress={() => router.push({ pathname: "/retail", params: { section: "Suppliers" } })} />
            <Button title="Shop Expenses & Cash Drawer" variant="secondary" onPress={() => router.push({ pathname: "/retail", params: { section: "Expenses" } })} />
            <Button title="In-App Counter Billing (Future POS)" variant="secondary" onPress={() => router.push({ pathname: "/retail", params: { section: "Sales", mode: "native" } })} />
          </Card>

          <Card>
            <Heading>3. Products, Labels &amp; Reports</Heading>
            <Muted>Edit items, print A4 shelf price tags, and check profit, expiry &amp; margin alerts.</Muted>
            <Button title="All Products & Print A4 Labels" variant="secondary" onPress={() => router.push("/items")} />
            <Button title="Profit, Waste, Expiry & Margin Reports" variant="secondary" onPress={() => router.push("/reports")} />
            <Button title="Store Health & Extra Tools" variant="secondary" onPress={() => router.push("/suite")} />
          </Card>

          <Card>
            <Heading>4. Shop Account &amp; Team</Heading>
            <Muted>Manage your login details, subscription, up to 2 staff accounts, and logs.</Muted>
            <Button title="Shop info, phone & password" variant="secondary" onPress={() => router.push("/account")} />
            <Button title="Membership & subscription" variant="secondary" onPress={() => router.push("/billing")} />
            <Button title="Cloud photo storage" variant="secondary" onPress={() => router.push("/cloud-storage")} />
            <Button title="Staff logins (max 2)" variant="secondary" onPress={() => router.push("/staff")} />
            <Button title="Past waste entries" variant="secondary" onPress={() => router.push("/history")} />
            <Button title="Activity audit log" variant="secondary" onPress={() => router.push("/activity")} />
          </Card>
        </>
      ) : (
        <>
          <Card>
            <Heading>My Account</Heading>
            <Button
              title="Password & account"
              variant="secondary"
              onPress={() => router.push("/account")}
            />
          </Card>
          <Card>
            <Heading>Daily Work Tools</Heading>
            <Muted>View today&apos;s shop checklist or check an item&apos;s live selling price.</Muted>
            <Button
              title="My Daily Checklist & Price Checker"
              onPress={() => router.push("/suite")}
            />
          </Card>
        </>
      )}
      {pending.length > 0 && (
        <Card>
          <Heading>Waiting to upload ({pending.length})</Heading>
          {pending.map((entry) => (
            <View
              key={entry.id}
              style={{
                gap: 5,
                paddingVertical: 8,
                borderBottomWidth: 1,
                borderBottomColor: colors.border,
              }}
            >
              <Heading>
                {entry.itemName} · {rupee(entry.estimate)}
              </Heading>
              <Muted>
                {entry.typeName} ·{" "}
                {entry.status === "failed"
                  ? "Needs attention"
                  : "Waiting for sync"}
              </Muted>
              {!!entry.error && <Notice message={entry.error} />}
              <View style={{ flexDirection: "row", gap: 18 }}>
                {entry.status === "failed" && (
                  <LinkText onPress={() => void retry(entry.id)}>
                    Retry
                  </LinkText>
                )}
                <LinkText onPress={() => remove(entry.id)}>Discard</LinkText>
              </View>
            </View>
          ))}
          <Button
            title="Upload now"
            variant="secondary"
            busy={syncing}
            onPress={() => void sync()}
          />
        </Card>
      )}
      {!!error && <Notice message={error} />}
      <Button
        title="Sign out"
        variant="secondary"
        onPress={() =>
          confirmAction(
            "Sign out?",
            pending.length
              ? "Pending entries remain on this device for this account."
              : "You can sign in again anytime.",
            "Sign out",
            () => {
              void signOut()
                .then(() => router.replace("/welcome"))
                .catch((e) => setError(errorMessage(e)));
            },
          )
        }
      />
    </Page>
  );
}
