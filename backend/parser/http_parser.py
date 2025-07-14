  # http_parser.py
import json
import re

def parse(log_line: str):
    """
    Parses HTTP logs to extract HTTP method, URL, status code, etc.
    Assumes the log line is a JSON string with a 'log' field.
    """
    try:
        log_data = json.loads(log_line)
        log_text = log_data.get("log", "")
        
        # Simple regex for HTTP method, URL, and status code
        method = re.search(r"\bGET\b|\bPOST\b|\bPUT\b|\bDELETE\b", log_text)
        url = re.search(r"(https?://[^\s]+)", log_text)
        status_code = re.search(r"(\d{3})", log_text)

        parsed_data = {
            "http_method": method.group(0) if method else None,
            "url": url.group(0) if url else None,
            # "status_code": status_code.group(0) if status_code else None,
            "status_code": status_code.group(1) if status_code else None,
            "log": log_text[:500]  # First 500 characters of the log text
        }
        
        log_data["parsed_http"] = parsed_data
        log_data["parsed_by"] = "analytics_server/80"
        return log_data
    except Exception as e:
        return {"log_line": log_line, "error": str(e), "parsed_by": "analytics_server/80"}
