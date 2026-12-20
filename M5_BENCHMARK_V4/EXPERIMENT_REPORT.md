# BÁO CÁO THỰC NGHIỆM BENCHMARK V4 (VALIDATION)

1. **Khắc phục lỗi chọn Threshold:** Thay vì tối ưu Accuracy thông thường trên tập mất cân bằng (200 Positive / 4750 Negative), Benchmark V4 quét `0.00 → 1.00` (bước `0.005`) và chọn ngưỡng tối ưu theo **Balanced Accuracy** & **Youden's J**.
2. **Khắc phục OpenCV:** `venv` dùng OpenCV `5.0.0` thiếu `CascadeClassifier`, nên bước tiền xử lý A–E được chạy bằng Python hệ thống (`OpenCV 4.13.0`) với tỷ lệ phát hiện mặt Haar Cascade là `88/100` ảnh Validation.
3. **Kết quả tại `0.37` (INT8 - Pi Pipeline):** `TP=184`, `FN=16`, `FP=858`, `TN=3892` | `TAR=92.0%`, `FAR=18.06%`, `Balanced Acc=86.97%`.
4. **Giới hạn:** Tập Test cũ đã được quan sát ở các vòng trước; cần một tập kiểm thử độc lập mới để xác nhận cuối cùng.
