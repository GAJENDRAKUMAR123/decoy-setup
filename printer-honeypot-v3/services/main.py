
import json
import datetime
import threading
import socketserver
import ssl
import os
import hashlib
import uuid
import socket
import time
import sys

from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from pathlib import Path


# ============================================================
# Configuration
# ============================================================

ROOT = Path(os.environ.get("PRINTER_ROOT", "/app"))

LOG = ROOT / "logs"
LOG.mkdir(parents=True, exist_ok=True)

PRINT_JOBS = LOG / "print_jobs"
PRINT_JOBS.mkdir(exist_ok=True)

STATE = LOG / "state.json"

LIMIT = 1024 * 1024
MAX_JOBS = 100
MAX_CONNECTIONS = 16
HTTP_TIMEOUT = 5
PRINTER_TIMEOUT = 3

lock = threading.RLock()

DEVICE = json.loads(
    (ROOT / "config/printer.json").read_text()
)

jobs = []


# ============================================================
# Persistent printer state
# ============================================================

if STATE.exists():
    try:
        saved = json.loads(STATE.read_text())
        jobs = saved.get("jobs", [])
        DEVICE.update(saved.get("device", {}))

    except (OSError, ValueError, TypeError) as error:
        print(
            f"[WARNING] Unable to load printer state: {error}",
            flush=True
        )


# ============================================================
# Structured logging
# ============================================================

def log(service, ip, **fields):

    event = {
        "timestamp": datetime.datetime.now(
            datetime.timezone.utc
        ).isoformat(),
        "src_ip": ip,
        "service": service,
        **fields
    }

    try:
        with lock:
            with (LOG / f"{service}.jsonl").open(
                "a", encoding="utf-8"
            ) as f:
                f.write(json.dumps(event) + "\n")

    except OSError as error:
        print(
            f"[ERROR] Logging failed: {error}",
            file=sys.stderr,
            flush=True
        )


# ============================================================
# Print job capture
# ============================================================

def capture(service, ip, data):

    if not data or len(data) > LIMIT:
        log(
            service,
            ip,
            event="capture_rejected",
            reason="invalid_size",
            size=len(data)
        )
        return False

    ident = uuid.uuid4().hex

    with lock:

        if len(list(PRINT_JOBS.glob("*.bin"))) >= MAX_JOBS:
            log(
                service,
                ip,
                event="capture_rejected",
                reason="storage_limit"
            )
            return False

        file_path = PRINT_JOBS / f"{ident}.bin"

        try:
            with file_path.open("xb") as f:
                f.write(data)

            file_path.chmod(0o600)

        except OSError as error:
            log(
                service,
                ip,
                event="capture_error",
                error=str(error)
            )
            return False

        job = {
            "id": ident,
            "size": len(data),
            "status": "Captured",
            "sha256": hashlib.sha256(data).hexdigest()
        }

        jobs.append(job)

        DEVICE["page_count"] += 1

        DEVICE["toner_percent"] = max(
            0,
            min(
                100,
                76 - (DEVICE["page_count"] - 1842) // 20
            )
        )

        DEVICE["paper_percent"] = max(
            0,
            min(
                100,
                85 - (DEVICE["page_count"] - 1842) // 5
            )
        )

        try:
            tmp = STATE.with_suffix(".tmp")

            tmp.write_text(
                json.dumps({
                    "device": DEVICE,
                    "jobs": jobs[-MAX_JOBS:]
                })
            )

            tmp.replace(STATE)

        except OSError as error:
            log(
                service,
                ip,
                event="state_save_error",
                error=str(error)
            )

        log(
            service,
            ip,
            event="job",
            **job
        )

    return True


# ============================================================
# Bounded connection handling
# ============================================================

class Bounded:

    def __init__(self, *args, **kwargs):

        self.slots = threading.BoundedSemaphore(
            MAX_CONNECTIONS
        )

        super().__init__(*args, **kwargs)

    def process_request(self, request, address):

        if not self.slots.acquire(False):

            self.shutdown_request(request)
            return

        try:
            super().process_request(request, address)

        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, *args):

        try:
            super().process_request_thread(*args)

        finally:
            self.slots.release()


# ============================================================
# HTTP / HTTPS server
# ============================================================

