# ADBHoney Android ADB Decoy

Dockerized Android ADB honeypot/decoy based on ADBHoney.

This setup exposes TCP port `5555`, behaves like an Android Debug Bridge service, captures ADB interactions, saves uploaded payloads, and automatically splits logs into:

```text
output/downloads.txt  -> uploaded files / possible malware payloads
output/logs.txt       -> interaction/session logs
```

## Decoy Type

```text
Type        : Low-interaction Android ADB honeypot
Port        : 5555/TCP
Best use    : ADB scan detection, adb connect logging, adb push payload capture
Not for     : Full Android malware execution or high-interaction sandboxing
```

## Folder Structure

```text
ADBHoney/
├── run.py
├── requirements.txt
├── adbhoney/
├── docker/
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── entrypoint.sh
│   ├── adbhoney.cfg
│   ├── adbhoney_splitter.py
│   ├── logs/
│   ├── dl/
│   └── output/
└── .dockerignore
```

## Prerequisites

Install Docker, Docker Compose, ADB, and Nmap.

```powershell
docker --version
docker compose version
adb version
nmap --version
```

## ADBHoney Configuration

Create or update:

```text
docker/adbhoney.cfg
```

Use:

```ini
[honeypot]
hostname = android-decoy-01
address = 0.0.0.0
port = 5555
download_dir = dl
log_dir = logs
http_download = true
http_timeout = 45
device_id = device::ro.product.name=starltexx;ro.product.model=SM-G960F;ro.product.device=starlte;features=cmd,stat_v2,shell_v2

[output_log]
enabled = true
log_file = adbhoney.log
log_level = info

[output_json]
enabled = true
log_file = adbhoney.json
```

Important:

```text
address = 0.0.0.0
port = 5555
```

Do not bind the honeypot to `127.0.0.1` if other machines need to connect.

## Dockerfile

Create:

```text
docker/Dockerfile
```

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /opt/adbhoney

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    tini \
    procps \
    net-tools \
    iproute2 \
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
```

## Docker Compose

Create:

```text
docker/docker-compose.yml
```

```yaml
services:
  adbhoney:
    build:
      context: ..
      dockerfile: docker/Dockerfile

    container_name: adbhoney
    restart: unless-stopped

    ports:
      - "5555:5555/tcp"

    volumes:
      - ./logs:/opt/adbhoney/logs
      - ./dl:/opt/adbhoney/dl
      - ./output:/opt/adbhoney/output
      - ./adbhoney.cfg:/etc/adbhoney.cfg:ro

    security_opt:
      - no-new-privileges:true
```

Important:

```yaml
build:
  context: ..
  dockerfile: docker/Dockerfile
```

This is required because `run.py` is in the main `ADBHoney` folder.

## Entrypoint Script

Create:

```text
docker/entrypoint.sh
```

```sh
#!/bin/sh
set -eu

cd /opt/adbhoney

mkdir -p logs dl output

if [ -f /etc/adbhoney.cfg ]; then
  cp /etc/adbhoney.cfg /opt/adbhoney/adbhoney.cfg
fi

touch /opt/adbhoney/logs/adbhoney.json
touch /opt/adbhoney/logs/adbhoney.log
touch /opt/adbhoney/output/downloads.txt
touch /opt/adbhoney/output/logs.txt

echo "[+] Starting ADBHoney log splitter..."

python3 /opt/adbhoney/docker/adbhoney_splitter.py \
  --source /opt/adbhoney/logs/adbhoney.json \
  --source /opt/adbhoney/logs/adbhoney.log \
  --downloads /opt/adbhoney/output/downloads.txt \
  --interactions /opt/adbhoney/output/logs.txt &

SPLITTER_PID=$!

echo "[+] Splitter started with PID: $SPLITTER_PID"
echo "[+] Starting ADBHoney..."

python3 run.py &
ADBHONEY_PID=$!

trap "echo '[!] Stopping ADBHoney and splitter...'; kill $SPLITTER_PID $ADBHONEY_PID 2>/dev/null || true; exit 0" INT TERM

wait $ADBHONEY_PID
```

On Windows, keep this file as `LF` line endings, not `CRLF`.

## Log Splitter Script

Create:

```text
docker/adbhoney_splitter.py
```

```python
import argparse
import ast
import hashlib
import json
import time
from pathlib import Path

DOWNLOAD_EVENT_KEYWORDS = [
    "file_upload",
    "file.download",
    "download",
    "upload",
    "payload",
    "malware",
]


