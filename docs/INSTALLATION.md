# Hướng dẫn cài đặt và vận hành FaceDF

### 1. Máy chủ và cơ sở dữ liệu

Sử dụng Python 3.10 hoặc 3.11. Cài PostgreSQL và extension pgvector có hỗ trợ HNSW.

Sao chép `.env.example` thành `.env` ở thư mục gốc; cấu hình thông tin kết nối cơ sở dữ liệu và khóa JWT. Tạo khóa JWT ngẫu nhiên bằng:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Không commit file `.env` chứa thông tin thật.

Tạo cơ sở dữ liệu trống, đặt `DB_NAME` tương ứng và chạy `FaceRecognition-Backend-main/db/SQLDDL.sql` bằng psql hoặc pgAdmin. Với cơ sở dữ liệu đang có dữ liệu, sao lưu và kiểm tra schema trước khi áp dụng thay đổi.

Tại thư mục gốc, chạy PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r Admin-website-main/requirements.txt
python -m pip install -r FaceRecognition-Backend-main/requirements.txt
python FaceRecognition-Backend-main/db/init_users.py
```

Nhập thông tin tổ chức và tài khoản quản trị của bạn.

### 2. Khởi chạy dịch vụ

Mở hai cửa sổ terminal đã kích hoạt môi trường ảo:

**Web Admin — cổng 8000**

```powershell
cd Admin-website-main
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

**API nhận diện — cổng 8001**

```powershell
cd FaceRecognition-Backend-main
python -m uvicorn main:app --host 0.0.0.0 --port 8001
```

Mở `http://localhost:8000/login.html`. Đăng ký thiết bị với ID phù hợp (ví dụ `Raspi_Door_01`) và đăng ký người dùng đã đồng ý tham gia bằng ít nhất ba ảnh.

Để dựng riêng Admin bằng Docker, chạy từ thư mục gốc:

```bash
docker build -f Admin-website-main/Dockerfile -t facedf-admin .
```

Cấu hình biến môi trường và mạng kết nối cơ sở dữ liệu khi chạy container.

### 3. Triển khai Raspberry Pi

Sử dụng phiên bản Raspberry Pi OS tương thích với Python 3.9–3.11 và bản TFLite runtime phù hợp.

```bash
sudo apt install python3-venv python3-tk libgl1
cd FaceTrack_IOT_EDGE_COMPUTING
python3 -m venv --system-site-packages venv
source venv/bin/activate
pip install -r detect_and_crop/requirements.txt
cd detect_and_crop
export SERVER_URL=http://YOUR_SERVER_IP:8001/api/attendance/process
export DEVICE_ID=Raspi_Door_01
python main_gui_pi.py
```

Thay `YOUR_SERVER_IP` bằng địa chỉ IP máy chủ trong mạng LAN. Sử dụng màn hình desktop để chạy GUI; có thể dùng `python main.py` thay thế nếu cần camera/stream. Không chạy hai chương trình camera cùng lúc. Cấu hình IP của Pi trên Web Admin để xem MJPEG.

Chương trình `main_gui.py` dùng thêm mô hình MediaPipe BlazeFace (`face_detector.tflite`) và sẽ tải từ địa chỉ được khai báo trong mã nguồn khi chưa có file. Nếu đã có mô hình trên máy, đặt file vào `detect_and_crop/`. Pipeline `main.py` và `main_gui_pi.py` sử dụng Haar Cascade đi kèm.
