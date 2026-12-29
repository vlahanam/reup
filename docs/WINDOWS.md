# Reup Studio 0.3 · Windows x64

Bản thử nghiệm portable, chưa ký số. Giải nén toàn bộ vào thư mục riêng trên ổ NTFS. Mở **ReupStudio.exe** và giữ nguyên thư mục **runtime** cạnh ứng dụng. Không cần WSL, Python hệ thống hoặc FFmpeg riêng. Máy cần WebView2 Runtime và các DLL Microsoft Visual C++ x64 phù hợp. Bản này chưa được kiểm tra trên máy Windows 10 sạch.

## Dữ liệu và nâng cấp từ 0.1 hoặc 0.2

Đóng bản cũ rồi mở 0.3. PostgreSQL 18.7 được khởi động tự động từ runtime/postgres, chỉ nhận kết nối trên máy này. Lần đầu có thể mất khoảng một phút. Không cài dịch vụ Windows hoặc dùng cổng cố định. Khi ổ đĩa không hỗ trợ tên ngắn Windows và đường dẫn có dấu gây lỗi, hãy giải nén vào một thư mục ngắn không dấu trên NTFS.

Khi nâng cấp từ 0.1, ứng dụng nhập queue.sqlite một lần khi khởi tạo PostgreSQL. Tác vụ đang chạy dở được đưa về trạng thái tạm dừng. Nếu nhập lỗi, dữ liệu cũ được giữ để thử lại. Không chạy xen kẽ hai phiên bản vì dữ liệu không đồng bộ ngược về 0.1.

Thư mục hồ sơ là `%LOCALAPPDATA%\vn.reup.studio`. Sau khi đóng ứng dụng và PostgreSQL đã dừng, sao lưu toàn bộ thư mục gồm postgres-18, jobs và tệp cũ nếu có. Không xóa connection.key. Mật khẩu cục bộ và khóa DeepSeek được bảo vệ bằng DPAPI gắn với tài khoản Windows. Nếu khởi động thất bại, kiểm tra initdb.log và server.log trong postgres-18.

## Xử lý video đầu tiên

1. Mở **Cài đặt**. Nhập khóa vào trường API Key, lưu, sau đó chọn **Thử dịch**. Nút này gọi thật và có thể phát sinh phí. URL mặc định là https://api.deepseek.com và mô hình mặc định là deepseek-flash. Chỉ dùng máy chủ bạn tin cậy. Khóa được bảo vệ bằng DPAPI của tài khoản Windows. Đổi Base URL sẽ bỏ khóa cũ nếu chưa nhập khóa mới.
2. Mở **Video mới**, chọn tệp MP4 có phụ đề chữ Trung hoặc dán URL đầy đủ dạng https://www.bilibili.com/video/BV… cho nội dung bạn có quyền sử dụng. Chọn thư mục đầu ra khác thư mục ứng dụng. Bắt đầu bằng **Duyệt thủ công**, H.264, chế độ làm mờ và Whisper Tiny có sẵn. Mô hình Whisper lớn hơn cần mạng để tải vào bộ nhớ đệm lần đầu.
3. Sau khi xác nhận quyền và thêm video, mở **Hàng đợi → Chọn vùng**. Dùng ba công cụ để vẽ ô trên ảnh. Để chọn khung khác, tua video gốc rồi bấm **Lấy khung hình đang xem**. Có thể lưu mẫu theo tên kênh rồi chọn mẫu trong Video mới cho cả lô sau. Có thể bỏ trống vùng chữ để OCR tự tìm trong khung hình. Khi người dẫn luôn ở một góc, ưu tiên khoanh cả ô camera. Đánh dấu thanh vật phẩm làm vùng bảo vệ.
4. Chọn **Phân tích và dịch**. Khi có cảnh báo, kiểm tra các câu OCR và ASR không khớp, sửa tiếng Việt và bấm mốc thời gian ở đầu câu rồi dùng **Thử 10 giây**. Nếu không có khóa, tác vụ dừng ở bước dịch. Chọn **Nhập bản dịch thủ công** hoặc cấu hình khóa rồi **Thử lại**. Dùng **Lưu nháp** trước khi rời màn hình. Chọn **Kiểu chữ và thông số xuất** để thay phông, màu, cỡ, vị trí, nền, viền, bóng, hiệu ứng và codec.
5. Chọn **Xuất video**. Kiểm tra video và ba tệp phụ đề rời trong thư mục đích. Nếu audio không phù hợp MP4, bấm **Sửa thông số xuất**, chọn MKV rồi xuất lại. Chế độ tự động có thể xuất mà chưa xem thử. Kiểm tra kỹ phần chữ, người dẫn và âm thanh trước khi sử dụng.

## Máy RTX 3060 12 GB

