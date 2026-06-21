#!/bin/sh
set -eu

cd /opt/adbhoney

mkdir -p logs dl output

if [ -f /etc/adbhoney.cfg ]; then
  cp /etc/adbhoney.cfg /opt/adbhoney/adbhoney.cfg
fi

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

trap "echo '[!] Stopping...'; kill $SPLITTER_PID $ADBHONEY_PID 2>/dev/null || true; exit 0" INT TERM

wait $ADBHONEY_PID

# #!/bin/sh
# set -eu

# cd /opt/adbhoney

# mkdir -p logs dl

# if [ -f /etc/adbhoney.cfg ]; then
#   cp /etc/adbhoney.cfg /opt/adbhoney/adbhoney.cfg
# fi

# exec python3 run.py