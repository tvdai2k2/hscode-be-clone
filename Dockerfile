# ---------- Stage 1: build (có gcc/g++ để build wheel cho pandas, torch, opencv...) ----------
FROM python:3.11-slim AS builder

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc g++ build-essential && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# torch bản CPU-only để không kéo theo CUDA runtime libs (giảm vài GB)
RUN pip install --no-cache-dir --prefix=/install torch==2.3.1 --index-url https://download.pytorch.org/whl/cpu
# Cài vào /install để copy sang stage runtime, không mang theo build tools
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# ---------- Stage 2: runtime (nhẹ, không có compiler) ----------
FROM python:3.11-slim

WORKDIR /app

# Một số package (opencv, torch...) vẫn cần vài shared lib runtime dù không cần compiler
RUN apt-get update && \
    apt-get install -y --no-install-recommends libgomp1 libzbar0 && \
    rm -rf /var/lib/apt/lists/*

# Copy Python packages đã build từ stage builder
COPY --from=builder /install /usr/local

# Copy source code
COPY . .

# Chạy bằng non-root user
RUN useradd --create-home --shell /bin/bash appuser && chown -R appuser:appuser /app
# Tạo sẵn thư mục cache HuggingFace để named volume mount vào đây thừa hưởng
# quyền của appuser (Docker chỉ copy ownership từ image khi volume còn rỗng).
RUN mkdir -p /home/appuser/.cache/huggingface && \
    chown -R appuser:appuser /home/appuser/.cache
USER appuser

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]