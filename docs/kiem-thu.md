# Reup Studio 0.3 · Báo cáo P0–P4

Ngày 29/12/2026. [Hướng dẫn Windows và RTX 3060](WINDOWS.md) · [Roadmap](../README.md) · [Tiêu chí nghiệm thu](thiet-ke.md). Các kết quả 0.1 và 0.2 ở cuối trang là lịch sử.

## P0 · Môi trường và thiết bị

- Dựng release Tauri 2 bằng MinGW-w64 trong WSL2. Đã chạy EXE trên Windows 11 Intel Arc, kiểm tra màn hình Video mới qua Windows UI Automation, khởi động và thoát ứng dụng. PostgreSQL 18.7 là kho dữ liệu đang dùng.
- Đã chạy setup_gpu.py trong thư mục thử trên Windows, tải và kiểm tra sáu gói NVIDIA theo SHA-256. Kiểm tra nạp DLL không báo lỗi. Bản PyAV liệt kê cuda, bản ONNX Runtime liệt kê CUDAExecutionProvider. Máy này không có NVIDIA. Check-RTX.cmd ghi nhận QSV H.264 và libx264 hoạt động. Whisper CUDA, hai encoder NVENC, NVDEC, YOLOX CUDA và PP-OCR CUDA chưa đạt trên máy này. Cần chạy lại trên RTX 3060.
- Windows dùng onnxruntime-gpu 1.23.2 và đường dự phòng CPU. Detector và recognizer PP-OCRv4 chạy qua RapidOCR. Rust chỉ lập lịch một công đoạn AI. Khi một worker OCR, ASR hoặc theo dõi dùng GPU thoát đột ngột, Core thử lại một lần trên CPU. Bộ nhớ dành cho vùng cấp phát CUDA của phiên YOLOX hoặc LaMa giới hạn 6 GiB. Các thành phần khác có bộ cấp phát riêng nên đây không phải giới hạn VRAM toàn ứng dụng.

## P1 · Nhập, dịch và xuất

- Bài tải chạy yt-dlp với máy chủ HTTP nội bộ có danh sách phát HLS 360p tạo từ clip của dự án. Đã xác minh nhận tiến độ, độ phân giải và thời lượng. Rust vẫn giới hạn đầu vào mạng ở URL Bilibili HTTPS hợp lệ. Chưa có URL Bilibili được phép để kiểm thử trực tiếp.
- Bài tích hợp qua trường hợp thiếu khóa, nhập bản dịch thủ công, lưu nháp PostgreSQL, xem thử và xuất H.264. Thử riêng xem từ giây 8, HEVC/MKV, phông Tahoma, viền, bóng, nền chữ, đường dẫn tạm có dấu và AAC giữ nguyên từng byte sau khi trích ADTS. Không dùng bản dịch tay làm bằng chứng chất lượng DeepSeek. Bài live_and_cache chưa chạy vì thiếu khóa.
- Có thể lấy khung từ video gốc để khoanh vùng, chọn mẫu kênh, lọc câu cần đối chiếu và đổi kiểu chữ. Video không được WebView2 giải mã có thể chỉ hiện ảnh đầu. Chưa kiểm tra tự động mọi thao tác giao diện.

## P2 · Tự động hóa

- tests/layouts.py đặt cùng một dòng của clip dự án ở trên, giữa và dưới khung hình 640×360. Cả ba lần đọc đúng “我们需要更多的红石”, điểm nội bộ 0,997–0,998. Đây là ba biến thể của một dòng chữ, chưa có số đo CER hoặc F1 trên kênh độc lập.
- OCR ưu tiên dải chữ gần giữa theo chiều ngang, xử lý thay đổi hàng điểm ảnh, bỏ vùng HUD tự động. ASR đọc chồng 2 giây mỗi phía, phân từ về một đoạn theo trung điểm. Theo dõi ưu tiên ID đang bám và các ứng viên ở hai cạnh, mở rộng nhanh và thu vùng từ từ. Cần kiểm tra ngoại lệ camera biến mất hoặc chuyển vị trí. Khi không đủ độ phủ hoặc có bất đồng, tác vụ tự động chuyển sang duyệt.

## P3 · Lưu tiến độ, kiểm thử và phát hành

