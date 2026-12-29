# Thiết kế ứng dụng Việt hóa video Trung – Việt

**Kiến trúc đã duyệt · Bản 03 · Windows 10/11 x64 · Phát triển trong WSL2**

## 01. Quyết định kiến trúc

> **Chọn Tauri 2 + Rust + React/TypeScript + Python AI Worker.** Rust quản lý từng tác vụ từ lúc nhập nguồn đến lúc lưu tệp. Python chạy mô hình trong tiến trình riêng. FFmpeg áp dụng hiệu ứng và mã hóa video. Người dùng có thể sửa một câu rồi xuất lại mà không phải chạy lại AI.

### Mức khả thi theo tình huống

| Tình huống | Đánh giá kỹ thuật | Cách kiểm soát |
|---|---|---|
| Video có phụ đề ổn định, khung người dẫn cố định | Cao với hai vùng do người dùng xác nhận | Lưu vùng mẫu theo kênh, cho phép sửa theo thời gian. |
| Chữ đổi vị trí, nhiều màu, có HUD hoặc bình luận bay | Khả thi nhưng cần dữ liệu kiểm thử thật | Chỉ che khi có bằng chứng thị giác. Xem lại các đoạn xung đột. |
| Người dẫn di chuyển, biến mất hoặc dùng avatar | Khó tự động hóa hoàn toàn | Theo dõi theo cảnh, cho đặt khung mốc và tắt tính năng cho từng video. |
| Khôi phục chính xác nền bị chữ che | Không thể bảo đảm từ hình gốc | Mặc định làm mờ. Thử phục hồi nền ở giai đoạn nghiên cứu. |

### Phạm vi triển khai

- **Bản đầu** nhận tệp cục bộ hoặc URL Bilibili hợp lệ. Chạy một video mỗi lần, hỗ trợ hàng đợi, vùng thủ công, đọc chữ (OCR), nhận dạng lời nói (ASR), dịch bằng DeepSeek API, duyệt và xuất MP4 H.264 cùng phụ đề rời.
- **Bản tiếp theo** tự định vị vùng, theo dõi người dẫn, xử lý hàng loạt không cần giám sát khi đủ tin cậy, thêm HEVC và MKV.
- **Điều kiện đầu tư tiếp** là mẫu thử trên video Minecraft thực tế giữ được giao diện trò chơi (HUD) và bản cài Windows chạy độc lập. Đo hai điều này trước khi hoàn thiện giao diện.

### Cơ sở đánh giá

Tệp đính kèm chứa yêu cầu bằng văn bản. Chưa có video hoặc ảnh tham chiếu để xác định vùng thật. Máy phát triển hiện báo Windows 11, WSL2, khoảng 31,7 GiB RAM hệ thống và Intel Arc Graphics. Chưa thấy NVIDIA qua truy vấn Windows hay `nvidia-smi`. Mọi chỉ tiêu RTX 3060 dưới đây là mục tiêu cần đo trên máy đích.

## 02. Lựa chọn công nghệ

### Ba hướng triển khai desktop

| Phương án | Lợi thế trong dự án này | Chi phí và kết luận |
|---|---|---|
| **Tauri 2 + Rust + React** | Dùng WebView2 có sẵn hoặc cài kèm. Rust phù hợp quản lý tiến trình, tệp và trạng thái bền vững. React thuận tiện cho timeline và trình chỉnh sửa. | Duy trì Rust, TypeScript và Python, phải kiểm thử IPC và bộ cài. Chọn cho vòng đời dài. |
| PySide6 + Python | Thử mô hình và dựng công cụ nội bộ nhanh, ít ranh giới ngôn ngữ. | Vẫn cần tách mô hình nặng khỏi UI. Đóng gói Qt cùng các thư viện AI và làm trình biên tập tùy biến cần công sức. Phù hợp nếu mục tiêu thu hẹp thành công cụ cá nhân. |
| Electron + React | Chủ động phiên bản Chromium, hệ sinh thái giao diện phong phú. | Phân phối thêm Chromium và Node, vẫn cần worker cho AI. Hợp lý nếu đội ngũ đã có ứng dụng Electron cần tái sử dụng. |

