import {
  createContext,
  useContext,
  useCallback,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { AppState, Platform } from "react-native";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { ApiError } from "@/lib/api";
import {
  enqueue,
  getPending,
  mark,
  removePending,
  writeCache,
  type Pending,
} from "./db";
import type { Draft, Entry } from "@/features/wastage/types";
type Sync = {
  pending: Pending[];
  syncing: boolean;
  save: (draft: Draft) => Promise<"saved" | "queued" | "failed">;
  sync: () => Promise<void>;
  retry: (id: string) => Promise<void>;
  discard: (id: string) => Promise<void>;
  scope: string;
};
const Context = createContext<Sync | null>(null);
export function SyncProvider({ children }: { children: ReactNode }) {
  const { state, api } = useAuth();
  const qc = useQueryClient();
  const user = state.status === "ready" ? state.user : null;
  const scope = user ? user.shop_id + "_" + user.id : "";
  const offline = useRef(false);
  offline.current = state.status === "ready" && state.offline;
  const [pending, setPending] = useState<Pending[]>([]),
    [syncing, setSyncing] = useState(false);
  const active = useRef(true),
    running = useRef<Promise<void> | null>(null);
  const reload = useCallback(async () => {
    if (scope && active.current) setPending(await getPending(scope));
  }, [scope]);
  const sync = useCallback(async () => {
    if (!user || !active.current) return;
    if (running.current) return running.current;
    const run = (async () => {
      setSyncing(true);
      try {
        const rows = await getPending(scope);
        if (!rows.length && offline.current) {
          try {
            const shop = await api("/shop/", {}, user.id);
            await writeCache(scope, "shop", shop);
            void qc.invalidateQueries({ queryKey: [scope] });
          } catch {}
        }
        for (const item of rows) {
          if (!active.current) break;
          if (item.status === "failed") continue;
          try {
            const payload: Record<string, string> = {
              id: item.id,
              item_id: String(item.item_id),
              wastage_type_id: String(item.wastage_type_id),
              weight_kg: item.weight_kg,
              weight_source: item.weight_source,
              created_at: item.created_at,
            };
            if (item.cost_per_unit) payload.cost_per_unit = item.cost_per_unit;
            if (item.weight_ocr_kg) payload.weight_ocr_kg = item.weight_ocr_kg;
            let body: object | FormData = payload;
            if (item.photoUri) {
              const form = new FormData();
              for (const [k, v] of Object.entries(payload)) form.append(k, v);
              if (Platform.OS === "web")
                form.append(
                  "photo",
                  await (await fetch(item.photoUri)).blob(),
                  "proof.jpg",
                );
              else
                form.append("photo", {
                  uri: item.photoUri,
                  name: "proof.jpg",
                  type: "image/jpeg",
                } as unknown as Blob);
              body = form;
            }
            await api<Entry>("/wastage/", { method: "POST", body }, user.id);
            await removePending(scope, item.id);
            void qc.invalidateQueries({ queryKey: [scope] });
          } catch (error) {
            if (
              error instanceof ApiError &&
              (error.status === 0 ||
                error.status === 401 ||
                error.status === 429 ||
                error.status >= 500)
            )
              break;
            await mark(
              scope,
              item.id,
              "failed",
              error instanceof Error ? error.message : "Upload rejected.",
            );
          }
        }
      } finally {
        if (active.current) {
          await reload();
          setSyncing(false);
        }
      }
    })();
    running.current = run;
    try {
      await run;
    } finally {
      running.current = null;
    }
  }, [user?.id, scope, api, qc, reload]);
  useEffect(() => {
    active.current = true;
    void reload().catch(() => {});
    void sync().catch(() => {});
    // Prime the catalogue and shop settings after first sign-in for offline recording.
    if (user && !offline.current)
      for (const [key, path] of [
        ["items", "/items/"],
        ["types", "/types/"],
        ["shop", "/shop/"],
      ]) {
        void api(path, {}, user.id)
          .then((value) => writeCache(scope, key, value))
          .catch(() => {});
      }
    const timer = setInterval(() => {
      void sync().catch(() => {});
    }, 15000);
    const listener = AppState.addEventListener("change", (s) => {
      if (s === "active") void sync().catch(() => {});
    });
    return () => {
      active.current = false;
      clearInterval(timer);
      listener.remove();
    };
  }, [scope, reload, sync]);
  const save = async (draft: Draft) => {
    await enqueue(scope, draft);
    await reload();
    // Do not hold up a staff member while a slow/offline upload is pending.
    await Promise.race([
      sync().catch(() => {}),
      new Promise<void>((resolve) => setTimeout(resolve, 1800)),
    ]);
    const entry = (await getPending(scope)).find((e) => e.id === draft.id);
    return !entry ? "saved" : entry.status === "failed" ? "failed" : "queued";
  };
  return (
    <Context.Provider
      value={{
        pending,
        syncing,
        save,
        sync,
        scope,
        retry: async (id) => {
          await mark(scope, id, "pending");
          await sync();
        },
        discard: async (id) => {
          await removePending(scope, id);
          await reload();
        },
      }}
    >
      {children}
    </Context.Provider>
  );
}
export function useSync() {
  const x = useContext(Context);
  if (!x) throw new Error("Missing SyncProvider");
  return x;
}
