# Reup Studio 0.2 · Kiểm thử chuyển sang PostgreSQL 18

**29/12/2026.** Đã loại bỏ rusqlite và libsqlite3-sys khỏi đồ thị phụ thuộc Rust. Bản portable kèm PostgreSQL 18.7 x64. Python chỉ dùng trình đọc SQLite trong bước chuyển dữ liệu một lần khi có tệp của 0.1.

| Kiểm tra | Kết quả |
|---|---|
| Nâng cấp trên WSL2 và Windows 11 | Đã thử dữ liệu lỗi để buộc hoàn tác, sau đó sửa và nhập lại. Giữ ID 23, thời gian, số nguyên lớn trong JSON, token dạng byte và cache tiếng Việt. Mở lại không lặp lịch sử, ID kế tiếp là 24. |
| Kết nối và lưu trữ | Dùng máy chủ PostgreSQL thật, khóa hồ sơ ngăn hai phiên cùng thao tác. Tác vụ đang chạy chuyển sang tạm dừng khi mở lại. Thử lưu khóa DPAPI trên Windows đạt. |
| Pipeline trên Windows 11 | 4/4 bài tích hợp qua, gồm OCR, ASR, xử lý thiếu khóa, nhập bản dịch bằng tay, xem thử và kết xuất QSV trong thư mục tiếng Việt. Thời gian 77,77 giây cho cả bộ có tạo các cụm dữ liệu tạm. |
| WSL2 | 3 bài unit Rust qua, 3 bài tích hợp Rust qua khi bật thử với video. 7 bài Python qua. Vite, TypeScript, ESLint, Rust fmt, Clippy và Ruff đạt. |
| Mở ứng dụng | Giao diện Tauri qua màn hình khởi động, máy chủ 18.7 chỉ nghe trên 127.0.0.1 và đóng có checkpoint khi thoát. Hồ sơ thật trước khi nâng cấp trống, nên kiểm thử chuyển bản ghi dùng cơ sở dữ liệu riêng. |
| Chưa xác minh | Chưa chạy bài gọi DeepSeek trả phí do thiếu khóa. Không kiểm chứng lại NVIDIA hoặc Windows 10. Máy thử bật tên ngắn NTFS cho đường dẫn có dấu. |

ZIP 0.2 có 9.621 mục, 483.926.458 byte. Đã kiểm tra CRC và SHA-256. Xem [hướng dẫn nâng cấp và sao lưu](WINDOWS.md).

## Lưu kết quả lịch sử của bản 0.1

Ngày 29/12/2026. Bản chạy thử nội bộ. [Thiết kế](thiet-ke.md) mô tả mục tiêu dài hạn. Bảng dưới đây phân biệt kết quả đã chạy với phần chưa nghiệm thu.

| Giai đoạn | Đã có trong mã và bằng chứng | Còn thiếu để nghiệm thu |
|---|---|---|
| P0 · Kiểm chứng một phần | Đã chạy Rust ↔ Python qua JSON Lines, OCR, Whisper, YOLOX và ByteTrack. Build release GNU x64 trong WSL2, giải nén và mở trên Windows 11. QSV và libx264 hoạt động. | RTX 3060, CUDA, NVENC, NVDEC, API DeepSeek có khóa, video Bilibili được phép dùng và máy Windows sạch. |
| P1 · MVP thử nghiệm | UI, tệp cục bộ, vùng thủ công, ba hiệu ứng, phụ đề Việt có dấu, chỉnh câu, xem thử 10 giây, xuất MP4 và ASS, SRT, VTT. Đã kiểm tra đường dẫn Unicode. | Chưa xác nhận đường đi URL → dịch thật → xuất. Cần clip thực 30 phút và kiểm tra nhiều codec. Phát lại MKV/HEVC phụ thuộc WebView2. |
| P2 · Tự động hóa một phần | Nhiều nguồn, lịch tuần tự, tìm chữ trong dải dưới, so sánh khung nhỏ, ghép theo thời gian, đánh cờ bất đồng và theo dõi khung người. Auto chuyển sang duyệt khi có cảnh báo. | Chưa có tập gắn nhãn Minecraft. Chưa đo F1, CER, độ che nhầm, lời thoại dài và chất lượng xưng hô theo kênh. |
| P3 · Đã có bản portable | SQLite WAL, lịch sử chuyển bước, tiếp tục từ công đoạn, ASR có checkpoint 60 giây, cache dịch theo nhóm, hủy cây tiến trình Windows qua Job Object, kiểm tra đầu ra, tự đánh số tránh ghi đè. | Chưa kiểm thử đủ sự cố mất điện, hết đĩa, treo worker, tệp VFR phức tạp và video 1080p nhiều giờ. Còn thiếu ký số, dọn cache có hạn mức, quản lý mô hình đầy đủ, số đo tài nguyên trực tiếp trên UI và thử nâng cấp. |
| P4 · Thuật toán thử nghiệm | Dùng khung sạch trong khoảng 0,75 giây nếu vùng biên ít thay đổi. Bỏ lịch sử khi khác cảnh. Dùng OpenCV Telea khi không có vùng phù hợp, giữ vùng HUD. | Chưa có mô hình video inpainting học sâu. Chưa đánh giá nhấp nháy và chất lượng nền trên gameplay thật. Không thể suy ra nền chính xác khi bị che suốt video. |

## Kết quả chạy