1. Giải nén vào nơi có quyền ghi. Cập nhật driver NVIDIA trên máy đích. Đóng Reup Studio và chạy **Setup-RTX.cmd** một lần nếu máy chưa có bộ thư viện tương thích. Xác nhận tải khoảng 1,8 GB, cần ít nhất 6 GiB trống. Công cụ lấy các gói CUDA 12.8, cuBLAS, cuFFT, NVRTC, nvJitLink và cuDNN 9 từ PyPI, kiểm tra SHA-256 theo cuda.json rồi giải nén DLL vào runtime/cuda12. Không thay PATH hệ thống. Xem điều khoản [CUDA](https://docs.nvidia.com/cuda/eula/index.html) và [cuDNN](https://docs.nvidia.com/deeplearning/cudnn/backend/latest/reference/eula.html) trước khi cài. Để gỡ bộ thư viện riêng, đóng ứng dụng và xóa đúng thư mục runtime/cuda12.
2. Chạy **Check-RTX.cmd**. Công cụ dùng sample.mp4 trong gói và ghi diagnostics.json bên cạnh ứng dụng. Xem kết quả từng bài, gồm Whisper CUDA FP16, PP-OCR CUDA, YOLOX CUDA, NVDEC qua PyAV và FFmpeg, H.264 và HEVC NVENC. QSV là phép thử riêng cho Intel. Tệp JSON chỉ chứa kết quả và thời gian. Chẩn đoán không gọi DeepSeek.
3. Mở ứng dụng, bật **Ưu tiên GPU nếu có**. Tại **Cài đặt**, chọn Whisper small hoặc medium rồi **Tải và kiểm tra**. Tiny kèm sẵn dùng để kiểm tra nhanh. Các trọng số bổ sung tải vào models trong hồ sơ Windows. Xem thiết bị thực tế từng bước và **Nhật ký xử lý** ở hàng đợi. CPU và VRAM là số đo toàn hệ thống và toàn card đầu tiên, RAM tính cho worker và các tiến trình con. Giá trị đỉnh lấy theo mẫu, có thể bỏ qua đột biến rất ngắn.
4. Với video riêng, mở PowerShell tại thư mục ReupStudio và chạy lệnh dưới đây để kiểm tra thêm codec nguồn.

```powershell
.\runtime\python.exe .\check_windows.py --video "D:\Video\Đầu vào.mp4"
```

## Phục hồi nền và giới hạn

- **Nền + Telea** dùng khung sạch gần nhất, ước lượng chuyển động rồi nội suy cục bộ nếu thiếu dữ liệu. **Nền + LaMa AI** tải thêm 208 MB lần đầu. LaMa dự đoán phần bị che ở khung cần phục hồi. Hệ thống tái sử dụng vùng dự đoán trong thời gian ngắn khi biên còn khớp và bỏ lịch sử lúc đổi cảnh. Có thể sinh chi tiết sai, nhấp nháy và chạy rất chậm trên CPU. Nên thử trước bằng đoạn ngắn.
- Bảo vệ thanh vật phẩm bằng ô HUD. Ô này giới hạn hiệu ứng trước nén. Theo dõi có thể nhầm nhân vật hoặc bỏ sót người. Với camera cố định nên đánh dấu cả ô người dẫn. Luôn xem lại nếu cần ẩn danh.
- Mỗi lần chỉ xử lý một tác vụ. Tạm dừng ở bước AI có thể cần xử lý lại phần chưa ghi checkpoint. OCR và ASR lưu theo phút, theo dõi người chạy lại từ đầu bước. Dịch dùng cache theo nhóm đã hoàn tất. Tạm dừng dịch đợi yêu cầu mạng đang chạy. Khi xuất, mỗi đoạn dài khoảng 120 giây, có SHA-256. Bản xem thử dùng H.264 và AAC. Bản cuối giữ luồng âm thanh đầu tiên. Bước công bố cuối khóa thao tác tạm dừng và hủy.
- Chọn thư mục tạm khi xuất nếu ổ hồ sơ thiếu dung lượng. Cần chỗ cho cả các đoạn đã mã hóa lẫn tệp xuất. Khi thành công ứng dụng dọn các đoạn. Nút **Dọn tệp tạm** chỉ dọn danh sách tệp trung gian trong hồ sơ của tác vụ đã xong hoặc đã hủy. Thư mục Reup-… trên ổ tạm tự chọn có thể còn sau khi hủy. Giữ lại nếu cần tiếp tục tác vụ. Tệp nguồn tải về, preview và dữ liệu PostgreSQL được giữ trong hồ sơ, có thể chứa nội dung riêng tư.
- Bản portable dành cho thử nghiệm nội bộ, chưa ký. Trước khi phân phối, kiểm tra quyền sử dụng FFmpeg, yt-dlp, mô hình, font và các thư viện. Xem LICENSE trong runtime, windows.lock và giấy phép kèm từng thư viện. [LaMa](https://github.com/advimman/lama) của Suvorov và cộng sự, WACV 2022, sử dụng dữ liệu Places2 của Zhou và cộng sự, [bản ONNX của Carve](https://huggingface.co/Carve/LaMa-ONNX).
