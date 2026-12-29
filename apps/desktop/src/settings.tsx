import { useState } from "react";
import { KeyRound, Save, Send } from "lucide-react";
import { call, type Prefs, type Props } from "./api";
export function Settings({
  config,
  run,
  refresh,
}: { config: { prefs: Prefs; configured: boolean } } & Props) {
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
    <section className="panel settings">
      <h2>
        <KeyRound />
        DeepSeek API
      </h2>
      <p>
        Chỉ gửi văn bản, ngữ cảnh và bảng thuật ngữ. Mỗi lần thử kết nối có thể
        phát sinh chi phí.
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
                "Kết quả từ cấu hình đã lưu · " + (await call<string>("test")),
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
  );
}
