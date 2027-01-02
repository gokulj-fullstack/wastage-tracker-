import { Redirect, router } from "expo-router";
import { useState } from "react";
import { Switch, View } from "react-native";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import {
  Page,
  Card,
  Heading,
  Muted,
  Loading,
  Empty,
  errorMessage,
} from "@/components/Toolkit";
import { Field } from "@/components/Field";
import { Button } from "@/components/Button";
import { Notice } from "@/components/Notice";
import { colors } from "@/theme/tokens";
type Staff = {
  id: number;
  name: string;
  email: string;
  is_active: boolean;
  role: "staff";
};
export default function Staff() {
  const { state, api } = useAuth(),
    { scope } = useSync(),
    qc = useQueryClient();
  const owner = state.status === "ready" && state.user.role === "owner";
  const query = useQuery({
    queryKey: [scope, "staff"],
    queryFn: () => api<Staff[]>("/staff/"),
    enabled: owner,
    retry: false,
  });
  const [editing, setEditing] = useState<Staff | null | undefined>(),
    [name, setName] = useState(""),
    [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  if (!owner) return <Redirect href="/add" />;
  const open = (member: Staff | null) => {
    setEditing(member);
    setName(member?.name ?? "");
    setEmail(member?.email ?? "");
    setPassword("");
    setError("");
  };
  const submit = async () => {
    setBusy(true);
    setError("");
    try {
      await api(editing ? "/staff/" + editing.id + "/" : "/staff/", {
        method: editing ? "PATCH" : "POST",
        body: { name, email, ...(password ? { password } : {}) },
      });
      await qc.invalidateQueries({ queryKey: [scope, "staff"] });
      setEditing(undefined);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const toggle = async (member: Staff, value: boolean) => {
    try {
      await api("/staff/" + member.id + "/", {
        method: "PATCH",
        body: { is_active: value },
      });
      await qc.invalidateQueries({ queryKey: [scope, "staff"] });
    } catch (e) {
      setError(errorMessage(e));
    }
  };
  const staffCount = query.data?.length ?? 0;
  const limitReached = staffCount >= 2;
  return (
    <Page title="Staff helpers" back>
      <Button
        title="View shop activity &amp; staff audit log"
        variant="secondary"
        onPress={() => router.push("/activity")}
      />
      {editing === undefined ? (
        limitReached ? (
          <Card>
            <Heading>Staff limit reached (2 / 2)</Heading>
            <Muted>
              Each shop login can have up to 2 staff accounts. You can edit or enable/disable them below.
            </Muted>
          </Card>
        ) : (
          <Button
            title={`+ Add staff helper (${staffCount}/2)`}
            onPress={() => open(null)}
          />
        )
      ) : (
        <Card>
          <Heading>
            {editing ? "Edit helper" : "New helper"}
          </Heading>
          <Field label="Name" value={name} onChangeText={setName} />
          <Field
            label="Email"
            value={email}
            onChangeText={setEmail}
            keyboardType="email-address"
            autoCapitalize="none"
          />
          <Field
            label={editing ? "New password (optional)" : "Password"}
            value={password}
            onChangeText={setPassword}
            password
          />
          <Muted>
            Helpers can add waste and see only their own list.
          </Muted>
          <Button
            title="Save helper"
            busy={busy}
            onPress={() => void submit()}
          />
          <Button
            title="Cancel"
            variant="secondary"
            onPress={() => setEditing(undefined)}
          />
        </Card>
      )}
      {error ? <Notice message={error} /> : null}
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <Notice message={errorMessage(query.error)} />
      ) : query.data?.length === 0 ? (
        <Empty title="No staff accounts" />
      ) : (
        query.data?.map((member) => (
          <Card key={member.id}>
            <View
              style={{ flexDirection: "row", alignItems: "center", gap: 12 }}
            >
              <View style={{ flex: 1 }}>
                <Heading>{member.name}</Heading>
                <Muted>{member.email}</Muted>
                <Muted>{member.is_active ? "Active" : "Disabled"}</Muted>
              </View>
              <Switch
                value={member.is_active}
                onValueChange={(v) => void toggle(member, v)}
                trackColor={{ true: colors.primary }}
              />
            </View>
            <Button
              title="Edit account"
              variant="secondary"
              onPress={() => open(member)}
            />
          </Card>
        ))
      )}
    </Page>
  );
}
