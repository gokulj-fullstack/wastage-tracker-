import { useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { ApiError, request, type ApiOptions } from "@/lib/api";
import { authApi } from "./authApi";
import { tokenStore } from "./tokenStore";
import type { TokenPair, User } from "./types";

type State =
  | { status: "loading" }
  | { status: "signedOut" }
  | { status: "retry"; message: string }
  | { status: "ready"; user: User; offline: boolean };
type Auth = {
  state: State;
  access: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  restore: () => Promise<void>;
  refreshIdentity: () => Promise<void>;
  api: <T>(
    path: string,
    options?: ApiOptions,
    expectedUser?: number,
  ) => Promise<T>;
};
const Context = createContext<Auth | null>(null);
export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ status: "loading" });
  const [access, setAccess] = useState<string | null>(null);
  const tokens = useRef<TokenPair | null>(null),
    identity = useRef<User | null>(null);
  const restoring = useRef<Promise<void> | null>(null),
    refreshing = useRef<Promise<string> | null>(null);
  const queryClient = useQueryClient();
  const clear = useCallback(async () => {
    await tokenStore.clear();
    tokens.current = null;
    identity.current = null;
    setAccess(null);
    queryClient.clear();
    setState({ status: "signedOut" });
  }, [queryClient]);
  const rotate = useCallback(async (expectedUser?: number) => {
    if (expectedUser !== undefined && identity.current?.id !== expectedUser)
      throw new ApiError(401, "Account changed.");
    if (refreshing.current) return refreshing.current;
    const run = (async () => {
      const refresh = await tokenStore.read();
      if (!refresh) throw new ApiError(401, "Session expired.");
      const result = await authApi.refresh(refresh);
      if (expectedUser !== undefined && identity.current?.id !== expectedUser)
        throw new ApiError(401, "Account changed.");
      await tokenStore.write(result.refresh);
      tokens.current = result;
      setAccess(result.access);
      return result.access;
    })();
    refreshing.current = run;
    try {
      return await run;
    } finally {
      refreshing.current = null;
    }
  }, []);
  const restore = useCallback(async () => {
    if (restoring.current) return restoring.current;
    const run = (async () => {
      const saved = await tokenStore.read();
      if (!saved) {
        await clear();
        return;
      }
      const cached = await tokenStore.readUser().catch(() => null);
      if (cached) {
        identity.current = cached;
        setState({ status: "ready", user: cached, offline: false });
      } else {
        setState({ status: "loading" });
      }
      try {
        const token = await rotate();
        if (cached && identity.current?.id !== cached.id) return;
        const user = await authApi.me(token);
        if (cached && identity.current?.id !== cached.id) return;
        identity.current = user;
        await tokenStore.writeUser(user);
        const changed =
          !cached ||
          cached.id !== user.id ||
          cached.shop_id !== user.shop_id ||
          cached.role !== user.role ||
          cached.shop_name !== user.shop_name ||
          cached.plan_status !== user.plan_status ||
          cached.personalization?.perishable_focus !== user.personalization?.perishable_focus ||
          JSON.stringify(cached.personalization?.quick_actions ?? []) !==
            JSON.stringify(user.personalization?.quick_actions ?? []);
        if (changed || !cached) {
          if (cached && cached.id !== user.id) queryClient.clear();
          setState({ status: "ready", user, offline: false });
        }
      } catch (error) {
        if (error instanceof ApiError && [401, 403].includes(error.status)) {
          await clear();
          return;
        }
        if (cached) {
          identity.current = cached;
          setState({ status: "ready", user: cached, offline: true });
        } else {
          setState({
            status: "retry",
            message: "Could not restore your session. Connect and try again.",
          });
        }
      }
    })();
    restoring.current = run;
    try {
      await run;
    } finally {
      restoring.current = null;
    }
  }, [rotate, clear, queryClient]);
  useEffect(() => {
    void restore();
  }, [restore]);
  const signIn = useCallback(
    async (email: string, password: string) => {
      const {
        access: jwt,
        refresh,
        user,
      } = await authApi.login(email, password);
      await tokenStore.write(refresh);
      await tokenStore.writeUser(user);
      tokens.current = { access: jwt, refresh };
      identity.current = user;
      setAccess(jwt);
      queryClient.clear();
      setState({ status: "ready", user, offline: false });
    },
    [queryClient],
  );
  const api = useCallback(
    async <T,>(
      path: string,
      options: ApiOptions = {},
      expectedUser?: number,
    ): Promise<T> => {
      const account = expectedUser ?? identity.current?.id;
      if (!account || identity.current?.id !== account)
        throw new ApiError(401, "Sign in again.");
      try {
        let jwt = tokens.current?.access ?? (await rotate(account));
        if (identity.current?.id !== account)
          throw new ApiError(401, "Account changed.");
        try {
          const result = await request<T>(path, { ...options, access: jwt });
          setState((prev) =>
            prev.status === "ready" && prev.offline
              ? { ...prev, offline: false }
              : prev,
          );
          return result;
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== 401) throw error;
          jwt = await rotate(account);
          if (identity.current?.id !== account)
            throw new ApiError(401, "Account changed.");
          const result = await request<T>(path, { ...options, access: jwt });
          setState((prev) =>
            prev.status === "ready" && prev.offline
              ? { ...prev, offline: false }
              : prev,
          );
          return result;
        }
      } catch (error) {
        if (
          error instanceof ApiError &&
          error.status === 401 &&
          identity.current?.id === account
        )
          await clear();
        if (error instanceof ApiError && error.status === 0)
          setState((prev) =>
            prev.status === "ready" && !prev.offline
              ? { ...prev, offline: true }
              : prev,
          );
        throw error;
      }
    },
    [rotate, clear],
  );
  const refreshIdentity=useCallback(async()=>{const id=identity.current?.id;if(!id)return;const user=await api<User>("/auth/me/",{},id);if(identity.current?.id!==id)return;identity.current=user;await tokenStore.writeUser(user);setState({status:"ready",user,offline:false});},[api]);
  const signOut = useCallback(async () => {
    const pair = tokens.current,
      saved = await tokenStore.read();
    await clear();
    // Revocation is best-effort if network is unavailable.
    if (saved)
      try {
        if (pair) {
          try {
            await authApi.logout(saved, pair.access);
            return;
          } catch {}
        }
        const fresh = await authApi.refresh(saved);
        await authApi.logout(fresh.refresh, fresh.access);
      } catch {}
  }, [clear]);
  return (
    <Context.Provider value={{ state, access, signIn, signOut, restore, refreshIdentity, api }}>
      {children}
    </Context.Provider>
  );
}
export function useAuth() {
  const a = useContext(Context);
  if (!a) throw new Error("Missing AuthProvider");
  return a;
}
