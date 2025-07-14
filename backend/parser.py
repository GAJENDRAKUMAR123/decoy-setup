# parser.py
import json
import re
import requests
import os
import ipaddress
from pymongo import MongoClient
from datetime import datetime
from parsers.http_parser import parse as http_parse  # Import the http parser
from parsers.default_parser import parse as default_parse  # Import the default parser

# Load MongoDB URI from environment
MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise ValueError("MONGO_URI environment variable not set")

# Constants
IPAPI_URL = "https://api.ipapi.is?ip={}"  # API URL for IP enrichment
ACK_LOG_PATH = "/app/ack.log"  # Path to store acknowledgement logs

# MongoDB setup
client = MongoClient(MONGO_URI)
central_db = client.centralDB  # Use centralDB database
logs_db = client.logs  # logs collection
ip_metadata_collection = central_db.ip_metadata  # Collection for storing IP metadata

# Regex to extract IP address from logs
ip_pattern = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')

# Function to write acknowledgement messages into a log file
def write_ack(message: str):
    """Writes a log message with a timestamp to an acknowledgement file."""
    timestamp = datetime.utcnow().isoformat()
    with open(ACK_LOG_PATH, "a") as f:
        f.write(f"{timestamp} - {message}\n")

# Function to extract IP address from a given log text
def extract_ip(log_text: str):
    """Extracts the first valid IP address from the provided log text."""
    match = ip_pattern.search(log_text)
    return match.group(0) if match else None

# Function to check if the given IP is a private IP address
def is_private_ip(ip: str) -> bool:
    """Determines if an IP address is private."""
    try:
        return ipaddress.ip_address(ip).is_private
    except ValueError:
        return True  # Treat malformed IPs as private

# Function to get enriched information for an IP
def get_ip_info(ip: str):
    """Fetches enriched data for an IP address, either from MongoDB or IPAPI."""
    if is_private_ip(ip):
        return get_private_ip_info(ip)

    # First check if the IP is already in the MongoDB database
    doc = ip_metadata_collection.find_one({"ip": ip})
    if doc:
        return doc

    # If not in MongoDB, fetch from IPAPI
    try:
        response = requests.get(IPAPI_URL.format(ip), timeout=5)
        if response.status_code == 200:
            raw_data = response.json()

            data = {
                "ip": raw_data.get("ip"),
                "location": raw_data.get("location", {}),
                "asn": raw_data.get("asn", {}),
                "ip_type": "public"
            }

            ip_metadata_collection.insert_one(data)
            return data
    except Exception as e:
        write_ack(f"Error - IPAPI request failed for {ip} - {e}")

    return {"ip": ip, "ip_type": "unknown", "note": "IP enrichment failed"}

def get_private_ip_info(ip: str):
    """Returns detailed information about a private/reserved IP."""
    return {"ip": ip, "ip_type": "private", "note": "Private IP"}

# Main function to process the log and decide which parser to use based on the container
def process_log(log_line: str):
    """
    Processes the log line, checks container type, parses it accordingly, and stores the data.
    """
    try:
        log_data = json.loads(log_line)  # Assuming the log line is in JSON format
        container_name = log_data.get("container", "default")

        # Process the log based on the container name
        if container_name == "http":
            parsed_data = http_parse(log_line)  # Use the HTTP parser
        else:
            parsed_data = default_parse(log_line)  # Use the default parser

        ip = extract_ip(parsed_data.get("log", ""))
        if ip:
            ip_info = get_ip_info(ip)
            parsed_data["ip_info"] = ip_info

        # Store enriched log data in MongoDB
        topic_collection_name = f"{container_name}_logs"
        collection = logs_db[topic_collection_name]
        collection.insert_one(parsed_data)

        write_ack(f"Log processed and stored for container {container_name}")
    except Exception as e:
        write_ack(f"Error processing log: {e}")