class HTTP(Bounded, ThreadingHTTPServer):

    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address,
        handler,
        tls_context=None
    ):

        self.tls_context = tls_context

        self.protocol = (
            "https" if tls_context else "http"
        )

        super().__init__(
            server_address,
            handler
        )

    def get_request(self):

        connection, address = super().get_request()

        connection.settimeout(HTTP_TIMEOUT)

        return connection, address

    def finish_request(self, request, client_address):

        if self.tls_context is None:

            super().finish_request(
                request,
                client_address
            )

            return

        tls_socket = None

        try:
            tls_socket = self.tls_context.wrap_socket(
                request,
                server_side=True,
                do_handshake_on_connect=False
            )

            tls_socket.settimeout(HTTP_TIMEOUT)
            tls_socket.do_handshake()

            log(
                "http",
                client_address[0],
                event="tls_connection",
                protocol="https",
                src_port=client_address[1],
                dst_port=self.server_address[1],
                tls_version=tls_socket.version()
            )

            super().finish_request(
                tls_socket,
                client_address
            )

        finally:
            if tls_socket is not None:
                tls_socket.close()

    def handle_error(self, request, client_address):

        error = sys.exc_info()[1]

        # Unsupported TLS versions, invalid TLS records,
        # failed handshakes and unexpected TLS disconnects.

        if isinstance(error, ssl.SSLError):

            log(
                "http",
                client_address[0],
                event="tls_error",
                protocol=self.protocol,
                src_port=client_address[1],
                dst_port=self.server_address[1],
                reason=getattr(error, "reason", None),
                error=str(error)[:2048]
            )

            return

        # Common network errors caused by scanners
        # or clients disconnecting unexpectedly.

        if isinstance(
            error,
            (
                ConnectionResetError,
                ConnectionAbortedError,
                BrokenPipeError,
                TimeoutError
            )
        ):

            log(
                "http",
                client_address[0],
                event="connection_error",
                protocol=self.protocol,
                src_port=client_address[1],
                dst_port=self.server_address[1],
                error=str(error)[:2048]
            )

            return

        # Preserve unexpected programming errors.

        super().handle_error(
            request,
            client_address
        )


# ============================================================
# Web management interface
# ============================================================

class Web(SimpleHTTPRequestHandler):

    server_version = "NetworkPrinter/3.0"
    sys_version = ""

    def version_string(self):
        return self.server_version

    def log_message(self, fmt, *args):

        method = getattr(self, "command", None)
        path = getattr(self, "path", None)
        request_line = getattr(self, "requestline", "")

        log(
            "http",
            self.client_address[0],
            protocol=self.server.protocol,
            src_port=self.client_address[1],
            dst_port=self.server.server_address[1],
            method=method or "UNKNOWN",
            path=(path or "")[:2048],
            request_line=(request_line or "")[:4096],
            message=(fmt % args)[:4096]
        )

    def do_GET(self):

        if self.path == "/api/status":

            with lock:
                data = json.dumps(
                    dict(DEVICE, jobs=jobs[-20:])
                ).encode("utf-8")

            self.send_response(200)

            self.send_header(
                "Content-Type",
                "application/json"
            )

            self.send_header(
                "Content-Length",
                str(len(data))
            )

            self.send_header(
                "Cache-Control",
                "no-store"
            )

            self.end_headers()
            self.wfile.write(data)

        else:
            super().do_GET()

    def do_POST(self):

        log(
            "http",
            self.client_address[0],
            event="post_denied",
            protocol=self.server.protocol,
            src_port=self.client_address[1],
            path=self.path[:2048]
        )

        self.send_error(403)

    def do_OPTIONS(self):

        self.send_response(200)

        self.send_header(
            "Allow",
            "GET, HEAD, OPTIONS"
        )

        self.send_header(
            "Content-Length",
            "0"
        )

        self.end_headers()

    def list_directory(self, path):

        self.send_error(403)

        return None


# ============================================================
# TCP printer server
# ============================================================

class TCP(Bounded, socketserver.ThreadingTCPServer):

    allow_reuse_address = True
    daemon_threads = True


# ============================================================
# JetDirect / PJL / LPD handler
# ============================================================

