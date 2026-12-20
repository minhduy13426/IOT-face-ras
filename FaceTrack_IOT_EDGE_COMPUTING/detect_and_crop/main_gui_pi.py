"""
GIAO DIỆN MÀN HÌNH TRẠM ĐIỂM DANH KHUÔN MẶT (RASPBERRY PI 4 - VNC / HDMI)
Thiết kế theo phong cách trạm NhaxeIT (Tkinter Dark Theme):
- Bên trái: Khung Camera trực tiếp (640x360) + Ô Nhật ký hệ thống ([PERF], [OFFLINE], ...)
- Bên phải: Ô Thông báo lớn (thay LCD) + Trạng thái Server/Offline Buffer + Thông số Pi + Lịch sử gần nhất

Cách chạy trên Raspberry Pi (VNC/HDMI hoặc qua SSH):
    DISPLAY=:0 python main_gui_pi.py
    DISPLAY=:0 python main_gui_pi.py --toan-man-hinh   # Nhấn Esc để thoát
"""
import argparse
import csv
import io
import json
import os
import queue
import sqlite3
import sys
import threading
import time
import tkinter as tk
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
import socketserver

import cv2
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

try:
    from tflite_runtime.interpreter import Interpreter
except ImportError:
    try:
        from ai_edge_litert.interpreter import Interpreter
    except ImportError:
        from tensorflow import lite as tflite
        Interpreter = tflite.Interpreter

# --- CẤU HÌNH ---
SERVER_URL = os.environ.get("SERVER_URL", "http://192.168.1.2:8001/api/attendance/process")
STREAM_PORT = 8080
METRICS_CSV = "m4_metrics.csv"
OFFLINE_DB = "offline_buffer.db"
DEVICE_ID = os.getenv("DEVICE_ID", "Raspi_Door_01")

MIN_FACE_AREA_RATIO = 0.2
HOLD_TIME_SECONDS = 0.3

RONG_XEM, CAO_XEM = 640, 360
NHIP_MS = 60
NEN, CHU = "#1e1e1e", "#d0d0d0"
MAU_TB = {
    "dat": "#1f7a1f",
    "tu_choi": "#8b0000",
    "offline": "#9a6a00",
    "cho": "#2d3e50",
}


class GhiRaHaiNoi(io.TextIOBase):
    """Đưa toàn bộ print() vào ô nhật ký trên cửa sổ, đồng thời in ra terminal."""
    def __init__(self, q):
        self.q = q

    def write(self, s):
        if s:
            self.q.put(s)
            sys.__stdout__.write(s)
            sys.__stdout__.flush()
        return len(s)


def get_pi_ram_mb():
    try:
        with open("/proc/self/status", "r") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024.0, 1)
    except Exception:
        pass
    return 0.0


def get_pi_temp_c():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            return round(int(f.read().strip()) / 1000.0, 1)
    except Exception:
        pass
    return 0.0


def log_m4_metric(status, student_info, embed_ms, http_ms, e2e_ms):
    ram_mb = get_pi_ram_mb()
    temp_c = get_pi_temp_c()
    file_exists = os.path.exists(METRICS_CSV)
    try:
        with open(METRICS_CSV, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["timestamp", "status", "student", "embed_ms", "http_ms", "e2e_ms", "ram_mb", "temp_c"])
            writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                status, student_info,
                round(embed_ms, 2), round(http_ms, 2), round(e2e_ms, 2),
                ram_mb, temp_c
            ])
    except Exception:
        pass
    print(f"[PERF] Embed: {embed_ms:.1f} ms | HTTP+DB: {http_ms:.1f} ms | Tổng E2E: {e2e_ms:.1f} ms | RAM: {ram_mb:.1f} MB | Temp: {temp_c:.1f}°C")
    return ram_mb, temp_c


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


