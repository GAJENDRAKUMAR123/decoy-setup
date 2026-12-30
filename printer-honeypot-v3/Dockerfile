FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 cups snmpd openssl samba && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY . /app
# RUN chmod +x entrypoint.sh
EXPOSE 80 443 515 631 9100 161/udp 445
# ENTRYPOINT ["/app/entrypoint.sh"]
RUN sed -i 's/\r$//' /app/entrypoint.sh \
    && chmod +x /app/entrypoint.sh

ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]
