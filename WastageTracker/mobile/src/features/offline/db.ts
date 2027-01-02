import * as SQLite from "expo-sqlite";
import * as FileSystem from "expo-file-system/legacy";
import { Platform } from "react-native";
import type { Draft } from "@/features/wastage/types";
export type Pending = Draft & { status: "pending" | "failed"; error?: string };
type SavedRow = {
  id: string;
  payload: string;
  status: "pending" | "failed";
  error: string | null;
};
let dbPromise: Promise<SQLite.SQLiteDatabase> | null = null;
const webCache = new Map<string, string>(),
  webQueue = new Map<string, Pending[]>();
async function db() {
  if (!dbPromise)
    dbPromise = (async () => {
      const db = await SQLite.openDatabaseAsync("wastage.db");
      await db.execAsync(
        "PRAGMA journal_mode = WAL; CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL); CREATE TABLE IF NOT EXISTS pending (scope TEXT NOT NULL,id TEXT NOT NULL,payload TEXT NOT NULL,status TEXT NOT NULL,error TEXT,PRIMARY KEY(scope,id));",
      );
      return db;
    })();
  return dbPromise;
}
export async function readCache<T>(
  scope: string,
  key: string,
): Promise<T | null> {
  const composite = scope + ":" + key;
  const raw =
    Platform.OS === "web"
      ? webCache.get(composite)
      : (
          await (
            await db()
          ).getFirstAsync<{ value: string }>(
            "SELECT value FROM cache WHERE key=?",
            composite,
          )
        )?.value;
  return raw ? (JSON.parse(raw) as T) : null;
}
export async function writeCache(scope: string, key: string, value: unknown) {
  const composite = scope + ":" + key,
    raw = JSON.stringify(value);
  if (Platform.OS === "web") {
    webCache.set(composite, raw);
    return;
  }
  await (
    await db()
  ).runAsync(
    "INSERT OR REPLACE INTO cache(key,value) VALUES(?,?)",
    composite,
    raw,
  );
}
export async function enqueue(scope: string, draft: Draft) {
  let photoUri = draft.photoUri;
  if (photoUri && Platform.OS !== "web") {
    const dir = FileSystem.documentDirectory + "pending/" + scope + "/";
    await FileSystem.makeDirectoryAsync(dir, { intermediates: true });
    const to = dir + draft.id + ".jpg";
    await FileSystem.copyAsync({ from: photoUri, to });
    photoUri = to;
  }
  const payload = { ...draft, photoUri };
  if (Platform.OS === "web") {
    webQueue.set(scope, [
      ...(webQueue.get(scope) ?? []),
      { ...payload, status: "pending" },
    ]);
    return;
  }
  await (
    await db()
  ).runAsync(
    "INSERT INTO pending(scope,id,payload,status) VALUES(?,?,?,?)",
    scope,
    draft.id,
    JSON.stringify(payload),
    "pending",
  );
}
export async function getPending(scope: string): Promise<Pending[]> {
  if (Platform.OS === "web") return webQueue.get(scope) ?? [];
  const rows = await (
    await db()
  ).getAllAsync<SavedRow>(
    "SELECT id,payload,status,error FROM pending WHERE scope=? ORDER BY rowid",
    scope,
  );
  return rows.map((row) => ({
    ...(JSON.parse(row.payload) as Draft),
    status: row.status,
    error: row.error ?? undefined,
  }));
}
export async function mark(
  scope: string,
  id: string,
  status: "pending" | "failed",
  error?: string,
) {
  if (Platform.OS === "web") {
    webQueue.set(
      scope,
      (webQueue.get(scope) ?? []).map((i) =>
        i.id === id ? { ...i, status, error } : i,
      ),
    );
    return;
  }
  await (
    await db()
  ).runAsync(
    "UPDATE pending SET status=?,error=? WHERE scope=? AND id=?",
    status,
    error ?? null,
    scope,
    id,
  );
}
export async function removePending(scope: string, id: string) {
  const entry = (await getPending(scope)).find((row) => row.id === id);
  if (Platform.OS === "web") {
    webQueue.set(
      scope,
      (webQueue.get(scope) ?? []).filter((row) => row.id !== id),
    );
    return;
  }
  await (
    await db()
  ).runAsync("DELETE FROM pending WHERE scope=? AND id=?", scope, id);
  if (entry?.photoUri)
    await FileSystem.deleteAsync(entry.photoUri, { idempotent: true }).catch(
      () => {},
    );
}