def get_offline_count():
    try:
        conn = sqlite3.connect(OFFLINE_DB)
        cnt = conn.execute("SELECT COUNT(*) FROM pending_attendance").fetchone()[0]
        conn.close()
        return cnt
    except Exception:
        return 0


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
    print(f"[OFFLINE BUFFER] Mất kết nối Server! Đã lưu vector + timestamp ({ts}) vào SQLite (Đang chờ: {count} bản ghi)")
    return count


def sync_offline_records():
    conn = sqlite3.connect(OFFLINE_DB)
    rows = conn.execute("SELECT id, device_id, vector_json, created_at FROM pending_attendance ORDER BY id ASC").fetchall()
    if not rows:
        conn.close()
        return 0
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
        print(f"[OFFLINE SYNC] Đã kết nối lại Server! Tự động đồng bộ bù {synced}/{len(rows)} bản ghi từ SQLite lên Server.")
    return synced


def get_haar_path(filename):
    paths = [
        "/usr/share/opencv4/haarcascades/",
        "/usr/share/opencv/haarcascades/",
        "/usr/share/opencv4/data/haarcascades/",
        os.path.dirname(os.path.abspath(__file__)),
        os.path.join(os.getcwd(), "haarcascades/"),
        os.getcwd(),
    ]
    if hasattr(cv2, "data") and hasattr(cv2.data, "haarcascades"):
        paths.append(cv2.data.haarcascades)
    for p in paths:
        full = os.path.join(p, filename)
        if os.path.exists(full):
            return full
    return None


