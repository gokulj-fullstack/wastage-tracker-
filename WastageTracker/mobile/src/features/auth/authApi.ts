import { request } from "@/lib/api";
import type { LoginResult, TokenPair, User } from "./types";

export const authApi = {
  login: (email: string, password: string) =>
    request<LoginResult>("/auth/login/", {
      method: "POST",
      body: { email, password },
    }),
  refresh: (refresh: string) =>
    request<TokenPair>("/auth/refresh/", { method: "POST", body: { refresh } }),
  me: (access: string) => request<User>("/auth/me/", { access }),
  logout: (refresh: string, access: string) =>
    request<void>("/auth/logout/", {
      method: "POST",
      body: { refresh },
      access,
    }),
};
