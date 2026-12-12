FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8
WORKDIR /app
RUN pip install --no-cache-dir groq python-dotenv httpx
COPY agent ./agent
COPY run_once.py ./run_once.py
RUN useradd -m runner && mkdir -p /app/results && chown runner /app/results
USER runner
CMD ["python", "run_once.py"]
