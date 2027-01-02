import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";
import type { User } from "./types";
const store: Record<string, string> = {};
const REFRESH = "wastage.refresh.v1";
const USER = "wastage.user.v1";
async function get(key: string) {
  return Platform.OS === "web"
    ? (store[key] ?? null)
    : SecureStore.getItemAsync(key);
}
async function set(key: string, value: string) {
  if (Platform.OS === "web") {
    store[key] = value;
    return;
  }
  await SecureStore.setItemAsync(key, value);
}
async function remove(key: string) {
  if (Platform.OS === "web") {
    delete store[key];
    return;
  }
  await SecureStore.deleteItemAsync(key);
}
export const tokenStore = {
  read: () => get(REFRESH),
  write: (value: string) => set(REFRESH, value),
  readUser: async (): Promise<User | null> => {
    const raw = await get(USER);
    return raw ? (JSON.parse(raw) as User) : null;
  },
  writeUser: (user: User) => set(USER, JSON.stringify(user)),
  clear: async () => {
    await remove(REFRESH);
    await remove(USER);
  },
};
