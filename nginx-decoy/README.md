# Nginx Decoy

A containerized low-interaction Nginx honeypot that presents an HTTP login decoy and records connection and credential-related activity.

## Features

- Nginx decoy endpoint on host port `3000`
- Persistent capture storage at `./data`
- Read-only container filesystem
- Limited Linux capabilities
- Docker health checks
- Container resource limits
- JSON-file log rotation

## Project Structure

```text
nginx-decoy/
├── docker-compose.yml
├── data/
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

Check the container:

```bash
docker compose ps
docker logs -f nginx-decoy
```

The service is exposed at:

```text
http://localhost:3000
```

Stop the service:

```bash
docker compose down
```

## Docker Compose Configuration

The container uses:

```yaml
image: devgajendra/images:nginx-honeypot
ports:
  - "3000:8080"
```

This maps host port `3000` to container port `8080`.

### Volumes

| Mount | Purpose |
|---|---|
| `./data:/data` | Persistent captured requests and decoy data |

The container reads account data from:

```text
/app/login-accounts.json
```

and writes runtime data under:

```text
/data
```

### Environment Variables

| Variable | Default |
|---|---|
| `DATA_DIR` | `/data` |
| `ACCOUNTS_FILE` | `/app/login-accounts.json` |

## Security Profile

The compose file applies these restrictions:

- read-only root filesystem
- `no-new-privileges`
- all capabilities dropped, with only a small allowlist added
- 100-process limit
- 192 MB memory limit
- 50% CPU limit
- temporary filesystems for runtime paths
- Docker log size limits

The temporary paths include:

```text
/tmp
/run
/var/cache/nginx
/var/log/nginx
```

## Testing

Use the service locally:

```bash
curl -i http://127.0.0.1:3000/
```

To test the login decoy:

```bash
curl -i -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data 'username=test&password=harmless-test-password' \
  http://127.0.0.1:3000/
```

Use only harmless test credentials. Do not submit real passwords or production secrets.

## Logs

Follow Docker output:

```bash
docker logs -f nginx-decoy
```

List persistent capture files:

```bash
find ./data -maxdepth 2 -type f -printf '%p\n'
```

Docker logging is configured with:

- maximum log size: `10 MB`
- maximum number of rotated logs: `5`

## Health Check

The health check verifies both the Nginx PID and collector PID:

```text
/tmp/nginx.pid
/tmp/collector.pid
```

Inspect health status:

```bash
docker inspect --format '{{json .State.Health}}' nginx-decoy
```

## Troubleshooting

### Container is unhealthy

Inspect the container and health output:

```bash
docker compose ps
docker inspect nginx-decoy
docker logs nginx-decoy
```

Inside the container, verify the PID files:

```bash
docker exec nginx-decoy sh -c \
  'test -s /tmp/nginx.pid && cat /tmp/nginx.pid; test -s /tmp/collector.pid && cat /tmp/collector.pid'
```

### Port 3000 is already in use

Find which process owns the port:

```bash
sudo ss -ltnp 'sport = :3000'
```

Change the host side of the mapping if needed:

```yaml
ports:
  - "3001:8080"
```

Then recreate the container:

```bash
docker compose up -d --force-recreate
```

### Permission errors in `data/`

The container writes captured data to a bind-mounted directory. Ensure the Docker host permits container writes:

```bash
ls -ld ./data
```

Do not use the decoy data directory for real credentials or sensitive files.

## Responsible Use

Run this decoy only in a controlled lab or isolated network segment. Restrict inbound access, prevent sensitive host mounts, and handle captured credentials as potentially sensitive information.
