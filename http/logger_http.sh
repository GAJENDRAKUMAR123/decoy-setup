#!/bin/bash

# Define the container name
CONTAINER_NAME="la"  # Replace with the actual container name if needed

# Define the output file
OUTPUT_FILE="json/http.json"

# Check if Docker socket is available
if [ ! -e /var/run/docker.sock ]; then
  echo "Docker socket not found. Is Docker running?"
  exit 1
fi

# Fetch logs from the Docker container
echo "Fetching logs from container: $CONTAINER_NAME..."

docker logs "$CONTAINER_NAME" > "$OUTPUT_FILE"

if [ $? -eq 0 ]; then
  echo "Logs fetched successfully and saved to $OUTPUT_FILE"
else
  echo "Failed to fetch logs from container $CONTAINER_NAME"
  exit 1
fi
