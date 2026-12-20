import time
import os

LOG_FILES = ["/var/log/decoy/auth.log", "/var/log/decoy/commands.log"]

def follow(files):
    for f in files:
        if not os.path.exists(f):
            open(f, 'a').close()
    
    fps = {f: open(f, 'r') for f in files}
    for fp in fps.values():
        fp.seek(0, os.SEEK_END)

    while True:
        activity = False
        for path, fp in fps.items():
            line = fp.readline()
            if line:
                tag = "AUTH" if "auth.log" in path else "CMD"
                print(f"[{tag}] {line.strip()}", flush=True)
                activity = True
        if not activity:
            time.sleep(0.5)

if __name__ == "__main__":
    print("[INFO] Decoy telemetry logger started...", flush=True)
    follow(LOG_FILES)