class FaceAttendanceGUI:
    def __init__(self, root, fullscreen=False):
        self.root = root
        self.q_log = queue.Queue()
        self.dang_dong = False
        self.latest_frame = None
        self.raw_frame = None
        self.frame_lock = threading.Lock()

        # Trạng thái hiển thị bên phải
        self.tb_state = ("cho", "ĐIỂM DANH KHUÔN MẶT", "Đang khởi động camera & AI...")
        self.server_online = True
        self.offline_count = get_offline_count()
        self.perf_text = "Embed: -- ms | E2E: -- ms\nRAM: -- MB | Temp: -- °C"
        self.history = []

        root.title("Trạm Điểm Danh Khuôn Mặt - Edge AI (Raspberry Pi 4)")
        root.configure(bg=NEN)
        if fullscreen:
            root.attributes("-fullscreen", True)

        # --- BỐ CỤC 2 CỘT GIỐNG NHAXE_IT ---
        trai = tk.Frame(root, bg=NEN)
        trai.pack(side="left", padx=8, pady=8)
        phai = tk.Frame(root, bg=NEN, width=340)
        phai.pack(side="left", fill="y", padx=(0, 8), pady=8)

        # Cột trái: Camera + Log
        self.o_cam = tk.Label(trai, bg="black", width=RONG_XEM, height=CAO_XEM)
        self.o_cam.pack()
        self.anh_tk = None

        self.o_log = tk.Text(
            trai, height=11, width=80, bg="black", fg=CHU,
            state="disabled", font=("DejaVu Sans Mono", 9), wrap="word"
        )
        for tag, mau in (("dat", "#5fd75f"), ("tu_choi", "#ff5f5f"), ("offline", "#ffaf5f")):
            self.o_log.tag_config(tag, foreground=mau)
        self.o_log.pack(pady=(6, 0), fill="x")

        # Cột phải: Ô thông báo lớn + Trạng thái + Thông số + Lịch sử
        self.o_tb1 = tk.Label(
            phai, text="ĐIỂM DANH KHUÔN MẶT", bg=MAU_TB["cho"], fg="white",
            width=20, font=("DejaVu Sans", 16, "bold"), pady=10
        )
        self.o_tb1.pack(fill="x")
        self.o_tb2 = tk.Label(
            phai, text="Đang khởi động...", bg=MAU_TB["cho"], fg="white",
            wraplength=320, font=("DejaVu Sans", 13), pady=8
        )
        self.o_tb2.pack(fill="x", pady=(0, 10))

        self.o_server = tk.Label(
            phai, text="SERVER: ĐANG KẾT NỐI", bg="#1f7a1f", fg="white",
            font=("DejaVu Sans", 12, "bold"), pady=6
        )
        self.o_server.pack(fill="x", pady=(0, 8))

        self.o_perf = tk.Label(
            phai, text=self.perf_text, fg="#87afff", bg=NEN,
            justify="left", font=("DejaVu Sans Mono", 10)
        )
        self.o_perf.pack(anchor="w", pady=(0, 10))

        tk.Label(phai, text="LỊCH SỬ GẦN NHẤT:", fg="#aaaaaa", bg=NEN, font=("DejaVu Sans", 10, "bold")).pack(anchor="w")
        self.o_history = tk.Label(
            phai, text="(Chưa có lượt điểm danh)", fg=CHU, bg=NEN,
            justify="left", font=("DejaVu Sans Mono", 10)
        )
        self.o_history.pack(anchor="w", pady=(4, 0))

        sys.stdout = GhiRaHaiNoi(self.q_log)
        root.protocol("WM_DELETE_WINDOW", self.thoat)
        root.bind("<Escape>", lambda e: self.thoat())

        init_offline_db()
        threading.Thread(target=self.start_mjpeg_server, daemon=True).start()
        threading.Thread(target=self.ai_worker, daemon=True).start()
        root.after(NHIP_MS, self.nhip_ui)

    def start_mjpeg_server(self):
        gui = self

        class StreamHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-type", "multipart/x-mixed-replace; boundary=--jpgboundary")
                self.end_headers()
                while not gui.dang_dong:
                    with gui.frame_lock:
                        frame = gui.raw_frame if gui.raw_frame is not None else gui.latest_frame
                    if frame is None:
                        time.sleep(0.05)
                        continue
                    ok, jpg = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
                    if not ok:
                        continue
                    try:
                        self.wfile.write(b"--jpgboundary\r\n")
                        self.send_header("Content-type", "image/jpeg")
                        self.send_header("Content-length", str(len(jpg)))
                        self.end_headers()
                        self.wfile.write(jpg.tobytes())
                        self.wfile.write(b"\r\n")
                        time.sleep(0.04)
                    except Exception:
                        break

            def log_message(self, format, *args):
                pass

        class ThreadedHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
            daemon_threads = True

        try:
            server = ThreadedHTTPServer(("0.0.0.0", STREAM_PORT), StreamHandler)
            print(f"--- Đã mở luồng MJPEG Stream tại cổng :{STREAM_PORT} (xem trên Web Admin) ---")
            server.serve_forever()
        except Exception as e:
            print(f"Cảnh báo: Không mở được cổng stream {STREAM_PORT}: {e}")

    def ai_worker(self):
        face_xml = get_haar_path("haarcascade_frontalface_default.xml")
        eye_xml = get_haar_path("haarcascade_eye.xml")
        if not face_xml:
            print("CRITICAL ERROR: Không tìm thấy haarcascade_frontalface_default.xml!")
            return
        face_cascade = cv2.CascadeClassifier(face_xml)
        eye_cascade = cv2.CascadeClassifier(eye_xml)

        model_path = "facenet512_int8.tflite" if os.path.exists("facenet512_int8.tflite") else "facenet512.tflite"
        try:
            try:
                interpreter = Interpreter(model_path=model_path, num_threads=4)
            except Exception:
                interpreter = Interpreter(model_path=model_path)
            interpreter.allocate_tensors()
            in_det = interpreter.get_input_details()
            out_det = interpreter.get_output_details()
            print(f"--- Đã nạp model {model_path} (4 threads) thành công! ---")
        except Exception as e:
            print(f"LỖI nạp model TFLite: {e}")
            return

        def extract_vec(face_img):
            img = cv2.resize(face_img, (160, 160))
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            mean, std = img.mean(), img.std()
            img = (img - mean) / (std + 1e-7)
            inp = np.expand_dims(img, axis=0).astype(np.float32)
            interpreter.set_tensor(in_det[0]["index"], inp)
            interpreter.invoke()
            return interpreter.get_tensor(out_det[0]["index"])[0].tolist()

        cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
        if not cap.isOpened():
            cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if actual_w == 0 or actual_h == 0:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        print(f"--- Camera đã mở: {actual_w}x{actual_h} (Stream JPEG Quality=92) ---")
        if not cap.isOpened():
            print("LỖI: Không mở được Camera USB!")
            self.tb_state = ("tu_choi", "LỖI CAMERA", "Không tìm thấy Camera USB")
            return

        print("Hệ thống sẵn sàng! Đưa khuôn mặt vào khung hình để điểm danh.")
        self.tb_state = ("cho", "SẴN SÀNG", "Mời nhìn thẳng vào camera")

        face_start_time = None
        face_processed = False
        result_time = 0

        while not self.dang_dong:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            raw = cv2.flip(frame, 1)
            with self.frame_lock:
                self.raw_frame = raw.copy()
            frame = cv2.resize(raw, (640, 480)) if (raw.shape[1] != 640 or raw.shape[0] != 480) else raw.copy()
            h, w, _ = frame.shape
            frame_area = h * w
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            faces = face_cascade.detectMultiScale(gray, 1.2, 5, minSize=(100, 100))
            if len(faces) == 0:
                face_start_time = None
                face_processed = False
                if time.time() - result_time > 3.5:
                    self.tb_state = ("cho", "SẴN SÀNG", "Mời nhìn thẳng vào camera")
            else:
                x, y, wf, hf = max(faces, key=lambda b: b[2] * b[3])
                if (wf * hf) / frame_area < MIN_FACE_AREA_RATIO:
                    cv2.rectangle(frame, (x, y), (x + wf, y + hf), (0, 255, 255), 2)
                    face_start_time = None
                    face_processed = False
                    self.tb_state = ("cho", "ĐỨNG GẦN HƠN", "Vui lòng tiến lại gần camera")
                else:
                    roi_gray = gray[y:y + hf, x:x + wf]
                    eyes = eye_cascade.detectMultiScale(roi_gray, 1.1, 4, minSize=(20, 20))
                    if len(eyes) >= 1:
                        cv2.rectangle(frame, (x, y), (x + wf, y + hf), (0, 255, 0), 2)
                        if face_start_time is None:
                            face_start_time = time.time()
                        elif (time.time() - face_start_time >= HOLD_TIME_SECONDS) and not face_processed:
                            self.tb_state = ("offline", "ĐANG XỬ LÝ...", "Vui lòng giữ yên khuôn mặt")
                            t_e2e_start = time.perf_counter()
                            pad = int(wf * 0.1)
                            face_crop = frame[max(0, y - pad):min(h, y + hf + pad), max(0, x - pad):min(w, x + wf + pad)]

                            t_emb = time.perf_counter()
                            vec = extract_vec(face_crop)
                            embed_ms = (time.perf_counter() - t_emb) * 1000.0

                            t_http = time.perf_counter()
                            try:
                                res = requests.post(SERVER_URL, json={"device_id": DEVICE_ID, "vector": vec}, timeout=5)
                                http_ms = (time.perf_counter() - t_http) * 1000.0
                                e2e_ms = (time.perf_counter() - t_e2e_start) * 1000.0
                                self.server_online = True

                                data = res.json()
                                raw_msg = data.get("message", "")
                                if "thành công" in raw_msg.lower():
                                    name = raw_msg.split(": ")[-1] if ": " in raw_msg else "Sinh viên"
                                    mssv = data.get("student_id", "N/A")
                                    self.tb_state = ("dat", "ĐIỂM DANH THÀNH CÔNG", f"{name}\nMSSV: {mssv}")
                                    ram, temp = log_m4_metric("SUCCESS", f"{mssv} - {name}", embed_ms, http_ms, e2e_ms)
                                    self.history.insert(0, f"{datetime.now().strftime('%H:%M:%S')} | {mssv} - {name}")
                                    self.history = self.history[:6]
                                else:
                                    self.tb_state = ("tu_choi", "KHÔNG NHẬN DIỆN ĐƯỢC", "Người lạ hoặc chưa đăng ký")
                                    ram, temp = log_m4_metric("UNKNOWN", "N/A", embed_ms, http_ms, e2e_ms)

                                self.perf_text = f"Embed: {embed_ms:.1f} ms | E2E: {e2e_ms:.1f} ms\nRAM: {ram:.1f} MB | Temp: {temp:.1f}°C"
                                sync_offline_records()
                                self.offline_count = get_offline_count()
                            except Exception:
                                http_ms = (time.perf_counter() - t_http) * 1000.0
                                e2e_ms = (time.perf_counter() - t_e2e_start) * 1000.0
                                self.server_online = False
                                cnt = save_offline_record(DEVICE_ID, vec)
                                self.offline_count = cnt
                                self.tb_state = ("offline", "MẤT KẾT NỐI SERVER", f"Đã lưu Offline Buffer ({cnt} bản ghi)")
                                ram, temp = log_m4_metric("NET_ERROR", "N/A", embed_ms, http_ms, e2e_ms)
                                self.perf_text = f"Embed: {embed_ms:.1f} ms | E2E: {e2e_ms:.1f} ms\nRAM: {ram:.1f} MB | Temp: {temp:.1f}°C"

                            result_time = time.time()
                            face_processed = True
                    else:
                        cv2.rectangle(frame, (x, y), (x + wf, y + hf), (0, 0, 255), 2)
                        face_start_time = None

            with self.frame_lock:
                self.latest_frame = frame

        cap.release()

    def nhip_ui(self):
        if self.dang_dong:
            return

        # 1. Cập nhật khung camera (dùng PPM + tk.PhotoImage, không cần PIL.ImageTk)
        with self.frame_lock:
            frame = self.latest_frame
        if frame is not None:
            resized = cv2.resize(frame, (RONG_XEM, CAO_XEM))
            ok, buf = cv2.imencode(".ppm", resized)
            if ok:
                img = tk.PhotoImage(data=buf.tobytes())
                self.anh_tk = img
                self.o_cam.configure(image=img)

        # 2. Cập nhật log từ queue
        if not self.q_log.empty():
            self.o_log.configure(state="normal")
            while not self.q_log.empty():
                line = self.q_log.get_nowait()
                tag = None
                if "THÀNH CÔNG" in line or "[OFFLINE SYNC]" in line or "SUCCESS" in line:
                    tag = "dat"
                elif "LỖI" in line or "KHÔNG" in line or "Mất kết nối" in line:
                    tag = "tu_choi"
                elif "[OFFLINE BUFFER]" in line:
                    tag = "offline"
                self.o_log.insert("end", line, tag)
            self.o_log.see("end")
            self.o_log.configure(state="disabled")

        # 3. Cập nhật ô thông báo & trạng thái
        kind, t1, t2 = self.tb_state
        mau = MAU_TB.get(kind, MAU_TB["cho"])
        self.o_tb1.configure(text=t1, bg=mau)
        self.o_tb2.configure(text=t2, bg=mau)

        if self.server_online:
            self.o_server.configure(text=f"SERVER: ONLINE (Chờ sync: {self.offline_count})", bg="#1f7a1f")
        else:
            self.o_server.configure(text=f"SERVER: OFFLINE (Đã đệm: {self.offline_count})", bg="#8b0000")

        self.o_perf.configure(text=self.perf_text)
        if self.history:
            self.o_history.configure(text="\n".join(self.history))

        self.root.after(NHIP_MS, self.nhip_ui)

    def thoat(self):
        self.dang_dong = True
        self.root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--toan-man-hinh", action="store_true", help="Chạy toàn màn hình (Esc để thoát)")
    args = parser.parse_args()

    root = tk.Tk()
    app = FaceAttendanceGUI(root, fullscreen=args.toan_man_hinh)
    root.mainloop()

