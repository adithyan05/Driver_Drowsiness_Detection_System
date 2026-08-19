# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS frontend-build
WORKDIR /build
COPY driver-ui/package.json driver-ui/package-lock.json ./
RUN npm ci
COPY driver-ui/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STATIC_DIR=/app/static MODEL_PATH=/app/model/best_drowsiness_model.h5 CORS_ORIGINS=""
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
COPY driverbackend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY driverbackend/ ./
COPY --from=frontend-build /build/dist ./static
EXPOSE 7860
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860"]
