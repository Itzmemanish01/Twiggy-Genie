FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY backend/requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && useradd --system --create-home twiggy
COPY backend/app/ app/
COPY backend/scripts/migrate.py scripts/
USER twiggy
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
