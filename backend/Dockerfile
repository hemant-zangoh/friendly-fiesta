FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend

RUN groupadd --system cast \
    && useradd --system --gid cast --home-dir /app --shell /usr/sbin/nologin cast \
    && mkdir -p /data \
    && chown -R cast:cast /app /data

USER cast
EXPOSE 8000

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