def parse_event(line: str):
    line = line.strip()
    if not line:
        return None

    try:
        obj = json.loads(line)
        if isinstance(obj, dict) and "eventid" in obj:
            return obj
    except Exception:
        pass

    if "{'eventid':" in line or '{"eventid":' in line:
        start = line.find("{")
        end = line.rfind("}")
        if start != -1 and end != -1 and end > start:
            raw = line[start:end + 1]
            try:
                obj = ast.literal_eval(raw)
                if isinstance(obj, dict) and "eventid" in obj:
                    return obj
            except Exception:
                try:
                    obj = json.loads(raw)
                    if isinstance(obj, dict) and "eventid" in obj:
                        return obj
                except Exception:
                    return None

    return None


def is_download_or_payload(event: dict) -> bool:
    eventid = str(event.get("eventid", "")).lower()

    if any(keyword in eventid for keyword in DOWNLOAD_EVENT_KEYWORDS):
        return True

    file_fields = ["filename", "outfile", "shasum", "sha256", "md5", "url"]
    if any(field in event for field in file_fields):
        return True

    return False


def calculate_file_hashes(file_path: Path):
    hashes = {
        "md5_hash": "-",
        "sha1_hash": "-",
        "sha256_hash": "-",
        "file_size": "-",
    }

    if not file_path.exists() or not file_path.is_file():
        return hashes

    md5 = hashlib.md5()
    sha1 = hashlib.sha1()
    sha256 = hashlib.sha256()

    total_size = 0

    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            total_size += len(chunk)
            md5.update(chunk)
            sha1.update(chunk)
            sha256.update(chunk)

    hashes["md5_hash"] = md5.hexdigest()
    hashes["sha1_hash"] = sha1.hexdigest()
    hashes["sha256_hash"] = sha256.hexdigest()
    hashes["file_size"] = str(total_size)

    return hashes


def event_fingerprint(event: dict) -> str:
    raw = json.dumps(event, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8", errors="ignore")).hexdigest()


def format_download(event: dict) -> str:
    outfile = event.get("outfile", "-")
    file_path = Path("/opt/adbhoney") / outfile if outfile != "-" else Path("-")
    hashes = calculate_file_hashes(file_path)

    sha256_value = (
        hashes.get("sha256_hash")
        if hashes.get("sha256_hash") != "-"
        else event.get("shasum") or event.get("sha256") or "-"
    )

    return (
        f"[{event.get('timestamp', '-')}] "
        f"POTENTIAL_PAYLOAD "
        f"src_ip={event.get('src_ip', '-')} "
        f"src_port={event.get('src_port', '-')} "
        f"dst_ip={event.get('dst_ip', '-')} "
        f"dst_port={event.get('dst_port', '-')} "
        f"filename={event.get('filename', '-')} "
        f"outfile={outfile} "
        f"file_size={hashes.get('file_size', '-')} "
        f"md5_hash={hashes.get('md5_hash', '-')} "
        f"sha1_hash={hashes.get('sha1_hash', '-')} "
        f"sha256_hash={sha256_value} "
        f"url={event.get('url', '-')} "
        f"session={event.get('session', '-')} "
        f"sensor={event.get('sensor', '-')}"
    )


def format_interaction(event: dict) -> str:
    eventid = event.get("eventid", "-")
    command = event.get("command") or event.get("input") or event.get("cmd") or event.get("message") or "-"

    return (
        f"[{event.get('timestamp', '-')}] "
        f"{eventid} "
        f"src_ip={event.get('src_ip', '-')} "
        f"src_port={event.get('src_port', '-')} "
        f"dst_ip={event.get('dst_ip', '-')} "
        f"dst_port={event.get('dst_port', '-')} "
        f"duration={event.get('duration', '-')} "
        f"command={command} "
        f"session={event.get('session', '-')} "
        f"sensor={event.get('sensor', '-')}"
    )


def process_line(line: str, downloads_file: Path, interactions_file: Path, seen: set):
    event = parse_event(line)
    if not event:
        return

    fp = event_fingerprint(event)
    if fp in seen:
        return

    seen.add(fp)

    if is_download_or_payload(event):
        with downloads_file.open("a", encoding="utf-8") as f:
            f.write(format_download(event) + "\n")
    else:
        with interactions_file.open("a", encoding="utf-8") as f:
            f.write(format_interaction(event) + "\n")


def follow_files(source_files, downloads_file, interactions_file, from_start=False):
    seen = set()
    positions = {}

    downloads_file.parent.mkdir(parents=True, exist_ok=True)
    interactions_file.parent.mkdir(parents=True, exist_ok=True)
    downloads_file.touch(exist_ok=True)
    interactions_file.touch(exist_ok=True)

    for src in source_files:
        src = Path(src)
        positions[str(src)] = 0 if from_start and src.exists() else (src.stat().st_size if src.exists() else 0)

    print("[+] ADBHoney splitter started")
    print(f"[+] downloads file   : {downloads_file}")
    print(f"[+] interactions file: {interactions_file}")
    print("[+] watching:")
    for src in source_files:
        print(f"    - {src}")

    while True:
        for src in source_files:
            src = Path(src)
            src_key = str(src)

            if not src.exists():
                continue

            current_size = src.stat().st_size
            old_pos = positions.get(src_key, 0)

            if current_size < old_pos:
                old_pos = 0

            with src.open("r", encoding="utf-8", errors="ignore") as f:
                f.seek(old_pos)
                for line in f:
                    process_line(line, downloads_file, interactions_file, seen)
                positions[src_key] = f.tell()

        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description="Split ADBHoney events into downloads.txt and logs.txt")
    parser.add_argument("--source", action="append", required=True, help="Source log file")
    parser.add_argument("--downloads", default="downloads.txt", help="Output file for payload events")
    parser.add_argument("--interactions", default="logs.txt", help="Output file for interaction events")
    parser.add_argument("--from-start", action="store_true", help="Process existing old lines also")

    args = parser.parse_args()

    follow_files(
        source_files=args.source,
        downloads_file=Path(args.downloads),
        interactions_file=Path(args.interactions),
        from_start=args.from_start,
    )


