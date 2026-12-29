import { useState } from "react";
import {
  call,
  type Job,
  type Metrics,
  type Props,
  stages,
  status,
} from "./api";

function time(s: number) {
  const t = Math.round(s);
  return [Math.floor(t / 3600), Math.floor((t % 3600) / 60), t % 60]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
}

type Event = {
  at: number;
  stage: string;
  status: string;
  ms: number | null;
  metrics?: Metrics;
};
export function Progress({ job: j, run }: { job: Job; run: Props["run"] }) {
  const [history, set] = useState<Event[]>();
  const m = j.metrics,
    t = j.elapsed || 0;
  const active = ["running", "pausing"].includes(j.status);
  const devices = [
    ["Giải mã", j.decoder],
    ["OCR", j.ocr],
    ["Whisper", j.asr],
    ["Camera", j.camera],
    ["Xuất", j.encoder],
  ]
    .filter(([, v]) => v)
    .map(([k, v]) => k + " " + v?.replace("ExecutionProvider", ""))
    .join("  ·  ");
  return (
    <>
      {devices && <p>{devices}</p>}
      {active && (
        <>
          <p>
            Đã chạy {time(t)}{" "}
            {m?.speed != null && <> · {(m.speed / 1048576).toFixed(2)} MiB/s</>}
            {m?.eta != null ? (
              <> · Còn khoảng {time(m.eta)}</>
            ) : (
              j.progress > 0.01 &&
              j.progress < 1 && (
                <> · Còn khoảng {time((t * (1 - j.progress)) / j.progress)}</>
              )
            )}
          </p>
          {m && (
            <p>
              CPU {m.cpu}% · RAM worker {m.ram} MiB · Ổ tạm trống{" "}
              {(m.free / 1024).toFixed(1)} GiB
              {m.gpu != null && (
                <>
                  {" "}
                  · GPU {m.gpu}% · VRAM {m.vram}/{m.total} MiB
                </>
              )}
            </p>
          )}
        </>
      )}
      <details
        onToggle={(e) => {
          if (e.currentTarget.open)
            run(async () => set(await call<Event[]>("history", { id: j.id })));
        }}
      >
        <summary>Nhật ký xử lý</summary>
        {history?.map((h, i) => (
          <p key={i}>
            {new Date(h.at * 1000).toLocaleString("vi-VN")} · {stages[h.stage]}{" "}
            · {status[h.status]}{" "}
            {h.ms != null && <> · {(h.ms / 1000).toFixed(1)} s</>}
            {h.metrics && (
              <>
                {" "}
                · RAM đỉnh {h.metrics.peak} MiB{" "}
                {h.metrics.peakVram && (
                  <> · VRAM đỉnh toàn GPU {h.metrics.peakVram} MiB</>
                )}
              </>
            )}
          </p>
        ))}
      </details>
    </>
  );
}
