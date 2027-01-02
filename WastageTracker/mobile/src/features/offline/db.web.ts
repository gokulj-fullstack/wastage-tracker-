// The application is Android-first. The web preview uses memory only, never
// browser-persisted tenant photos or tokens. Native Android uses SQLite.
import type { Draft } from "@/features/wastage/types";
export type Pending = Draft & { status: "pending" | "failed"; error?: string };
const cache = new Map<string, unknown>(),
  queue = new Map<string, Pending[]>();
export async function readCache<T>(
  scope: string,
  key: string,
): Promise<T | null> {
  return (cache.get(scope + ":" + key) as T) ?? null;
}
export async function writeCache(scope: string, key: string, value: unknown) {
  cache.set(scope + ":" + key, value);
}
export async function enqueue(scope: string, draft: Draft) {
  queue.set(scope, [
    ...(queue.get(scope) ?? []),
    { ...draft, status: "pending" },
  ]);
}
export async function getPending(scope: string) {
  return queue.get(scope) ?? [];
}
export async function mark(
  scope: string,
  id: string,
  status: "pending" | "failed",
  error?: string,
) {
  queue.set(
    scope,
    (queue.get(scope) ?? []).map((e) =>
      e.id === id ? { ...e, status, error } : e,
    ),
  );
}
export async function removePending(scope: string, id: string) {
  queue.set(
    scope,
    (queue.get(scope) ?? []).filter((e) => e.id !== id),
  );
}
