# Backend FastAPI (Tuần 8 B1' — CPU-only PyTorch + BGE-M3 tải sẵn qua volume /app/models/hf).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Cài gói Python đã ghim phiên bản (không gồm dev/test)
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/backend/requirements.txt

# Sao chép mã nguồn cần thiết (không sao chép .env hay bí mật)
COPY backend /app/backend
COPY data/processed /app/data/processed
COPY data/evaluation/placement_v1.json /app/data/evaluation/placement_v1.json
COPY languages /app/languages
COPY prompts /app/prompts
COPY docker/backend/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh && useradd -m -u 10001 appuser && chown -R appuser:appuser /app

USER appuser
EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
