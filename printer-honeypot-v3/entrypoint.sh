#!/bin/sh
set -eu

echo "=============================================="
echo "  GENERIC PRINTER HONEYPOT V3"
echo "=============================================="

# ------------------------------------------------
# Initialize runtime directories
# ------------------------------------------------

echo "[INFO] Initializing directories..."

mkdir -p \
    /app/logs \
    /app/logs/smb \
    /app/logs/binaries \
    /app/logs/print_jobs \
    /app/shares/scan \
    /app/shares/documents \
    /app/shares/print \
    /run/cups \
    /run/samba \
    /var/cache/samba \
    /var/lib/samba \
    /var/log/samba

# ------------------------------------------------
# Configure SMB share permissions
# ------------------------------------------------

echo "[INFO] Configuring SMB share permissions..."

chmod 755 /app/shares
chmod 755 /app/shares/scan
chmod 755 /app/shares/documents

chown nobody:nogroup /app/shares/print
chmod 700 /app/shares/print

chmod 700 /app/logs/binaries
chmod 700 /app/logs/print_jobs

# ------------------------------------------------
# Start CUPS / IPP
# ------------------------------------------------

echo "[INFO] Starting CUPS service..."

cp /app/config/cupsd.conf /etc/cups/cupsd.conf

cupsd -t
cupsd

echo "[OK] CUPS startup command completed"

# ------------------------------------------------
# Start SNMP
# ------------------------------------------------

echo "[INFO] Starting SNMP service..."

snmpd \
    -C \
    -c /app/config/snmpd.conf \
    -Lf /app/logs/snmp.log

echo "[OK] SNMP startup command completed"

# ------------------------------------------------
# Generate HTTPS certificate
# ------------------------------------------------

echo "[INFO] Configuring HTTPS certificate..."

if [ ! -s /tmp/printer.crt ] || [ ! -s /tmp/printer.key ]; then

    openssl req \
        -x509 \
        -newkey rsa:2048 \
        -nodes \
        -days 365 \
        -subj "/CN=network-printer" \
        -keyout /tmp/printer.key \
        -out /tmp/printer.crt \
        2>/dev/null

fi

chmod 600 /tmp/printer.key
chmod 644 /tmp/printer.crt

echo "[OK] HTTPS certificate ready"

# ------------------------------------------------
# Validate Samba configuration
# ------------------------------------------------

echo "[INFO] Validating Samba configuration..."

# SMB repair permissions
mkdir -p /app/shares/scan /app/shares/documents /app/shares/print /app/logs/smb /app/logs/binaries /app/logs/print_jobs
chmod 755 /app /app/shares /app/shares/scan /app/shares/documents
chown nobody:nogroup /app/shares/print
chmod 700 /app/shares/print
if ! testparm -s /app/config/smb.conf >/dev/null; then
    echo "[ERROR] Invalid Samba configuration"
    exit 1
fi

echo "[OK] Samba configuration validated"

# ------------------------------------------------
# Start Samba
# ------------------------------------------------

echo "[INFO] Starting Samba SMB service..."

smbd \
    --foreground \
    --no-process-group \
    --configfile=/app/config/smb.conf \
    >> /app/logs/smb/startup.log 2>&1 &

SMB_PID=$!

# ------------------------------------------------
# Verify Samba startup
# ------------------------------------------------

echo "[INFO] Waiting for SMB port 445..."

if ! python3 - <<'PY'
import socket
import time
import sys

for attempt in range(15):
    try:
        with socket.create_connection(
            ("127.0.0.1", 445), timeout=1
        ):
            print("[OK] SMB port 445 is listening")
            sys.exit(0)
    except OSError:
        time.sleep(1)

print("[ERROR] SMB port 445 is not listening")
sys.exit(1)
PY
then
    echo "[ERROR] Samba startup failed"
    tail -n 50 /app/logs/smb/startup.log
    exit 1
fi

if ! kill -0 "$SMB_PID" 2>/dev/null; then
    echo "[ERROR] Samba process terminated"
    exit 1
fi

echo "[OK] Samba process is running"

# ------------------------------------------------
# Start malware capture agent
# ------------------------------------------------

echo "[INFO] Starting malware capture agent..."

python3 -u /app/services/malware_capture.py \
    >> /app/logs/malware_agent.log 2>&1 &

CAPTURE_PID=$!

sleep 1

if ! kill -0 "$CAPTURE_PID" 2>/dev/null; then
    echo "[ERROR] Malware capture agent failed"
    tail -n 50 /app/logs/malware_agent.log
    exit 1
fi

echo "[OK] Malware capture agent is running"

# ------------------------------------------------
# Start main printer application
# ------------------------------------------------

echo "=============================================="
echo "[INFO] Starting Python printer services..."
echo "=============================================="

exec python3 -u /app/services/main.py
