import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import { readCache, writeCache } from "@/features/offline/db";
import { ApiError } from "@/lib/api";
import type { Item, Shop, WastageType } from "./types";

function useCached<T>(key: string, path: string) {
  const { api, state } = useAuth();
  const { scope } = useSync();
  const qc = useQueryClient();
  useEffect(() => {
    let active = true;
    void readCache<T>(scope, key)
      .then((value) => {
        if (
          active &&
          value !== null &&
          qc.getQueryData([scope, key]) === undefined
        )
          qc.setQueryData([scope, key], value);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [scope, key, qc]);
  return useQuery({
    queryKey: [scope, key],
    networkMode: "always",
    retry: false,
    queryFn: async () => {
      try {
        if (state.status === "ready" && state.offline) {
          const cached = await readCache<T>(scope, key);
          if (cached !== null) return cached;
        }
        const value = await api<T>(path);
        await writeCache(scope, key, value).catch(() => {});
        return value;
      } catch (e) {
        if (e instanceof ApiError && e.status === 0) {
          const cached = await readCache<T>(scope, key);
          if (cached !== null) return cached;
        }
        throw e;
      }
    },
  });
}
export const useItems = (inactive = false) =>
  useCached<Item[]>(
    inactive ? "items-all" : "items",
    inactive ? "/items/?inactive=1" : "/items/",
  );
export const useTypes = () => useCached<WastageType[]>("types", "/types/");
export const useShop = () => useCached<Shop>("shop", "/shop/");
