#!/bin/bash

echo "========== CONTAINER STATUS =========="
sudo docker compose ps

CID=$(sudo docker compose ps -q printer)

if [ -z "$CID" ]; then
    echo "[ERROR] Printer container not running"
    exit 1
fi

echo
echo "========== DOCKER SECURITY =========="

sudo docker inspect "$CID" --format '
ReadonlyRootfs: {{.HostConfig.ReadonlyRootfs}}
CapAdd: {{json .HostConfig.CapAdd}}
CapDrop: {{json .HostConfig.CapDrop}}
SecurityOpt: {{json .HostConfig.SecurityOpt}}
Tmpfs: {{json .HostConfig.Tmpfs}}
AppArmor: {{.AppArmorProfile}}
'

echo
echo "========== DIRECTORY PERMISSIONS =========="

sudo docker exec "$CID" sh -c '
id nobody
ls -ldn /app /app/shares /app/shares/print
'

echo
echo "========== ROOT WRITE TEST =========="

sudo docker exec "$CID" sh -c '
F=/app/shares/print/root-test-$$.txt
if touch "$F"; then
    echo "[PASS] Root write access"
    rm -f "$F"
else
    echo "[FAIL] Root write access"
fi
'

echo
echo "========== GUEST WRITE TEST =========="

sudo docker exec -u nobody:nogroup "$CID" sh -c '
id
F=/app/shares/print/guest-test-$$.txt
if touch "$F"; then
    echo "[PASS] Guest write access"
    rm -f "$F"
else
    echo "[FAIL] Guest write access"
fi
'

echo
echo "========== SAMBA CAPABILITIES =========="

sudo docker exec "$CID" sh -c '
PID=$(pgrep -o smbd)
if [ -n "$PID" ]; then
    grep -E "Uid|Gid|Cap|NoNewPrivs|Seccomp" \
        /proc/$PID/status
fi
'

echo
echo "========== SAMBA CONFIGURATION =========="

sudo docker exec "$CID" \
    testparm -s /app/config/smb.conf

echo
echo "========== SMB UPLOAD TEST =========="

TESTFILE=$(mktemp)
echo "Harmless printer diagnostic test" > "$TESTFILE"

sudo docker exec "$CID" \
    smbcontrol -s /app/config/smb.conf all debug 5

smbclient //127.0.0.1/PRINT \
    -U 'guest%' \
    -m SMB3 \
    -c "put $TESTFILE diagnostic-$(date +%s).txt"

rm -f "$TESTFILE"

echo
echo "========== SAMBA ERROR LOGS =========="

sudo docker exec "$CID" sh -c '
tail -n 150 /app/logs/smb/access.log
'

sudo docker exec "$CID" \
    smbcontrol -s /app/config/smb.conf all debug 2

echo
echo "========== KERNEL SECURITY LOGS =========="

sudo dmesg 2>/dev/null | \
    grep -Ei "apparmor|denied|smbd|seccomp" | tail -n 30

echo
echo "========== DIAGNOSTICS COMPLETE =========="
