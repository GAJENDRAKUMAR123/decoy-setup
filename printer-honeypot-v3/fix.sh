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