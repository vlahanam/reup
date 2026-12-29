import { useRef, useState, useEffect, type PointerEvent } from "react";
import { convertFileSrc } from "@tauri-apps/api/core";
import { Check, Play, ArrowLeft, Scan, RefreshCcw } from "lucide-react";
import { call, basename, type Job, type Props } from "./api";

type Detail = {
  poster: string;
  previewPath?: string;
  path: string;
  result?: string;
  options: { camera: string };
  info: { width: number; height: number; duration: number };
  warning: boolean;
  cues?: {
    id: number;
    start: number;
    end: number;
    vi?: string;
    zh: string;
    asr?: string;
    check?: boolean;
  }[];
};
type Box = [number, number, number, number];
const labels = { subtitle: "Phụ đề", face: "Người dẫn", hud: "Bảo vệ HUD" };
type Area = keyof typeof labels;
export function Editor({
  job,
  run,
  refresh,
  back,
}: { job: Job; back: () => void } & Props) {
  const [p, set] = useState<Detail>(),
    [area, select] = useState<Area>("subtitle"),
    [boxes, draw] = useState<Partial<Record<Area, Box>>>({}),
    [camera, cam] = useState("off"),
    [lines, edit] = useState<string[]>([]),
    [override, overrideFace] = useState(false),
    [original, compare] = useState(false);
  const start = useRef<number[] | null>(null),
    video = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    run(async () => {
      const data = await call<Detail>("detail", { id: job.id });
      set(data);
      cam(data.options.camera);
      edit(data.cues?.map((c) => c.vi || "") || []);
    });
  }, [job.id]);
  if (!p) return <p>Đang tải video…</p>;
  const regions = job.status === "regions";
  function submit(action: string) {
    run(async () => {
      await call(action, { id: job.id, ...boxes, camera, lines });
      await refresh();
      back();
    });
  }
  function point(e: PointerEvent) {
    const b = e.currentTarget.getBoundingClientRect();
    return [(e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height].map(
      (v) => Math.min(1, Math.max(0, v)),
    );
  }
  function move(e: PointerEvent) {
    if (!start.current) return;
    const [a, b] = start.current,
      [x, y] = point(e);
    if (Math.abs(a - x) > 0.01 && Math.abs(b - y) > 0.01) {
      draw({
        ...boxes,
        [area]: [
          Math.min(a, x),
          Math.min(b, y),
          Math.max(a, x),
          Math.max(b, y),
        ],
      });
      if (area === "face") cam("manual");
    }
  }
  const output = p.result || p.previewPath;
  return (
    <>
      <button onClick={back}>
        <ArrowLeft /> Hàng đợi
      </button>
      <h2>
        {basename(job.source)}{" "}
        <small>
          {p.info.width} × {p.info.height}
        </small>
      </h2>
      <div className="editor">
        <section>
          {!regions && job.status === "review" && (
            <button
              onClick={() => {
                overrideFace(!override);
                select("face");
                draw({});
              }}
            >
              {override ? "Bỏ vùng thay thế" : "Chọn lại vùng người dẫn"}
            </button>
          )}
          {regions || override ? (
            <>
              <div className="actions">
                {(Object.keys(labels) as Area[])
                  .filter((k) => !override || k === "face")
                  .map((k) => (
                    <button
                      key={k}
                      className={area === k ? "selected" : ""}
                      onClick={() => select(k)}
                    >
                      <Scan />
                      {labels[k]}
                    </button>
                  ))}
                <button
                  title="Xóa vùng hiện tại"
                  onClick={() => {
                    const next = { ...boxes };
                    delete next[area];
                    draw(next);
                  }}
                >
                  <RefreshCcw />
                </button>
              </div>
              <div
                className="canvas"
                onPointerDown={(e) => {
                  start.current = point(e);
                  e.currentTarget.setPointerCapture(e.pointerId);
                }}
                onPointerMove={move}
                onPointerUp={() => (start.current = null)}
                onPointerCancel={() => (start.current = null)}
              >
                <img draggable={false} src={convertFileSrc(p.poster)} />
                {Object.entries(boxes).map(([k, [a, b, x, y]]) => (
                  <i
                    key={k}
                    className={k}
                    style={{
                      left: a * 100 + "%",
                      top: b * 100 + "%",
                      width: (x - a) * 100 + "%",
                      height: (y - b) * 100 + "%",
                    }}
                  />
                ))}
              </div>
            </>
          ) : null}
          <video
            ref={video}
            controls
            src={convertFileSrc(
              !regions && output && !original ? output : p.path,
            )}
            poster={convertFileSrc(p.poster)}
          />
          {!regions && output && (
            <button onClick={() => compare(!original)}>
              {original ? "Xem kết quả" : "Xem bản gốc"}
            </button>
          )}
        </section>
        <section className="panel">
          {regions ? (
            <>
              <h2>Khoanh vùng</h2>
              <p>
                Kéo trên ảnh để đánh dấu từng vùng. Bỏ trống vùng phụ đề để tự
                tìm chữ ở nửa dưới khung hình.
              </p>
              <label>
                Che người dẫn
                <select value={camera} onChange={(e) => cam(e.target.value)}>
                  <option value="off">Tắt</option>
                  <option value="manual">Vùng đã vẽ</option>
                  <option value="auto">YOLOX + ByteTrack</option>
                </select>
              </label>
              <button
                className="primary"
                disabled={camera === "manual" && !boxes.face}
                onClick={() => submit("regions")}
              >
                Phân tích và dịch
              </button>
            </>
          ) : (
            <>
              <h2>{lines.length} câu phụ đề</h2>
              {p.warning && (
                <p className="warn">
                  Cần đối chiếu bản nhận dạng hoặc vùng người dẫn trước khi
                  xuất.
                </p>
              )}
              {job.status !== "done" && (
                <div className="actions">
                  <button onClick={() => submit("preview")}>
                    <Play />
                    Thử 10 giây đầu
                  </button>
                  <button className="primary" onClick={() => submit("render")}>
                    <Check />
                    Xuất video
                  </button>
                </div>
              )}
              <div className="cues">
                {p.cues?.map((c, i) => (
                  <div key={c.id}>
                    <button
                      className={c.check ? "warn" : ""}
                      onClick={() => {
                        if (video.current) video.current.currentTime = c.start;
                      }}
                    >
                      {c.start.toFixed(2)} – {c.end.toFixed(2)} s
                    </button>{" "}
                    {c.zh}
                    {c.asr && <p>ASR · {c.asr}</p>}
                    <input
                      readOnly={job.status === "done"}
                      placeholder="Nhập tiếng Việt"
                      value={lines[i]}
                      onChange={(e) =>
                        edit(
                          lines.map((s, j) => (i === j ? e.target.value : s)),
                        )
                      }
                    />
                  </div>
                ))}
              </div>
            </>
          )}
        </section>
      </div>
    </>
  );
}
