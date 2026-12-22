import { keepPreviousData, useQuery } from "@tanstack/react-query";

export const BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export async function api<T = any>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, init);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `Request failed (${res.status})`);
  }
  return res.json();
}

export const useApi = <T = any>(path: string | null) =>
  useQuery<T>({ queryKey: [path], queryFn: () => api<T>(path!), enabled: !!path, placeholderData: keepPreviousData });

export const qs = (o: Record<string, string | number>) =>
  "?" + new URLSearchParams(Object.entries(o).filter(([, v]) => v !== "").map(([k, v]) => [k, String(v)]));
