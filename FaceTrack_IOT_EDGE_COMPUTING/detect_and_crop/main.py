import cv2
import os
import time
import csv
import sqlite3
from datetime import datetime
import requests
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import socketserver
from PIL import Image, ImageDraw, ImageFont
import numpy as np

try:
    from tflite_runtime.interpreter import Interpreter
except ImportError:
    try:
        from ai_edge_litert.interpreter import Interpreter
    except ImportError:
        from tensorflow import lite as tflite
        Interpreter = tflite.Interpreter
import json

# --- CONFIG ---
SERVER_URL = os.environ.get("SERVER_URL", "http://192.168.1.2:8001/api/attendance/process")
STREAM_PORT = 8080
METRICS_CSV = "m4_metrics.csv"
OFFLINE_DB = "offline_buffer.db"

def init_offline_db():
    conn = sqlite3.connect(OFFLINE_DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pending_attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            vector_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def save_offline_record(device_id, vector):
    conn = sqlite3.connect(OFFLINE_DB)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO pending_attendance (device_id, vector_json, created_at) VALUES (?, ?, ?)",
        (device_id, json.dumps(vector), ts)
    )
    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM pending_attendance").fetchone()[0]
    conn.close()
    print(f"[OFFLINE BUFFER] Mat ket noi Server! Da luu vector + timestamp ({ts}) vao SQLite (Dang cho: {count} ban ghi)")
    return count

def sync_offline_records():
    conn = sqlite3.connect(OFFLINE_DB)
    rows = conn.execute("SELECT id, device_id, vector_json, created_at FROM pending_attendance ORDER BY id ASC").fetchall()
    if not rows:
        conn.close()
        return
    synced = 0
    for row_id, dev_id, vec_json, ts in rows:
        try:
            res = requests.post(SERVER_URL, json={"device_id": dev_id, "vector": json.loads(vec_json)}, timeout=5)
            if res.status_code == 200:
                conn.execute("DELETE FROM pending_attendance WHERE id = ?", (row_id,))
                conn.commit()
                synced += 1
        except Exception:
            break
    conn.close()
    if synced > 0:
        print(f"[OFFLINE SYNC] Da ket noi lai Server! Tu dong dong bo bu {synced}/{len(rows)} ban ghi tu SQLite len Server.")

init_offline_db()

MIN_FACE_AREA_RATIO = 0.2  # Tăng ngưỡng diện tích để bắt buộc đứng gần
HOLD_TIME_SECONDS = 0.3

def get_pi_ram_mb():
    """Đọc RAM đang sử dụng của tiến trình hiện tại (MB) trên Linux/Pi."""
    try:
        with open("/proc/self/status", "r") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024.0, 1)
    except Exception:
        pass
    return 0.0

def get_pi_temp_c():
    """Đọc nhiệt độ CPU Raspberry Pi (°C)."""
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            return round(int(f.read().strip()) / 1000.0, 1)
    except Exception:
        return 0.0

def log_m4_metric(status_str, student_info, embed_ms, http_ms, e2e_ms):
    """In thông số hiệu năng ra terminal và lưu vào m4_metrics.csv."""
    ram_mb = get_pi_ram_mb()
    temp_c = get_pi_temp_c()
    print(f"[PERF] Embed: {embed_ms:.1f} ms | HTTP+DB: {http_ms:.1f} ms | Tổng E2E: {e2e_ms:.1f} ms | RAM: {ram_mb} MB | Temp: {temp_c}°C")
    file_exists = os.path.exists(METRICS_CSV)
    try:
        with open(METRICS_CSV, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["timestamp", "status", "student", "embed_ms", "http_ms", "e2e_ms", "ram_mb", "temp_c"])
            writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                status_str,
                student_info,
                round(embed_ms, 2),
                round(http_ms, 2),
                round(e2e_ms, 2),
                ram_mb,
                temp_c
            ])
    except Exception as e:
        print(f"[PERF] Lỗi ghi CSV: {e}")

