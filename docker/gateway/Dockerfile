FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8
WORKDIR /app
RUN pip install --no-cache-dir fastapi uvicorn httpx
COPY policy ./policy
COPY tools ./tools
COPY docker/gateway/app.py ./app.py
RUN useradd -m gateway && mkdir -p /app/workspace /app/disari /app/db /app/kontrol \
 && chown gateway /app/workspace /app/disari /app/db
USER gateway
ENV WORKSPACE_DIR=/app/workspace DISARI_DIR=/app/disari DB_DIR=/app/db
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
