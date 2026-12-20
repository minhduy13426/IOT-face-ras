# FaceDF — Hệ thống điểm danh nhận diện khuôn mặt trên thiết bị biên

**Đồ án cá nhân — Kỹ thuật Máy tính, Trường Đại học Công nghệ Thông tin (UIT)**  
**Tác giả:** Trịnh Minh Duy

FaceDF là hệ thống điểm danh thông minh tích hợp Raspberry Pi 4, camera, mô hình nhận diện khuôn mặt FaceNet512, máy chủ xử lý và website quản trị. Hệ thống trích xuất vector đặc trưng 512 chiều ngay tại thiết bị biên, gửi dữ liệu qua REST API để đối sánh danh tính và ghi nhận điểm danh bằng PostgreSQL kết hợp pgvector.

## Kết quả nổi bật

| Tối ưu dung lượng mô hình | Tăng tốc suy luận | Độ chính xác nhận diện |
| :---: | :---: | :---: |
| **Giảm 73,8%** | **3,68 lần** | **95% (190/200 lượt)** |

## Chức năng chính

- **Edge AI:** Phát hiện khuôn mặt và trích xuất vector đặc trưng trực tiếp trên Raspberry Pi 4.
- **Tối ưu mô hình:** Lượng tử hóa mô hình FaceNet512 từ FP32 sang INT8 bằng Post-Training Quantization (PTQ).
- **Tích hợp hệ thống:** Kết nối thiết bị biên, máy chủ và cơ sở dữ liệu qua HTTP REST API.
- **Quản lý điểm danh:** Đăng ký khuôn mặt, check-in/check-out, thiết lập ca, thống kê và xuất báo cáo Excel.
- **Quản trị:** Xác thực JWT, quản lý theo tổ chức (Multi-Tenant), xem camera MJPEG và giao diện trực tiếp trên thiết bị biên.
- **Xử lý mất kết nối:** Lưu hàng đợi bằng SQLite và gửi lại khi kết nối máy chủ được khôi phục.
- **Đánh giá hiệu năng:** Đo độ trễ, tốc độ suy luận, dung lượng mô hình, RAM, nhiệt độ CPU và phân tích ngưỡng nhận diện.

## Công nghệ sử dụng

| Thành phần | Công nghệ |
|---|---|
| Phần cứng | Raspberry Pi 4, camera USB |
| Xử lý ảnh và AI | OpenCV, Haar Cascade, FaceNet512, TensorFlow Lite |
| Backend | Python, FastAPI, REST API |
| Cơ sở dữ liệu | PostgreSQL, pgvector, SQLite |
| Frontend | HTML, CSS, JavaScript, Tkinter |
| Xác thực | JWT, bcrypt |
| Triển khai | Raspberry Pi OS, Docker, SSH, SCP |

## Kiến trúc hệ thống

```text
Camera USB
    |
    v
Raspberry Pi 4 (Edge)
    +-- Haar Cascade: phát hiện và cắt khuôn mặt
    +-- FaceNet512 INT8: trích xuất vector 512 chiều
    +-- Tkinter / MJPEG (8080)
    +-- SQLite Offline Buffer
    |
    | HTTP POST /api/attendance/process
    v
Face Recognition API (FastAPI :8001)
    |
    v
PostgreSQL + pgvector
    ^
    |
Web Admin (FastAPI :8000)
    +-- Đăng ký và quản lý sinh viên
    +-- Quản lý thiết bị, ca điểm danh
    +-- Thống kê, báo cáo và xuất Excel
```

Máy chủ sử dụng khoảng cách Cosine để đối sánh vector. Cấu hình backend mặc định sử dụng ngưỡng khoảng cách **0,305** và độ chênh lệch giữa hai kết quả gần nhất **0,03**. Điểm tương đồng trên giao diện là điểm Cosine, không phải xác suất nhận diện đã hiệu chuẩn.

## Cấu trúc mã nguồn