# --- HAAR CASCADE (Tìm kiếm đường dẫn trên Pi) ---
def get_haar_path(filename):
    # Các đường dẫn phổ biến trên Raspberry Pi / Linux
    paths = [
        "/usr/share/opencv4/haarcascades/",
        "/usr/share/opencv/haarcascades/",
        "/usr/share/opencv4/data/haarcascades/",
        os.path.dirname(os.path.abspath(__file__)),
        os.path.join(os.getcwd(), "haarcascades/"),
        os.getcwd()
    ]
    
    # Thử cả đường dẫn từ cv2 nếu có
    if hasattr(cv2, 'data') and hasattr(cv2.data, 'haarcascades'):
        paths.append(cv2.data.haarcascades)

    for p in paths:
        full_path = os.path.join(p, filename)
        if os.path.exists(full_path):
            return full_path
    return None

face_xml = get_haar_path('haarcascade_frontalface_default.xml')
eye_xml = get_haar_path('haarcascade_eye.xml')

if not face_xml:
    print("CRITICAL ERROR: Không tìm thấy file haarcascade_frontalface_default.xml trên hệ thống!")
    print("Vui lòng chạy: sudo apt install libopencv-dev")
    exit(1)

face_cascade = cv2.CascadeClassifier(face_xml)
eye_cascade  = cv2.CascadeClassifier(eye_xml)

# --- TFLITE FACENET512 SETUP (Ho tro ca FP32 va INT8) ---
MODEL_MODE = os.environ.get("MODEL_MODE", "INT8").upper()  # Mac dinh uu tien chay INT8, dat MODEL_MODE=FP32 neu muon ve goc
if MODEL_MODE == "INT8" and os.path.exists("facenet512_int8.tflite"):
    FACENET_MODEL_PATH = "facenet512_int8.tflite"
    print("--- [EDGE-AI] Su dung mo hinh luong tu hoa INT8: facenet512_int8.tflite (~23.5 MB) ---")
else:
    FACENET_MODEL_PATH = "facenet512.tflite"
    print(f"--- [EDGE-AI] Su dung mo hinh FP32 goc: {FACENET_MODEL_PATH} (~94 MB) ---")

interpreter = None
input_details = None
output_details = None

try:
    # Set num_threads=4 để tận dụng tối đa 4 nhân CPU ARM Cortex-A72 của Raspberry Pi 4
    try:
        interpreter = Interpreter(model_path=FACENET_MODEL_PATH, num_threads=4)
    except Exception:
        interpreter = Interpreter(model_path=FACENET_MODEL_PATH)
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()
    output_details = interpreter.get_output_details()
    print(f"--- Da load model Facenet512 ({FACENET_MODEL_PATH}) voi 4 CPU Threads thanh cong! ---")
except Exception as e:
    print(f"WARNING: Loi load model Facenet512: {e}")
    print("Vui long kiem tra file facenet512_int8.tflite hoac facenet512.tflite trong thu muc.")

def extract_face_vector(face_img):
    if interpreter is None:
        return None
    # 1. Resize
    img = cv2.resize(face_img, (160, 160))
    # 2. RGB
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    # 3. Standardize (mean=0, std=1)
    mean, std = img.mean(), img.std()
    img = (img - mean) / (std + 1e-7)
    # 4. Expand dims
    input_data = np.expand_dims(img, axis=0).astype(np.float32)
    # 5. Inference
    interpreter.set_tensor(input_details[0]['index'], input_data)
    interpreter.invoke()
    # 6. Get output
    vector = interpreter.get_tensor(output_details[0]['index'])[0]
    # KHÔNG NORMALIZE để đồng bộ với Backend (DeepFace không normalize)
    return vector.tolist()

