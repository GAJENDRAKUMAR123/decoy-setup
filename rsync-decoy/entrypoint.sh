#!/bin/bash

set -e

mkdir -p /var/log/rsync
touch /var/log/rsync/rsync.log
tail -n 0 -F /var/log/rsync/rsync.log >&1 &

echo "[+] Starting rsync honeypot"
echo "[+] Version:"
/usr/local/bin/rsync --version | head -n 1

exec /usr/local/bin/rsync \
    --daemon \
    --no-detach \
    --config=/etc/rsyncd.conf
