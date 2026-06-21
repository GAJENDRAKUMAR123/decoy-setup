import argparse
import ast
import hashlib
import json
import time
from pathlib import Path


DOWNLOAD_EVENT_KEYWORDS = [
    "file_upload",
    "file.download",
    "download",
    "upload",
    "payload",
    "malware",
]


def parse_event(line: str):
    line = line.strip()
    if not line:
        return None

    # adbhoney.json format: {"eventid": "..."}
    try:
        obj = json.loads(line)
        if isinstance(obj, dict) and "eventid" in obj:
            return obj
    except Exception:
        pass

    # adbhoney.log format can contain: INFO - {'eventid': '...'}
    if "{'eventid':" in line or '{"eventid":' in line:
        start = line.find("{")
        end = line.rfind("}")
        if start != -1 and end != -1 and end > start:
            raw = line[start:end + 1]
            try:
                obj = ast.literal_eval(raw)
                if isinstance(obj, dict) and "eventid" in obj:
                    return obj
            except Exception:
                try:
                    obj = json.loads(raw)
                    if isinstance(obj, dict) and "eventid" in obj:
                        return obj
                except Exception:
                    return None

    return None


def is_download_or_payload(event: dict) -> bool:
    eventid = str(event.get("eventid", "")).lower()

    if any(keyword in eventid for keyword in DOWNLOAD_EVENT_KEYWORDS):
        return True

    # Extra safety: if ADBHoney logs file indicators, send to downloads.txt
    file_fields = ["filename", "outfile", "shasum", "sha256", "md5", "url"]
    if any(field in event for field in file_fields):
        return True

    return False


