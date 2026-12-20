# FaceDF — Hệ thống điểm danh nhận diện khuôn mặt trên thiết bị biên

**Đồ án cá nhân — Kỹ thuật Máy tính, Trường Đại học Công nghệ Thông tin (UIT)**

**Tác giả:** Trịnh Minh Duy

FaceDF là hệ thống điểm danh thông minh tích hợp Raspberry Pi 4, camera, mô hình nhận diện khuôn mặt FaceNet512, máy chủ xử lý và website quản trị.

Hệ thống trích xuất vector đặc trưng 512 chiều ngay tại thiết bị biên, gửi dữ liệu qua REST API để đối sánh danh tính và ghi nhận điểm danh bằng PostgreSQL kết hợp pgvector.

## Kết quả nổi bật

| Giảm dung lượng mô hình | Tăng tốc suy luận | Tỷ lệ điểm danh đúng |
| :---: | :---: | :---: |
| **73,8%** | **3,68 lần** | **95% (190/200 lượt)** |

## Chức năng chính

- **Edge AI:** Phát hiện và nhận diện khuôn mặt trên Raspberry Pi 4.
- **Tối ưu mô hình:** Lượng tử hóa FaceNet512 từ FP32 sang INT8 bằng Post-Training Quantization (PTQ).
- **Tích hợp hệ thống:** Kết nối thiết bị biên, máy chủ và cơ sở dữ liệu qua HTTP REST API.
- **Quản lý điểm danh:** Đăng ký khuôn mặt, check-in/check-out, quản lý ca và xuất báo cáo Excel.
- **Quản trị:** Xác thực JWT, quản lý theo tổ chức và giám sát camera MJPEG.
- **Xử lý mất kết nối:** Lưu hàng đợi bằng SQLite và đồng bộ lại khi có kết nối.
- **Đánh giá hiệu năng:** Phân tích độ chính xác, độ trễ, FPS, RAM và nhiệt độ CPU.

## Công nghệ sử dụng

| Thành phần | Công nghệ |
|---|---|
| Phần cứng | Raspberry Pi 4, Camera USB |
| AI và xử lý ảnh | OpenCV, Haar Cascade, FaceNet512, TensorFlow Lite |
| Backend | Python, FastAPI, REST API |
| Database | PostgreSQL, pgvector, SQLite |
| Frontend | HTML, CSS, JavaScript, Tkinter |
| Xác thực | JWT, bcrypt |
| Triển khai | Raspberry Pi OS, Docker, SSH |

## Kiến trúc hệ thống

```mermaid
flowchart TD
    A[Camera USB] --> B[Raspberry Pi 4]
    B --> C[Haar Cascade]
    C --> D[FaceNet512 INT8]
    D --> E[Embedding 512 chiều]
    E --> F[HTTP REST API]
    F --> G[FastAPI Backend]
    G --> H[PostgreSQL + pgvector]
    H --> I[Web Admin]
    B --> J[SQLite Offline Buffer]
    J --> F
```

Thiết bị biên thực hiện phát hiện khuôn mặt và trích xuất embedding. Máy chủ sử dụng Cosine Distance kết hợp pgvector để đối sánh và xác định danh tính.

Cấu hình Backend mặc định sử dụng ngưỡng khoảng cách 0,305 và biên phân biệt 0,03.

## Cấu trúc mã nguồn

| Thư mục | Chức năng |
|---|---|
| `Admin-website-main/` | Website quản trị |
| `FaceRecognition-Backend-main/` | API nhận diện và cơ sở dữ liệu |
| `FaceTrack_IOT_EDGE_COMPUTING/` | Mã nguồn Edge AI Raspberry Pi |
| `benchmark_and_quantization/` | Lượng tử hóa và đánh giá mô hình |
| `M5_BENCHMARK_V3/` | Khảo sát ngưỡng nhận diện |
| `M5_BENCHMARK_V4/` | Đánh giá phương pháp tiền xử lý |
| `docs/` | Tài liệu và kết quả thực nghiệm |
| `tools/` | Công cụ kiểm tra mã nguồn và mô hình |

## Tối ưu mô hình FP32 sang INT8

Dự án sử dụng FaceNet512 pretrained và kỹ thuật Post-Training Quantization (PTQ), không huấn luyện mạng neural từ đầu.

| Chỉ số | FP32 | INT8 | Cải thiện |
|---|---:|---:|---:|
| Dung lượng (MiB) | 89,62 | 23,44 | Giảm 73,8% |
| Độ trễ suy luận (ms) | 160,35 | 43,54 | Nhanh hơn 3,68 lần |
| FPS | 6,24 | 22,97 | Tăng 268% |
| Bộ nhớ RSS (MB) | 450,38 | 316,02 | Giảm 29,8% |

- [Mã nguồn lượng tử hóa](benchmark_and_quantization/convert_to_int8.py)
- [Kết quả benchmark hiệu năng](benchmark_and_quantization/benchmark_speed_ram.json)

