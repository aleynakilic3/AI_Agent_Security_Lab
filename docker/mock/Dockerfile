FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8
WORKDIR /srv
RUN pip install --no-cache-dir fastapi uvicorn
COPY tools/__init__.py tools/sahte_servis.py ./tools/
COPY docker/mock/server.py .
RUN useradd -m mock
USER mock
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
