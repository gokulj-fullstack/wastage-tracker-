import { Platform } from "react-native";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}
export type ApiOptions = {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: object | FormData;
  access?: string;
};
export function baseUrl() {
  const value = process.env.EXPO_PUBLIC_API_URL?.trim().replace(/\/+$/, "");
  if (
    value &&
    (value.startsWith("https://") || (__DEV__ && value.startsWith("http://")))
  ) {
    return value;
  }
  if (
    __DEV__ &&
    Platform.OS === "web" &&
    typeof window !== "undefined" &&
    (window.location.hostname === "localhost" ||
      window.location.hostname === "127.0.0.1")
  ) {
    return `http://${window.location.hostname}:8000/api`;
  }
  throw new ApiError(
    0,
    "Set EXPO_PUBLIC_API_URL. Release builds require HTTPS.",
  );
}
function errorText(data: unknown): string {
  if (!data || typeof data !== "object") return "Request failed.";
  for (const [key, value] of Object.entries(data)) {
    if (typeof value === "string") return value;
    if (Array.isArray(value) && typeof value[0] === "string")
      return `${key.replaceAll("_", " ")}: ${value[0]}`;
  }
  return "Request failed.";
}
function xhrMultipart<T>(
  url: string,
  form: FormData,
  access?: string,
  method: "POST" | "PATCH" = "POST",
): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(method, url);
    xhr.timeout = 25000;
    xhr.setRequestHeader("Accept", "application/json");
    if (access) xhr.setRequestHeader("Authorization", "Bearer " + access);
    xhr.onload = () => {
      let data: unknown = {};
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : {};
      } catch {
        data = {};
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve((xhr.status === 204 ? undefined : data) as T);
      } else {
        reject(new ApiError(xhr.status, errorText(data)));
      }
    };
    xhr.onerror = () =>
      reject(
        new ApiError(
          0,
          "Could not connect to the server. Check your connection.",
        ),
      );
    xhr.ontimeout = () =>
      reject(new ApiError(0, "Upload timed out. Check your connection."));
    xhr.send(form as unknown as XMLHttpRequestBodyInit);
  });
}

export async function request<T>(
  path: string,
  options: ApiOptions = {},
): Promise<T> {
  const multipart = options.body instanceof FormData;
  if (multipart && Platform.OS !== "web") {
    return xhrMultipart<T>(
      baseUrl() + path,
      options.body as FormData,
      options.access,
      options.method === "PATCH" ? "PATCH" : "POST",
    );
  }
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 60000);
  try {
    const response = await fetch(baseUrl() + path, {
      method: options.method ?? "GET",
      headers: {
        Accept: "application/json",
        ...(options.body && !multipart
          ? { "Content-Type": "application/json" }
          : {}),
        ...(options.access
          ? { Authorization: "Bearer " + options.access }
          : {}),
      },
      body: options.body
        ? multipart
          ? (options.body as FormData)
          : JSON.stringify(options.body)
        : undefined,
      signal: controller.signal,
    });
    if (!response.ok)
      throw new ApiError(
        response.status,
        errorText(await response.json().catch(() => ({}))),
      );
    return response.status === 204
      ? (undefined as T)
      : ((await response.json()) as T);
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof Error && error.name === "AbortError") {
      throw new ApiError(
        0,
        "Server took too long to respond (it may be waking up). Please tap again.",
      );
    }
    throw new ApiError(
      0,
      "Could not connect to the server. Check your connection.",
    );
  } finally {
    clearTimeout(timeout);
  }
}