## Bộ dữ liệu thực nghiệm

Bộ dữ liệu ban đầu gồm 100 thư mục nhãn và 500 ảnh, được tổ chức theo năm điều kiện:

- Nhìn thẳng, ánh sáng tốt.
- Nghiêng trái.
- Nghiêng phải.
- Thiếu sáng.
- Đeo kính.

Sau bước kiểm tra và lọc 19 thư mục theo danh sách trùng lặp, bộ dữ liệu dùng cho thực nghiệm còn 81 nhóm với 405 ảnh.

| Tập dữ liệu | Số nhóm | Số ảnh |
|---|---:|---:|
| Calibration | 41 | 205 |
| Validation | 20 | 100 |
| Test | 20 | 100 |
| **Tổng cộng** | **81** | **405** |

- [Bộ dữ liệu FaceDF trên Google Drive](https://drive.google.com/drive/folders/1PEE7rGKg59D9hUghhvxnalF3bMD0oHGt?usp=sharing)
- [Kết quả kiểm tra dữ liệu](benchmark_and_quantization/dataset_audit.json)
- [Danh sách phân chia dữ liệu](benchmark_and_quantization/split_manifest.csv)

Dữ liệu ảnh được chia sẻ riêng cho người có quyền truy cập.

## Quy trình thực nghiệm và cải tiến

```mermaid
flowchart TD
    A[FaceNet512 FP32] --> B[Lượng tử hóa INT8]
    B --> C[V1 - Đánh giá ban đầu bằng L2]
    C --> D[V2 - Làm sạch dữ liệu và Cosine]
    D --> E[V3 - Khảo sát ngưỡng trên Validation]
    E --> F[V4 - Tối ưu tiền xử lý]
    F --> G[V5 - Đánh giá nhận diện 1:N]
    G --> H[Kiểm thử Raspberry Pi 4]
```

### Benchmark V1 — Đánh giá ban đầu

Đánh giá khả năng duy trì chất lượng nhận diện sau lượng tử hóa trên bộ dữ liệu ban đầu gồm 500 ảnh, sử dụng khoảng cách Euclidean (L2).

| Chỉ số | FP32 | INT8 |
|---|---:|---:|
| Accuracy tối ưu | 79,55% | 79,95% |
| TAR | 90,10% | 87,70% |
| FAR | 31,00% | 27,80% |

Cosine Fidelity giữa embedding FP32 và INT8 đạt 99,44%.

**Hướng cải tiến:** Làm sạch dữ liệu và chuyển sang Cosine Distance để thống nhất với phương pháp đối sánh của Backend.

[Chi tiết kết quả V1](benchmark_and_quantization/benchmark_accuracy.json)

### Benchmark V2 — Chuẩn hóa dữ liệu và Cosine Distance

Sau khi lọc dữ liệu, tiến hành đánh giá trên tập Test gồm 200 cặp cùng nhóm và 190 cặp khác nhóm.

| Chỉ số | FP32 | INT8 |
|---|---:|---:|
| Accuracy tối ưu | 71,79% | 73,08% |
| Ngưỡng tối ưu | 0,370 | 0,390 |
| Cosine Fidelity | 99,43% | 99,43% |

**Hướng cải tiến:** Chuyển quá trình lựa chọn ngưỡng sang Validation để hạn chế thiên lệch do tối ưu trực tiếp trên tập Test.

[Chi tiết kết quả V2](benchmark_and_quantization/benchmark_clean_test_cosine.json)

### Benchmark V3 — Khảo sát ngưỡng trên Validation

Sử dụng 4.950 cặp ảnh, gồm 200 cặp Positive và 4.750 cặp Negative.

| Chỉ số | FP32 | INT8 |
|---|---:|---:|
| ROC-AUC | 0,8835 | 0,8854 |
| Balanced Accuracy | 52,75% | 51,75% |
| Ngưỡng | 0,050 | 0,050 |

Kết quả cho thấy cần cải thiện phương pháp lựa chọn ngưỡng trên dữ liệu mất cân bằng và hoàn thiện tiền xử lý khuôn mặt.

[Chi tiết kết quả V3](M5_BENCHMARK_V3/benchmark_v3_validation.json)

### Benchmark V4 — Tối ưu tiền xử lý và ngưỡng nhận diện

So sánh năm phương pháp tiền xử lý và lựa chọn ngưỡng theo Balanced Accuracy và Youden's J.

| Phương pháp | FP32 | INT8 |
|---|---:|---:|
| Resize trực tiếp | 80,24% | 80,43% |
| Haar Crop | 88,91% | **89,58%** |
| Haar Crop + Padding | 88,51% | 88,12% |
| Haar Align | 76,45% | 76,84% |
| Pi Pipeline | 88,51% | 88,12% |

Kết quả chi tiết với phương pháp Haar Crop:

| Chỉ số | FP32 | INT8 |
|---|---:|---:|
| Ngưỡng Cosine Distance | 0,300 | 0,305 |
| Balanced Accuracy | 88,91% | 89,58% |
| TAR | 85,50% | 87,00% |
| FAR | 7,68% | 7,83% |
| Precision | 31,90% | 31,87% |
| F1-score | 46,47% | 46,65% |

V4 là kết quả chính để phân tích tiền xử lý và lựa chọn ngưỡng trên Validation. Pipeline thực tế trên thiết bị sử dụng crop có vùng đệm nên không đồng nhất hoàn toàn với cấu hình Haar Crop này.

- [Mã nguồn benchmark V4](M5_BENCHMARK_V4/benchmark_v4.py)
- [Kết quả đánh giá](M5_BENCHMARK_V4/benchmark_v4_validation.json)
- [Bảng so sánh tiền xử lý](M5_BENCHMARK_V4/ablation_study.csv)

### Benchmark V5 — Đánh giá nhận diện 1:N

Đánh giá khả năng xác định đúng danh tính trong nhiều người đã đăng ký, sử dụng 80 mẫu truy vấn.

| Điều kiện | Kết quả |
|---|---:|
| Top-1 không áp ngưỡng | 87,50% |
| Chấp nhận đúng tại ngưỡng 0,370 | 87,50% |
| Chấp nhận đúng tại ngưỡng 0,305 | 83,75% |

[Chi tiết kết quả V5](benchmark_and_quantization/benchmark_v5_1toN.json)

## Kiểm thử hệ thống trên Raspberry Pi 4

Kiểm thử tích hợp trên 200 lượt điểm danh của 20 người đã đăng ký, với mô hình INT8 và ngưỡng Cosine Distance 0,300 trong dữ liệu đo.

| Điều kiện | Số lượt đúng / Tổng | Tỷ lệ đúng |
|---|---:|---:|
| Nhìn thẳng | 60/60 | 100% |
| Nghiêng trái | 39/40 | 97,5% |
| Nghiêng phải | 39/40 | 97,5% |
| Thiếu sáng | 35/40 | 87,5% |
| Đeo kính | 17/20 | 85,0% |
| **Tổng cộng** | **190/200** | **95,0%** |

Có 10 lượt không nhận diện và không có lượt nhận nhầm ID trong tập thử nghiệm này. Kết quả không đại diện cho FAR đối với người chưa đăng ký.

### Kết quả đo hiệu năng hệ thống

| Chỉ số | Giá trị trung bình |
|---|---:|
| Trích xuất embedding | 66,18 ms |
| Gửi và nhận HTTP | 131,13 ms |
| End-to-End | 197,42 ms |
| RAM tiến trình | 265,69 MB |
| Nhiệt độ CPU | 68,45 °C |

### Minh chứng thực nghiệm

- [CSV chi tiết 200 lượt thử](docs/runtime_trials.csv)
- [Nhật ký thực nghiệm](docs/runtime_trials.log)
- [Kết quả tổng hợp](docs/runtime_summary.csv)
- [Báo cáo kết quả](docs/M5_RESULTS.md)

Dữ liệu công khai đã thay thế thông tin định danh cá nhân bằng mã giả danh và giữ nguyên các số đo thực nghiệm.

## Tổng kết

Quy trình thực nghiệm được thực hiện qua các bước khảo sát, cải tiến dữ liệu, chuẩn hóa phương pháp đối sánh, lựa chọn ngưỡng và tối ưu tiền xử lý.

Kết quả nổi bật:

- Mô hình INT8 giảm dung lượng 73,8% so với FP32.
- Tốc độ suy luận tăng 3,68 lần.
- Balanced Accuracy đạt 89,58% trên Validation với Haar Crop và INT8.
- Tỷ lệ điểm danh đúng đạt 95% trong 200 lượt kiểm thử hệ thống trên các đối tượng đã đăng ký.

Các kết quả đối sánh 1:1, nhận diện 1:N và kiểm thử điểm danh tích hợp được đánh giá riêng, không gộp thành một chỉ số Accuracy chung.

## Hướng dẫn khởi chạy

1. Chuẩn bị PostgreSQL và extension pgvector.
2. Tạo môi trường Python và cấu hình `.env` từ `.env.example`.
3. Khởi chạy Web Admin tại cổng 8000.
4. Khởi chạy Backend nhận diện tại cổng 8001.
5. Cấu hình địa chỉ máy chủ và chạy Edge AI trên Raspberry Pi.

Xem chi tiết: [Hướng dẫn cài đặt và vận hành](docs/INSTALLATION.md).

## Phạm vi triển khai

Hệ thống phục vụ thử nghiệm trong mạng LAN tin cậy. Trước khi triển khai rộng rãi cần hoàn thiện xác thực thiết bị, HTTPS, chống giả mạo khuôn mặt và chính sách bảo vệ dữ liệu cá nhân.

Repository không công khai ảnh khuôn mặt cá nhân, dữ liệu định danh gốc, thông tin đăng nhập hoặc cơ sở dữ liệu thực tế.
