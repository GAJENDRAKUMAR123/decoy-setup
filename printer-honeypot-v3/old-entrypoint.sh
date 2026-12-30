#!/bin/sh
set -eu
mkdir -p /app/logs /run/cups
cp /app/config/cupsd.conf /etc/cups/cupsd.conf
cupsd
snmpd -C -c /app/config/snmpd.conf -Lf /app/logs/snmp.log
openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj /CN=network-printer -keyout /tmp/printer.key -out /tmp/printer.crt 2>/dev/null
mkdir -p /app/logs/smb /app/logs/print_jobs /app/shares/print /run/samba
chmod 1777 /app/shares/print
testparm -s /app/config/smb.conf >/dev/null
smbd -D -s /app/config/smb.conf
python3 /app/services/malware_capture.py &
exec python3 /app/services/main.py
