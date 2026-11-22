FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Runtime dependencies only (pytest/httpx are for tests).
RUN pip install "fastapi>=0.110" "uvicorn>=0.29" "pydantic>=2.6"

# Run as an unprivileged user (uid 1000 is also what Hugging Face Spaces expects),
# because the app executes user-submitted Python.
RUN useradd -m -u 1000 app
WORKDIR /app
COPY --chown=app:app backend/app ./backend/app
COPY --chown=app:app frontend ./frontend
USER app
WORKDIR /app/backend

# Hosts inject $PORT (Render: 10000). Hugging Face Spaces uses 7860.
ENV PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