# --- VIETNAMESE FONT SETUP ---
def draw_text_vietnamese(image, text, position, font_size, color):
    # Chuyển từ OpenCV (BGR) sang PIL (RGB)
    img_pil = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(img_pil)
    
    # Thử các đường dẫn font phổ biến trên Raspberry Pi
    font_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf"
    ]
    font = None
    for path in font_paths:
        try:
            font = ImageFont.truetype(path, font_size)
            break
        except: continue
    
    if font is None: font = ImageFont.load_default()
    
    draw.text(position, text, font=font, fill=color)
    # Chuyển ngược lại OpenCV (RGB sang BGR)
    return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)

# --- STREAM SERVER ---
output_frame = None
raw_frame = None # Thêm biến lưu ảnh sạch
frame_lock = threading.Lock()

class MJPEGStreamHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/log':
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-type', 'application/json; charset=utf-8')
            self.end_headers()
            import json
            global last_result, result_color, result_id
            data = {"msg": last_result, "color": list(result_color), "id": result_id}
            self.wfile.write(json.dumps(data).encode('utf-8'))
            return

        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-type', 'multipart/x-mixed-replace; boundary=frame')
        self.end_headers()
        try:
            while True:
                with frame_lock:
                    # Kiểm tra xem đường dẫn có bắt đầu bằng /raw không (để bỏ qua query params như ?t=...)
                    frame_to_send = raw_frame if self.path.startswith('/raw') else output_frame
                    if frame_to_send is None: continue
                    _, jpeg = cv2.imencode('.jpg', frame_to_send, [cv2.IMWRITE_JPEG_QUALITY, 70])
                self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\n\r\n')
                self.wfile.write(jpeg.tobytes())
                self.wfile.write(b'\r\n')
                time.sleep(0.04)
        except: pass
    def log_message(self, *args): pass

class ThreadingHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True

threading.Thread(target=lambda: ThreadingHTTPServer(('0.0.0.0', STREAM_PORT), MJPEGStreamHandler).serve_forever(), daemon=True).start()

# --- KHOI TAO CAMERA ---
# Ép dùng CAP_V4L2 để tránh lỗi GStreamer trên Raspberry Pi
cap = cv2.VideoCapture(0, cv2.CAP_V4L2)

# Thiết lập độ phân giải (thử 640x480 để ổn định trước)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

if not cap.isOpened():
    print("ERROR: Khong the mo Camera! Kiem tra index hoac ket noi.")
    exit(1)

# Lấy lại thông số thực tế
width  = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
print(f"--- Camera dang chay o do phan giai: {width}x{height} ---")

face_start_time = None
face_processed = False
last_result = ""
result_time = 0
result_color = (0, 255, 0)
result_id = 0  # Tăng mỗi lần có kết quả mới để Laptop không bỏ lỡ

print(f"He thong san sang! OBS xem tai: http://<IP_PI>:{STREAM_PORT}")

