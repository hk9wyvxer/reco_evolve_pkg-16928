FROM python:3.12-slim
WORKDIR /workspace
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/workspace
COPY requirements.lock /workspace/requirements.lock
RUN pip install --no-cache-dir -r requirements.lock
COPY app/ /workspace/app/
COPY db/init/ /workspace/db/init/
COPY fixtures/ /workspace/fixtures/
COPY instruction.md /workspace/instruction.md
RUN python3 -B -c "from app.reco.catalog import seed_items; assert len(seed_items()) == 18; print('seed catalog ok')"
EXPOSE 8080
CMD ["python3", "-B", "-m", "app.reco.service"]