if __name__ == "__main__":
    main()
```

## Docker Ignore

Create `.dockerignore` in the main `ADBHoney` folder:

```text
venv
__pycache__
*.pyc
*.pyo
*.pyd
.git
.gitignore
docker/logs
docker/dl
docker/output
logs
dl
output
*.log
*.out
```

## Build and Run

From PowerShell:

```powershell
cd "E:\testing projects\android\ADBHoney\docker"

mkdir logs -ErrorAction SilentlyContinue
mkdir dl -ErrorAction SilentlyContinue
mkdir output -ErrorAction SilentlyContinue

docker compose down
docker compose build --no-cache
docker compose up
```

Run in background:

```powershell
docker compose up -d
```

Check container:

```powershell
docker ps
```

Expected:

```text
0.0.0.0:5555->5555/tcp
```

Check live logs:

```powershell
docker logs -f adbhoney
```

## Windows Firewall

Run PowerShell as Administrator:

```powershell
New-NetFirewallRule `
  -DisplayName "ADBHoney Android Decoy 5555" `
  -Direction Inbound `
  -Protocol TCP `
  -LocalPort 5555 `
  -Action Allow
```

## Connect Using ADB

From the same host:

```powershell
adb connect 127.0.0.1:5555
adb devices
```

Expected:

```text
127.0.0.1:5555    device
```

Run test commands:

```powershell
adb -s 127.0.0.1:5555 shell id
adb -s 127.0.0.1:5555 shell uname -a
adb -s 127.0.0.1:5555 shell getprop
adb -s 127.0.0.1:5555 shell ls
```

If ADB shows more than one device, always use:

```powershell
adb -s 127.0.0.1:5555 <command>
```

## Dummy Payload Test

Create a harmless dummy payload:

```powershell
cd "E:\testing projects\android"

@'
#!/system/bin/sh
echo "I LOVE YOU - DUMMY TEST PAYLOAD ONLY"
echo "This is a harmless ADBHoney test script."
echo "No malware action performed."

MARKER="/data/local/tmp/iloveyou_dummy_marker.txt"
COPY="/data/local/tmp/iloveyou_dummy_copy.txt"

echo "I LOVE YOU - DUMMY TEST PAYLOAD ONLY" > "$MARKER"
cp "$MARKER" "$COPY" 2>/dev/null

echo "Created marker file: $MARKER"
echo "Created dummy copy: $COPY"
echo "Test completed."
'@ | Set-Content -Encoding ASCII .\virus.sh
```

Push it:

```powershell
adb -s 127.0.0.1:5555 push .\virus.sh /data/local/tmp/virus.sh
```

Run simulated commands:

```powershell
adb -s 127.0.0.1:5555 shell chmod +x /data/local/tmp/virus.sh
adb -s 127.0.0.1:5555 shell /data/local/tmp/virus.sh
```

## Output Files

Check processed outputs:

