FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /opt/adbhoney

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    tini \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt* ./

RUN python3 -m pip install --no-cache-dir --upgrade pip setuptools wheel && \
    if [ -f requirements.txt ]; then python3 -m pip install --no-cache-dir -r requirements.txt; fi && \
    python3 -m pip install --no-cache-dir requests

COPY . /opt/adbhoney

COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh

RUN sed -i 's/\r$//' /usr/local/bin/entrypoint.sh && \
    chmod +x /usr/local/bin/entrypoint.sh && \
    mkdir -p /opt/adbhoney/logs /opt/adbhoney/dl /opt/adbhoney/output

EXPOSE 5555

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
