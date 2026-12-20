import ast, hashlib, json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
edge = root / "FaceTrack_IOT_EDGE_COMPUTING/detect_and_crop"
for p in root.rglob("*.py"):
    ast.parse(p.read_text(encoding="utf-8-sig"), filename=str(p))
for name, expected in {
    "facenet512.tflite": "8cad3f72a9757901b249f900d2274bbce49a4a83835e3611a165924e219b5e31",
    "facenet512_int8.tflite": "0dd2436f085d4ca491325e6aa30873fef231306820e285e0fcccc93a70ae0754",
}.items():
    data = (edge/name).read_bytes()
    assert data[4:8] == b"TFL3", name
    assert hashlib.sha256(data).hexdigest() == expected, name
    assert len(data) < 100 * 1024**2, name
v4 = json.loads((root/"M5_BENCHMARK_V4/benchmark_v4_validation.json").read_text())
assert v4["int8_model_sha256"] == hashlib.sha256((edge/"facenet512_int8.tflite").read_bytes()).hexdigest()
print("PASS: Python syntax, TFLite headers, model SHA256, V4 hash, individual model size")