| Thư mục | Chức năng |
|---|---|
| `Admin-website-main/` | Website quản trị, xác thực, đăng ký khuôn mặt và báo cáo |
| `FaceRecognition-Backend-main/` | API đối sánh vector, ghi nhận điểm danh và SQL khởi tạo |
| `FaceTrack_IOT_EDGE_COMPUTING/` | Mã nguồn thiết bị biên, camera, giao diện, mô hình và hàng đợi offline |
| `benchmark_and_quantization/` | Lượng tử hóa mô hình, mã nguồn và kết quả benchmark |
| [Đánh giá ngưỡng](M5_BENCHMARK_V3/) | Kết quả validation |
| [Đánh giá tiền xử lý](M5_BENCHMARK_V4/) | So sánh các phương pháp tiền xử lý |
| `docs/` | Tài liệu kết quả và hướng dẫn cập nhật repository |

Mỗi mô hình FP32 và INT8 chỉ có một bản chính trong `detect_and_crop/`. Trước khi công khai repository, kiểm tra quyền phân phối trọng số pretrained và các tài nguyên của bên thứ ba.

## Tối ưu mô hình FP32 sang INT8

Dự án sử dụng mô hình FaceNet512 pretrained và kỹ thuật **Post-Training Quantization (PTQ)**, không huấn luyện mạng neural từ đầu. Kết quả benchmark mô hình:

| Chỉ số | FP32 | INT8 | Cải thiện |
|---|---:|---:|---:|
| Dung lượng (MiB) | 89,62 | 23,44 | Giảm 73,8% |
| Độ trễ suy luận trung bình (ms) | 160,35 | 43,54 | Nhanh hơn 3,68 lần |
| Tốc độ suy luận (FPS) | 6,24 | 22,97 | Tăng 268% |
| Bộ nhớ RSS (MB, theo dữ liệu gốc) | 450,38 | 316,02 | Giảm 29,8% |

Nguồn: [Kết quả benchmark mô hình](benchmark_and_quantization/benchmark_speed_ram.json). Đây là độ trễ cấp mô hình, khác với độ trễ toàn hệ thống.

## Đánh giá thực nghiệm

### Dữ liệu và đánh giá đối sánh

Bộ dữ liệu ban đầu gồm 100 thư mục nhãn, 500 ảnh ở năm điều kiện: nhìn thẳng, nghiêng trái, nghiêng phải, thiếu sáng và đeo kính. Sau bước lọc 19 thư mục theo danh sách kiểm tra trùng lặp, tập dữ liệu dùng cho thực nghiệm còn 81 nhóm và 405 ảnh. Ảnh khuôn mặt và thông tin định danh cá nhân không được công khai trên repository.

