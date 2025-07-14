# consumer.py
from kafka import KafkaConsumer
import os
import logging
import time  # Missing import for time.sleep
from parser import process_log

# Logging setup
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logging.getLogger("kafka").setLevel(logging.WARNING)

# Environment variables
KAFKA_BROKER = os.getenv("KAFKA_BROKER", "localhost:9092")
KAFKA_TOPICS_ENV = os.getenv("KAFKA_TOPICS", "logs")

# Convert space-separated topics to list
KAFKA_TOPICS = KAFKA_TOPICS_ENV.strip().split()

LOG_FILE_PATH = "/app/app.log"

def write_log_to_file(log_entry):
    """Function to write log entry to the app log file"""
    with open(LOG_FILE_PATH, 'a') as log_file:
        log_file.write(log_entry + '\n')

def start_kafka_consumer():
    logging.info(f"Connecting to Kafka at {KAFKA_BROKER}, topics: {KAFKA_TOPICS}")
    try:
        consumer = KafkaConsumer(
            *KAFKA_TOPICS,
            bootstrap_servers=[KAFKA_BROKER],
            value_deserializer=lambda m: m.decode('utf-8'),
            auto_offset_reset='latest',
            enable_auto_commit=True,
            group_id='log-parser-group'
        )
    except Exception as e:
        logging.error(f"Failed to connect to Kafka: {e}")
        return

    logging.info("Connected to Kafka. Listening for messages...")
    for message in consumer:
        logging.info(f"Received message from topic {message.topic}")
        log_entry = message.value
        process_log(log_entry)  # Process the log through parser
        write_log_to_file(log_entry)  # Write log to app.log

def tail_log_file(file_path):
    logging.info(f"Tail reading log file: {file_path}")
    with open(file_path, 'r') as f:
        f.seek(0, 2)  # Seek to end of file
        while True:
            line = f.readline()
            if not line:
                time.sleep(0.5)
                continue
            process_log(line)  # Process the log through parser
            write_log_to_file(line)  # Write log to app.log

if __name__ == "__main__":
    # Option 1: Start Kafka consumer (uncomment this to start Kafka consumer)
    start_kafka_consumer()
    
    # Option 2: Tail a log file (uncomment this to start tailing a log file)
    # tail_log_file(LOG_FILE_PATH)
