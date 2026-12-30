#!/bin/bash

set -u

TARGET="${1:-127.0.0.1}"
PORT="${2:-445}"
SHARE="${3:-PRINT}"

SUCCESS=0
FAILED=0

WORKDIR=$(mktemp -d)
trap 'rm -rf "$WORKDIR"' EXIT

echo "=========================================="
echo " PRINTER SMB MALWARE CAPTURE TEST"
echo "=========================================="
echo "Target : $TARGET"
echo "Port   : $PORT"
echo "Share  : $SHARE"
echo "Time   : $(date)"
echo "=========================================="

if ! command -v smbclient >/dev/null 2>&1; then
    echo "[ERROR] smbclient is not installed"
    exit 1
fi

# Generate harmless synthetic test payloads

printf 'Honeypot synthetic executable test\n' \
    > "$WORKDIR/update.exe"

printf 'Honeypot synthetic DLL test\n' \
    > "$WORKDIR/printer.dll"

printf 'REM Harmless honeypot test\n' \
    > "$WORKDIR/install.bat"

printf '# Harmless honeypot test\n' \
    > "$WORKDIR/update.ps1"

printf '#!/bin/sh\n# Harmless honeypot test\n' \
    > "$WORKDIR/payload.sh"

printf 'Honeypot synthetic firmware test\n' \
    > "$WORKDIR/firmware.bin"

printf 'Honeypot synthetic document test\n' \
    > "$WORKDIR/document.pdf"

# Generate a 64 KiB binary test file

dd if=/dev/urandom \
    of="$WORKDIR/random.bin" \
    bs=1024 count=64 status=none

echo
echo "========== SHARE ENUMERATION =========="

timeout 15 smbclient -L "//$TARGET" \
    -p "$PORT" \
    -U 'guest%' \
    -m SMB3

echo
echo "========== UPLOAD ATTEMPTS ============="

for FILE in "$WORKDIR"/*; do

    NAME=$(basename "$FILE")
    REMOTE="$(date +%s%N)-$NAME"

    echo
    echo "[TEST] Uploading $NAME"
    echo "Size   : $(stat -c%s "$FILE") bytes"
    echo "SHA256 : $(sha256sum "$FILE" | awk '{print $1}')"

    OUTPUT=$(timeout 15 smbclient \
        "//$TARGET/$SHARE" \
        -p "$PORT" \
        -U 'guest%' \
        -m SMB3 \
        -c "put $FILE $REMOTE" 2>&1)

    RESULT=$?

    echo "$OUTPUT"

    if [ "$RESULT" -eq 0 ] && \
       ! echo "$OUTPUT" | grep -q 'NT_STATUS_'; then

        echo "[PASS] Upload successful"
        SUCCESS=$((SUCCESS + 1))

    else

        echo "[FAIL] Upload unsuccessful"
        FAILED=$((FAILED + 1))

    fi

    sleep 3

done

echo
echo "=========================================="
echo " TEST SUMMARY"
echo "=========================================="
echo "Successful uploads : $SUCCESS"
echo "Failed uploads     : $FAILED"
echo "Total attempts     : $((SUCCESS + FAILED))"
echo "=========================================="

if [ "$FAILED" -gt 0 ]; then
    exit 1
fi
