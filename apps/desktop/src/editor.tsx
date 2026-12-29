import { useRef, useState, useEffect, type PointerEvent } from "react";
import { convertFileSrc } from "@tauri-apps/api/core";
import { Check, Play, ArrowLeft, Scan, RefreshCcw } from "lucide-react";
import {
  presets,
  type RegionPreset,
  type Box,
  call,
  basename,
  type Job,
  type Props,
} from "./api";

type Detail = {
  poster: string;
  previewPath?: string;
  path: string;
  result?: string;
  options: RegionPreset & {
    size?: number;
    font?: string;
    position?: number;
    color?: string;
    outline?: number;
    shadow?: number;
    panel?: string;
    format?: string;
    codec?: string;
    effect?: string;
    gpu?: boolean;
  };
  previewStart?: number;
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
  const [at, seek] = useState(0),
    [name, rename] = useState(""),
    [msg, say] = useState(""),
    [filter, flag] = useState(false),
    [page, turn] = useState(0);
  const [style, change] = useState<Partial<Detail["options"]>>({});
  const seekTo = useRef(0),
    still = useRef<HTMLVideoElement>(null);
  const start = useRef<number[] | null>(null),
    video = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    run(async () => {
      const data = await call<Detail>("detail", { id: job.id });
      set(data);
      const { camera, face, hud, subtitle, ...rest } = data.options;
      cam(camera);
      if (job.status === "regions")
        draw({
          ...(face && { face }),
          ...(hud && { hud }),
          ...(subtitle && { subtitle }),
        });
      change(rest);
      seek(data.previewStart || 0);
      edit(data.cues?.map((c) => c.vi || "") || []);
    });
  }, [job.id]);
  if (!p) return <p>Đang tải video…</p>;
  const regions = job.status === "regions";
  function submit(action: string) {
    run(async () => {
      await call(action, {
        id: job.id,
        ...style,
        outline: style.outline ?? 2,
        position: style.position ?? null,
        ...boxes,
        camera,
        lines,
        start: at,
      });
      if (action === "draft") {
        say("Đã lưu bản nháp");
        return;
      }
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
  const offset =
    original || p.result || !p.previewPath ? 0 : p.previewStart || 0;
  const visible = (p.cues || [])
    .map((c, i) => ({ c, i }))
    .filter(({ c }) => !filter || c.check);
  function jump(t: number) {
    seek(t);
    if (!video.current) return;
    if (
      !original &&
      p?.previewPath &&
      !p.result &&
      (t < offset || t >= offset + 10)
    ) {
      seekTo.current = t;
      compare(true);
    } else video.current.currentTime = Math.max(0, t - offset);
  }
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
              <button
                onClick={() => {
                  if (still.current && video.current)
                    still.current.currentTime =
                      video.current.currentTime + offset;
                }}
              >
                Lấy khung hình đang xem
              </button>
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
                <video
                  ref={still}
                  muted
                  preload="metadata"
                  src={convertFileSrc(p.path)}
                  poster={convertFileSrc(p.poster)}
                  style={{ aspectRatio: p.info.width + "/" + p.info.height }}
                />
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
            onLoadedMetadata={(e) => {
              e.currentTarget.currentTime = Math.min(
                e.currentTarget.duration,
                Math.max(0, seekTo.current - offset),
              );
            }}
            controls
            src={convertFileSrc(
              !regions && output && !original ? output : p.path,
            )}
            poster={convertFileSrc(p.poster)}
          />
          {!regions && output && (
            <button
              onClick={() => {
                seekTo.current = (video.current?.currentTime || 0) + offset;
                compare(!original);
              }}
            >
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
                tìm chữ. Chọn thời điểm trên video rồi lấy khung hình để vẽ.
              </p>
              <label>
                Che người dẫn
                <select value={camera} onChange={(e) => cam(e.target.value)}>
                  <option value="off">Tắt</option>
                  <option value="manual">Vùng đã vẽ</option>
                  <option value="auto">YOLOX + ByteTrack</option>
                </select>
              </label>
              <label>
                Mẫu theo kênh
                <input
                  placeholder="Tên mẫu"
                  value={name}
                  onChange={(e) => rename(e.target.value)}
                />
              </label>
              <button
                disabled={!name.trim() || (camera === "manual" && !boxes.face)}
                onClick={() => {
                  localStorage.setItem(
                    "regions-v1",
                    JSON.stringify({
                      ...presets(),
                      [name.trim()]: { ...boxes, camera },
                    }),
                  );
                  say("Đã lưu mẫu cho video mới");
                }}
              >
                Lưu mẫu vùng
              </button>
              <p>{msg}</p>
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
                <>
                  <details>
                    <summary>Kiểu chữ và thông số xuất</summary>
                    <div className="pair">
                      {(
                        [
                          [
                            "font",
                            "Phông chữ",
                            ["Arial", "Segoe UI", "Tahoma"],
                          ],
                          ["color", "Màu chữ", ["Trắng", "Vàng", "Xanh ngọc"]],
                          [
                            "panel",
                            "Nền chữ",
                            ["Trong suốt", "Đen", "Xanh đậm"],
                          ],
                          ["format", "Định dạng", ["mp4", "mkv"]],
                          ["codec", "Mã hóa", ["h264", "hevc"]],
                          [
                            "effect",
                            "Hiệu ứng",
                            ["blur", "pixel", "inpaint", "lama"],
                          ],
                        ] as const
                      ).map(([key, title, values]) => (
                        <label key={key}>
                          {title}
                          <select
                            value={style[key] || values[0]}
                            onChange={(e) =>
                              change({ ...style, [key]: e.target.value })
                            }
                          >
                            {values.map((v) => (
                              <option key={v}>{v}</option>
                            ))}
                          </select>
                        </label>
                      ))}
                      <label>
                        Vị trí
                        <select
                          value={style.position || ""}
                          onChange={(e) =>
                            change({
                              ...style,
                              position: e.target.value
                                ? +e.target.value
                                : undefined,
                            })
                          }
                        >
                          <option value="">Theo vùng gốc</option>
                          <option value="0.12">Trên</option>
                          <option value="0.5">Giữa</option>
                          <option value="0.8">Dưới</option>
                        </select>
                      </label>
                    </div>
                    <label>
                      Viền chữ · {style.outline ?? 2} px
                      <input
                        type="range"
                        min="0"
                        max="6"
                        value={style.outline ?? 2}
                        onChange={(e) =>
                          change({ ...style, outline: +e.target.value })
                        }
                      />
                    </label>
                    <label>
                      Đổ bóng · {style.shadow ?? 1} px
                      <input
                        type="range"
                        min="0"
                        max="6"
                        value={style.shadow ?? 1}
                        onChange={(e) =>
                          change({ ...style, shadow: +e.target.value })
                        }
                      />
                    </label>
                    <label>
                      Cỡ chữ · {((style.size || 0.052) * 100).toFixed(1)}%
                      <input
                        type="range"
                        min="0.03"
                        max="0.08"
                        step="0.001"
                        value={style.size || 0.052}
                        onChange={(e) =>
                          change({ ...style, size: +e.target.value })
                        }
                      />
                    </label>
                    <label className="switch">
                      Ưu tiên GPU
                      <input
                        type="checkbox"
                        checked={style.gpu !== false}
                        onChange={(e) =>
                          change({ ...style, gpu: e.target.checked })
                        }
                      />
                    </label>
                  </details>
                  <div className="actions">
                    <button onClick={() => submit("draft")}>Lưu nháp</button>
                    <button onClick={() => submit("preview")}>
                      <Play />
                      Thử 10 giây từ{" "}
                      {Math.min(at, Math.max(0, p.info.duration - 10)).toFixed(
                        1,
                      )}{" "}
                      s
                    </button>
                    <button
                      className="primary"
                      onClick={() => submit("render")}
                    >
                      <Check />
                      Xuất video
                    </button>
                  </div>
                  <p>{msg}</p>
                </>
              )}
              <div className="actions">
                <button
                  onClick={() => {
                    flag(!filter);
                    turn(0);
                  }}
                >
                  {filter ? "Tất cả" : "Chỉ câu cần duyệt"}
                </button>
                {visible.length > 50 && (
                  <>
                    <button disabled={!page} onClick={() => turn(page - 1)}>
                      Trước
                    </button>
                    {page + 1}/{Math.ceil(visible.length / 50)}
                    <button
                      disabled={(page + 1) * 50 >= visible.length}
                      onClick={() => turn(page + 1)}
                    >
                      Sau
                    </button>
                  </>
                )}
              </div>
              <div className="cues" key={page}>
                {visible.slice(page * 50, page * 50 + 50).map(({ c, i }) => (
                  <div key={c.id}>
                    <button
                      className={c.check ? "warn" : ""}
                      onClick={() => {
                        jump(c.start);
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
                      onChange={(e) => {
                        say("");
                        edit(
                          lines.map((s, j) => (i === j ? e.target.value : s)),
                        );
                      }}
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
