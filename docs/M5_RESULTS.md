# Kết quả thực nghiệm FaceDF

## Tối ưu mô hình FP32 sang INT8

Dự án sử dụng mô hình FaceNet512 pretrained và kỹ thuật **Post-Training Quantization (PTQ)**, không huấn luyện mạng neural từ đầu. Kết quả benchmark mô hình:

| Chỉ số | FP32 | INT8 | Cải thiện |
|---|---:|---:|---:|
| Dung lượng (MiB) | 89,62 | 23,44 | Giảm 73,8% |
| Độ trễ suy luận trung bình (ms) | 160,35 | 43,54 | Nhanh hơn 3,68 lần |
| Tốc độ suy luận (FPS) | 6,24 | 22,97 | Tăng 268% |
| Bộ nhớ RSS (MB, theo dữ liệu gốc) | 450,38 | 316,02 | Giảm 29,8% |

Nguồn: [Kết quả benchmark mô hình](../benchmark_and_quantization/benchmark_speed_ram.json). Đây là độ trễ cấp mô hình, khác với độ trễ toàn hệ thống.

## Đánh giá thực nghiệm

### Dữ liệu và đánh giá đối sánh

Bộ dữ liệu ban đầu gồm 100 thư mục nhãn, 500 ảnh ở năm điều kiện: nhìn thẳng, nghiêng trái, nghiêng phải, thiếu sáng và đeo kính. Sau khi loại 19 thư mục trùng lặp, tập dữ liệu đã lọc còn 81 nhóm và 405 ảnh. Ảnh khuôn mặt và thông tin định danh cá nhân không được công khai trên repository.

Thực nghiệm đối sánh với phương pháp Haar Crop sử dụng 200 cặp cùng nhóm và 4.750 cặp khác nhóm trên tập validation. Ngưỡng được chọn riêng cho từng mô hình theo Balanced Accuracy.

| Chỉ số | FP32 | INT8 |
|---|---:|---:|
| Ngưỡng Cosine Distance | 0,300 | 0,305 |
| Balanced Accuracy | 88,91% | 89,58% |
| TAR (tỷ lệ chấp nhận đúng) | 85,50% | 87,00% |
| FAR (tỷ lệ chấp nhận sai) | 7,68% | 7,83% |
| Precision | 31,90% | 31,87% |
| F1-score | 46,47% | 46,65% |

Nguồn: [Kết quả validation](../M5_BENCHMARK_V4/benchmark_v4_validation.json), cấu hình Haar Crop. Cấu hình tiền xử lý này được đánh giá riêng; pipeline trên thiết bị sử dụng crop có vùng đệm.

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
- Xem [bảng tổng hợp điều kiện](runtime_summary.csv) và [chỉ số runtime](runtime_summary.json).


Bảng tổng hợp runtime được tính từ 200 dòng CSV, đối chiếu với LOG tương ứng; dữ liệu cá nhân gốc không được phân phối.