def event_fingerprint(event: dict) -> str:
    raw = json.dumps(event, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8", errors="ignore")).hexdigest()


# def format_download(event: dict) -> str:
#     return (
#         f"[{event.get('timestamp', '-')}] "
#         f"POTENTIAL_PAYLOAD "
#         f"src_ip={event.get('src_ip', '-')} "
#         f"src_port={event.get('src_port', '-')} "
#         f"dst_ip={event.get('dst_ip', '-')} "
#         f"dst_port={event.get('dst_port', '-')} "
#         f"filename={event.get('filename', '-')} "
#         f"outfile={event.get('outfile', '-')} "
#         f"sha256={event.get('shasum') or event.get('sha256') or '-'} "
#         f"url={event.get('url', '-')} "
#         f"session={event.get('session', '-')} "
#         f"sensor={event.get('sensor', '-')}"
#     )

def calculate_file_hashes(file_path: Path):
    hashes = {
        "md5_hash": "-",
        "sha1_hash": "-",
        "sha256_hash": "-",
        "file_size": "-",
    }

    if not file_path.exists() or not file_path.is_file():
        return hashes

    md5 = hashlib.md5()
    sha1 = hashlib.sha1()
    sha256 = hashlib.sha256()

    total_size = 0

    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            total_size += len(chunk)
            md5.update(chunk)
            sha1.update(chunk)
            sha256.update(chunk)

    hashes["md5_hash"] = md5.hexdigest()
    hashes["sha1_hash"] = sha1.hexdigest()
    hashes["sha256_hash"] = sha256.hexdigest()
    hashes["file_size"] = str(total_size)

    return hashes

def format_download(event: dict) -> str:
    outfile = event.get("outfile", "-")

    # ADBHoney gives outfile like dl/<sha256>.raw
    file_path = Path("/opt/adbhoney") / outfile if outfile != "-" else Path("-")
    hashes = calculate_file_hashes(file_path)

    sha256_value = (
        hashes.get("sha256_hash")
        if hashes.get("sha256_hash") != "-"
        else event.get("shasum") or event.get("sha256") or "-"
    )

    return (
        f"[{event.get('timestamp', '-')}] "
        f"POTENTIAL_PAYLOAD "
        f"src_ip={event.get('src_ip', '-')} "
        f"src_port={event.get('src_port', '-')} "
        f"dst_ip={event.get('dst_ip', '-')} "
        f"dst_port={event.get('dst_port', '-')} "
        f"filename={event.get('filename', '-')} "
        f"outfile={outfile} "
        f"file_size={hashes.get('file_size', '-')} "
        f"md5_hash={hashes.get('md5_hash', '-')} "
        f"sha1_hash={hashes.get('sha1_hash', '-')} "
        f"sha256_hash={sha256_value} "
        f"url={event.get('url', '-')} "
        f"session={event.get('session', '-')} "
        f"sensor={event.get('sensor', '-')}"
    )

def format_interaction(event: dict) -> str:
    eventid = event.get("eventid", "-")

    # Support future command-style fields if ADBHoney logs them
    command = (
        event.get("command")
        or event.get("input")
        or event.get("cmd")
        or event.get("message")
        or "-"
    )

    return (
        f"[{event.get('timestamp', '-')}] "
        f"{eventid} "
        f"src_ip={event.get('src_ip', '-')} "
        f"src_port={event.get('src_port', '-')} "
        f"dst_ip={event.get('dst_ip', '-')} "
        f"dst_port={event.get('dst_port', '-')} "
        f"duration={event.get('duration', '-')} "
        f"command={command} "
        f"session={event.get('session', '-')} "
        f"sensor={event.get('sensor', '-')}"
    )


def process_line(line: str, downloads_file: Path, interactions_file: Path, seen: set):
    event = parse_event(line)
    if not event:
        return

    fp = event_fingerprint(event)
    if fp in seen:
        return
    seen.add(fp)

    if is_download_or_payload(event):
        with downloads_file.open("a", encoding="utf-8") as f:
            f.write(format_download(event) + "\n")
    else:
        with interactions_file.open("a", encoding="utf-8") as f:
            f.write(format_interaction(event) + "\n")


def follow_files(source_files, downloads_file, interactions_file, from_start=False):
    seen = set()
    positions = {}

    downloads_file.parent.mkdir(parents=True, exist_ok=True)
    interactions_file.parent.mkdir(parents=True, exist_ok=True)

    for src in source_files:
        src = Path(src)
        if src.exists():
            positions[str(src)] = 0 if from_start else src.stat().st_size
        else:
            positions[str(src)] = 0

    print("[+] ADBHoney splitter started")
    print(f"[+] downloads file   : {downloads_file}")
    print(f"[+] interactions file: {interactions_file}")
    print("[+] watching:")
    for src in source_files:
        print(f"    - {src}")

    while True:
        for src in source_files:
            src = Path(src)
            src_key = str(src)

            if not src.exists():
                continue

            current_size = src.stat().st_size
            old_pos = positions.get(src_key, 0)

            # Handle log rotation/truncate
            if current_size < old_pos:
                old_pos = 0

            with src.open("r", encoding="utf-8", errors="ignore") as f:
                f.seek(old_pos)
                for line in f:
                    process_line(line, downloads_file, interactions_file, seen)
                positions[src_key] = f.tell()

        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description="Split ADBHoney events into downloads.txt and logs.txt")
    parser.add_argument(
        "--source",
        action="append",
        required=True,
        help="Source log file. Use multiple --source values if needed.",
    )
    parser.add_argument(
        "--downloads",
        default="downloads.txt",
        help="Output file for file upload / suspicious payload events.",
    )
    parser.add_argument(
        "--interactions",
        default="logs.txt",
        help="Output file for normal interaction events.",
    )
    parser.add_argument(
        "--from-start",
        action="store_true",
        help="Process existing old lines also. Default watches only new lines.",
    )

    args = parser.parse_args()

    follow_files(
        source_files=args.source,
        downloads_file=Path(args.downloads),
        interactions_file=Path(args.interactions),
        from_start=args.from_start,
    )


if __name__ == "__main__":
    main()