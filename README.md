# Reup Studio

Ứng dụng desktop Việt hóa video Trung – Việt cho Windows x64. Bản 0.3 dùng Tauri 2, Rust, React/TypeScript, Python và FFmpeg. Dịch mặc định qua [DeepSeek API](https://api-docs.deepseek.com/). Trạng thái hiện tại là **bản thử nghiệm chạy được**, còn các điều kiện nghiệm thu trong [báo cáo kiểm thử](docs/kiem-thu.md).

- [Bản Windows portable](dist/ReupStudio-win64.zip) · [SHA-256](dist/ReupStudio-win64.sha256)
- [Cách sử dụng và kiểm tra GPU](docs/WINDOWS.md) · [Thiết kế đã cập nhật](docs/thiet-ke.pdf)
- [Sơ đồ hệ thống](docs/so-do/kien-truc.svg) · [Luồng video](docs/so-do/pipeline.svg)

## Tiến độ triển khai 0.3

| Giai đoạn | Chức năng hiện có | Đã chạy kiểm tra |
|---|---|---|
| P0 | Công cụ cài thư viện GPU cục bộ, chẩn đoán theo từng bộ xử lý, Tauri và IPC | Windows 11, PostgreSQL 18.7, QSV, CPU. Chờ chạy trên RTX 3060 và gọi API có khóa |
| P1 | Hàng đợi, URL, khoanh vùng trên khung chọn, chỉnh kiểu chữ, lưu nháp, xem 10 giây từ câu chọn và xuất | HLS cục bộ, video mẫu 30 phút ở 1 fps với bản dịch tay, MP4/H.264, MKV/HEVC, giữ AAC. Chưa thử một URL Bilibili có quyền tải |
| P2 | Mẫu vùng cho cả lô, OCR đa vị trí, lọc cảnh báo, Whisper có chồng biên, theo dõi người dẫn bằng YOLOX và ByteTrack | Đọc đúng chữ ở ba bố cục thử. Cần bộ Minecraft gắn nhãn để chấm độ chính xác |
| P3 | Tạm dừng trong công đoạn, kiểm tra worker, tải và xác minh mô hình, nhật ký tài nguyên, dọn tệp, ZIP Windows | Dừng và chạy tiếp OCR, giữ bản nháp, khôi phục đoạn hỏng, kiểm tra PTS video VFR và timeline 3 giờ |
| P4 | Phục hồi nền theo chuyển động, Telea hoặc LaMa, tránh HUD, xuất theo đoạn 120 giây | Đã đo trên nền đối chứng với Windows và WSL2. Cần chấm cảnh chuyển động thật |

Xem [kết quả và phần chưa nghiệm thu](docs/kiem-thu.md) trước khi chạy hàng loạt. Không có khóa hoặc video của người dùng trong gói.

## Bắt đầu trên Windows

Giải nén toàn bộ ZIP vào ổ Windows rồi mở **ReupStudio.exe**. Giữ nguyên thư mục runtime. Chọn **Cài đặt → API Key → Lưu cài đặt → Thử dịch** để kiểm tra khóa. Bài thử gọi API thật. Trong **Video mới**, chọn tệp hoặc thêm URL Bilibili, chọn đầu ra và xác nhận quyền sử dụng. Chọn chế độ duyệt thủ công cho lần đầu. Nếu không có khóa, dùng **Nhập bản dịch thủ công** khi bước dịch báo lỗi.

Bản portable đã kèm Python nhúng, bộ trọng số PP-OCRv4, Whisper Tiny, YOLOX Tiny, FFmpeg, FFprobe và yt-dlp. Whisper lớn hơn tải thêm khi chọn lần đầu. Trên RTX 3060, mở **Setup-RTX.cmd** để cài riêng CUDA 12.8 và cuDNN 9 trong runtime khi cần, sau đó chạy **Check-RTX.cmd** để tạo diagnostics.json. Không cần Python hay WSL trên máy đích. Cần driver NVIDIA, WebView2 và Visual C++ x64 tương thích. Khi không có NVIDIA, ứng dụng có thể dùng Intel QSV hoặc CPU.

Trong **Cài đặt**, tải và kiểm tra Whisper hoặc LaMa để dùng ngoại tuyến. Chỉ dịch qua DeepSeek cần gửi văn bản ra ngoài. Xem cam kết dữ liệu và cách nâng cấp trong [hướng dẫn Windows](docs/WINDOWS.md).

## PostgreSQL 18

Bản portable kèm PostgreSQL 18.7 x64. Rust tự quản lý một cụm dữ liệu riêng cho hồ sơ người dùng, chỉ nghe trên 127.0.0.1 với cổng trống do hệ điều hành chọn và xác thực SCRAM. Không cần cài dịch vụ Windows hay sửa PostgreSQL hệ thống. Máy chủ khởi động khi mở ứng dụng và nhận yêu cầu dừng khi đóng. Chỉ mở một phiên cho mỗi hồ sơ.

Khi nâng cấp 0.1, hãy đóng bản cũ trước. Lần khởi động đầu tiên đọc **queue.sqlite** ở chế độ chỉ đọc và nhập cấu hình, khóa API đã mã hóa, hàng đợi, lịch sử cùng cache dịch trong một giao dịch. Mã tác vụ giữ nguyên để tìm đúng thư mục media. Tệp cũ giữ nguyên, các thay đổi về sau chỉ ghi PostgreSQL. Xem [lưu ý sao lưu](docs/WINDOWS.md).

## Các phần có thể thay đổi độc lập

| Đường dẫn | Nhiệm vụ |
|---|---|
| apps/desktop/src | Nhập nguồn, hàng đợi, khoanh vùng, duyệt câu, xem thử và cấu hình |
| apps/desktop/src-tauri | Cầu nối Tauri, kiểm soát đường dẫn WebView2, chạy lịch nền |
| crates/core/src/lib.rs | Hàng đợi PostgreSQL 18, chuyển trạng thái, điều phối và kiểm tra đầu vào |
| crates/core/src/storage | Khởi động, dừng, khóa hồ sơ, schema PostgreSQL, nhập dữ liệu cũ |
| crates/core/src/translate.rs | Trait Provider, nhóm câu, yêu cầu DeepSeek, kiểm tra ID, cache, thử lại |
| crates/core/src/secret.rs | DPAPI trên Windows. Chỉ đọc biến DEEPSEEK_API_KEY cho host mặc định nếu chưa có khóa lưu |
| crates/core/src/worker.rs, process_tree.rs | IPC JSON Lines với tiến trình theo công đoạn, Windows Job Object |
| workers/python | Nhập và dò media, OCR, ASR, YOLOX, ByteTrack, ghép câu, mặt nạ, ASS, FFmpeg |
| scripts | Đóng gói portable và kiểm tra phần cứng |

Rust là thành phần ghi PostgreSQL 18. Một luồng lập lịch chạy từng công đoạn, giải phóng tiến trình và mô hình trước khi chuyển bước. Rust gửi JSON có version, id, stage, payload qua stdin. Worker báo tiến độ, lỗi hoặc hoàn thành qua stdout, ghi kết quả vào result.json sau khi đổi tên nguyên tử. Mỗi tác vụ có thư mục riêng. Thời gian trong mã là giây theo PTS, vùng là [trái, trên, phải, dưới] chuẩn hóa 0–1. Dữ liệu trung gian có thể chứa nội dung riêng tư.

**Thay đổi so với thiết kế ban đầu** gồm DeepSeek thay dịch cục bộ, PP-OCRv4 qua RapidOCR/ONNX Runtime để tránh đóng gói thêm PaddlePaddle, Python nhúng thay PyInstaller và các module Rust cùng crate để giảm số gói. Python xử lý khung hình và gọi công cụ media bằng danh sách đối số. Rust sở hữu vòng đời worker. Bản 0.3 phát hành dưới dạng ZIP chứa EXE và runtime đi kèm.

## Phát triển và kiểm thử

Cần Rust stable, Node 22, npm, Python 3.10 hoặc 3.11, FFmpeg có libass, FFprobe và yt-dlp trong PATH. Cài thư viện Python vào vùng phụ thuộc riêng. Tại thư mục gốc trên WSL2, sau khi kích hoạt môi trường Python dùng chung, chạy lần lượt các lệnh sau.

```bash
source ~/.venv/bin/activate
python -m pip install --target .tools/python -r workers/python/requirements.txt pytest ruff yt-dlp
export PYTHONPATH="$PWD/.tools/python"
export PATH="$PWD/.tools/python/bin:$PWD/.tools/bin:$PATH"
python scripts/package.py --postgres-only linux
cargo test
cargo clippy --all-targets -- -D warnings
python -m pytest -q
python -m ruff check workers/python tests scripts
npm ci --prefix apps/desktop
npm run lint --prefix apps/desktop
npm run build --prefix apps/desktop
```

Trên Windows dùng `python scripts/package.py --postgres-only windows` khi phát triển. Có thể trỏ REUP_PG_BIN tới thư mục tuyệt đối chứa postgres, pg_ctl và initdb phiên bản 18 khi chạy mã nguồn. Các bài kiểm thử tạo cụm tạm trong thư mục riêng. [Bộ nhị phân Zonky](https://github.com/zonkyio/embedded-postgres-binaries) được tải theo phiên bản và xác minh SHA-256.

Khi chạy worker từ mã nguồn, đặt yolox_tiny.onnx đã xác minh vào .tools/models hoặc trỏ REUP_MODELS đến thư mục chứa mô hình. Có thể tái sử dụng thư mục runtime của ZIP cho REUP_MODELS. Xem URL và checksum trong scripts/package.py. Các tệp Whisper và LaMa dùng phiên bản và SHA-256 trong workers/python/models.json. Rust đặt REUP_CACHE ở models trong hồ sơ ứng dụng. Khi chạy riêng script Python, thư mục mặc định là ~/.cache/reup.

```bash
export REUP_VIDEO="$PWD/tests/fixtures/Thử nghiệm.mp4"
cargo test --test pipeline -- --include-ignored --nocapture
```

Bài tích hợp dùng clip kiểm thử có chữ và giọng tổng hợp. Nó gỡ biến khóa trong tiến trình kiểm thử, xác minh dừng ở bước dịch rồi nhập câu thủ công để kiểm tra render. Riêng bài dưới đây cần biến DEEPSEEK_API_KEY hợp lệ và **có tính phí**. Nó kiểm tra giữ ID, thời gian và chạy lại từ cache với khóa trống.

```bash
cargo test live_and_cache -- --ignored
```

## Dựng bản Windows

Trên Windows x64 có Rust MSVC, Build Tools C++, WebView2, Node và Python có pip, chạy từ thư mục dự án. Khi phát triển dùng npm run tauri -- dev trong apps/desktop với REUP_PYTHON trỏ tới Python Windows đã cài các phụ thuộc. Trang vite riêng không có Rust IPC.

```powershell
npm ci --prefix apps/desktop
npm run build --prefix apps/desktop
cargo build --locked --release -p reup --features custom-protocol
python scripts/package.py --binary target/release/reup.exe
```

Bản 0.3 đã dựng bằng MinGW-w64 trong WSL2. Trên máy đã chuẩn bị MinGW và Rust target x86_64-pc-windows-gnu, thay hai lệnh cuối bằng các lệnh dưới. Cần kiểm tra lại bản tạo ra trên Windows.

```bash
cargo build --locked --release -p reup --target x86_64-pc-windows-gnu --features custom-protocol
python scripts/package.py --binary target/x86_64-pc-windows-gnu/release/reup.exe
```

Script đóng gói PostgreSQL 18.7 vào runtime/postgres, tải các thành phần theo phiên bản đã chọn, kiểm tra SHA-256 cho tệp thực thi tải riêng, Python nhúng và trọng số, cài wheel theo windows.lock và tạo ZIP cùng checksum trong dist. Không dùng riêng tệp exe trong target để phát hành. Chưa ký mã hay hoàn thành rà soát giấy phép để phân phối công khai.

Để chạy lại bài kiểm tra luồng 30 phút, tạo phiên bản 1 fps của clip thử như sau. Khung cuối được lặp và âm thanh được nối thêm khoảng lặng.

```bash
ffmpeg -v error -i "tests/fixtures/Thử nghiệm.mp4" -vf "fps=1,tpad=stop_mode=clone:stop_duration=1800" -af apad -t 1800 -c:v libx264 -preset ultrafast .tools/full30.mp4
REUP_VIDEO="$PWD/.tools/full30.mp4" cargo test --test pipeline full_pipeline -- --ignored --nocapture
```

Các bài độc lập sau kiểm tra mốc thời gian ba giờ với 10.800 khung, bố cục chữ và phục hồi nền trên WSL2.

```bash
export PYTHONPATH="$PWD/workers/python:$PYTHONPATH"
python tests/long_render.py
python tests/layouts.py
python tests/benchmark_fill.py
```

Hai lệnh cuối kiểm tra OCR ở ba vị trí và đo sai số phục hồi trên nền có mẫu đối chứng. Bài LaMa tải mô hình 208 MB trong lần đầu. Xem [hợp đồng đầu vào LaMa](https://huggingface.co/sapienkit/LaMa-ONNX/blob/main/README.md) và [CUDA Execution Provider](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html).

[Xem video xuất thử với bản dịch nhập tay](docs/mau/ket-qua-thu.mp4). Kết quả này chỉ dùng kiểm tra mặt nạ, phụ đề và audio.
