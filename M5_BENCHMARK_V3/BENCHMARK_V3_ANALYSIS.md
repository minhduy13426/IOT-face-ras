# BÁO CÁO PHÂN TÍCH BENCHMARK V3 (VALIDATION - 4.950 CẶP)

## 1. Giao thức Benchmark & Lý do 190 vs 4.750 cặp Negative
- Trong lần đo trước, tập Test chỉ lấy cặp đại diện (`C(20,2) = 190` cặp Negative).
- Trong Benchmark V3 trên tập `Validation` (20 nhóm × 5 ảnh = 100 ảnh), ta đánh giá **đầy đủ toàn bộ** `200` cặp Positive và `4.750` cặp Negative (`190 × 25 = 4.750`).

## 2. Kết quả thực nghiệm trên Validation (4.950 cặp)
- **FP32 (Baseline):** `ROC-AUC = 0.8835`.
- **INT8 (Quantized - 100 người):** `ROC-AUC = 0.8854` (không suy hao, thậm chí nhỉnh hơn FP32 `0.0019`).
- **Kết luận:** Nguyên nhân Accuracy thấp trên tập ảnh thô không nằm ở lượng tử hóa INT8, mà do tập `dataset_test` chứa nhiều ảnh góc nghiêng/thiếu sáng/đeo kính chưa qua Face Detection & Alignment (do `venv` Windows thiếu `cv2.CascadeClassifier` nên chưa chạy được nhánh Haar Crop/Align trên Windows).

## 3. Đối chiếu tiền xử lý Edge vs Admin vs Quantization
- **Edge (`main_gui_pi.py` / `main.py`):** Haar Cascade + Eye Check → Crop (+10% pad) → Resize `160×160` → `BGR2RGB` → Standardize `(img - mean)/(std + 1e-7)` → TFLite INT8.
- **Admin (`CE334-AIOT-Admin-website-main/main.py`):** Resize `160×160` → `BGR2RGB` → Standardize → TFLite INT8.
- **Backend (`CE344-AIOT-FaceRecognition-Backend-main/main.py`):** Cosine Distance `<=>` với `DISTANCE_THRESHOLD = 0.37`.
