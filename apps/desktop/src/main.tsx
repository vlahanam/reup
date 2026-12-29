import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { isTauri } from "@tauri-apps/api/core";
import { open } from "@tauri-apps/plugin-dialog";
import {
  Film,
  FolderOpen,
  Plus,
  Settings2,
  Layers3,
  ArrowRight,
  Link2,
  CheckCircle2,
  SlidersHorizontal,
  TriangleAlert,
  ScanText,
  ListVideo,
  X,
  MonitorPlay,
} from "lucide-react";
import { status, stages, basename, call, type Job, type Prefs } from "./api";
import { Progress } from "./progress";
import { presets } from "./api";
import { Editor } from "./editor";
import { Settings } from "./settings";
import "./style.css";

const pages = ["Video mới", "Hàng đợi", "Cài đặt"];
const defaults = {
  auto: false,
  ocr: true,
  speech: true,
  whisper: "tiny",
  camera: "off",
  gpu: true,
  effect: "blur",
  strength: 15,
  quality: 20,
  format: "mp4",
  codec: "h264",
  height: 1080,
  size: 0.052,
};
function App() {
  const [ready, setReady] = useState(false);
  const [page, go] = useState(0),
    [jobs, list] = useState<Job[]>([]),
    [config, save] = useState<{ prefs: Prefs; configured: boolean }>(),
    [current, pick] = useState<Job>(),
    [error, warn] = useState(""),
    [pending, busy] = useState(false);
  const [sources, setSources] = useState(""),
    [output, dest] = useState(localStorage.getItem("output") || ""),
    [scratch, temp] = useState(localStorage.getItem("scratch") || ""),
    [rights, agree] = useState(false),
    [opts, set] = useState<typeof defaults>(() => ({
      ...defaults,
      ...JSON.parse(localStorage.getItem("options-v3") || "{}"),
    }));
  const [preset, choose] = useState("");
  const files = Array.from(
    new Set(
      sources
        .split("\n")
        .map((x) => x.trim())
        .filter(Boolean),
    ),
  );
  const refresh = async () => {
    list(await call<Job[]>("list"));
    save(await call("settings"));
  };
  const run = async (task: () => Promise<void>) => {
    busy(true);
    warn("");
    try {
      await task();
    } catch (e) {
      warn(String(e));
    } finally {
      busy(false);
    }
  };
  useEffect(() => {
    if (!isTauri()) {
      warn("Mở Reup Studio bằng ứng dụng desktop để kết nối với Rust Core.");
      return;
    }
    let timer: number | undefined;
    let stopped = false;
    async function connect() {
      try {
        if (!(await call<boolean>("ready"))) {
          if (!stopped) timer = window.setTimeout(connect, 500);
          return;
        }
        await refresh();
        if (stopped) return;
        setReady(true);
        timer = window.setInterval(
          () =>
            call<Job[]>("list")
              .then(list)
              .catch((e) => warn(String(e))),
          1400,
        );
      } catch (e) {
        warn(String(e));
      }
    }
    void connect();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, []);
  if (!ready)
    return (
      <main>
        <section className="panel empty">
          <MonitorPlay />
          <h2>Reup Studio</h2>
          {error ? (
            <p className="warn">{error}</p>
          ) : (
            <>
              <p>
                Đang khởi động PostgreSQL 18. Lần đầu có thể mất khoảng một
                phút.
              </p>
              <progress />
            </>
          )}
        </section>
      </main>
    );
  const navigate = (n: number) => {
    go(n);
    pick(undefined);
    warn("");
  };
  const queued = jobs.filter((j) =>
    ["running", "queued", "pausing"].includes(j.status),
  ).length;
  const change = (id: number, action: string) =>
    run(async () => {
      await call(action, { id });
      await refresh();
    });
  const submit = () =>
    run(async () => {
      await call("enqueue", {
        sources: files,
        rights,
        output,
        options: { ...opts, ...presets()[preset], scratch },
      });
      localStorage.setItem("output", output);
      localStorage.setItem("scratch", scratch);
      localStorage.setItem("options-v3", JSON.stringify(opts));
      setSources("");
      agree(false);
      await refresh();
      navigate(1);
    });
  const props = { run, refresh };
  return (
    <div className="shell">
      <aside>
        <div className="logo">
          <span>
            <MonitorPlay />
          </span>
          Reup <b>Studio</b>
        </div>
        <div className="caption">KHÔNG GIAN LÀM VIỆC</div>
        {pages.map((name, i) => {
          const Icon = [Plus, ListVideo, Settings2][i];
          return (
            <button
              key={name}
              className={page === i ? "selected" : ""}
              onClick={() => navigate(i)}
            >
              <Icon />
              {name}
              {i === 1 && queued > 0 && <small>{queued}</small>}
            </button>
          );
        })}
        <div className="bottom">
          <div className="caption">DỊCH THUẬT</div>
          <button onClick={() => navigate(2)}>
            <i className={config?.configured ? "online" : "offline"} />
            DeepSeek{" "}
            <small>{config?.configured ? "Sẵn sàng" : "Cấu hình"}</small>
          </button>
        </div>
      </aside>
      <main>
        <header>
          <div>
            <div className="caption">TRUNG → VIỆT</div>
            <h1>{current ? "Biên tập video" : pages[page]}</h1>
          </div>
          <span className="pill">
            <Layers3 /> {queued} đang xử lý hoặc chờ
          </span>
        </header>
        {error && (
          <div className="notice">
            <TriangleAlert />
            {error}
            <button onClick={() => warn("")}>
              <X />
            </button>
          </div>
        )}
        {pending && <progress className="busy" />}
        {current ? (
          <Editor job={current} back={() => pick(undefined)} {...props} />
        ) : page === 0 ? (
          <div className="workspace">
            <div>
              <section className="panel">
                <h2>
                  <Link2 />
                  Nguồn video
                </h2>
                <textarea
                  className="urls"
                  placeholder={"Dán URL Bilibili, mỗi dòng một liên kết…"}
                  value={sources}
                  onChange={(e) => setSources(e.target.value)}
                />
                <div className="between">
                  <button
                    onClick={() =>
                      run(async () => {
                        const selection = await open({
                          multiple: true,
                          filters: [
                            {
                              name: "Video",
                              extensions: [
                                "mp4",
                                "mkv",
                                "mov",
                                "webm",
                                "avi",
                                "m4v",
                              ],
                            },
                          ],
                        });
                        if (selection)
                          setSources([...files, ...selection].join("\n"));
                      })
                    }
                  >
                    <Film />
                    Chọn tệp trên máy
                  </button>
                  <small>{files.length} video</small>
                </div>
                <label>
                  Thư mục đầu ra
                  <div className="folder">
                    <input
                      value={output}
                      placeholder="Chọn nơi lưu video và phụ đề"
                      onChange={(e) => dest(e.target.value)}
                    />
                    <button
                      title="Chọn thư mục"
                      onClick={() =>
                        run(async () => {
                          const path = await open({ directory: true });
                          if (path) dest(path);
                        })
                      }
                    >
                      <FolderOpen />
                    </button>
                  </div>
                </label>
                <label>
                  Thư mục tạm khi xuất
                  <div className="folder">
                    <input
                      value={scratch}
                      placeholder="Mặc định trong hồ sơ ứng dụng"
                      onChange={(e) => temp(e.target.value)}
                    />
                    <button
                      title="Chọn thư mục tạm"
                      onClick={() =>
                        run(async () => {
                          const folder = await open({ directory: true });
                          if (folder) temp(folder);
                        })
                      }
                    >
                      <FolderOpen />
                    </button>
                  </div>
                </label>
              </section>
              <section className="panel">
                <h2>
                  <ScanText />
                  Quy trình Việt hóa
                </h2>
                <div className="tabs">
                  {["Duyệt thủ công", "Tự động"].map((v, i) => (
                    <button
                      key={v}
                      className={opts.auto === !!i ? "selected" : ""}
                      onClick={() => set({ ...opts, auto: !!i })}
                    >
                      {v}
                    </button>
                  ))}
                </div>
                <label>
                  Mẫu vùng theo kênh
                  <select
                    value={preset}
                    onChange={(e) => choose(e.target.value)}
                  >
                    <option value="">Không dùng mẫu</option>
                    {Object.keys(presets()).map((k) => (
                      <option key={k}>{k}</option>
                    ))}
                  </select>
                </label>
                {preset && (
                  <p>
                    Áp dụng vùng chữ, HUD và cách che người dẫn đã lưu cho cả
                    lô.
                  </p>
                )}
                <p>
                  {opts.auto
                    ? "Tự tìm chữ và xuất khi không có cảnh báo. Kiểm tra kết quả trước khi sử dụng."
                    : "Khoanh vùng chữ, người dẫn và HUD trước khi dịch. Duyệt từng câu trước khi xuất."}
                </p>
                {(
                  [
                    ["ocr", "Đọc phụ đề tiếng Trung"],
                    ["speech", "Nhận dạng lời thoại"],
                    ["gpu", "Ưu tiên GPU nếu có"],
                  ] as const
                ).map(([k, v]) => (
                  <label className="switch" key={k}>
                    {v}
                    <input
                      type="checkbox"
                      checked={opts[k]}
                      onChange={(e) => set({ ...opts, [k]: e.target.checked })}
                    />
                  </label>
                ))}
              </section>
            </div>
            <section className="panel controls">
              <h2>
                <SlidersHorizontal />
                Thông số xử lý
              </h2>
              <div className="pair">
                {(
                  [
                    [
                      "height",
                      "Chất lượng tải",
                      [
                        [720, "720p"],
                        [1080, "1080p"],
                        [2160, "2160p"],
                      ],
                    ],
                    [
                      "whisper",
                      "Whisper",
                      ["tiny", "small", "medium", "large-v3"],
                    ],
                    [
                      "camera",
                      "Người dẫn",
                      [
                        ["off", "Không che"],
                        ["auto", "Tự tìm"],
                      ],
                    ],
                    [
                      "effect",
                      "Hiệu ứng",
                      [
                        ["blur", "Làm mờ"],
                        ["pixel", "Ô vuông"],
                        ["inpaint", "Nền + Telea"],
                        ["lama", "Nền + LaMa AI"],
                      ],
                    ],
                    ["format", "Định dạng", ["mp4", "mkv"]],
                    ["codec", "Mã hóa", ["h264", "hevc"]],
                  ] as const
                ).map(([key, title, values]) => (
                  <label key={key}>
                    {title}
                    <select
                      value={opts[key]}
                      onChange={(e) =>
                        set({
                          ...opts,
                          [key]:
                            key === "height" ? +e.target.value : e.target.value,
                        })
                      }
                    >
                      {values.map((o) =>
                        typeof o === "string" ? (
                          <option key={o}>{o}</option>
                        ) : (
                          <option key={o[0]} value={o[0]}>
                            {o[1]}
                          </option>
                        ),
                      )}
                    </select>
                  </label>
                ))}
              </div>
              {["inpaint", "lama"].includes(opts.effect) ? (
                <p className="warn">
                  Phục hồi nền có thể gây nhấp nháy.{" "}
                  {opts.effect === "lama" &&
                    "LaMa tải 208 MB lần đầu và chạy chậm trên CPU. Nên xem thử trước."}
                </p>
              ) : (
                <label>
                  Cường độ che · {opts.strength}
                  <input
                    type="range"
                    min="4"
                    max="32"
                    value={opts.strength}
                    onChange={(e) =>
                      set({ ...opts, strength: +e.target.value })
                    }
                  />
                </label>
              )}
              <label>
                Chất lượng · {opts.quality} (thấp hơn là nét hơn)
                <input
                  type="range"
                  min="15"
                  max="32"
                  value={opts.quality}
                  onChange={(e) => set({ ...opts, quality: +e.target.value })}
                />
              </label>
              <label>
                Cỡ chữ · {(opts.size * 100).toFixed(1)}% chiều cao
                <input
                  type="range"
                  min=".03"
                  max=".08"
                  step=".001"
                  value={opts.size}
                  onChange={(e) => set({ ...opts, size: +e.target.value })}
                />
              </label>
              <label className="consent">
                <input
                  type="checkbox"
                  checked={rights}
                  onChange={(e) => agree(e.target.checked)}
                />
                Tôi có quyền dùng video và đồng ý gửi văn bản phụ đề đến
                DeepSeek khi có khóa.
              </label>
              <button
                className="primary wide"
                disabled={
                  pending ||
                  !rights ||
                  !files.length ||
                  !output ||
                  (!opts.ocr && !opts.speech)
                }
                onClick={submit}
              >
                Thêm vào hàng đợi <ArrowRight />
              </button>
            </section>
          </div>
        ) : page === 2 ? (
          config && <Settings {...props} config={config} />
        ) : (
          <>
            <div className="stats">
              {[
                ["Tổng số", jobs.length],
                ["Đang chờ", jobs.filter((j) => j.status === "queued").length],
                [
                  "Đang chạy",
                  jobs.filter((j) => ["running", "pausing"].includes(j.status))
                    .length,
                ],
                [
                  "Chờ duyệt",
                  jobs.filter((j) => ["review", "regions"].includes(j.status))
                    .length,
                ],
                ["Hoàn thành", jobs.filter((j) => j.status === "done").length],
                ["Thất bại", jobs.filter((j) => j.status === "failed").length],
              ].map(([name, count]) => (
                <div key={name}>
                  {name}
                  <strong>{count}</strong>
                </div>
              ))}
            </div>
            {!jobs.length && (
              <section className="panel empty">
                <Film />
                <h2>Chưa có tác vụ</h2>
                <button onClick={() => navigate(0)}>
                  <Plus />
                  Thêm video
                </button>
              </section>
            )}
            {jobs.map((j) => (
              <section className="panel job" key={j.id}>
                <div className="between">
                  <h2>
                    <Film />
                    {basename(j.source)}
                  </h2>
                  <small>{status[j.status]}</small>
                </div>
                {j.error && <p className="warn">{j.error}</p>}
                {j.output && <p>{j.output}</p>}
                {["running", "queued", "pausing"].includes(j.status) && (
                  <>
                    <p>
                      {stages[j.stage]} · {Math.round(j.progress * 100)}%
                    </p>
                    <progress value={j.progress} max={1} />
                  </>
                )}
                <Progress job={j} run={run} />
                <div className="actions">
                  {j.status === "failed" &&
                    ["preview", "render"].includes(j.stage) && (
                      <button onClick={() => change(j.id, "edit")}>
                        Sửa thông số xuất
                      </button>
                    )}
                  {["regions", "review", "done"].includes(j.status) && (
                    <button className="primary" onClick={() => pick(j)}>
                      <CheckCircle2 />
                      {j.status === "done" ? "Xem kết quả" : status[j.status]}
                    </button>
                  )}
                  {j.status === "failed" &&
                    ["ocr", "speech", "camera", "align"].includes(j.stage) && (
                      <button onClick={() => change(j.id, "reselect")}>
                        Chọn lại vùng
                      </button>
                    )}
                  {j.status === "failed" && j.stage === "translate" && (
                    <button onClick={() => change(j.id, "manual")}>
                      Nhập bản dịch thủ công
                    </button>
                  )}
                  {["queued", "running"].includes(j.status) && (
                    <button onClick={() => change(j.id, "pause")}>
                      Tạm dừng
                    </button>
                  )}
                  {["paused", "failed"].includes(j.status) && (
                    <button onClick={() => change(j.id, "resume")}>
                      {j.status === "failed" ? "Thử lại" : "Tiếp tục"}
                    </button>
                  )}
                  {!["cancelled", "done"].includes(j.status) && (
                    <button onClick={() => change(j.id, "cancel")}>Hủy</button>
                  )}
                </div>
              </section>
            ))}
          </>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
