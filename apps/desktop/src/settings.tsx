import { useState } from "react";
import { KeyRound, Save, Send } from "lucide-react";
import { call, type Prefs, type Props } from "./api";
export function Settings({
  config,
  run,
  refresh,
}: { config: { prefs: Prefs; configured: boolean } } & Props) {
  const [model, select] = useState("tiny"),
    [result, note] = useState(""),
    [loading, busy] = useState(false);
  const [prefs, set] = useState(config.prefs),
    [key, setKey] = useState(""),
    [msg, say] = useState("");
  function save(clear = false) {
    run(async () => {
      await call("save", { prefs, key: clear ? "" : key, clear });
      setKey("");
      await refresh();
      say(clear ? "Đã xóa khóa lưu cục bộ" : "Đã lưu cấu hình");
    });
  }
  return (
    <>
      <section className="panel settings">
        <h2>Mô hình và bộ nhớ tạm</h2>
        <p>
          Tải trước để dùng ngoại tuyến. Ứng dụng đối chiếu SHA-256 mỗi lần nạp
          mô hình và tải lại tệp thiếu hoặc sai.
        </p>
        <label>
          Mô hình
          <select value={model} onChange={(e) => select(e.target.value)}>
            <option value="tiny">Whisper tiny · có sẵn</option>
            <option value="small">Whisper small · 486 MB</option>
            <option value="medium">Whisper medium · 1,53 GB</option>
            <option value="large-v3">Whisper large-v3 · 3,09 GB</option>
            <option value="lama">LaMa · 208 MB</option>
          </select>
        </label>
        <div className="actions">
          <button
            disabled={loading}
            onClick={() =>
              run(async () => {
                busy(true);
                note("");
                try {
                  const r = await call<{ bytes: number }>("models", { model });
                  note(
                    model +
                      " · Đã xác minh " +
                      Math.round(r.bytes / 1e6) +
                      " MB",
                  );
                } finally {
                  busy(false);
                }
              })
            }
          >
            {loading ? "Đang tải và kiểm tra…" : "Tải và kiểm tra"}
          </button>
          <button
            onClick={() =>
              run(async () => {
                const n = await call<number>("cleanup");
                note(
                  "Đã dọn " +
                    (n / 1048576).toFixed(1) +
                    " MiB tệp tạm của tác vụ đã xong hoặc đã hủy.",
                );
              })
            }
          >
            Dọn tệp tạm
          </button>
        </div>
        <p>{result}</p>
      </section>
      <section className="panel settings">
        <h2>
          <KeyRound />
          DeepSeek API
        </h2>
        <p>
          Chỉ gửi văn bản, ngữ cảnh và bảng thuật ngữ. Mỗi lần thử kết nối có
          thể phát sinh chi phí.
        </p>
        <label>
          API Key
          <input
            type="password"
            autoComplete="off"
            placeholder={
              config.configured
                ? "Đã cấu hình · để trống để giữ nguyên"
                : "Nhập khóa DeepSeek"
            }
            value={key}
            onChange={(e) => setKey(e.target.value)}
          />
        </label>
        <div className="pair">
          <label>
            Base URL
            <input
              value={prefs.base}
              onChange={(e) => set({ ...prefs, base: e.target.value })}
            />
          </label>
          <label>
            Mô hình
            <input
              value={prefs.model}
              onChange={(e) => set({ ...prefs, model: e.target.value })}
            />
          </label>
        </div>
        <p>
          Khi thay đổi Base URL, hãy nhập khóa mới dành cho máy chủ bạn tin cậy.
        </p>
        <div className="pair">
          {(
            [
              ["batch", "Số câu mỗi nhóm", 1, 32],
              ["timeout", "Thời gian chờ (giây)", 5, 240],
              ["temperature", "Temperature", 0, 2],
              ["retries", "Số lần thử lại", 0, 5],
            ] as const
          ).map(([k, name, min, max]) => (
            <label key={k}>
              {name}
              <input
                type="number"
                min={min}
                max={max}
                step={k === "temperature" ? 0.1 : 1}
                value={prefs[k]}
                onChange={(e) => set({ ...prefs, [k]: +e.target.value })}
              />
            </label>
          ))}
        </div>
        <label>
          Thuật ngữ và quy tắc xưng hô
          <textarea
            value={prefs.glossary}
            onChange={(e) => set({ ...prefs, glossary: e.target.value })}
          />
        </label>
        <div className="actions">
          <button className="primary" onClick={() => save()}>
            <Save /> Lưu cài đặt
          </button>
          <button
            onClick={() =>
              run(async () =>
                say(
                  "Kết quả từ cấu hình đã lưu · " +
                    (await call<string>("test")),
                ),
              )
            }
          >
            <Send /> Thử dịch
          </button>
          <button onClick={() => save(true)}>Xóa khóa</button>
        </div>
        <p>{msg}</p>
      </section>
    </>
  );
}
