FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/workspace

WORKDIR /workspace

COPY app ./app
COPY README.md ./README.md

RUN python3 -m compileall -q app \
    && python3 -c "from app.reco import seed_items; assert len(seed_items()) >= 16; print('seed catalog ok')"

CMD ["python3", "-m", "app.reco.cli", "--query", "waterproof trail"]
