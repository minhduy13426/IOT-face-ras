FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
COPY Admin-website-main/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY Admin-website-main/main.py ./main.py
COPY Admin-website-main/frontend ./frontend
COPY FaceTrack_IOT_EDGE_COMPUTING/detect_and_crop/facenet512_int8.tflite ./model/facenet512_int8.tflite
ENV FACENET_INT8_PATH=/app/model/facenet512_int8.tflite
EXPOSE 8000
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
