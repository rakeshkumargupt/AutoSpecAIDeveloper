# Single-stage build using python:3.11 with IBM MQ redistributable client
# The redist tarball contains both headers (inc/) and libs (lib64/) needed
# to compile pymqi — no dependency on the ibmcom/mq image at build time.
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    git curl gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/* \
    && git config --global safe.directory '*'

# Install IBM MQ redistributable client from bundled source
# mqclient/mqclient.tar.gz is committed to the repo — no network download needed
COPY backend/mqclient/mqclient.tar.gz /tmp/mqclient.tar.gz
RUN mkdir -p /opt/mqm && \
    tar -xzf /tmp/mqclient.tar.gz -C /opt/mqm && \
    rm /tmp/mqclient.tar.gz

ENV MQ_INSTALLATION_PATH=/opt/mqm
ENV LD_LIBRARY_PATH=/opt/mqm/lib64:/opt/mqm/gskit8/lib64

WORKDIR /app

COPY backend/pyproject.toml ./backend/pyproject.toml

# Install all deps including pymqi (compiled against the redist headers above)
RUN pip install --no-cache-dir \
    fastapi uvicorn pydantic pydantic-settings httpx \
    python-multipart openai docker email-validator aiofiles watchfiles \
    whatthepatch && \
    MQ_INSTALLATION_PATH=/opt/mqm pip install --no-cache-dir pymqi

COPY backend/ ./backend/

ENV PYTHONPATH=/app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
