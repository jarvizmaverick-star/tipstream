import { router } from "expo-router";
import { storage } from "@/src/utils/storage";

export const BASE = process.env.EXPO_PUBLIC_BACKEND_URL as string;
const TOKEN_KEY = "admin_token";

export const getToken = () => storage.getItem<string | null>(TOKEN_KEY, null);
export const setToken = (t: string) => storage.setItem(TOKEN_KEY, t);
export const clearToken = () => storage.removeItem(TOKEN_KEY);

export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await getToken();
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (init.body && typeof init.body === "string") headers["Content-Type"] = "application/json";
  const r = await fetch(`${BASE}/api${path}`, { ...init, headers });
  const data = await r.json().catch(() => ({}));
  if (r.status === 401 && path !== "/auth/login" && path !== "/auth/change-pin") {
    await clearToken();
    router.replace("/lock");
  }
  if (!r.ok) {
    const d = data?.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? "Data tidak valid" : "Terjadi kesalahan");
  }
  return data as T;
}

export const rp = (n: number) => "Rp " + Math.round(n || 0).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");

export const rpShort = (n: number) =>
  n >= 1_000_000 ? `Rp ${(n / 1_000_000).toFixed(n % 1_000_000 ? 1 : 0).replace(".", ",")}jt`
  : n >= 1000 ? `Rp ${(n / 1000).toFixed(n % 1000 ? 1 : 0).replace(".", ",")}rb` : rp(n);

export type Tip = {
  id: string; name: string; amount: number; unique_code: number; total: number; message: string;
  status: "waiting" | "pending" | "approved" | "rejected"; created_at: string; claimed_at?: string | null;
  approved_at?: string | null;
  kind?: "tip" | "content"; content_id?: string; content_title?: string; email?: string;
};

export type Content = {
  id: string; thumbnail_id: string; title: string; caption: string; description: string; price: number;
  drive_link: string; active: boolean; created_at: string;
};

export type AlertConfig = {
  template: string; show_message: boolean; min_amount: number; duration: number; sound: boolean; volume: number;
  bg_from: string; bg_to: string; text_color: string; accent_color: string; radius: number;
  animation: "pop" | "slide" | "fade";
  idle_anim: "none" | "float" | "pulse" | "shake" | "wiggle" | "bounce" | "glow" | "swing";
  align_h: "left" | "center" | "right"; align_v: "top" | "center" | "bottom";
  show_bg: boolean; image_id: string; image_size: number; sound_source: "preset" | "custom"; sound_preset: string; sound_id: string;
};

export type GoalConfig = {
  title: string; target: number; bg_from: string; bg_to: string; bar_from: string; bar_to: string;
  text_color: string; show_percent: boolean; radius: number;
  milestones: Milestone[]; celebrate: boolean; sound: boolean;
  align_h: "left" | "center" | "right"; align_v: "top" | "center" | "bottom";
};

export type Milestone = { amount: number; label: string };

export type QrConfig = {
  title: string; subtitle: string; bg_from: string; bg_to: string; text_color: string; qr_dark: string; qr_light: string;
  size: number; radius: number; show_link: boolean; float_anim: boolean;
  align_h: "left" | "center" | "right"; align_v: "top" | "center" | "bottom";
};

export type Settings = {
  creator_name: string; greeting: string; min_amount: number; presets: number[]; qris_payload: string;
  qris_merchant: string; overlay_key: string; goal_started_at: string; alert: AlertConfig; goal: GoalConfig; qr: QrConfig; message: MessageConfig;
};

export type MessageConfig = {
  enabled: boolean; label: string; placeholder: string; max_length: number; min_amount: number; blocked_words: string[];
};

export type Stats = { pending: number; today_total: number; today_count: number; goal_current: number; goal_target: number };

export type MediaItem = { id: string; kind: "image" | "audio"; name: string; content_type: string; size: number; created_at: string };
export const mediaUrl = (id: string) => `${BASE}/api/media/${id}`;

export type Links = { base: string; tip_url: string; alert_url: string; goal_url: string; qr_url: string; content_url: string; is_preview: boolean };

export const tipLink = () => `${BASE}/api/tip`;
export const overlayUrl = (kind: "alert" | "goal" | "qr", key: string) => `${BASE}/api/overlay/${kind}?key=${key}`;

export type MonthRow = { month: string; total: number; count: number; rejected: number };
export type MonthDetail = {
  month: string; status: "approved" | "rejected"; total: number; count: number; average: number;
  top_supporter: { name: string; total: number } | null; tips: Tip[];
};
