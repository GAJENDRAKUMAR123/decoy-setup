import docker
from kafka import KafkaProducer
import json
import time
import os
import logging
from kafka.errors import KafkaError
from time import sleep

# --- Logging Setup ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# Silence Kafka debug logs
logging.getLogger("kafka").setLevel(logging.WARNING)

# --- Env Config ---
CONTAINER_NAME = os.getenv("CONTAINER_NAME")
TOPIC_NAME = os.getenv("TOPIC_NAME")
KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092")

if not CONTAINER_NAME:
    logging.error("Environment variable CONTAINER_NAME must be set")
    raise ValueError("CONTAINER_NAME not set")
if not TOPIC_NAME:
    logging.error("Environment variable TOPIC_NAME must be set")
    raise ValueError("TOPIC_NAME not set")

# --- Kafka Producer Setup ---
def create_kafka_producer():
    retries = 5
    while retries > 0:
        try:
            producer = KafkaProducer(
                bootstrap_servers=KAFKA_BROKER,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                retries=5,  # Retry up to 5 times
                acks='all',  # Ensures Kafka acknowledges every message
                request_timeout_ms=60000,  # Timeout for each request (60 seconds)
                delivery_timeout_ms=120000,  # Maximum time to deliver a message (2 minutes)
                batch_size=16384,  # Batch size of 16 KB before sending
                linger_ms=500,  # Wait for 500ms before sending the batch
                max_block_ms=10000  # Wait up to 10 seconds for a message batch to send
            )
            logging.info("Connected to Kafka successfully.")
            return producer
        except KafkaError as e:
            logging.error(f"Kafka connection error: {e}")
            retries -= 1
            if retries > 0:
                logging.info(f"Retrying Kafka connection in 5 seconds... (Retries left: {retries})")
                sleep(5)
            else:
                logging.error("Failed to connect to Kafka after multiple retries.")
                raise e

# --- Main Logic ---
def main():
    # Docker client setup
    client = docker.DockerClient(base_url='unix://var/run/docker.sock')

    # Create Kafka producer
    producer = create_kafka_producer()

    # Get container from Docker
    container = None
    while container is None:
        try:
            container = client.containers.get(CONTAINER_NAME)
            logging.info(f"Found container '{CONTAINER_NAME}', streaming logs to topic '{TOPIC_NAME}'.")
        except docker.errors.NotFound:
            logging.warning(f"Container '{CONTAINER_NAME}' not found. Retrying in 5 seconds...")
            sleep(5)
        except Exception as e:
            logging.error(f"Error connecting to Docker: {e}")
            sleep(5)

    # Start streaming logs
    try:
        for log in container.logs(stream=True, follow=True):
            log_line = log.decode('utf-8').strip()
            if log_line:  # Only process non-empty lines
                current_time = time.time()
                message = {
                    'container': CONTAINER_NAME,
                    'log': log_line,
                    'timestamp': current_time
                }

                try:
                    # Send log message to Kafka asynchronously
                    future = producer.send(TOPIC_NAME, message)
                    future.add_callback(on_send_success)
                    future.add_errback(on_send_error)
                    logging.info(f"Sent log: {log_line}")
                except KafkaError as e:
                    logging.error(f"Error sending message to Kafka: {e}")
            sleep(0.1)  # Small sleep to prevent CPU hogging

    except Exception as e:
        logging.error(f"Error while reading/sending logs: {e}")

    finally:
        if producer:
            producer.close()
            logging.info("Producer closed. Exiting...")

# Kafka message success callback
def on_send_success(record_metadata):
    logging.info(f"Successfully sent message to {record_metadata.topic} partition {record_metadata.partition} at offset {record_metadata.offset}")

# Kafka message error callback
def on_send_error(exception):
    logging.error(f"Failed to send message: {exception}")

if __name__ == "__main__":
    main()
