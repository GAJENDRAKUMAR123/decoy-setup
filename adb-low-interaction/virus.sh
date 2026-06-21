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
