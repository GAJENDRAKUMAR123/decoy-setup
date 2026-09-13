# Dockerized Rsync Honeypot

A lightweight Docker-based **rsync honeypot** for testing rsync discovery, file-transfer telemetry, logging, parser integration, and security monitoring workflows.

The honeypot exposes the native rsync daemon on **TCP/873** and can be configured with decoy modules such as `backup` and `documents`.

> **Lab use recommended.** This project is intended for controlled security testing, deception research, parser development, and telemetry validation. Do not expose an intentionally old or weak service to the public Internet unless it is properly isolated and you understand the risk.

---

## Features

- Native rsync daemon on TCP/873
- Docker / Docker Compose deployment
- Multiple decoy rsync modules
- Writable upload locations for telemetry testing
- Persistent rsync logs
- Rich transfer logging
- Docker log visibility
- Module enumeration testing
- Upload/download testing
- Nmap fingerprinting
- Safe payload testing
- Suitable for backend parser, SIEM, Kafka, MongoDB, or security analytics integration

---

## Example Architecture

```text
Client / Scanner
      |
      | TCP/873
      v
+----------------------+
|   Docker Host        |
|                      |
|  rsync-honeypot      |
|  +----------------+  |
|  | rsyncd 2.6.7   |  |
|  +----------------+  |
|        |             |
|        +--> backup   |
|        +--> documents|
|        |             |
|        +--> rsync.log|
+----------------------+
```

---

## Project Structure

Recommended layout:

```text
rsync-honeypot/
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh
├── rsyncd.conf
├── logs/
└── README.md
```

If you want host-visible decoy files, you may also use:

```text
honeypot/
├── backup/
└── documents/
```

For Linux permission compatibility, a **Docker named volume** is preferred for `/srv/rsync/share`.

---

## Requirements

- Docker
- Docker Compose
- rsync client for testing
- Optional:
  - Nmap
  - netcat
  - tcpdump
  - Wireshark

Check Docker:

```bash
docker --version
docker compose version
```

Check rsync client:

```bash
rsync --version
```

---

# Docker Deployment

## Dockerfile

