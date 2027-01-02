import { Redirect } from "expo-router";
import { useState } from "react";
import { Alert, StyleSheet, Text, View } from "react-native";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import { Page, Card, Heading, Muted, errorMessage } from "@/components/Toolkit";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { Notice } from "@/components/Notice";
import { colors } from "@/theme/tokens";
import { exportWastage } from "@/features/reports/export";

type Connection = { connected: boolean; cloud_name: string | null; verified_at: string | null; provider: "cloudinary" | "managed"; product_photo_count: number; proof_photo_count: number };
export default function CloudStorage() {
  const { state, api, access } = useAuth();
  const { scope } = useSync();
  const qc = useQueryClient();
  const owner = state.status === "ready" && state.user.role === "owner";
  const connection = useQuery({ queryKey: [scope, "cloud-storage"], queryFn: () => api<Connection>("/cloud-storage/"), enabled: owner });
  const [cloudName, setCloudName] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [apiSecret, setApiSecret] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  if (!owner) return <Redirect href="/settings" />;
  const connect = async () => {
    setBusy(true); setError(""); setMessage("");
    try {
      await api("/cloud-storage/", { method: "PATCH", body: { cloud_name: cloudName.trim(), api_key: apiKey.trim(), api_secret: apiSecret } });
      setApiKey(""); setApiSecret(""); setCloudName("");
      await qc.invalidateQueries({ queryKey: [scope, "cloud-storage"] });
      setMessage("Cloudinary verified and connected.");
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  const disconnect = () => Alert.alert("Disconnect Cloudinary?", "Existing photos remain in their original account. New photo uploads will need another Cloudinary connection.", [
    { text: "Cancel", style: "cancel" },
    { text: "Disconnect", style: "destructive", onPress: () => void (async () => {
      setBusy(true); setError("");
      try { await api("/cloud-storage/", { method: "DELETE" }); await qc.invalidateQueries({ queryKey: [scope, "cloud-storage"] }); setMessage("Cloudinary disconnected. Existing photos were retained."); }
      catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
    })() },
  ]);
  return <Page title="Cloud Storage" back>
    <View style={s.intro}><Text style={s.introTitle}>Your photos, your cloud.</Text><Text style={s.introBody}>Connect a dedicated Cloudinary API key for this shop. Product and proof photos are stored in your account.</Text></View>
    <Card><Heading>Connection</Heading><Text style={[s.status, connection.data?.connected && s.connected]}>{connection.isPending ? "Checking connection…" : connection.data?.connected ? "● Connected" : "○ Managed storage"}</Text>{!!connection.data?.cloud_name && <Muted>Cloud: {connection.data.cloud_name}</Muted>}{!!connection.data?.verified_at && <Muted>Verified {new Date(connection.data.verified_at).toLocaleString()}</Muted>}</Card>
    <Card><Heading>Stored photos</Heading><Muted>{connection.data ? `${connection.data.proof_photo_count} proof photos · ${connection.data.product_photo_count} product photos` : "Loading counts..."}</Muted><Muted>Storage: {connection.data?.provider === "cloudinary" ? "Your Cloudinary account" : "Managed private storage"}</Muted></Card>
    <Card><Heading>Data export</Heading><Muted>Download this shop's wastage records without proof photos.</Muted><Button title="Export CSV" variant="secondary" onPress={() => { if (access) void exportWastage(access, "csv").catch((e) => setError(errorMessage(e))); }} /><Button title="Export Excel" variant="secondary" onPress={() => { if (access) void exportWastage(access, "xlsx").catch((e) => setError(errorMessage(e))); }} /><Button title="This month's report (Excel)" variant="secondary" onPress={() => { if (access) void exportWastage(access, "xlsx", new Date().toISOString().slice(0, 7)).catch((e) => setError(errorMessage(e))); }} /></Card>
    <Card><Heading>{connection.data?.connected ? "Update credentials" : "Connect Cloudinary"}</Heading><Muted>Use an API key created specifically for Wastage Tracker.</Muted><Field label="Cloud Name" value={cloudName} onChangeText={setCloudName} autoCapitalize="none" autoCorrect={false} placeholder={connection.data?.cloud_name ?? "Your cloud name"} /><Field label="API Key" value={apiKey} onChangeText={setApiKey} autoCapitalize="none" autoCorrect={false} /><Field label="API Secret" value={apiSecret} onChangeText={setApiSecret} secureTextEntry autoCapitalize="none" autoCorrect={false} /><Button title={connection.data?.connected ? "Verify & update" : "Verify & connect"} busy={busy} disabled={!cloudName.trim() || !apiKey.trim() || !apiSecret} onPress={() => void connect()} /></Card>
    {!!connection.data?.connected && <Button title="Disconnect account" variant="secondary" disabled={busy} onPress={disconnect} />}
    {!!error && <Notice message={error} />}{!!message && <Text style={s.success}>{message}</Text>}
  </Page>;
}
const s = StyleSheet.create({ intro: { backgroundColor: colors.primary, borderRadius: 22, padding: 22, gap: 10 }, introTitle: { color: colors.white, fontSize: 24, fontWeight: "800" }, introBody: { color: "#D6E9D7", lineHeight: 21 }, status: { color: colors.muted, fontSize: 16, fontWeight: "700" }, connected: { color: colors.primary }, success: { color: colors.primary, fontWeight: "700" } });