class Printer(socketserver.StreamRequestHandler):

    def handle(self):

        self.request.settimeout(PRINTER_TIMEOUT)

        ip = self.client_address[0]
        src_port = self.client_address[1]
        dst_port = self.server.server_address[1]

        service = (
            "jetdirect"
            if dst_port == 9100
            else "lpd"
        )

        log(
            service,
            ip,
            event="connect",
            src_port=src_port,
            dst_port=dst_port
        )

        try:

            if service == "lpd":
                self.lpd(ip)
                return

            self.jetdirect(ip)

        except (OSError, ValueError) as error:

            log(
                service,
                ip,
                event="connection_error",
                src_port=src_port,
                dst_port=dst_port,
                error=str(error)[:2048]
            )

        finally:

            log(
                service,
                ip,
                event="disconnect",
                src_port=src_port,
                dst_port=dst_port
            )


    # ========================================================
    # JetDirect / PJL
    # ========================================================

    def jetdirect(self, ip):

        data = bytearray()

        deadline = time.monotonic() + 15

        while (
            len(data) < LIMIT
            and time.monotonic() < deadline
        ):

            try:
                line = self.rfile.readline(
                    min(8192, LIMIT - len(data))
                )

            except (OSError, TimeoutError):
                break

            if not line:
                break

            data.extend(line)

            cmd = line.replace(
                b"\x1b%-12345X",
                b""
            ).strip()

            upper = cmd.upper()

            with lock:

                replies = {

                    b"ID":
                        f'"{DEVICE["model"]}"',

                    b"STATUS":
                        'CODE=10001\r\n'
                        'DISPLAY="READY"\r\n'
                        'ONLINE=TRUE',

                    b"CONFIG":
                        "MEMORY=134217728\r\n"
                        "LANGUAGES [2 ENUMERATED]\r\n"
                        "PCL\r\n"
                        "POSTSCRIPT",

                    b"MEMORY":
                        "TOTAL=134217728\r\n"
                        "LARGEST=67108864",

                    b"PAGECOUNT":
                        str(DEVICE["page_count"]),

                    b"VARIABLES":
                        "COPIES=1\r\n"
                        "PAPER=A4"
                }

            if upper.startswith(b"@PJL INFO "):

                key = upper[10:]
                reply = replies.get(key)

                log(
                    "jetdirect",
                    ip,
                    event="pjl_command",
                    command=cmd[:1024].decode(
                        "utf-8",
                        errors="replace"
                    )
                )

                if reply is not None:

                    self.wfile.write(
                        b"@PJL INFO "
                        + key
                        + b"\r\n"
                        + reply.encode()
                        + b"\r\n\x0c"
                    )

            elif upper.startswith(b"@PJL ECHO "):

                self.wfile.write(
                    cmd[:512] + b"\r\n\x0c"
                )

        if data:

            log(
                "jetdirect",
                ip,
                event="request",
                length=len(data),
                payload_hex=data[:4096].hex()
            )

            if (
                b"@PJL" not in data.upper()
                or b"@PJL ENTER LANGUAGE" in data.upper()
            ):

                capture(
                    "jetdirect",
                    ip,
                    bytes(data)
                )


    # ========================================================
    # LPD protocol
    # ========================================================

    def lpd(self, ip):

        line = self.rfile.readline(1024)

        if not line:
            return

        log(
            "lpd",
            ip,
            event="command",
            payload_hex=line.hex()
        )

        if line[:1] in (b"\x03", b"\x04"):

            self.wfile.write(b"lp is ready\n")
            return

        if line[:1] != b"\x02":

            self.wfile.write(b"\x01")
            return

        self.wfile.write(b"\x00")

        total = 0

        for _ in range(8):

            line = self.rfile.readline(1024)

            if not line:
                return

            if line[:1] not in (b"\x02", b"\x03"):

                self.wfile.write(b"\x01")
                return

            try:
                fields = line[1:].split()

                if not fields:
                    raise ValueError("Missing file size")

                n = int(fields[0])

            except ValueError:

                self.wfile.write(b"\x01")

                log(
                    "lpd",
                    ip,
                    event="invalid_command",
                    payload_hex=line.hex()
                )

                return

            total += n

            if n < 0 or total > LIMIT:

                self.wfile.write(b"\x01")

                log(
                    "lpd",
                    ip,
                    event="job_rejected",
                    reason="invalid_size"
                )

                return

            self.wfile.write(b"\x00")

            data = self.rfile.read(n)
            end = self.rfile.read(1)

            ok = (
                len(data) == n
                and end == b"\x00"
                and (
                    line[:1] == b"\x02"
                    or capture("lpd", ip, data)
                )
            )

            self.wfile.write(
                b"\x00" if ok else b"\x01"
            )

            if not ok:
                return


# ============================================================
# Main application
# ============================================================

def main():

    handler = partial(
        Web,
        directory=str(ROOT / "http")
    )

    # TLS configuration

    ctx = ssl.SSLContext(
        ssl.PROTOCOL_TLS_SERVER
    )

    ctx.minimum_version = ssl.TLSVersion.TLSv1_2

    ctx.load_cert_chain(
        "/tmp/printer.crt",
        "/tmp/printer.key"
    )

    # Initialize services

    servers = [

        TCP(
            ("0.0.0.0", 515),
            Printer
        ),

        TCP(
            ("0.0.0.0", 9100),
            Printer
        ),

        HTTP(
            ("0.0.0.0", 80),
            handler
        ),

        HTTP(
            ("0.0.0.0", 443),
            handler,
            tls_context=ctx
        )
    ]

    print(
        "=" * 55,
        flush=True
    )

    print(
        " GENERIC PRINTER HONEYPOT V3",
        flush=True
    )

    print(
        "=" * 55,
        flush=True
    )

    print(
        f"[INFO] Printer model : {DEVICE.get('model')}",
        flush=True
    )

    print(
        f"[INFO] HTTP directory: {ROOT / 'http'}",
        flush=True
    )

    print(
        f"[INFO] Log directory : {LOG}",
        flush=True
    )

    for server in servers:

        thread = threading.Thread(
            target=server.serve_forever,
            daemon=True
        )

        thread.start()

        print(
            f"[INFO] Listening on "
            f"{server.server_address[0]}:"
            f"{server.server_address[1]}",
            flush=True
        )

    print(
        "[INFO] All Python printer services started",
        flush=True
    )

    try:

        threading.Event().wait()

    except KeyboardInterrupt:

        print(
            "[INFO] Shutting down printer services",
            flush=True
        )

    finally:

        for server in servers:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
