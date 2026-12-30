import json, datetime, threading, socketserver, ssl, os, hashlib, uuid, socket, time, sys
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from pathlib import Path
ROOT=Path(os.environ.get('PRINTER_ROOT','/app')); LOG=ROOT/'logs'; LOG.mkdir(exist_ok=True); (LOG/'print_jobs').mkdir(exist_ok=True)
lock=threading.RLock(); LIMIT=1024*1024
DEVICE=json.loads((ROOT/'config/printer.json').read_text()); jobs=[]
STATE=LOG/"state.json"
if STATE.exists():
    saved=json.loads(STATE.read_text()); jobs=saved.get("jobs",[]); DEVICE.update(saved.get("device",{}))
def log(service, ip, **fields):
    with lock, (LOG/f'{service}.jsonl').open('a') as f:
        f.write(json.dumps(dict(timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),src_ip=ip,service=service,**fields))+'\n')
def capture(service,ip,data):
    ident=uuid.uuid4().hex
    with lock:
        if len(list((LOG/'print_jobs').glob('*.bin'))) >= 100: return False
        (LOG/'print_jobs'/f'{ident}.bin').write_bytes(data)
        job=dict(id=ident,size=len(data),status='Captured',sha256=hashlib.sha256(data).hexdigest()); jobs.append(job); DEVICE['page_count']+=1; DEVICE['toner_percent']=max(0,76-(DEVICE['page_count']-1842)//20); DEVICE['paper_percent']=max(0,85-(DEVICE['page_count']-1842)//5); tmp=STATE.with_suffix('.tmp'); tmp.write_text(json.dumps(dict(device=DEVICE,jobs=jobs[-100:]))); tmp.replace(STATE)
        log(service,ip,event='job',**job)
    return True
class Bounded:
    def __init__(self,*a,**kw): self.slots=threading.BoundedSemaphore(16); super().__init__(*a,**kw)
    def process_request(self,request,address):
        if not self.slots.acquire(False): self.shutdown_request(request); return
        super().process_request(request,address)
    def process_request_thread(self,*a):
        try: super().process_request_thread(*a)
        finally: self.slots.release()
class HTTP(Bounded,ThreadingHTTPServer):
    def get_request(self):
        s,a=super().get_request(); s.settimeout(5); return s,a
class Web(SimpleHTTPRequestHandler):
    server_version='NetworkPrinter/3.0'; sys_version=''
    # def log_message(self,fmt,*args): log('http',self.client_address[0],method=self.command,path=self.path[:2048],message=(fmt%args)[:4096])
    
    def log_message(self, fmt, *args):
        method = getattr(self, "command", None)
        path = getattr(self, "path", None)
        request_line = getattr(self, "requestline", "")

        log("http", self.client_address[0],method=method or "UNKNOWN",path=(path or "")[:2048],request_line=(request_line or "")[:4096],message=(fmt % args)[:4096])

    def do_GET(self):
        if self.path=='/api/status':
            with lock: data=json.dumps(dict(DEVICE,jobs=jobs[-20:])).encode()
            self.send_response(200); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
        else: super().do_GET()
    def do_POST(self):
        log('http',self.client_address[0],event='post_denied',path=self.path[:2048]); self.send_error(403)
    def list_directory(self,path): self.send_error(403)
class TCP(Bounded,socketserver.ThreadingTCPServer):
    allow_reuse_address=True; daemon_threads=True
class Printer(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(3); ip=self.client_address[0]; service='jetdirect' if self.server.server_address[1]==9100 else 'lpd'; log(service,ip,event='connect')
        try:
            if service=='lpd': self.lpd(ip); return
            data=bytearray(); deadline=time.monotonic()+15
            while len(data)<LIMIT and time.monotonic()<deadline:
                try: line=self.rfile.readline(min(8192,LIMIT-len(data)))
                except (OSError,TimeoutError): break
                if not line: break
                data.extend(line); cmd=line.replace(b'\x1b%-12345X',b'').strip(); upper=cmd.upper()
                replies={b'ID':f'"{DEVICE["model"]}"',b'STATUS':'CODE=10001\r\nDISPLAY="READY"\r\nONLINE=TRUE',b'CONFIG':'MEMORY=134217728\r\nLANGUAGES [2 ENUMERATED]\r\nPCL\r\nPOSTSCRIPT',b'MEMORY':'TOTAL=134217728\r\nLARGEST=67108864',b'PAGECOUNT':str(DEVICE['page_count']),b'VARIABLES':'COPIES=1\r\nPAPER=A4'}
                if upper.startswith(b'@PJL INFO '):
                    key=upper[10:]; reply=replies.get(key)
                    if reply is not None: self.wfile.write(b'@PJL INFO '+key+b'\r\n'+reply.encode()+b'\r\n\x0c')
                elif upper.startswith(b'@PJL ECHO '): self.wfile.write(cmd[:512]+b'\r\n\x0c')
            if data:
                log(service,ip,event='request',length=len(data),payload_hex=data[:4096].hex())
                if b'@PJL' not in data.upper() or b'@PJL ENTER LANGUAGE' in data.upper(): capture(service,ip,bytes(data))
        except (OSError,ValueError): pass
    def lpd(self,ip):
        line=self.rfile.readline(1024); log('lpd',ip,event='command',payload_hex=line.hex())
        if line[:1] in (b'\x03',b'\x04'): self.wfile.write(b'lp is ready\n'); return
        if line[:1]!=b'\x02': self.wfile.write(b'\x01'); return
        self.wfile.write(b'\x00'); total=0
        for _ in range(8):
            line=self.rfile.readline(1024)
            if not line: return
            if line[:1] not in (b'\x02',b'\x03'): self.wfile.write(b'\x01'); return
            n=int(line[1:].split()[0]); total+=n
            if n<0 or total>LIMIT: self.wfile.write(b'\x01'); return
            self.wfile.write(b'\x00'); data=self.rfile.read(n); end=self.rfile.read(1)
            ok=len(data)==n and end==b'\x00' and (line[:1]==b'\x02' or capture('lpd',ip,data)); self.wfile.write(b'\x00' if ok else b'\x01')
            if not ok:return
if __name__=='__main__':
    handler=partial(Web,directory=str(ROOT/'http')); servers=[TCP(('0.0.0.0',p),Printer) for p in (515,9100)]+[HTTP(('0.0.0.0',p),handler) for p in (80,443)]
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain('/tmp/printer.crt','/tmp/printer.key'); servers[-1].socket=ctx.wrap_socket(servers[-1].socket,server_side=True,do_handshake_on_connect=False)
    for s in servers: threading.Thread(target=s.serve_forever,daemon=True).start()
    threading.Event().wait()
