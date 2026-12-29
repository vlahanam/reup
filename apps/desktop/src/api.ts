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
};
export const status: Record<string, string> = {
  queued: "Đang chờ",
  running: "Đang xử lý",
  review: "Duyệt bản dịch",
  regions: "Chọn vùng",
  done: "Hoàn thành",
  failed: "Cần kiểm tra",
  cancelled: "Đã hủy",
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
