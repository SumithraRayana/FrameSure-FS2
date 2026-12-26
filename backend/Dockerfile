# API image. Build context is the repository root (see docker-compose.yml),
# because the image also needs sample_data/ and scripts/.
#
# Ubuntu 24.04 is used on purpose: its ffmpeg package (6.1.1) is the exact
# version the frame-extraction code and the accuracy tests were run against.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3 python3-venv ffmpeg fonts-dejavu-core curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/venv

WORKDIR /srv/backend
# Dependencies first: this layer is rebuilt only when the requirements change.
COPY backend/requirements.txt backend/requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY backend/ /srv/backend/
COPY sample_data/ /srv/sample_data/
COPY scripts/ /srv/scripts/

COPY reports/ /srv/reports/
# Safe on Windows checkouts too: strip CR line endings and set the execute bit.
RUN sed -i 's/\r$//' /srv/backend/entrypoint.sh && chmod +x /srv/backend/entrypoint.sh

ENV DATA_DIR=/data \
    SAMPLE_DATA_DIR=/srv/sample_data \
    PYTHONPATH=/srv/backend
EXPOSE 8000
ENTRYPOINT ["sh", "/srv/backend/entrypoint.sh"]
