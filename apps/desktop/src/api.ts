import { invoke } from "@tauri-apps/api/core";
export function call<T>(action: string, data: unknown = {}): Promise<T> {
  return invoke("call", { action, data });
}
export type Job = {
  id: number;
  source: string;
  status: string;
  stage: string;
  error: string;
  progress: number;
  output?: string;
  metrics?: Metrics;
  elapsed?: number;
  encoder?: string;
  asr?: string;
  decoder?: string;
  ocr?: string;
  camera?: string;
};
export const status: Record<string, string> = {
  queued: "Đang chờ",
  running: "Đang xử lý",
  review: "Duyệt bản dịch",
  regions: "Chọn vùng",
  done: "Hoàn thành",
  failed: "Cần kiểm tra",
  cancelled: "Đã hủy",
  retry_cpu: "Chạy lại trên CPU",
  paused: "Tạm dừng",
  pausing: "Đang dừng",
};
export const stages: Record<string, string> = {
  import: "Nhập nguồn",
  ocr: "Đọc phụ đề",
  speech: "Nhận dạng giọng nói",
  camera: "Theo dõi người dẫn",
  align: "Đồng bộ",
  translate: "Dịch DeepSeek",
  preview: "Xem thử",
  render: "Xuất video",
};
export const basename = (p: string) => p.split(/[\\/]/).filter(Boolean).pop();
export type Prefs = {
  model: string;
  base: string;
  batch: number;
  timeout: number;
  temperature: number;
  retries: number;
  glossary: string;
};
export type Props = {
  run: (task: () => Promise<void>) => void;
  refresh: () => Promise<void>;
};

export type Metrics = {
  speed?: number;
  eta?: number;
  cpu: number;
  ram: number;
  peak: number;
  free: number;
  gpu?: number;
  vram?: number;
  peakVram?: number;
  total?: number;
};
export type Box = [number, number, number, number];
export type RegionPreset = {
  subtitle?: Box;
  hud?: Box;
  face?: Box;
  camera: string;
};
export function presets(): Record<string, RegionPreset> {
  return JSON.parse(localStorage.getItem("regions-v1") || "{}");
}