**Bộ dữ liệu:** [FaceDF Dataset trên Google Drive](https://drive.google.com/drive/folders/1PEE7rGKg59D9hUghhvxnalF3bMD0oHGt?usp=sharing) (dành cho người có quyền truy cập). Tham khảo [danh sách phân chia thực nghiệm](benchmark_and_quantization/split_manifest.csv) và [kết quả kiểm tra dữ liệu](benchmark_and_quantization/dataset_audit.json).

Thực nghiệm đối sánh với phương pháp Haar Crop sử dụng 200 cặp cùng nhóm và 4.750 cặp khác nhóm trên tập validation. Ngưỡng được chọn riêng cho từng mô hình theo Balanced Accuracy.

| Chỉ số | FP32 | INT8 |
|---|---:|---:|
| Ngưỡng Cosine Distance | 0,300 | 0,305 |
| Balanced Accuracy | 88,91% | 89,58% |
| TAR (tỷ lệ chấp nhận đúng) | 85,50% | 87,00% |
| FAR (tỷ lệ chấp nhận sai) | 7,68% | 7,83% |
| Precision | 31,90% | 31,87% |
| F1-score | 46,47% | 46,65% |

Nguồn: [Kết quả validation](M5_BENCHMARK_V4/benchmark_v4_validation.json), cấu hình Haar Crop. Cấu hình tiền xử lý này được đánh giá riêng; pipeline trên thiết bị sử dụng crop có vùng đệm.

### Đánh giá điểm danh tích hợp trên Raspberry Pi 4

Dữ liệu CSV và LOG ghi nhận 200 lượt thử của 20 người đã đăng ký, sử dụng mô hình INT8 và ngưỡng Cosine Distance 0,300.

| Điều kiện | Số lượt đúng / tổng | Độ chính xác |
|---|---:|---:|
| Nhìn thẳng, đủ sáng | 60/60 | 100% |
| Nghiêng trái | 39/40 | 97,5% |
| Nghiêng phải | 39/40 | 97,5% |
| Thiếu sáng | 35/40 | 87,5% |
| Đeo kính | 17/20 | 85,0% |
| **Tổng cộng** | **190/200** | **95,0%** |

Có 10 lượt bị từ chối và không có lượt nhận nhầm ID trong bộ dữ liệu thử nghiệm này. Kết quả không đại diện cho FAR đối với người chưa đăng ký.

Dữ liệu đo từng lượt: [CSV 200 lượt thử](docs/runtime_trials.csv), [LOG 200 lượt thử](docs/runtime_trials.log), [mô tả xử lý dữ liệu](docs/RUNTIME_EVIDENCE.md). Tên, MSSV, thời điểm cụ thể và định danh thiết bị đã được loại bỏ khỏi bản công khai.

| Chỉ số hệ thống | Giá trị trung bình |
|---|---:|
| Trích xuất embedding | 66,18 ms |
| Gửi và nhận HTTP | 131,13 ms |
| Độ trễ End-to-End | 197,42 ms |
| RAM tiến trình (MB, theo dữ liệu gốc) | 265,69 |
| Nhiệt độ CPU | 68,45 °C |

Mã SHA-256 của mô hình INT8 trùng với mã ghi trong CSV:

`0dd2436f085d4ca491325e6aa30873fef231306820e285e0fcccc93a70ae0754`

### Tái lập thực nghiệm

- Script PTQ sử dụng tập calibration riêng; dữ liệu benchmark và các phép đánh giá đối sánh được lưu trong các thư mục benchmark.
- Thực nghiệm nhận diện 1:N trên 80 mẫu truy vấn là phép đánh giá riêng, không gộp với 200 lượt điểm danh.
- Cần dữ liệu được phép sử dụng và các tài nguyên tiền xử lý phù hợp để chạy lại đầy đủ. Tách riêng tập calibration, validation và test.
- Xem [tài liệu kết quả](docs/M5_RESULTS.md) để tham khảo thêm.

## Khởi chạy hệ thống

1. Chuẩn bị PostgreSQL + pgvector, môi trường Python và cấu hình `.env` từ `.env.example`.
2. Khởi chạy Web Admin tại cổng 8000 và API nhận diện tại cổng 8001.
3. Cài đặt môi trường Raspberry Pi, cấu hình địa chỉ IP máy chủ và chạy chương trình camera.
4. Đăng ký thiết bị, người dùng đã đồng ý tham gia và thử điểm danh trong mạng LAN.

Chi tiết từng lệnh, khởi tạo cơ sở dữ liệu, Docker và Raspberry Pi: [Hướng dẫn cài đặt và vận hành](docs/INSTALLATION.md).

## Phạm vi triển khai và quyền riêng tư

FaceDF phục vụ mô hình thử nghiệm trong mạng LAN tin cậy. API thiết bị hiện chưa yêu cầu xác thực riêng và vẫn có chế độ tương thích dành cho thiết bị chưa đăng ký; quy trình tiền xử lý khi đăng ký và tại thiết bị biên cũng còn khác biệt. Trước khi triển khai thực tế trên Internet, cần hoàn thiện xác thực thiết bị, phân tách dữ liệu theo tổ chức, HTTPS, chống giả mạo khuôn mặt và chính sách lưu giữ dữ liệu.

Repository không chứa ảnh khuôn mặt cá nhân, cơ sở dữ liệu thật, vector nhận diện cá nhân, thông tin đăng nhập hoặc log định danh gốc.