```powershell
cd "E:\testing projects\android\ADBHoney\docker"

type .\output\logs.txt
type .\output\downloads.txt
```

Interaction logs:

```text
docker/output/logs.txt
```

Payload logs:

```text
docker/output/downloads.txt
```

Captured files:

```text
docker/dl/
```

Files are saved as:

```text
<sha256>.raw
```

## Manual Hash Check

PowerShell:

```powershell
cd "E:\testing projects\android\ADBHoney\docker"

Get-FileHash .\dl\*.raw -Algorithm MD5
Get-FileHash .\dl\*.raw -Algorithm SHA1
Get-FileHash .\dl\*.raw -Algorithm SHA256
```

Inside container:

```powershell
docker exec -it adbhoney sh
```

Then:

```sh
cd /opt/adbhoney
md5sum dl/*.raw
sha1sum dl/*.raw
sha256sum dl/*.raw
```

## Nmap Fingerprint Test

Basic scan:

```powershell
nmap -Pn -p 5555 127.0.0.1
```

Service fingerprint:

```powershell
nmap -sV --version-all --version-intensity 9 -Pn -p 5555 127.0.0.1
```

Debug fingerprint:

```powershell
nmap -sV --version-trace -Pn -p 5555 127.0.0.1
```

Nmap may show:

```text
5555/tcp open freeciv?
```

This does not mean it is Freeciv. If the fingerprint output contains `CNXN` and `device::`, the service is behaving like Android Debug Bridge.

## Scan All Services on Decoy IP

```powershell
nmap -p- -sV --version-all -Pn <DECOY_IP>
```

Example:

```powershell
nmap -p- -sV --version-all -Pn 192.168.1.50
```

Aggressive scan:

```powershell
nmap -A -p- -Pn <DECOY_IP>
```

Save output:

```powershell
nmap -p- -sV --version-all -Pn <DECOY_IP> -oN adbhoney_service_scan.txt
```

## Useful Docker Commands

```powershell
docker compose up -d
docker compose down
docker restart adbhoney
docker logs -f adbhoney
docker exec -it adbhoney sh
```

Inside container:

```sh
netstat -lntp
ss -lntp
```

## Troubleshooting

### `No option 'device_id' in section: 'honeypot'`

Fix `docker/adbhoney.cfg` and add:

```ini
device_id = device::ro.product.name=starltexx;ro.product.model=SM-G960F;ro.product.device=starlte;features=cmd,stat_v2,shell_v2
```

Restart:

```powershell
docker compose down
docker compose up --build
```

### `python3.12: not found`

Do not call `python3.12` directly in `entrypoint.sh`.

Use:

```sh
python3 run.py
```

### `more than one device/emulator`

Check:

```powershell
adb devices
```

Use specific target:

```powershell
adb -s 127.0.0.1:5555 shell id
adb -s 127.0.0.1:5555 push .\virus.sh /data/local/tmp/virus.sh
```

### Nmap Shows `freeciv?`

This is normal for this honeypot.

Use:

```powershell
nmap -sV --version-all --version-intensity 9 --version-trace -Pn -p 5555 127.0.0.1
```

If the output contains `CNXN` and `device::`, the service is responding like ADB.

### Output Files Not Updating

Check container logs:

```powershell
docker logs -f adbhoney
```

Check folders:

```powershell
ls .\logs
ls .\output
```

Check raw logs:

```powershell
type .\logs\adbhoney.json
type .\logs\adbhoney.log
```

## Security Notes

Use this decoy only in an isolated environment.

Recommended:

```text
Run on separate VM/VLAN
Do not connect to production network
Do not execute captured files
Hash and analyze payloads separately
Block or monitor outbound traffic
Periodically rotate logs and captured files
```

## High-Interaction Upgrade Path

To make this high-interaction, deploy a real Android emulator or Android device behind port `5555` with:

```text
ADB proxy/logger
tcpdump
logcat
file watcher
hash calculator
snapshot reset
network isolation
```

## Summary

This deployment provides:

```text
ADB scan detection
ADB connection logging
ADB file upload capture
SHA256/MD5/SHA1 hashing through splitter
Processed downloads.txt
Processed logs.txt
Dockerized deployment
Basic Nmap fingerprint validation
```

Primary validation commands:

```powershell
adb connect 127.0.0.1:5555
adb -s 127.0.0.1:5555 shell id
adb -s 127.0.0.1:5555 push .\virus.sh /data/local/tmp/virus.sh
type .\output\downloads.txt
type .\output\logs.txt
```
