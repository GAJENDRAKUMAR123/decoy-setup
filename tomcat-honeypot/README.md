# Tomcat Honeypot

A containerized Tomcat-style honeypot that exposes HTTP and HTTPS ports, collects login activity and access telemetry, and keeps captured data in persistent host-mounted storage.

## Features

- HTTP decoy on host port `8080`
- HTTPS decoy endpoint configured on host port `8443`
- Persistent data capture in `./data`
- Optional certificate mount at `./certs`
- Parsed event and credential logs
- Raw Tomcat runtime log capture
- Read-only-compatible runtime configuration
- Docker resource limits and health checking
- JSON-log rotation

## Project Structure

```text
tomcat-honeypot/
├── docker-compose.yml
├── data/
│   ├── access.log
│   ├── events.jsonl
│   ├── events.log
│   └── raw/
├── certs/
└── README.md
```

## Requirements

- Docker
- Docker Compose

Check the installation:

```bash
docker --version
docker compose version
```

## Deploy

From this directory:

```bash
docker compose up -d
```

Verify the container:

```bash
docker compose ps
docker logs -f tomcat-honeypot
```

The exposed endpoints are:

```text
HTTP:  http://localhost:8080
HTTPS: https://localhost:8443
```

HTTPS support is disabled by default in the provided compose file:

```yaml
SSL_ENABLED: "false"
```

Stop the service:

```bash
docker compose down
```

## Docker Compose Configuration

The container uses:

```yaml
image: devgajendra/images:tomcat-honeypot
ports:
  - "8080:8080"
  - "8443:8443"
```

### Volumes

| Mount | Purpose |
|---|---|
| `./data:/data` | Access, raw, parser, event, and credential data |
| `./certs:/certs:ro` | Optional read-only TLS certificates |

The existing data directory includes raw and parsed logs such as:

```text
data/access.log
data/events.jsonl
data/events.log
data/raw/access.log
data/raw/login.jsonl
data/raw/tomcat-runtime.log
```

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `TZ` | `Asia/Kolkata` | Container time zone |
| `LOG_TIMEZONE` | `Asia/Kolkata` | Time zone used in generated logs |
| `TOMCAT_LOGS_ENABLED` | `false` | Include original Tomcat runtime output in parser/stdout |
| `PARSER_STDOUT_ENABLED` | `true` | Print parsed events to container output |
| `CREDENTIAL_LOG_STDOUT` | `true` | Print credential events to container output |
| `JSON_LOGS_ENABLED` | `true` | Enable JSON event output |
| `PARSER_START_MODE` | `beginning` | Start parsing existing or new log input from the beginning |
| `LOG_MAX_BYTES` | `52428800` | Maximum parsed log size before rotation |
| `LOG_BACKUP_COUNT` | `5` | Number of rotated log files retained |
| `SSL_ENABLED` | `false` | Enable or disable HTTPS configuration |

Override values when starting the stack:

```bash
TZ=UTC LOG_TIMEZONE=UTC docker compose up -d
```

For a persistent configuration, copy values into a local `.env` file.

## HTTPS

The HTTPS configuration is currently disabled:

```yaml
SSL_ENABLED: "false"
```

To enable HTTPS with local certificates, ensure the container image expects certificates under `/certs`, set `SSL_ENABLED` to `true`, and mount a valid key pair into `./certs`.

Start with:

```bash
mkdir -p certs
docker compose up -d
```

Do not commit private keys or real certificates to Git.

## Security Profile

The compose file includes:

- `init: true`
- all Linux capabilities dropped
- `no-new-privileges`
- 200-process limit
- 512 MB memory limit
- 1.0 CPU limit
- `/tmp`, Tomcat temp, work, and log paths mounted as `tmpfs`
- Docker log size limits
- a 20-second shutdown grace period

## Testing

Test HTTP locally:

```bash
curl -i http://127.0.0.1:8080/
```

Test the login endpoint cautiously with harmless values:

```bash
curl -i -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data 'username=test&password=harmless-test-password' \
  http://127.0.0.1:8080/
```

Do not use real credentials.

If HTTPS is enabled:

```bash
curl -ik https://127.0.0.1:8443/
```

## Logs

Follow Docker and parser output:

```bash
docker logs -f tomcat-honeypot
```

Read captured event and raw logs from the host:

```bash
tail -f data/events.jsonl
tail -f data/events.log
tail -f data/raw/access.log
tail -f data/raw/login.jsonl
tail -f data/raw/tomcat-runtime.log
```

Docker logging is configured with:

- maximum log size: `10 MB`
- maximum number of rotated logs: `3`

## Health Check

The health check verifies:

```text
/tmp/tomcat.pid
```

and ensures that the process is alive.

Inspect health status:

```bash
docker inspect --format '{{json .State.Health}}' tomcat-honeypot
```

## Troubleshooting

### Container is unhealthy

```bash
docker compose ps
docker logs tomcat-honeypot
docker inspect tomcat-honeypot
```

Verify the PID file:

```bash
docker exec tomcat-honeypot sh -c 'test -s /tmp/tomcat.pid && cat /tmp/tomcat.pid'
```

### HTTP port is already in use

```bash
sudo ss -ltnp 'sport = :8080'
```

Change the host side of the mapping:

```yaml
ports:
  - "8081:8080"
```

Recreate the container:

```bash
docker compose up -d --force-recreate
```

### Capture data is missing

Verify the bind mount and directory permissions:

```bash
ls -ld ./data
docker inspect tomcat-honeypot
```

The compose mount must resolve to:

```text
./data:/data
```

### HTTPS does not start

Check that:

- `SSL_ENABLED` is `true`
- the certificate directory contains the files expected by the image
- no private key or certificate has invalid permissions
- the image has the required TLS configuration

## Responsible Use

Run this honeypot only in an isolated lab or authorized network segment. Restrict outbound access, do not mount sensitive host directories, and treat all captured credentials and payloads as potentially sensitive or malicious. Never execute captured files directly on the Docker host.