Dung lượng bản cài hoàn chỉnh chủ yếu đến từ mô hình, thư viện suy luận và công cụ media. Lợi ích chính của Tauri ở đây là giới hạn quyền của giao diện và tách vòng đời của các tiến trình. Xem [mô hình phân quyền Tauri](https://v2.tauri.app/security/capabilities/) và [yêu cầu Windows](https://v2.tauri.app/start/prerequisites/).

### Các khối xử lý

| Thành phần | Chọn và lý do | Đánh đổi cần xử lý |
|---|---|---|
| Nguồn | [yt-dlp](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) có bộ trích xuất BiliBili. Tách từng nền tảng qua bộ tiếp nhận nguồn. | Trang có thể thay đổi hoặc giới hạn chất lượng. Luôn hỗ trợ tệp sẵn có. |
| Media | FFprobe lấy thông số, FFmpeg ghép luồng, lọc và mã hóa. OpenCV đo biến đổi trên ảnh nhỏ. | Lọc trên CPU có thể chậm hơn bộ mã hóa GPU. Đo cả chuỗi. |
| AI | Python có thư viện OCR, ASR và nhận diện. Chạy tiến trình riêng theo công đoạn. | Khởi tạo chậm và dễ xung đột DLL. Tái sử dụng mô hình trong cùng công đoạn. |
| Lưu trữ | PostgreSQL 18 cục bộ cho hàng đợi, cấu hình, lịch sử và cache dịch. Tệp cho dữ liệu lớn. | Tệp và cơ sở dữ liệu có thể lệch nhau sau sự cố. Đối soát lúc mở lại. |

## 03. Sơ đồ kiến trúc hệ thống

![Sơ đồ kiến trúc desktop, Rust, worker, công cụ media và lưu trữ](so-do/kien-truc.svg)

### Ranh giới trách nhiệm

- **React** gửi lệnh có kiểu dữ liệu qua Tauri, nhận trạng thái và sự kiện. WebView chỉ được đọc bản xem thử do Rust cấp quyền. Không cung cấp lệnh shell tổng quát cho giao diện.
- **Rust** là nơi duy nhất đổi trạng thái tác vụ và ghi PostgreSQL 18. Mỗi tiến trình con nhận đúng đầu vào của công đoạn. Rust kiểm tra kết quả, cấp tài nguyên và giám sát thời gian chờ.
- **Python AI Worker** chạy dưới dạng tiến trình con. Giao tiếp hai chiều qua stdin/stdout, mỗi dòng là một thông điệp JSON. Log đi riêng qua stderr. Không mở cổng mạng cho IPC.
- **Công cụ media** đọc và ghi theo luồng. Rust truyền đường dẫn và khoảng thời gian. Khung hình gốc không đi qua React hoặc JSON. Mô hình AI và công cụ media trao đổi kết quả qua tệp trong thư mục tác vụ.
- **DeepSeek API** do Rust gọi qua HTTPS sau khi người dùng đồng ý. Chỉ gửi văn bản và ngữ cảnh dịch. Nếu không có khóa, có thể nhập tay bản dịch từ hàng đợi. Các bước nhận diện và kết xuất chạy trên máy.

> Nếu worker hết bộ nhớ, Rust có thể khởi động lại riêng công đoạn đó. Giao diện, bản dịch đã sửa và các tác vụ còn lại vẫn được giữ.

## 04. Sơ đồ xử lý một video

![Sơ đồ từ nguồn đến OCR, nhận dạng tiếng nói, dịch, duyệt và xuất](so-do/pipeline.svg)

Ba nhánh phân tích có đầu vào độc lập. GPU phục vụ tuần tự từng nhánh. Có thể tắt nhánh người dẫn. Chế độ tự động chuyển sang chờ duyệt nếu vùng che đụng HUD, mất dấu người dẫn, câu dịch thiếu ID sau khi thử lại hoặc OCR và lời nói mâu thuẫn quá ngưỡng đã hiệu chỉnh.

### Tiếp nhận và kiểm tra nguồn

1. Tách URL theo dòng, loại trùng theo mã video và phần đã chọn, xác nhận quyền sử dụng. Dùng [đầu ra có cấu trúc của yt-dlp](https://github.com/yt-dlp/yt-dlp#embedding-yt-dlp) để lấy các định dạng khả dụng, giới hạn độ phân giải và hiện tốc độ, phần trăm, ETA nếu có.
2. Kiểm tra dung lượng trước khi tải, giữ tệp gốc riêng. Nếu cần, ghép audio và video bằng cách sao chép luồng. Nếu không truy cập được nguồn, báo nguyên nhân và cho nhập tệp hợp lệ.
3. FFprobe đọc codec, độ phân giải, tỷ lệ điểm ảnh, xoay, màu, các luồng âm thanh và mốc thời gian. Video thiếu audio vẫn có thể chạy OCR. Nếu không có cả chữ lẫn giọng, dừng để người dùng quyết định.


## 05. Nhận diện vùng cần che

### Phụ đề cứng và giao diện Minecraft

1. **Khoanh vùng tìm kiếm.** Lấy mẫu nhiều cảnh đầu, giữa và cuối, ưu tiên nửa dưới gần tâm. Dò thêm toàn khung thưa hơn để phát hiện bố cục mới. Cho vẽ vùng tìm kiếm và vùng cấm che, ví dụ thanh máu, thanh vật phẩm, tâm ngắm và khung chat. Các vùng là gợi ý ban đầu, có thể sửa theo từng cảnh.
2. **Tìm thay đổi với chi phí thấp.** Trên ảnh nhỏ, đo thay đổi của nét chữ, màu viền và thành phần liên thông ở 4–6 mẫu/giây. Bổ sung lần dò định kỳ để hạn chế bỏ sót. Khi có thay đổi, chọn vài khung rõ nét để chạy [PaddleOCR](https://www.paddleocr.ai/main/en/version3.x/pipeline_usage/OCR.html). Thử PP-OCRv5 mobile trước, so sánh bản server khi chữ nhỏ hoặc cách điệu.
3. **Ổn định qua thời gian.** Gom dòng theo tọa độ và khoảng cách, liên kết theo độ giao nhau của hộp và độ giống văn bản. Dùng nhiều quan sát để xác nhận xuất hiện hoặc biến mất. Làm mượt hộp, giữ một khoảng ngắn khi OCR hụt. Tách tại điểm cắt cảnh. Quay lại đọc từng khung quanh biên để tinh chỉnh theo thời điểm trình chiếu.
4. **Tạo mặt nạ.** Nới hộp vừa đủ phủ viền chữ, loại vùng bảo vệ. Tách hộp từng dòng nếu che cả khối sẽ chạm HUD. Chữ chạy ngang, số điểm cố định và chat nhiều dòng là tín hiệu loại trừ. Nếu chữ đè trực tiếp lên HUD, báo xung đột để duyệt.

Với 1 giờ ở 60 fps có 216.000 khung. Lấy mẫu 5 Hz tạo 18.000 phép kiểm tra ảnh nhỏ, chỉ một phần cần OCR. Việc giải mã vẫn có thể phải đọc các khung trung gian. Chữ tồn tại dưới 200 ms có thể lọt giữa hai mẫu.

Ví dụ, nếu chữ hiện từ 12,40 đến 14,00 giây nhưng lời nói kéo dài đến 14,35 giây, mặt nạ chữ phải tắt lúc 14,00. Có thể giữ câu Việt thêm 0,35 giây nếu chưa có câu kế tiếp và bố cục vẫn an toàn.

### Người dẫn và khung camera

- **Bản đầu** cho đặt hình chữ nhật, độ mờ và khoảng hiệu lực. Lưu tọa độ chuẩn hóa trên hình đã xoay đúng chiều. Ưu tiên che toàn ô camera cố định, bao gồm vai và thân.
- **Tự động** thử [YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) loại người kết hợp tín hiệu khuôn mặt, biên ô và độ bền vị trí gần góc. [ByteTrack](https://github.com/FoundationVision/ByteTrack) nối các phát hiện giữa khung hình. Theo dõi riêng người dẫn tách nền, nội suy giữa các mốc và đặt lại khi đổi cảnh.
- **Giới hạn** gồm avatar, camera trong suốt, người bị cắt nửa thân và nhân vật trong game. Khi mất dấu quá ngưỡng, chuyển sang duyệt. Nếu người dùng yêu cầu ẩn danh, chặn xuất đến khi xác nhận vùng an toàn. Làm mờ đơn thuần không bảo đảm ẩn danh.

## 06. Từ lời thoại đến bản dịch Việt

### Ghép hai nguồn bằng thời gian

Trích riêng bản âm thanh phân tích mono 16 kHz. Dùng [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper) ở chế độ chép lời `zh`, bật lọc vùng có giọng nói (VAD), lấy thời gian đoạn và từ khi cần. Chia cửa sổ 30–60 giây có chồng lấn khoảng 1–2 giây, cộng mốc gốc và khử trùng tại biên. Thử `small` trước, so với `large-v3` trên đoạn khó.

Tiếng nổ và nhạc có thể kích hoạt nhận dạng sai. VAD mạnh có thể bỏ mất câu ngắn. Đối chiếu xác suất im lặng, lặp bất thường và tín hiệu OCR. Giữ hai bản gốc cho người duyệt, không cộng trực tiếp hai điểm tin cậy khác thang đo.

| Bằng chứng | Văn bản và thời gian để dịch | Quyết định che |
|---|---|---|
| OCR và lời nói gần khớp | Ghép theo giao thời gian, thứ tự và độ giống chữ đã chuẩn hóa. Cho phép một câu nói ứng với nhiều dòng. | Bám thời gian hiện chữ và hộp OCR. |
| Chỉ thấy phụ đề rõ | Dịch nếu xác nhận là lời dẫn hoặc chú thích cần dịch. | Che đúng khoảng hiện chữ. |
| Chỉ có giọng nói | Tạo câu theo ASR tại vị trí an toàn nếu bật bổ sung lời nói. | Không tạo mặt nạ từ giọng nói. |
| Nội dung mâu thuẫn | Kiểm tra độ trễ theo cảnh, giữ cả hai phương án, gắn cờ duyệt. | Không đoán vùng khi hình ảnh thiếu bằng chứng. |

### Dịch theo ngữ cảnh và giữ quyền sửa

- [DeepSeek API](https://api-docs.deepseek.com/) là dịch vụ mặc định. Rust dùng deepseek-flash, tắt thinking và yêu cầu [đầu ra JSON](https://api-docs.deepseek.com/guides/json_mode/). Không cần nạp mô hình dịch vào VRAM. Áp dụng từ điển Minecraft và cho người duyệt sửa tiếng lóng, giọng kể.
- Chia lô khoảng 10–20 câu, kèm 2–3 câu lân cận làm ngữ cảnh. Dùng từ điển theo dự án, ví dụ “hồng thạch” hoặc “đá đỏ” theo quy ước của kênh. Bắt buộc trả về đúng ID, không sửa thời gian. Kiểm tra thiếu, trùng, sai ngôn ngữ, tên riêng và câu quá dài.
- Rust tách nhà cung cấp qua trait Provider. Cache dựa trên ngữ cảnh, từ điển, phiên bản lời nhắc, máy chủ, model và nhiệt độ. Thử lại lỗi mạng, 408, 429 và 5xx với thời gian chờ tăng dần. Bảo vệ khóa bằng DPAPI.

## 07. Xem thử và kết xuất

### Một dòng thời gian cho mọi định dạng

Dùng thời gian trình chiếu (PTS) và cơ số thời gian của nguồn để quy đổi sang micro giây, cùng mốc cho cả hình và tiếng. Khoảng hiệu lực gồm thời điểm bắt đầu và loại thời điểm kết thúc. Giữ độ lệch gốc giữa hai luồng. Không suy thời gian từ số thứ tự khung chia FPS khi nguồn có tốc độ khung hình biến đổi (VFR).

- Trình xem tạo bản nhẹ H.264/AAC khi WebView2 không phát được nguồn. Ánh xạ thao tác kéo chuột qua phần ảnh thật, trừ dải đen và hệ số phóng. Xem thử 5–10 giây quanh câu đã sửa bằng cùng bộ dựng hiệu ứng, font và độ phân giải xuất.
- ASS lưu vị trí, màu chữ, font, cỡ chữ, viền, bóng và nền. Đo chiều rộng theo font tiếng Việt, ưu tiên tối đa hai dòng. Nếu quá dài, chia câu theo nhịp đọc hoặc yêu cầu biên tập. Neo tại tâm hộp chữ gốc và dịch chuyển khi va chạm vùng bảo vệ. SRT/VTT ưu tiên thời gian và văn bản, không bảo toàn đầy đủ kiểu ASS.

### Một lần mã hóa hình cho bản cuối

| Bước | Cách thực hiện |
|---|---|
| Làm mờ hoặc tạo ô vuông | Vùng cố định dùng crop, gblur hoặc thu nhỏ rồi phóng bằng nearest-neighbor, sau đó overlay có điều kiện thời gian. Vùng động dùng mặt nạ bám PTS với maskedmerge. Sinh mặt nạ theo luồng có bộ đệm giới hạn. |
| Chèn phụ đề | Dùng [FFmpeg có libass](https://www.ffmpeg.org/ffmpeg-filters.html#subtitles) sau khi che cả hai vùng. Kiểm tra dấu Việt và thay thế ký tự điều khiển ASS từ nội dung bên ngoài. |
| Mã hóa và ghép | Mặc định giữ độ phân giải, nhịp khung và tỷ lệ ảnh. Xuất H.264/MP4, thêm HEVC/MKV sau. Cho chọn chất lượng hoặc bitrate theo dung lượng ước tính. [Sao chép audio](https://ffmpeg.org/ffmpeg.html#Streamcopy) nếu tương thích, nếu không đề xuất MKV hoặc xin phép đổi sang AAC. |
| Kiểm tra tệp | Ghi tên tạm trong thư mục đích, kiểm tra luồng, thời lượng, giải mã mẫu và đồng bộ. Đổi tên theo cơ chế không thay thế tệp có sẵn, tự thêm số nếu trùng. |

> Lọc hình buộc phải mã hóa lại video. Vùng ngoài mặt nạ vẫn có thể thay đổi nhẹ do nén. [LaMa](https://github.com/advimman/lama) phục hồi từng ảnh có thể gây nhấp nháy hoặc bịa chi tiết vật phẩm. Chỉ thử trên đoạn ngắn và so sánh với làm mờ.


## 08. Hàng đợi, IPC và khôi phục

### Quyền sở hữu dữ liệu

| Dữ liệu | Nội dung tối thiểu | Quy tắc |
|---|---|---|
| `jobs`, `runs` | Nguồn, cấu hình đã chốt, trạng thái, lần chạy, thời gian, mã lỗi | Mỗi lần thử có ID riêng, bỏ sự kiện trễ từ lần cũ. |
| `artifacts` | Công đoạn, đoạn thời gian, đường dẫn tương đối, hàm băm, phiên bản | Chỉ tái sử dụng khi khớp đầu vào, mô hình và cấu hình liên quan. |
| `cues`, `revisions` | ID, thời gian, OCR, ASR, tiếng Việt, điểm tin cậy, cờ sửa tay | Lưu lịch sử và khả năng hoàn tác. |
| `tracks`, `keyframes` | Loại vùng, khoảng hiện, hình học chuẩn hóa, cường độ, vùng bảo vệ | Có thể sửa vùng che mà giữ nguyên câu dịch. |

### Hợp đồng giao tiếp

Rust mở worker và kiểm tra phiên bản giao thức qua `hello`. Mỗi thông điệp gồm `version`, `job_id`, `run_id`, `stage`, `seq`, `type` và `payload`. Lệnh chính gồm `start`, `pause`, `cancel`. Worker phản hồi `progress`, `checkpoint`, `completed` hoặc `failed` cùng mã lỗi và khả năng thử lại. Kết quả lớn chỉ trả tham chiếu tệp. Giới hạn kích thước dòng, kiểm tra schema và gom sự kiện UI khoảng 4 lần/giây.

### Khi tác vụ bị gián đoạn

1. Luồng chính đi từ chờ đến chạy, có thể chờ duyệt, sau đó kết xuất, kiểm tra và hoàn tất. Tạm dừng có hiệu lực khi worker xác nhận đã lưu đoạn đang xử lý. Hủy sẽ dừng cây tiến trình theo thời hạn, không đụng tệp nguồn.
2. Mỗi đoạn hoàn tất được ghi tệp tạm, đóng, đổi tên rồi ghi nhận trong giao dịch PostgreSQL 18. Sau khi mở lại, kiểm tra tác vụ dang dở, đối chiếu tệp và chạy lại từ đoạn chưa hợp lệ đầu tiên. Giữ phần chồng lấn để không mất câu tại biên.
3. Khi mất mạng, thử lại có giới hạn và giãn cách. Khi hết đĩa, dừng chờ xử lý. Sửa câu chỉ làm mất hiệu lực bản ASS, bản xem thử và kết xuất liên quan. Đổi vùng OCR sẽ phải ghép và dịch lại phần bị ảnh hưởng, giữ bản sửa tay để đối chiếu.
4. **Giới hạn MVP** là phải mã hóa lại từ đầu nếu dừng giữa lượt render. Bảo toàn kết quả phân tích. Chỉ thêm render theo đoạn sau khi kiểm tra điểm nối, khung khóa, âm thanh và nguồn VFR.

## 09. Ngân sách RTX 3060 12 GB

> **Khởi điểm thử nghiệm** là một công đoạn AI dùng GPU tại một thời điểm, giới hạn mềm khoảng 9 GiB cho ứng dụng và chừa khoảng 3 GiB cho hiển thị, driver và dao động. Giảm tiếp theo bộ nhớ thực sự còn trống. Đây là chính sách lập lịch, không phải giới hạn phần cứng.

| Công đoạn | Cấu hình thử đầu tiên | Khi chạm ngân sách |
|---|---|---|
| OCR | OpenCV trên CPU để lọc thay đổi, PP-OCR mobile theo vùng, lô 1–4 ảnh. | Hạ lô, giới hạn kích thước ảnh, chuyển CPU. |
| Theo dõi | YOLOX nhỏ, suy luận thưa trong vùng, ByteTrack trên CPU. | Giảm số mẫu, dùng vùng cố định được xác nhận. |
| ASR | Faster-Whisper FP16, lô 1, dùng INT8/FP16 nếu backend hỗ trợ. | Giảm mô hình, chạy INT8 trên CPU. |
| Dịch | DeepSeek API, 16 câu mỗi nhóm theo mặc định. Không dùng VRAM cho mô hình dịch. | Giảm nhóm, thử lại có giới hạn, giữ cache và cho phép nhập tay. |
| Render | So sánh giải mã CPU với NVDEC, lọc và chèn ASS trên CPU, mã hóa NVENC. | Thử QSV trên Intel nếu khả dụng, cuối cùng dùng encoder CPU có trong bản FFmpeg. |

[Đo tham khảo của Faster-Whisper](https://github.com/SYSTRAN/faster-whisper#large-v2-model-on-gpu) trên RTX 3070 Ti 8 GB với large-v2 ghi nhận 4.525 MB ở FP16 và 6.090 MB khi tăng batch lên 8. Các số này minh họa chi phí tăng lô. Cần đo lại từng model trên RTX 3060.

### Quy tắc vận hành

- Nạp mô hình một lần cho cả công đoạn, xử lý các đoạn nối tiếp, giải phóng bằng cách thoát tiến trình trước khi cấp GPU cho mô hình kế tiếp. Nếu hết VRAM, lưu tiến độ, giảm lô và thử lại một lần rồi chuyển cấu hình nhẹ.
- Giữ hàng đợi khung hình hữu hạn. Không lưu toàn bộ video dưới dạng ảnh. Hạn chế tải song song theo tốc độ đĩa và dung lượng còn lại. Giữ một suất render cho tới khi có số đo thực tế.
- [RTX 3060 hỗ trợ phần cứng video NVIDIA](https://developer.nvidia.com/video-encode-decode-support-matrix). Khi dùng bộ lọc CPU, chi phí sao chép từ GPU có thể làm mất lợi thế của NVDEC. So sánh thời gian toàn tuyến với [FFmpeg tăng tốc NVIDIA](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/ffmpeg-with-nvidia-gpu/index.html) và [QSV](https://ffmpeg.org/ffmpeg-codecs.html#QSV-Encoders) bằng một đoạn mã hóa thật.

## 10. Từ WSL2 đến Windows native

### Phân công môi trường

| Trong WSL2 | Trên Windows x64 |
|---|---|
| Phát triển React, kiểm tra kiểu, unit test Rust thuần, thử mô hình trên dữ liệu mẫu, kiểm thử hợp đồng IPC. | Kiểm tra WebView2, đường dẫn, DPAPI, điều khiển tiến trình, DLL, driver, font, codec và bộ cài. |
| Dùng môi trường Python Linux và thư viện Linux. Có thể kiểm thử CPU trước. | Dùng bản mã nguồn cùng commit trong thư mục NTFS, môi trường Python Windows sạch, cài lại Node dependencies và Rust target MSVC. |

### Cấu hình GPU trên máy có NVIDIA

1. **Windows** cài driver NVIDIA tương thích, khởi động lại khi cần. Trong PowerShell kiểm tra `nvidia-smi`, `wsl --update` và `wsl -l -v`. Xác nhận distro chạy WSL phiên bản 2. Nếu máy chỉ thấy Intel, giữ chế độ CPU và kiểm tra QSV riêng.
2. **WSL2** kiểm tra `nvidia-smi` hoặc `/usr/lib/wsl/lib/nvidia-smi`. Theo [hướng dẫn CUDA trong WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html), driver dùng từ Windows. Không cài driver hiển thị NVIDIA Linux trong WSL. Nếu phải biên dịch CUDA, chọn gói toolkit đúng phiên bản như `cuda-toolkit-X-Y` từ kho NVIDIA.
3. **Từng hệ điều hành** khóa phiên bản Python, framework, CTranslate2, CUDA runtime, cuBLAS và cuDNN. [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper#gpu) mô tả tổ hợp CUDA 12 và cuDNN 9 cho các bản CTranslate2 tương ứng. Kiểm tra bằng suy luận thật. Tách gói OCR và ASR nếu DLL xung đột. Không buộc máy người dùng cài bộ công cụ biên dịch CUDA.

### Quy trình phát hành đề xuất

1. Dùng máy Windows hoặc CI Windows cho bản chính thức. Chuẩn bị [C++ Build Tools, Windows SDK, Rust MSVC, WebView2](https://v2.tauri.app/start/prerequisites/) và Node LTS, Python x64 đã khóa.
2. Đóng gói Python nhúng, wheel Windows và DLL cạnh tệp thực thi. Bản portable thử nghiệm dùng target GNU từ WSL2, sau đó kiểm tra trực tiếp trên Windows. Không dùng thư viện Linux trong gói.
3. Chạy kiểm thử cài đặt trên máy Windows sạch không có WSL, Python, FFmpeg hay công cụ lập trình. Kiểm thử GPU riêng trên máy thật có RTX 3060. Không dùng kết quả CI CPU để chứng nhận hỗ trợ CUDA.

## 11. Bộ cài, mô hình và an toàn

### Tạo bộ cài Windows

- Bản portable do scripts/package.py dựng. ZIP chứa ứng dụng Tauri, WebView2Loader khi cần, Python nhúng, mô hình nhỏ, FFmpeg, FFprobe và yt-dlp trong runtime. Tầng Rust gọi worker trong thư mục này. Không cần Python hệ thống.
- Nếu bổ sung NSIS hoặc WiX, khai báo cả runtime dưới [bundle.resources](https://v2.tauri.app/develop/resources/) và kiểm thử cài mới trước khi phát hành. Lệnh đóng gói Tauri đơn lẻ hiện chưa tạo bộ cài đủ thư viện.
- Ưu tiên NSIS. Dùng [WebView2 offlineInstaller](https://v2.tauri.app/distribute/windows-installer/) cho máy thiếu mạng. Ký ứng dụng và bộ cài, kiểm tra Visual C++ runtime. Tách gói CUDA lớn khỏi bộ cài cơ bản. Bản ngoại tuyến cần kèm cả gói mô hình đã chọn.

### Quản lý mô hình

Rust quản lý danh mục có chữ ký gồm ID, phiên bản, backend, kích thước, SHA-256, giấy phép, URL được phép và phiên bản worker tương thích. Hiển thị tổng dung lượng trước khi tải. Hỗ trợ tải tiếp vào tệp tạm, kiểm tra hash, chạy thử rồi chuyển phiên bản đang dùng. Giữ phiên bản cũ cho tác vụ dở dang. Có thể nhập gói đã xác minh từ ổ cứng. Không tải mã thực thi tùy ý từ kho mô hình.

### Bảo vệ dữ liệu và kiểm soát phát hành

- Chỉ nhận HTTPS từ miền nền tảng được hỗ trợ, xác minh đích chuyển hướng và từ chối địa chỉ nội bộ. Truyền đối số riêng, tắt cấu hình ngoài ý muốn của yt-dlp, không ghép chuỗi lệnh. Dùng tên nội bộ an toàn cho filtergraph. Dùng PathBuf và API Unicode của Windows. Giữ nguyên tên hiển thị, lọc ký tự và tên thiết bị bị cấm khi tạo tên tệp. Không đưa thư mục nguồn vào danh sách dọn tệp.
- Giữ khóa API theo người dùng bằng [Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata). Không ghi khóa, cookie, URL có token hoặc toàn bộ lời thoại vào log. Chỉ cấp quyền cần thiết cho cửa sổ Tauri.
- Kiểm tra giấy phép từng bản dựng, font, trọng số, DLL và yêu cầu phân phối kèm. Đặc biệt xem [FFmpeg](https://ffmpeg.org/legal.html) và [bản thực thi yt-dlp](https://github.com/yt-dlp/yt-dlp#license). Lưu danh mục phiên bản, thông báo bản quyền và nguồn tương ứng khi cần trước khi phát hành.


## 12. Cấu trúc dự án và giao diện

### Cây thư mục đề xuất

```text
reup/
├── apps/desktop/
│   ├── src/                React, TypeScript, giao diện và trạng thái hiển thị
│   └── src-tauri/          Lệnh Tauri, quyền, WebView2, vòng đời tiến trình
├── crates/
│   ├── core/               Hàng đợi, trạng thái, lịch GPU, thử lại
│   ├── media/              Nguồn tải, FFprobe, hiệu ứng, xem thử, xuất
│   ├── storage/            PostgreSQL 18, chuyển dữ liệu, checkpoint
│   ├── providers/          Dịch qua API, hạn mức, kho bí mật
│   └── models/             Danh mục, tải, xác thực và chọn phiên bản
├── workers/python/
│   ├── runtime/            IPC, kiểm tra tài nguyên, ghi tiến độ
│   ├── vision/             Vùng chữ, OCR, người dẫn, theo dõi
│   ├── speech/             VAD, ASR, khử trùng qua biên đoạn
│   ├── alignment/          Ghép OCR và lời nói, đánh dấu cần duyệt
│   └── render/             Hiệu ứng, mặt nạ, phụ đề và mã hóa
├── contracts/              JSON Schema, ví dụ hợp lệ và không hợp lệ
├── tests/                  Unit, integration, video mẫu, kiểm thử tải
├── packaging/windows/      Cấu hình đóng gói, manifest và kiểm thử bộ cài
└── docs/                   Thiết kế và biên bản các quyết định
```

Cấu hình người dùng lưu dưới thư mục dữ liệu ứng dụng do Windows cung cấp. Tách `models/` dùng chung và `jobs/<id>/` có các vùng `source/`, `analysis/`, `review/`, `preview/` và `temp/`. Chỉ xóa dữ liệu nằm trong danh sách tạm đã đăng ký sau khi đầu ra hợp lệ. Tệp gốc bên ngoài dự án luôn là đầu vào chỉ đọc.

### Năm màn hình và hành động chính

| Màn hình | Nội dung cần có |
|---|---|
| Tổng quan | Tổng số, chờ, chạy, chờ duyệt, xong và lỗi. CPU, RAM, GPU, VRAM nếu hệ thống cung cấp. |
| Nhập video | Nhiều URL hoặc tệp, phần video, chất lượng, thư mục đích, chế độ, cấu hình riêng từng video. |
| Xem và sửa | So sánh trước/sau đồng bộ, vẽ vùng, khóa HUD, chỉnh câu và kiểu chữ, nhảy đến điểm cần duyệt. |
| Hàng đợi | Công đoạn, tiến độ, thời gian, tốc độ, ETA, tạm dừng, tiếp tục, hủy và thử lại. |
| Cài đặt | Giao diện tối, thư mục tạm, cấu hình GPU, OCR, ASR, mô hình dịch, API, phụ đề, codec và số tác vụ đồng thời. |

## 13. Lộ trình từ thử nghiệm tới phát hành

> Xây một luồng xử lý ngắn từ tệp gốc đến video xem được trên Windows trước. Chỉ đầu tư vào tự động hóa khi đã biết cách đo lỗi che nhầm HUD và có đường sửa thủ công.

| Giai đoạn | Phạm vi thực hiện | Điều kiện để đi tiếp |
|---|---|---|
| **P0 · Kiểm chứng** | Chọn clip được phép dùng. Thử Tauri gọi worker đóng gói, nhận tiến độ, tạo hiệu ứng và ASS tiếng Việt. So sánh OCR, ASR, dịch và codec trên cùng clip. | Chạy từ bản cài Windows sạch với tệp có dấu. Có số đo từng bước và ghi nhận lỗi trên 3 kiểu bố cục. |
| **P1 · MVP có duyệt** | Tệp và URL Bilibili, hàng đợi tuần tự, chọn vùng chữ và camera thủ công, vùng cấm che, OCR + ASR, dịch DeepSeek, chỉnh câu, xem thử và xuất H.264/MP4, SRT/ASS/VTT. | Xử lý trọn video 30 phút. Sửa một câu không gọi lại AI. Xử lý được audio không tương thích và trùng tên. |
| **P2 · Tự động hóa** | Tìm vùng chữ, khung camera và theo dõi, xử lý hàng loạt, cờ chất lượng, vùng mẫu theo kênh, MKV và HEVC. | Đạt ngưỡng trên bộ đánh giá chưa dùng để chỉnh tham số. Các trường hợp không chắc chắn phải đi qua quy tắc duyệt. |
| **P3 · Production** | Khôi phục sau sự cố, thử lại, cập nhật mô hình, quản lý dung lượng, log chẩn đoán, ký và nâng cấp bộ cài. Kiểm thử dài và máy không có GPU NVIDIA. | Qua thử nghiệm 3 giờ, mất mạng, hết đĩa, mất worker, đường dẫn Unicode và cài mới/nâng cấp trên Windows 10/11. |
| **P4 · Nghiên cứu** | Phục hồi nền có tính nhất quán theo thời gian, bám người dẫn phức tạp, kết xuất theo đoạn có thể tiếp tục. | So sánh mù với bản làm mờ, đo chi phí thêm, kiểm tra nhấp nháy và sai lệch tại điểm nối trước khi bật. |

### Quy tắc khi chất lượng chưa đạt

Nếu OCR sai do phông chữ, dùng vùng người dùng chọn và lời thoại hỗ trợ. Nếu nhận diện người dẫn che nhầm nhân vật, giữ vùng cố định làm mặc định. Nếu dịch không đạt, điều chỉnh thuật ngữ và đánh giá theo bảng ở trang sau.

## 14. Tiêu chí nghiệm thu chất lượng

### Bộ kiểm thử đối chứng

Đề xuất ít nhất 30 clip dài 30–90 giây, có quyền sử dụng và đến từ nhiều kênh. Phân bổ clip có phụ đề một hoặc hai dòng, chữ động, HUD sáng, khung người dẫn cố định và di chuyển, camera biến mất, nhạc lớn, im lặng và đoạn không có chữ. Gắn nhãn thủ công thời gian, hộp chữ, vùng người dẫn, vùng HUD cần bảo vệ và bản dịch tham khảo.

Tách kênh dùng tinh chỉnh khỏi kênh nghiệm thu. Có ít nhất 200 câu dịch được hai người biết Trung–Việt chấm độc lập. Ghi kết quả trước khi chỉnh tay và tỷ lệ phải chuyển duyệt. Tính cả trường hợp bỏ sót, báo riêng từng nhóm cảnh khó.

| Chỉ số đề nghị cho P2 | Cách đo và ngưỡng ban đầu |
|---|---|
| Phát hiện phụ đề | Ghép một–một khi giao trên hợp (IoU) theo thời gian ≥ 0,5 và IoU hộp trung vị ≥ 0,5. F1 ≥ 0,90 trên cảnh chuẩn. Sai lệch biên p95 ≤ 250 ms trên cặp ghép đúng. |
| Nhận dạng chữ và tiếng | Tỷ lệ lỗi ký tự tiếng Trung (CER) ≤ 10% trên chữ rõ. CER lời thoại ≤ 15% trên tiếng rõ. Đo riêng cảnh nhiễu. Tối đa 1 câu giả trên 10 phút không lời. |
| Che chữ và bảo vệ HUD | Trên khung đã gắn nhãn, mặt nạ phủ ≥ 95% diện tích chữ cần che ngoài vùng cấm. Không giao vùng cấm đã khóa. Báo riêng điểm xung đột. |
| Người dẫn | Phủ ≥ 95% diện tích vùng yêu cầu trên ≥ 95% khung có người. Che nhầm ở ≤ 1% khung vắng người. Mọi đoạn yêu cầu ẩn danh cần kiểm tra riêng. |
| Dịch và trình bày | ≥ 90% câu đạt ít nhất 4/5 cả đúng nghĩa lẫn tự nhiên theo chấm thống nhất. ≥ 95% thuật ngữ đúng bảng đã duyệt. Không mất câu, vỡ dấu, tràn khung hoặc sai ID. |
| Mức tự động hóa | Với cảnh chuẩn, mục tiêu ≤ 15% câu phải duyệt. Báo đồng thời tỷ lệ lỗi trong phần tự thông qua để tránh bỏ qua cảnh khó. |

Dùng P0 để hiệu chỉnh ngưỡng tin cậy, chốt chỉ tiêu trước khi mở bộ kiểm thử độc lập. Một kết quả tốt trung bình không đủ để chấp nhận việc xóa nguồn, lộ dữ liệu hoặc ghi đè đầu ra. Các lỗi này luôn chặn phát hành.

## 15. Kiểm thử hiệu năng và độ bền

### Cách đo trên cấu hình đích

Chạy cùng cấu hình và phiên bản mô hình trên video 1080p30 dài 30 phút, 1080p60 dài 1 giờ và video VFR dài 3 giờ. Ghi cấu hình CPU, GPU, driver, RAM, ổ đĩa, codec, mật độ câu và độ phân giải. Chạy 3 lần cho mỗi cấu hình chính, phân biệt lần nạp mới và lần dùng lại cache. Báo trung vị, giá trị xấu nhất, RAM/VRAM đỉnh, dung lượng tạm và thời gian từng bước.

| Nhóm | Điều kiện đạt đề xuất |
|---|---|
| Tốc độ | RTF = thời gian xử lý / thời lượng video, không tính tải và thời gian người duyệt. Mục tiêu P2 cho 1080p30 trên RTX 3060 là RTF ≤ 1,5 với cấu hình đã chốt ở P0. Ví dụ 30 phút video tối đa 45 phút xử lý. Đo riêng tốc độ xuất. |
| Bộ nhớ | Mục tiêu GPU ≤ 9 GiB theo tiến trình nếu đo được, RAM tổng ứng dụng ≤ 12 GiB trên máy 32 GB. Không hết bộ nhớ trong 3 giờ. So sánh mức ổn định ở đầu và cuối cùng công đoạn. |
| Chất lượng xuất | Giữ kích thước và nhịp khung của nguồn, kiểm tra PTS với VFR. Sai lệch đồng bộ A/V tăng thêm ≤ 80 ms ở đầu, giữa và cuối. Kiểm tra audio copy bằng đối chiếu dữ liệu âm thanh đã giải mã và độ trễ đầu luồng. |
| Phục hồi | Dừng worker giữa đoạn và đóng app khi đang render. Phải dùng lại kết quả đã xác minh, không nhân đôi câu, không công bố tệp dở dang. Kiểm tra thêm nguồn thiếu audio và file bị lỗi. |
| Tương thích | Cài và chạy bằng tài khoản thường trên Windows 10/11 x64, thư mục “Dự án Việt hóa”, khoảng trắng, ký tự đặc biệt, tệp trùng tên. Thử cả ngoại tuyến, QSV nếu có và CPU. |

### Kiểm thử tự động

- **Unit test** cho quy đổi PTS, ghép câu, nội suy vùng, quy tắc bảo vệ HUD, định dạng ASS, khóa sửa tay, tên tệp và chuyển trạng thái.
- **Integration test** cho Rust ↔ worker, thông điệp lỗi, nhận diện đoạn dở, FFmpeg với video mẫu, giới hạn API, băm tệp gốc trước/sau và kiểm tra bộ cài trên máy sạch.

> **Trạng thái** Kiến trúc đã được duyệt. Xem README và báo cáo kiểm thử trong kho mã để phân biệt tính năng đang chạy, phần thử nghiệm và tiêu chí chưa nghiệm thu.