while True:
    ret, frame = cap.read()
    if not ret: break
    
    # Tạo một bản sao sạch của frame trước khi vẽ bất kỳ thứ gì lên
    frame_raw_copy = frame.copy()
    
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, 1.3, 5)
    
    has_face = False
    display_msg = ""
    rect_color = (255, 0, 0) # Mặc định Xanh dương

    if len(faces) > 0:
        # Lấy khuôn mặt to nhất
        x, y, w_f, h_f = sorted(faces, key=lambda f: f[2]*f[3], reverse=True)[0]
        
        # YÊU CẦU CAO: Mặt phải chiếm ít nhất 50% chiều rộng khung hình mới cho phép nhận diện
        if w_f < frame.shape[1] * 0.5:
            rect_color = (0, 0, 255) # Đỏ
            display_msg = "Tiến lại gần hơn"
            face_start_time = None
        else:
            # Kiểm tra nhìn thẳng (tìm mắt)
            roi_gray = gray[y:y+h_f, x:x+w_f]
            eyes = eye_cascade.detectMultiScale(roi_gray)
            
            if len(eyes) >= 1:
                has_face = True
                rect_color = (255, 0, 0) # Xanh dương
                display_msg = "Giữ nguyên khuôn mặt"
                
                if face_start_time is None: face_start_time = time.time()
                elif time.time() - face_start_time >= HOLD_TIME_SECONDS and not face_processed:
                    # Trich xuat vector tai bien
                    face_roi = frame[y:y+h_f, x:x+w_f]
                    
                    # Thay doi hien thi khi dang trich xuat
                    cv2.putText(frame, "Dang trich xuat...", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,255), 2)
                    
                    t_e2e_start = time.perf_counter()
                    vector = extract_face_vector(face_roi)
                    embed_ms = (time.perf_counter() - t_e2e_start) * 1000.0
                    
                    if vector is not None:
                        payload = {
                            "device_id": os.getenv("DEVICE_ID", "Raspi_Door_01"),
                            "vector": vector
                        }
                        t_http_start = time.perf_counter()
                        try:
                            res = requests.post(SERVER_URL, json=payload, timeout=10)
                            http_ms = (time.perf_counter() - t_http_start) * 1000.0
                            e2e_ms = (time.perf_counter() - t_e2e_start) * 1000.0
                            data = res.json()
                            raw_msg = data.get('message', '')
                            
                            if "thành công" in raw_msg.lower():
                                name = raw_msg.split(": ")[-1] if ": " in raw_msg else "N/A"
                                mssv = data.get('student_id', 'N/A')
                                last_result = f"Thành công: {name} - {mssv}"
                                result_color = (0, 255, 0)
                                log_m4_metric("SUCCESS", f"{mssv} - {name}", embed_ms, http_ms, e2e_ms)
                            else:
                                last_result = "Không tìm thấy sinh viên"
                                result_color = (0, 0, 255)
                                log_m4_metric("UNKNOWN", "N/A", embed_ms, http_ms, e2e_ms)
                            
                            result_id += 1  # Đánh dấu kết quả mới
                            result_time = time.time()
                            sync_offline_records()
                        except: 
                            http_ms = (time.perf_counter() - t_http_start) * 1000.0
                            e2e_ms = (time.perf_counter() - t_e2e_start) * 1000.0
                            pending_cnt = save_offline_record("Raspi_Door_01", vector)
                            last_result = f"Offline: Da luu ({pending_cnt})"
                            result_color = (0, 165, 255)
                            log_m4_metric("NET_ERROR", "N/A", embed_ms, http_ms, e2e_ms)
                            result_id += 1
                            result_time = time.time()
                    else:
                        last_result = "Lỗi TFLite"
                        result_color = (0, 0, 255)
                        result_id += 1
                        result_time = time.time()
                    face_processed = True
            else:
                rect_color = (0, 0, 255) # Đỏ (Không nhìn thẳng)
                display_msg = "Hãy nhìn thẳng vào Camera"

        cv2.rectangle(frame, (x, y), (x+w_f, y+h_f), rect_color, 2)
        if display_msg:
            color_pil = (rect_color[2], rect_color[1], rect_color[0])
            frame = draw_text_vietnamese(frame, display_msg, (x, y-30), 20, color_pil)
    else:
        face_start_time = None
        face_processed = False

    # VẤN ĐỀ 4: Hiển thị thông báo kết quả và biến mất sau 3 giây
    if last_result:
        if time.time() - result_time < 3:
            # Sử dụng hàm vẽ tiếng Việt mới (Cỡ chữ giảm xuống 22)
            color_pil = (result_color[2], result_color[1], result_color[0]) 
            frame = draw_text_vietnamese(frame, last_result, (20, 50), 22, color_pil)
        else:
            last_result = "" # Xóa thông báo sau 3s

    # Lưu cả 2 bản: bản sạch (raw_frame) và bản có vẽ (output_frame)
    with frame_lock:
        raw_frame = frame_raw_copy
        output_frame = frame.copy()
    if cv2.waitKey(1) == 27: break

cap.release()
