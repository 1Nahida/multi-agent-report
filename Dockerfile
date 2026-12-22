# ---------- builder：编译依赖 ----------
FROM python:3.11-slim AS builder
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv export --frozen --no-dev --no-hashes -o requirements.txt \
 && uv pip install --system -r requirements.txt

# ---------- runner：运行镜像 ----------
FROM python:3.11-slim AS runner
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai \
    HOME=/home/app \
    CREWAI_TRACING_ENABLED=false
RUN groupadd -r app && useradd -r -g app -d /home/app -m app \
 && apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY --chown=app:app . .
RUN chmod +x /app/deploy/scripts/entrypoint.sh \
 && mkdir -p logs output && chown -R app:app logs output
USER app
EXPOSE 8000
ENTRYPOINT ["/app/deploy/scripts/entrypoint.sh"]
CMD ["gunicorn","app.main:app","-k","uvicorn.workers.UvicornWorker","-b","0.0.0.0:8000","-w","4","--timeout","300"]