- TypeScript, ESLint, Vite production build, Rust fmt, Clippy với cảnh báo là lỗi cho Core Linux và workspace Windows GNU, Ruff đều qua. Python có 7 bài qua, bao gồm bảo vệ HUD, phục hồi nền tĩnh, ghép câu, thoát ký tự ASS và trùng tên tệp.
- Rust trên WSL2 có 4 bài mặc định qua, bài tích hợp media chạy riêng qua. Bài gọi DeepSeek và kiểm tra cache còn bỏ qua do chưa có khóa. Các bài kiểm tra hợp đồng JSON xác minh trường sai, mất câu, ID và chữ Trung còn sót. Chưa kiểm tra phản hồi 429, backoff hay số token tính phí với dịch vụ thật.
- Bản Windows portable có 8.116 mục ZIP, kích thước 440.281.161 byte, giải nén 970.236.958 byte. Đã kiểm tra CRC, đối chiếu SHA-256 và chạy ReupStudio.exe trên Windows 11 Intel Arc. Windows UI Automation đọc được các điều khiển React của màn hình Video mới. Chưa tự động hóa mọi thao tác giao diện.
- Bốn bài Rust native Windows qua trên thư viện vừa giải nén, gồm kiểm tra đầu vào, trạng thái hàng đợi, bảo vệ khóa DPAPI và xử lý video. Bộ test dùng một chương trình Rust gọi cùng Core và runtime của gói. Không cài Python hay build tools vào Windows.
- Chẩn đoán Windows cho kết quả đạt với thư viện AI, H.264 QSV và libx264. Không có nvidia-smi. Whisper CUDA FP16 thất bại ở khởi tạo CUDA. H.264 và HEVC NVENC cùng NVDEC báo thiếu nvcuda.dll. Đã kèm công cụ chạy lại trên máy đích. Pipeline hiện giải mã bằng CPU.

## Phạm vi dữ liệu và hiệu năng

[Clip kiểm thử](../tests/fixtures/Thử%20nghiệm.mp4) do dự án tạo có độ dài 7,90 giây, 640×360, 24 fps, chữ Trung cố định, thanh màu vàng và tiếng Trung tổng hợp eSpeak. OCR qua PP-OCRv4/ONNX khớp “我们需要更多的红石” với điểm 0,997 trên khung mẫu. Whisper Tiny nhận sai “红石” thành “方式”. Bài tích hợp xác nhận lỗi thiếu khóa và nhập câu Việt thủ công, không dùng bản dịch đó để chấm DeepSeek. Không có video thật trong tệp đính kèm.

Bài tích hợp gồm khởi động nhiều tiến trình, nhận diện, đường lỗi thiếu khóa, xem thử **và** xuất lại. WSL2 dùng libx264 mất 8,92 giây, đỉnh RSS do GNU time ghi nhận 377.620 KiB cho phép đo này. Windows dùng QSV mất 38,68 giây cho cả bộ bốn bài trên gói mới giải nén. Kết quả có chi phí nạp thư viện, khác môi trường và không thể dùng so sánh riêng tốc độ encoder. YOLOX và ByteTrack đã giữ cùng ID ở hai lần phát hiện cuối trên bốn lần đưa vào [ảnh tĩnh astronaut của scikit-image](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut). Chưa chứng minh theo dõi được người dẫn di chuyển.

| Hiệu ứng | Thời gian một lần xuất CPU trên WSL2 | Sai khác tuyệt đối trung bình trên thanh màu ở khung đầu, thang 0–255 |
|---|---:|---:|
| Gaussian Blur | 0,931 giây | 1,291 |
| Pixelation | 0,617 giây | 1,291 |
| Phục hồi nền | 2,082 giây | 1,017 |

So khớp SHA-256 luồng AAC trích dưới dạng ADTS ở cả ba đầu ra với nguồn đều giống nhau. Phần hình được mã hóa lại nên vẫn có sai khác sau nén. Bài kiểm tra mặt nạ trước nén giữ nguyên các điểm ảnh trong vùng bảo vệ. Mức RSS lớn nhất của tiến trình Python đo sau ba lượt là 121.080 KiB, không gồm toàn bộ tiến trình phụ hoặc VRAM.

Bài riêng kiểm tra timeline có nguồn FFmpeg testsrc2 dài 3 giờ, 320×180 ở 1 fps, 1.080 câu đã định sẵn, không âm thanh. Render CPU mất 25,47 giây, 10.800 khung, thời lượng 10.800 giây, RSS 86.368 KiB theo GNU time. Đây là thử nghiệm mốc thời gian và xuất theo luồng, không chạy nhận diện hay dịch, chưa đo tải 1080p30/60.

## Điều kiện thử tiếp

1. Chạy [chẩn đoán Windows](WINDOWS.md) trên RTX 3060. Thử video thật với CUDA, QSV nếu có và CPU riêng, ghi peak VRAM và RAM của cả cây tiến trình.
2. Với khóa do chủ tài khoản nhập trực tiếp, thử dịch một nhóm ngắn. Chấm đúng nghĩa, đúng thuật ngữ, giữ nguyên ID và thời gian. Kiểm tra API thật và cache bằng bài live_and_cache trong README.
3. Dùng URL có quyền tải và 30 clip đại diện, tách dữ liệu tinh chỉnh khỏi dữ liệu chấm. Đối chiếu các ngưỡng tại mục 14–15 của thiết kế. Thử Windows 10/11 sạch, mất mạng, gián đoạn khi xuất và chạy lại sau lỗi.