- Kiểm tra trạng thái PostgreSQL, lưu khóa DPAPI, tạm dừng worker trong lúc OCR và tiếp tục. Dừng được kiểm tra qua tiến độ hoặc mỗi giây khi worker im lặng. Giới hạn im lặng 10 phút. Dịch còn phải đợi yêu cầu HTTPS đang thực hiện. Nhật ký hiển thị thời gian và mẫu tài nguyên từng công đoạn. Số đo VRAM là toàn bộ GPU đầu tiên. Với tác vụ dịch Rust, không có mẫu worker.
- tests/test_resume.py tạo video VFR có AAC. Bài thử dừng sau hai đoạn 2 giây rồi ghi hỏng một đoạn trong thư mục tạm. Khi tiếp tục, chỉ đoạn còn toàn vẹn được dùng lại. Luồng âm thanh giữ nguyên, PTS từng khung sai lệch trong ngưỡng 2 ms, không có video đầu ra dở dang. Khi xuất thật, đoạn mặc định dài 120 giây. Đầu ra chỉ được công bố sau khi Core xác nhận. Chưa kiểm thử cắt điện đúng lúc đổi tên tệp.
- tests/long_render.py chạy 10.800 khung 320×180, 1 fps trong 3 giờ thời gian video, 90 đoạn. Kết quả đúng 10.800 giây và 10.800 khung, xuất mất 32,64 giây, RSS lớn nhất theo GNU time 90.668 KiB. Lượt riêng 1920×1080, 1 fps, 1.800 khung mất 33,59 giây, RSS 848.392 KiB. Cả hai dùng testsrc2 không tiếng và phụ đề định sẵn.
- Bài pipeline 30 phút trên WSL2 dùng clip mẫu 640×360, lấy 1 fps và giữ khung cuối cùng với âm thanh im lặng sau phần đầu. Đã chạy import, OCR, Whisper Tiny, YOLOX và ByteTrack, ghép câu, nhánh thiếu khóa DeepSeek, lưu nháp, xem thử và xuất libx264. Thời gian 128,37 giây, RSS lớn nhất 291.820 KiB theo GNU time. Phần lớn video đứng hình nên không suy tốc độ gameplay từ phép đo này.
- 11 bài pytest qua. WSL2 có 4 bài unit Rust qua và 4 bài tích hợp qua khi bật media. Native Windows 11 có 5 bài tích hợp qua trong 99,37 giây bao gồm tạo cụm PostgreSQL riêng. MinGW có cảnh báo `corrupt .drectve at end of def file` khi liên kết binary kiểm thử. Release build, TypeScript, Vite, ESLint, Cargo fmt, Clippy và Ruff đều qua.
- ZIP 0.3 có 9.649 mục, 722.092.926 byte, 1.450.224.164 byte sau giải nén. Đã kiểm CRC, đối chiếu EXE và mã Python bên trong. [SHA-256](../dist/ReupStudio-win64.sha256). Gói portable chưa ký, cần thử thêm Windows 10 sạch, hết đĩa, gián đoạn mạng dài, mất điện, nâng cấp ở nhiều cấu hình và tải 1080p30/60 hàng giờ.

## P4 · Phục hồi nền

tests/benchmark_fill.py so sánh sáu khung 320×180 với nền ô vuông đã biết, có chữ che và vùng HUD. Mô hình [LaMa FP32](https://huggingface.co/Carve/LaMa-ONNX) suy luận một lần, năm khung tiếp theo dùng lại kết quả. Thời gian gồm nạp mô hình từ đĩa. RAM lấy theo mẫu sau mỗi khung. MAE là sai khác tuyệt đối trung bình trước nén trên vùng che ngoài HUD, thang 0–255, càng thấp càng tốt.

| Chế độ | MAE Windows | Giây Windows | RAM Windows (MiB) | MAE WSL2 | Giây WSL2 | RAM WSL2 (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| Làm mờ | 23,939 | 0,203 | 58 | 23,518 | 0,128 | 81 |
| Telea | 41,407 | 0,141 | 59 | 41,407 | 0,116 | 84 |
| LaMa | 6,946 | 11,141 | 663 | 6,946 | 7,487 | 1.031 |

Ba chế độ đều giữ nguyên điểm ảnh trong ô HUD và biến thiên lỗi bằng 0 trên nền tĩnh này. LaMa là mô hình ảnh dùng tại các khung cần điền. Phần xử lý video dùng luồng quang học, kiểm tra viền và ngắt lịch sử khi đổi cảnh. Kết quả chưa cho biết mức nhấp nháy khi lia máy. Cần bộ video Minecraft có nhãn, chấm mù và số đo trên RTX trước khi chọn mặc định. Bản 0.3 vẫn mặc định làm mờ.

## Lịch sử 0.2 · Kiểm thử chuyển sang PostgreSQL 18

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
