#!/usr/bin/env bash
set -Eeuo pipefail
cd "${1:-.}"
[[ $EUID == 0 ]] || { echo 'Run with sudo'; exit 1; }
for f in Dockerfile entrypoint.sh config/smb.conf docker-compose.yml services/malware_capture.py; do
  [[ -f $f ]] || { echo "Missing $f; run from V3 project root"; exit 1; }
done
for c in docker python3 smbclient timeout sha256sum; do command -v "$c" >/dev/null || { echo "Missing dependency: $c"; exit 1; }; done
docker compose version >/dev/null
backup=$(mktemp -d /var/tmp/printer-v3-backup.XXXXXXXX)
cp -a Dockerfile entrypoint.sh docker-compose.yml "$backup/"
cp -a config/smb.conf "$backup/"
echo "Backup: $backup"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'echo "Repair failed at line $LINENO. Backup: $backup"; docker compose logs --tail=40 printer || true; tail -n 50 logs/smb/access.log 2>/dev/null || true' ERR
python3 - <<'PY'
from pathlib import Path
import re
p=Path('docker-compose.yml'); s=p.read_text()
pat=r'(?m)^(\s*-\s*)[\x27\x22]?/app/shares/print:[^\n]+$'
s,n=re.subn(pat,lambda m:m[1]+"'/app/shares/print:size=32m,mode=0700,uid=65534,gid=65534,noexec,nosuid,nodev'",s)
if n!=1: raise SystemExit('Unexpected PRINT mount layout; no automatic compose edit')
p.write_text(s)
p=Path('entrypoint.sh'); s=p.read_text(encoding='utf-8-sig').lstrip('\n'); s=s.replace('\r','');
if not s.startswith('#!/bin/sh'): raise SystemExit('Unexpected entrypoint interpreter')
# Enforce permissions immediately before configuration validation, after any old chmod.
marker='# SMB repair permissions'
if marker not in s:
    match=re.search(r'(?m)^.*testparm.*$',s)
    if not match: raise SystemExit('Cannot locate Samba validation in entrypoint')
    block='''# SMB repair permissions
mkdir -p /app/shares/scan /app/shares/documents /app/shares/print /app/logs/smb /app/logs/binaries /app/logs/print_jobs
chmod 755 /app /app/shares /app/shares/scan /app/shares/documents
chown nobody:nogroup /app/shares/print
chmod 700 /app/shares/print
'''
    s=s[:match.start()]+block+s[match.start():]
p.write_text(s); p.chmod(0o755)
p=Path('Dockerfile'); s=p.read_text(); s=re.sub(r'(?m)^ENTRYPOINT\s+.*$', 'ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]',s); p.write_text(s)
PY
cat > config/smb.conf <<'CONF'
[global]
    workgroup = WORKGROUP
    netbios name = NETWORKPRINTER
    server string = Generic Multifunction Printer
    server role = standalone server
    security = user
    map to guest = Bad User
    guest account = nobody
    server min protocol = SMB2_02
    server max protocol = SMB3
    smb ports = 445
    disable netbios = yes
    load printers = no
    disable spoolss = yes
    printing = bsd
    printcap name = /dev/null
    log file = /app/logs/smb/access.log
    log level = 3 auth_audit:3
    max log size = 10240
    max connections = 12
    follow symlinks = no
    wide links = no
[SCAN]
    path = /app/shares/scan
    guest ok = yes
    read only = yes
[DOCUMENTS]
    path = /app/shares/documents
    guest ok = yes
    read only = yes
[PRINT]
    path = /app/shares/print
    guest ok = yes
    guest only = yes
    read only = no
    force user = nobody
    force group = nogroup
    create mask = 0600
    force create mode = 0600
    directory mask = 0700
    force directory mode = 0700
CONF
sh -n entrypoint.sh
docker compose config --quiet
echo '[INFO] Rebuilding; existing PRINT tmpfs contents will be lost on recreation.'
docker compose build printer
docker compose up -d --no-deps --force-recreate printer
for i in {1..30}; do
  if docker compose exec -T printer python3 -c 'import socket; socket.create_connection(("127.0.0.1",445),1).close()' 2>/dev/null; then break; fi
  sleep 1
done
docker compose exec -T printer testparm -s /app/config/smb.conf
docker compose exec -T -u nobody printer sh -ec 'id; ls -ld /app/shares/print; p=$(mktemp /app/shares/print/.permission.XXXXXX); rm -f "$p"'
echo '[PASS] Guest filesystem write access'
endpoint=$(docker compose port printer 445 | head -n1)
port=${endpoint##*:}; host=${endpoint%:*}; host=${host#[}; host=${host%]}; [[ $host != 0.0.0.0 && $host != :: ]] || host=127.0.0.1
name="repair-test-$(date +%s%N).bin"
printf 'Harmless printer capture verification %s\n' "$name" > "$work/$name"
hash=$(sha256sum "$work/$name" | cut -d' ' -f1)
output=$(timeout 20 smbclient "//$host/PRINT" -p "$port" -U 'guest%' -m SMB3 -c "put $work/$name $name" 2>&1) || { echo "$output"; exit 1; }
echo "$output"
if grep -q NT_STATUS_ <<< "$output"; then echo '[FAIL] SMB upload'; exit 1; fi
echo '[PASS] SMB upload'
for i in {1..15}; do
  if [[ -f logs/binaries/$hash ]] && grep -F "$hash" logs/malware.jsonl 2>/dev/null | grep -Fq "$name"; then
    echo '[PASS] Capture file and metadata found'; echo "SHA256: $hash"; exit 0
  fi
  sleep 2
done
echo '[FAIL] Upload succeeded but capture verification timed out'; tail -n 30 logs/malware_agent.log 2>/dev/null || true; exit 1
