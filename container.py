"""Orbit process supervisor. Only synthetic frames are exposed."""
import http.server, json, os, secrets, subprocess, tempfile, threading, urllib.request
from pathlib import Path

root = Path(__file__).resolve().parent
token = secrets.token_hex(32)
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
guard = threading.Lock()
child = None
work = None

def stop():
    global child, work
    with guard:
        if child is not None:
            child.terminate()
            try:
                child.wait(timeout=4)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            child = None
        if work:
            work.cleanup()
            work = None

def start():
    global child, work
    with guard:
        if child is not None and child.poll() is None:
            return
        if work:
            work.cleanup()
        work = tempfile.TemporaryDirectory()
        child = subprocess.Popen([str(root/'sensing-server'),'--source','simulated',
            '--bind-addr','127.0.0.1','--http-port','39110','--ws-port','39111',
            '--ui-path',work.name],cwd=work.name,env={'RUVIEW_API_TOKEN':token,
            'HOME':work.name,'RUVIEW_UDP_BIND':'127.0.0.1'},stdout=subprocess.DEVNULL)

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,data,kind='application/json',code=200):
        self.send_response(code)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; frame-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'self'; form-action 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)
    def do_POST(self):
        if self.headers.get('X-Orbit')!='control' or self.path not in ('/start','/stop'):
            return self.send_error(403)
        (start if self.path=='/start' else stop)()
        self.reply(b'{}')
    def do_GET(self):
        if self.path in ('/','/amsat.html'):
            self.reply((root/('index.html' if self.path=='/' else 'amsat.html')).read_bytes(),'text/html; charset=utf-8')
        elif self.path=='/sample':
            try:
                if child is None or child.poll() is not None: raise ValueError()
                req=urllib.request.Request('http://127.0.0.1:39110/api/v1/sensing/latest',
                    headers={'Authorization':'Bearer '+token})
                with opener.open(req,timeout=1) as response:
                    d=json.load(response)
                data=dict(signal=d['features']['mean_rssi'],motion=d['classification']['motion_level'],
                          levels=d['nodes'][0]['amplitude'][:96],people=d['estimated_persons'])
            except (OSError,ValueError,KeyError,IndexError,TypeError):
                return self.reply(b'{}',code=503)
            self.reply(json.dumps(data).encode())
        else: self.send_error(404)

if __name__=='__main__':
    with http.server.ThreadingHTTPServer((os.getenv('BIND','127.0.0.1'),8787),Handler) as server:
        try:
            start()
            print('Orbit at http://127.0.0.1:8787',flush=True)
            server.serve_forever()
        except KeyboardInterrupt: pass
        finally: stop()