Example:

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update && \
    apt-get install -y \
        rsync \
        procps \
        ca-certificates && \
    rm -rf /var/lib/apt/lists/*

RUN groupadd -g 999 rsync && \
    useradd -u 999 -g rsync -M -s /usr/sbin/nologin rsync

RUN mkdir -p \
    /srv/rsync/share/backup \
    /srv/rsync/share/documents \
    /var/log/rsync && \
    chown -R rsync:rsync /srv/rsync/share

COPY rsyncd.conf /etc/rsyncd.conf
COPY entrypoint.sh /entrypoint.sh

RUN chmod +x /entrypoint.sh

EXPOSE 873/tcp

ENTRYPOINT ["/entrypoint.sh"]
```

> If your image builds rsync 2.6.7 from source instead of using the distribution package, keep that build process in your existing Dockerfile.

---

## Entrypoint

Example `entrypoint.sh`:

```sh
#!/bin/sh
set -e

# Keep rsync logs available through docker logs as well as the log file.
mkdir -p /var/log/rsync
touch /var/log/rsync/rsync.log

tail -n 0 -F /var/log/rsync/rsync.log &

exec /usr/local/bin/rsync \
    --daemon \
    --no-detach \
    --config=/etc/rsyncd.conf
```

If rsync is installed from the operating-system package, the binary may be:

```text
/usr/bin/rsync
```

Check with:

```bash
which rsync
```

---

# Rsync Configuration

Example `rsyncd.conf`:

```ini
uid = rsync
gid = rsync

use chroot = no

port = 873

log file = /var/log/rsync/rsync.log
transfer logging = yes

log format = %t [pid %p] [RSYNC] ACTION=%o CLIENT_IP="%a" HOST="%h" USER="%u" MODULE="%m" FILE="%f" SIZE="%l" BYTES="%b"

pid file = /run/rsync.pid
max connections = 20


[backup]
    path = /srv/rsync/share/backup
    comment = Backup Repository
    read only = no
    list = yes
    use chroot = no


[documents]
    path = /srv/rsync/share/documents
    comment = Documents Repository
    read only = no
    list = yes
    use chroot = no
```

### Important Options

| Option | Purpose |
|---|---|
| `uid` / `gid` | User used for module file operations |
| `use chroot = no` | Prevents rsync from attempting module chroot |
| `port = 873` | Native rsync daemon port |
| `transfer logging = yes` | Enables transfer-level log records |
| `log format` | Controls rich transfer log content |
| `read only = no` | Allows upload testing |
| `list = yes` | Makes module visible during enumeration |

---

# Docker Compose

Recommended `docker-compose.yml`:

```yaml
services:
  rsync-honeypot:
    build: .
    container_name: rsync-honeypot

    ports:
      - "873:873"

    environment:
      TZ: UTC

    volumes:
      - ./logs:/var/log/rsync
      - rsync-honeypot-data:/srv/rsync/share

    cap_add:
      - SETUID
      - SETGID

    restart: unless-stopped

volumes:
  rsync-honeypot-data:
```

## Why use a named volume?

On Windows, this bind mount:

```yaml
- ./honeypot:/srv/rsync/share
```

maps an NTFS directory into the Linux container.

Linux ownership commands such as:

```bash
chown -R rsync:rsync /srv/rsync/share
```

may fail with:

```text
Operation not permitted
```

A Docker named volume avoids that problem.

It is fine to keep logs on a Windows bind mount:

```yaml
- ./logs:/var/log/rsync
```

---

# Build and Start

Build:

```bash
docker compose build
```

Start:

```bash
docker compose up -d
```

Or rebuild and start:

```bash
docker compose up -d --build
```

Check:

```bash
docker ps
```

Expected port mapping:

```text
0.0.0.0:873->873/tcp
```

---

# Verify the Container

Check running processes:

```bash
docker exec rsync-honeypot sh -c "ps -ef | grep '[r]sync'"
```

Expected:

```text
/usr/local/bin/rsync --daemon --no-detach --config=/etc/rsyncd.conf
```

Check rsync version:

```bash
docker exec rsync-honeypot rsync --version
```

Example:

```text
rsync version 2.6.7 protocol version 29
```

Check configured user:

```bash
docker exec rsync-honeypot id rsync
```

Example:

```text
uid=999(rsync) gid=999(rsync) groups=999(rsync)
```

Check module directories:

```bash
docker exec rsync-honeypot \
  ls -lah /srv/rsync/share
```

---

# Service Checks

## Check TCP port

Linux:

```bash
nc -vz 127.0.0.1 873
```

Windows PowerShell:

```powershell
Test-NetConnection localhost -Port 873
```

---

## Nmap fingerprint

```bash
nmap -sV -p 873 127.0.0.1
```

More detailed:

```bash
nmap -Pn -sV --version-all -p 873 <HONEYPOT_IP>
```

---

## List rsync modules using Nmap

```bash
nmap -Pn -p 873 \
  --script rsync-list-modules \
  <HONEYPOT_IP>
```

---

# Rsync Functional Tests

## Module Enumeration

```bash
rsync rsync://127.0.0.1/
```

Expected:

```text
backup          Backup Repository
documents       Documents Repository
```

Remote host example:

```bash
rsync rsync://10.234.209.27/
```

---

## List Module Contents

```bash
rsync rsync://127.0.0.1/backup/
```

---

## Safe Upload Test

Create a harmless payload:

```bash
echo "RSYNC HONEYPOT TEST" > test.txt
```

Upload:

```bash
rsync -av ./test.txt \
  rsync://127.0.0.1/backup/
```

Remote example:

```bash
rsync -av ./test.txt \
  rsync://10.234.209.27/backup/
```

---

## Upload Using a Different Remote Filename

```bash
rsync -av ./test.txt \
  rsync://10.234.209.27/backup/test.lol
```

---

## Download Test

```bash
rsync -av \
  rsync://10.234.209.27/backup/test.txt \
  ./downloaded-test.txt
```

---

# Safe Security Test Scenarios

The following tests generate useful honeypot telemetry without using real malware or destructive exploits.

## 1. Service Discovery

```bash
nmap -sV -p 873 <HONEYPOT_IP>
```

Expected telemetry:

```text
connect from ...
```

---

## 2. Module Enumeration

```bash
rsync rsync://<HONEYPOT_IP>/
```

Expected log example:

```text
module-list request from UNKNOWN (<SOURCE_IP>)
```

---

## 3. Repository Listing

```bash
rsync rsync://<HONEYPOT_IP>/backup/
```

This simulates an actor browsing an exposed rsync repository.

---

## 4. Harmless File Upload

```bash
echo "TREACLE_TEST_PAYLOAD" > suspicious_payload.txt

rsync -av suspicious_payload.txt \
  rsync://<HONEYPOT_IP>/backup/
```

This is useful for validating:

- upload detection
- filename extraction
- source-IP extraction
- file-size extraction
- hashing pipelines
- malware-analysis pipeline triggers
- SIEM ingestion

---

## 5. Suspicious Filename Test

```bash
echo "SAFE TEST CONTENT" > update.sh

rsync -av update.sh \
  rsync://<HONEYPOT_IP>/backup/
```

Other harmless filenames:

```text
passwords.txt
backup.sql
credentials.csv
update.sh
payload.bin
invoice.exe
database.dump
private_key.pem
```

The contents should remain harmless.

---

## 6. Multiple Uploads

```bash
for i in 1 2 3 4 5
do
    echo "test-$i" > "payload-$i.txt"

    rsync -av "payload-$i.txt" \
      rsync://<HONEYPOT_IP>/backup/
done
```

Useful for testing event volume and parser consistency.

---

## 7. Invalid Module Request

```bash
rsync rsync://<HONEYPOT_IP>/does-not-exist/
```

Useful for testing failed access telemetry.

---

# Logs

Follow Docker logs:

```bash
docker logs -f rsync-honeypot
```

Read the raw rsync log:

```bash
docker exec rsync-honeypot \
  tail -f /var/log/rsync/rsync.log
```

Host copy:

```text
./logs/rsync.log
```

when using:

```yaml
- ./logs:/var/log/rsync
```

---

# Example Native Rsync Logs

Service startup:

```text
2026/09/13 03:43:15 [1] rsyncd version 2.6.7 starting, listening on port 873
```

Reverse-DNS failure:

```text
2026/09/13 03:46:24 [12] name lookup failed for 172.25.0.1: Name or service not known
```

Client connection:

```text
2026/09/13 03:46:24 [12] connect from UNKNOWN (172.25.0.1)
```

Module discovery:

```text
2026/09/13 03:46:24 [12] module-list request from UNKNOWN (172.25.0.1)
```

With transfer logging enabled, file events can contain:

```text
[RSYNC] ACTION=recv CLIENT_IP="172.25.0.1" HOST="UNKNOWN" USER="" MODULE="backup" FILE="test.txt" SIZE="3" BYTES="3"
```

---

# What Does `UNKNOWN` Mean?

Example:

```text
connect from UNKNOWN (172.25.0.1)
```

`UNKNOWN` means rsync could not resolve the source IP to a hostname using reverse DNS.

The source IP is still known:

```text
172.25.0.1
```

Check reverse lookup:

```bash
getent hosts 172.25.0.1
```

or:

```bash
nslookup 172.25.0.1
```

---

# Check Uploaded Files

```bash
docker exec rsync-honeypot \
  find /srv/rsync/share -type f -ls
```

Backup module:

```bash
docker exec rsync-honeypot \
  ls -lah /srv/rsync/share/backup/
```

Documents module:

```bash
docker exec rsync-honeypot \
  ls -lah /srv/rsync/share/documents/
```

---

# Copy Captured Files Out

Example:

```bash
docker cp \
  rsync-honeypot:/srv/rsync/share/backup/test.txt \
  ./test.txt
```

Treat unknown captured files as potentially hostile.

Do not execute captured files directly on the host.

---

# Troubleshooting

## `@ERROR: chroot failed`

Check:

```ini
use chroot = no
```

both globally and in each module.

Verify:

```bash
docker exec rsync-honeypot \
  grep -n "use chroot" /etc/rsyncd.conf
```

---

## `setgid 999 failed: Operation not permitted`

If the container drops capabilities, rsync may be unable to switch to the configured `rsync` user/group.

Use:

```yaml
cap_add:
  - SETUID
  - SETGID
```

Recreate the container:

```bash
docker compose down
docker compose up -d --build
```

---

## `chown: Operation not permitted`

This commonly happens with a Windows/NTFS bind mount.

Instead of:

```yaml
- ./honeypot:/srv/rsync/share
```

use:

```yaml
- rsync-honeypot-data:/srv/rsync/share
```

---

## `getcwd(): No such file or directory`

This is usually a local client-shell problem.

Move to a valid directory:

```bash
cd /
```

or:

```bash
cd ~
```

Then retry the rsync command.

---

## Module List Works but Module Access Fails

Check:

```bash
docker exec rsync-honeypot \
  cat /etc/rsyncd.conf
```

Check paths:

```bash
docker exec rsync-honeypot \
  ls -ld \
  /srv/rsync/share \
  /srv/rsync/share/backup \
  /srv/rsync/share/documents
```

Check logs:

```bash
docker exec rsync-honeypot \
  tail -n 50 /var/log/rsync/rsync.log
```

---

# Network Verification

Check listening socket inside the container:

```bash
docker exec rsync-honeypot \
  sh -c "ss -lntp 2>/dev/null || netstat -lntp"
```

Expected:

```text
0.0.0.0:873
```

Check Docker mapping:

```bash
docker port rsync-honeypot
```

Inspect:

```bash
docker inspect rsync-honeypot
```

---

# Packet Capture

For lab troubleshooting:

```bash
sudo tcpdump -i any \
  -nn \
  tcp port 873
```

Save to PCAP:

```bash
sudo tcpdump -i any \
  -nn \
  -s0 \
  -w rsync-test.pcap \
  tcp port 873
```

Do not capture traffic on networks where you do not have authorization.

---

# Security Notes

If this project intentionally exposes an old rsync release such as `2.6.7`:

- treat the container as untrusted
- avoid privileged mode
- isolate it from production networks
- restrict outbound connectivity
- do not mount Docker socket
- do not mount sensitive host directories
- use disposable data volumes
- monitor CPU, memory, disk, and network
- never execute uploaded files directly
- consider malware scanning outside the honeypot container
- keep the Docker host fully patched

For production deception systems, it is generally safer to emulate a legacy fingerprint rather than expose a genuinely vulnerable implementation.

---

# Stop / Remove

Stop:

```bash
docker compose down
```

Remove container and network:

```bash
docker compose down
```

Remove the named data volume too:

```bash
docker compose down -v
```

> `-v` deletes captured honeypot data stored in the Docker volume.

---

# Publishing to GitHub

Initialize:

```bash
git init
```

Create `.gitignore`:

```gitignore
logs/
*.log
*.pcap
.env
__pycache__/
.DS_Store
```

Do **not** commit captured payloads, credentials, secrets, API keys, private certificates, or real customer data.

Add files:

```bash
git add .
```

Commit:

```bash
git commit -m "Initial Dockerized rsync honeypot"
```

Set branch:

```bash
git branch -M main
```

Add your GitHub repository:

```bash
git remote add origin \
  https://github.com/<USERNAME>/<REPOSITORY>.git
```

Push:

```bash
git push -u origin main
```

GitHub does not support account-password authentication for Git pushes over HTTPS. Use a GitHub Personal Access Token or SSH authentication.

---

# Suggested `.gitignore`

```gitignore
# Logs
logs/
*.log

# Captures
*.pcap
*.pcapng

# Captured files
honeypot/

# Secrets
.env
*.key
*.pem

# Editor / OS
.vscode/
.idea/
.DS_Store
Thumbs.db

# Python
__pycache__/
*.pyc
```

---

# Responsible Use

This repository is intended for:

- honeypot development
- security research
- parser development
- detection engineering
- controlled vulnerability testing
- lab simulations
- defensive cybersecurity education

Only test systems and networks that you own or are explicitly authorized to assess.

---

## License

Choose a license appropriate for your project before publishing.

Common choices:

- MIT
- Apache-2.0
- GPL-3.0
