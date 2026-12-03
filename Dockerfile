# SentinelTrace — production container: one command runs the full sample evaluation.
#   docker build -t sentinel-trace . && docker run --rm sentinel-trace
# Runs: seed -> sample audits -> invariants I1-I12 -> 18 adversarial scenarios ->
# out-of-sample held-out evaluation -> 5,000-call benchmark (well under 3 minutes).
# Zero external services: with no MONGO_URL the backend uses an in-memory MongoDB emulation.
FROM python:3.11.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-deps -r requirements.txt && pip check

COPY src/backend ./src/backend
COPY tests ./tests
COPY pytest.ini Makefile ./

# Serve the API instead with:  docker run -p 8001:8001 sentinel-trace make api
EXPOSE 8001
CMD ["python", "src/backend/scripts/run_demo.py"]
