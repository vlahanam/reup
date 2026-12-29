# Reup Studio 0.2 · Windows x64

Bản thử nghiệm portable, chưa ký số. Giải nén toàn bộ vào thư mục riêng trên ổ NTFS. Mở **ReupStudio.exe** và giữ nguyên thư mục **runtime** cạnh ứng dụng. Không cần WSL, Python hệ thống hoặc FFmpeg riêng. Máy cần WebView2 Runtime và các DLL Microsoft Visual C++ x64 phù hợp. Bản này chưa được kiểm tra trên máy Windows 10 sạch.

## Dữ liệu và nâng cấp từ 0.1

Đóng bản cũ rồi mở 0.2. PostgreSQL 18.7 được khởi động tự động từ runtime/postgres, chỉ nhận kết nối trên máy này. Lần đầu có thể mất khoảng một phút. Không cài dịch vụ Windows hoặc dùng cổng cố định. Khi ổ đĩa không hỗ trợ tên ngắn Windows và đường dẫn có dấu gây lỗi, hãy giải nén vào một thư mục ngắn không dấu trên NTFS.

Ứng dụng nhập queue.sqlite một lần khi khởi tạo PostgreSQL. Tác vụ đang chạy dở được đưa về trạng thái tạm dừng. Nếu nhập lỗi, dữ liệu cũ được giữ để thử lại. Không chạy xen kẽ hai phiên bản vì dữ liệu không đồng bộ ngược về 0.1.

Thư mục hồ sơ là `%LOCALAPPDATA%\vn.reup.studio`. Sau khi đóng ứng dụng và PostgreSQL đã dừng, sao lưu toàn bộ thư mục gồm postgres-18, jobs và tệp cũ nếu có. Không xóa connection.key. Mật khẩu cục bộ và khóa DeepSeek được bảo vệ bằng DPAPI gắn với tài khoản Windows. Nếu khởi động thất bại, kiểm tra initdb.log và server.log trong postgres-18.

## Xử lý video đầu tiên

1. Mở **Cài đặt**. Nhập khóa vào trường API Key, lưu, sau đó chọn **Thử dịch**. Nút này gọi thật và có thể phát sinh phí. URL mặc định là https://api.deepseek.com và mô hình mặc định là deepseek-flash. Chỉ dùng máy chủ bạn tin cậy. Khóa được bảo vệ bằng DPAPI của tài khoản Windows. Đổi Base URL sẽ bỏ khóa cũ nếu chưa nhập khóa mới.
2. Mở **Video mới**, chọn tệp MP4 có phụ đề chữ Trung hoặc dán URL đầy đủ dạng https://www.bilibili.com/video/BV… cho nội dung bạn có quyền sử dụng. Chọn thư mục đầu ra khác thư mục ứng dụng. Bắt đầu bằng **Duyệt thủ công**, H.264, chế độ làm mờ và Whisper Tiny có sẵn. Mô hình Whisper lớn hơn cần mạng để tải vào bộ nhớ đệm lần đầu.
3. Sau khi xác nhận quyền và thêm video, mở **Hàng đợi → Chọn vùng**. Dùng ba công cụ để vẽ ô trên ảnh. Có thể bỏ trống vùng chữ để OCR tự tìm trong dải giữa phía dưới. Khi người dẫn luôn ở một góc, ưu tiên khoanh cả ô camera. Đánh dấu thanh vật phẩm làm vùng bảo vệ.
4. Chọn **Phân tích và dịch**. Khi có cảnh báo, kiểm tra các câu OCR và ASR không khớp, sửa tiếng Việt và dùng **Thử 10 giây đầu**. Nếu không có khóa, tác vụ dừng ở bước dịch. Chọn **Nhập bản dịch thủ công** hoặc cấu hình khóa rồi **Thử lại**. Văn bản đang sửa chỉ được lưu khi yêu cầu xem thử hoặc xuất.
5. Chọn **Xuất video**. Kiểm tra video và ba tệp phụ đề rời trong thư mục đích. Nếu audio không phù hợp MP4, tạo lại với MKV. Chế độ tự động có thể xuất mà chưa xem thử. Kiểm tra kỹ phần chữ, người dẫn và âm thanh trước khi sử dụng.

## Kiểm tra GPU

Mở PowerShell tại thư mục đã giải nén, thay đường dẫn bằng video hợp lệ. Lệnh chạy Python có sẵn trong gói, không cần thay đổi chính sách PowerShell.

```powershell
.\runtime\python.exe .\check_windows.py --video "D:\Video\Đầu vào.mp4"
```

Đọc từng dòng PASS, FAIL hoặc SKIP. Chỉ kết luận hỗ trợ RTX khi kiểm tra Whisper CUDA FP16, h264_nvenc, hevc_nvenc và NVDEC thành công trên máy đích. Bản này dùng CPU cho OCR và YOLOX. Ưu tiên GPU áp dụng cho ASR và mã hóa. Thiếu CUDA hoặc cuDNN có thể khiến ASR chạy CPU. Driver, CUDA, cuDNN và WebView2 không nằm trong ZIP.

## Giới hạn của bản thử nghiệm

- Không tự động che hoàn hảo. Theo dõi có thể nhầm nhân vật hoặc bỏ sót những khung đầu. Phục hồi dùng nền gần nhất và OpenCV Telea, có thể nhòe hoặc nhấp nháy. Không dùng làm công cụ bảo đảm ẩn danh.
- Chỉ mở một phiên ứng dụng. Dừng có hiệu lực sau công đoạn. Khi mở lại sau lỗi, nhấn Tiếp tục. Render bị gián đoạn sẽ chạy lại. Tránh xóa hoặc sửa tệp nguồn khi tác vụ đang hoạt động.
- PostgreSQL 18, ảnh xem thử, nội dung phụ đề và video tải nằm trong thư mục dữ liệu ứng dụng cục bộ vn.reup.studio. Dữ liệu dự án lưu ở dạng đọc được. Không chia sẻ thư mục này. Chưa tự dọn toàn bộ video đã tải.
- Gói dành cho thử nghiệm nội bộ. Trước khi phân phối, kiểm tra lại quyền sử dụng và nghĩa vụ với FFmpeg, yt-dlp, thư viện, mô hình và font. Xem runtime/LICENSE, runtime/LICENSE.txt, windows.lock và giấy phép kèm từng thư viện.
