# default_parser.py
import json

def parse(log_line: str):
    """
    A fallback parser that just returns the raw log data.
    """
    try:
        log_data = json.loads(log_line)
        log_data["parsed_by"] = "default_parser"
        return log_data
    except Exception as e:
        return {"log_line": log_line, "error": str(e), "parsed_by": "default_parser"}
