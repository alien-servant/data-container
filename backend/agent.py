#!/usr/bin/env python3
"""Backend agent for the container OS: scan, inspect, route, translate.

Stdlib only. Localhost-published by compose (127.0.0.1:8090).
Routing is allowlist-only to the OS's own container services — no open proxy.
Inspect never returns secret-looking env values.
"""
import hashlib, json, os, platform, shutil, socket, sys, time, urllib.request, urllib.error, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

# name -> (host, port, what it is). Env override SERVICE_<NAME>_URL for tests/host runs.
SERVICES = {
    "desktop":     ("desktop", 3000, "Ubuntu XFCE display + Firefox browser"),
    "terminal":    ("terminal", 7681, "web terminal (bash)"),
    "ruview":      ("ruview", 3000, "real RuView"),
    "colet-agent": ("colet-agent", 8080, "6GB Qwen agent (llama.cpp)"),
    "full-os":     ("full-os", 8006, "QEMU full OS display"),
    "data-container": ("data-container", 80, "sealed container pages"),
    "os":          ("os", 80, "OS booter page"),
    "translator":  ("translator", 5000, "LibreTranslate"),
}
SECRET_WORDS = ("TOKEN", "KEY", "SECRET", "PASSWORD", "PASS", "CREDENTIAL", "AUTH")

def service_url(name):
    env = os.environ.get("SERVICE_" + name.upper().replace("-", "_") + "_URL")
    if env:
        return env.rstrip("/")
    host, port, _ = SERVICES[name]
    return f"http://{host}:{port}"

def probe(name):
    host, port, what = SERVICES[name]
    url = service_url(name)
    parsed = urlparse(url)
    h, p = parsed.hostname, parsed.port or 80
    out = {"service": name, "what": what, "url": url, "dns": None, "tcp": False, "http": None}
    try:
        out["dns"] = socket.gethostbyname(h)
    except Exception as e:
        out["error"] = f"dns: {e}"
        return out
    try:
        with socket.create_connection((h, p), timeout=2):
            out["tcp"] = True
    except Exception as e:
        out["error"] = f"tcp: {e}"
        return out
    try:
        req = urllib.request.Request(url + "/", method="GET")
        with urllib.request.urlopen(req, timeout=3) as r:
            out["http"] = r.status
    except urllib.error.HTTPError as e:
        out["http"] = e.code
    except Exception as e:
        out["error"] = f"http: {e}"
    out["up"] = bool(out["tcp"])
    return out

def scan():
    results = [probe(n) for n in SERVICES]
    return {"agent": "backend-agent", "scanned": len(results),
            "up": [r["service"] for r in results if r.get("up")],
            "down": [r["service"] for r in results if not r.get("up")],
            "services": results}

def inspect_self(headers):
    env = {k: ("<hidden>" if any(w in k.upper() for w in SECRET_WORDS) else v)
           for k, v in sorted(os.environ.items())}
    return {"agent": "backend-agent", "python": sys.version.split()[0],
            "platform": platform.platform(), "cwd": os.getcwd(),
            "files": sorted(os.listdir("."))[:100], "env": env,
            "request_headers": dict(headers),
            "routes": {n: service_url(n) for n in SERVICES},
            "endpoints": ["/health", "/scan", "/inspect", "/route", "/route/<service>/<path>",
                          "/translate", "/languages"]}

def translate(text, source, target):
    # 1) LibreTranslate service
    try:
        body = json.dumps({"q": text, "source": source or "auto", "target": target,
                           "format": "text"}).encode()
        req = urllib.request.Request(service_url("translator") + "/translate", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read())
        return {"translated": d.get("translatedText"), "via": "translator (LibreTranslate)",
                "source": source, "target": target}
    except Exception as e1:
        pass
    # 2) Colet 6GB Qwen agent
    try:
        body = json.dumps({"messages": [
            {"role": "system", "content": "You are a translator. Reply with only the translation."},
            {"role": "user", "content": f"Translate to {target}: {text}"}],
            "temperature": 0.2}).encode()
        req = urllib.request.Request(service_url("colet-agent") + "/v1/chat/completions",
                                     data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read())
        return {"translated": d["choices"][0]["message"]["content"].strip(),
                "via": "colet-agent (Qwen)", "source": source, "target": target}
    except Exception as e2:
        return {"error": "no translator up", "detail": str(e2),
                "fix": "docker compose up translator   (or: docker compose up colet-agent)"}


# ---------- OS backend: apps, store, settings, files, security, system, notes ----------
DATA = os.environ.get("AGENT_DATA", os.path.join(os.getcwd(), "data"))
FILES_DIR = os.path.join(DATA, "files")
EVENTS = []
def _ensure():
    os.makedirs(FILES_DIR, exist_ok=True)
def _load(name, default):
    _ensure()
    try:
        with open(os.path.join(DATA, name)) as f: return json.load(f)
    except Exception:
        return default
def _save(name, obj):
    _ensure()
    tmp = os.path.join(DATA, name + ".tmp")
    with open(tmp, "w") as f: json.dump(obj, f, indent=1)
    os.replace(tmp, os.path.join(DATA, name))
def event(kind, detail):
    EVENTS.append({"t": int(time.time()), "kind": kind, "detail": str(detail)[:200]})
    del EVENTS[:-200]

APPS = [
 {"id":"desktop","name":"Desktop Display","what":"Ubuntu XFCE + Firefox","service":"desktop","port":3002},
 {"id":"terminal","name":"Terminal","what":"bash in container","service":"terminal","port":7681},
 {"id":"ruview","name":"RuView","what":"WiFi people view","service":"ruview","port":3000},
 {"id":"colet-agent","name":"Colet Agent","what":"6GB Qwen brain","service":"colet-agent","port":8082},
 {"id":"full-os","name":"Full OS QEMU","what":"Android/Debian any size","service":"full-os","port":8006},
 {"id":"translator","name":"Translator","what":"LibreTranslate","service":"translator","port":5000},
 {"id":"backend-agent","name":"Backend Agent","what":"scan inspect route translate","service":"backend-agent","port":8090},
 {"id":"sealed","name":"Sealed Container","what":"encrypted upload vault","service":"data-container","port":8080},
 {"id":"os-booter","name":"OS Booter","what":"5 OS + Colet OS v3 in browser","service":"os","port":8081},
]
def apps():
    installed = _load("installed.json", [a["id"] for a in APPS])
    return {"apps": [dict(a, installed=a["id"] in installed,
            start=f"docker compose up {a['service']}") for a in APPS]}
def safe_path(rel):
    _ensure()
    base = os.path.realpath(FILES_DIR)
    full = os.path.realpath(os.path.join(base, rel or ""))
    if full != base and not full.startswith(base + os.sep):
        raise ValueError("path escapes files sandbox")
    return full
def system_info():
    mem = {}
    try:
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1); mem[k] = v.strip()
    except Exception: pass
    disk = shutil.disk_usage(DATA if os.path.exists(DATA) else ".")
    return {"platform": platform.platform(), "python": sys.version.split()[0],
            "cpus": os.cpu_count(), "load": os.getloadavg() if hasattr(os, "getloadavg") else None,
            "mem_total": mem.get("MemTotal"), "mem_available": mem.get("MemAvailable"),
            "disk_total_gb": round(disk.total/1e9,1), "disk_free_gb": round(disk.free/1e9,1),
            "uptime_s": int(time.time() - START)}
START = time.time()
def security():
    sc = scan()
    return {"localhost_only_ports": [3002,7681,8006,8080,8081,8082,8090,5000],
            "firewall": "docker compose -f docker-compose.yml -f docker-compose.firewall.yml up desktop terminal backend-agent translator",
            "route_allowlist": sorted(SERVICES), "secrets_hidden_in_inspect": True,
            "services_up": sc["up"], "services_down": sc["down"],
            "warnings": ["Never publish desktop/terminal/agent ports to the internet.",
                         "Desktop has passwordless sudo inside its container."]}
FEATURES = ["desktop display","browser","terminal","firewall controls","backend agent",
 "scan everything","inspect everything","route everything","translate","app store",
 "settings sync","files sandbox","security center","agent center","system monitor",
 "notes","chat with Colet agent","sealed vault","OS booter","RuView","full OS QEMU",
 "6GB Qwen brain","window manager","start menu search","taskbar","themes/wallpapers",
 "calculator","paint","calendar/clock","event log"]

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def send_json(self, code, obj):
        body = json.dumps(obj, indent=1).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_OPTIONS(self):
        self.send_json(200, {"ok": True})
    def read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(min(n, 1_000_000)) if n else b""
    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/health"):
            return self.send_json(200, {"ok": True, "agent": "backend-agent",
                "does": ["scan", "inspect", "route", "translate"],
                "endpoints": inspect_self(self.headers)["endpoints"]})
        if u.path == "/scan":
            return self.send_json(200, scan())
        if u.path == "/inspect":
            return self.send_json(200, inspect_self(self.headers))
        if u.path == "/route":
            return self.send_json(200, {"routes": {n: {"to": service_url(n), "what": SERVICES[n][2],
                "use": f"/route/{n}/<path>"} for n in SERVICES},
                "note": "allowlist only, OS container services; websocket displays (desktop/terminal) open direct, HTTP routes here"})
        if u.path.startswith("/route/"):
            return self.proxy(u)
        if u.path == "/languages":
            try:
                with urllib.request.urlopen(service_url("translator") + "/languages", timeout=10) as r:
                    return self.send_json(200, json.loads(r.read()))
            except Exception:
                return self.send_json(200, {"languages": ["en", "es", "fr", "de", "it", "pt",
                    "ru", "ar", "fa", "zh", "ja", "ko", "hi"],
                    "note": "translator service down; start: docker compose up translator"})
        if u.path == "/apps" or u.path == "/store":
            return self.send_json(200, apps())
        if u.path == "/settings":
            return self.send_json(200, _load("settings.json", {"theme":"dark","accent":"#4f8cff","wallpaper":"nebula"}))
        if u.path == "/system":
            return self.send_json(200, system_info())
        if u.path == "/security":
            return self.send_json(200, security())
        if u.path == "/features":
            return self.send_json(200, {"count": len(FEATURES), "features": FEATURES})
        if u.path == "/events":
            return self.send_json(200, {"events": EVENTS[-100:]})
        if u.path == "/notes":
            return self.send_json(200, {"notes": _load("notes.json", [])})
        if u.path == "/files":
            try:
                rel = parse_qs(u.query).get("path", [""])[0]
                full = safe_path(rel)
                items = []
                for name in sorted(os.listdir(full)):
                    fp = os.path.join(full, name)
                    items.append({"name": name, "dir": os.path.isdir(fp),
                                  "size": os.path.getsize(fp) if os.path.isfile(fp) else None})
                return self.send_json(200, {"path": rel, "items": items})
            except Exception as e:
                return self.send_json(400, {"error": str(e)})
        if u.path == "/files/read":
            try:
                full = safe_path(parse_qs(u.query).get("path", [""])[0])
                with open(full, "r", errors="replace") as f: content = f.read(200000)
                return self.send_json(200, {"content": content})
            except Exception as e:
                return self.send_json(400, {"error": str(e)})
        return self.send_json(404, {"error": "no such endpoint", "path": u.path})
    def do_POST(self):
        u = urlparse(self.path)
        raw = self.read_body()
        try:
            data = json.loads(raw or b"{}")
        except Exception:
            data = {}
        if u.path == "/inspect":
            return self.send_json(200, {"inspected": {
                "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                "json_keys": sorted(data.keys()) if isinstance(data, dict) else None,
                "content_type": self.headers.get("Content-Type")},
                "self": inspect_self(self.headers)})
        if u.path == "/translate":
            text = str(data.get("text", "")).strip()
            if not text:
                return self.send_json(400, {"error": "send {text, target, source?}"})
            return self.send_json(200, translate(text, data.get("source", "auto"),
                                                 data.get("target", "es")))
        if u.path == "/settings":
            cur = _load("settings.json", {}); cur.update(data); _save("settings.json", cur)
            event("settings", list(data.keys())); return self.send_json(200, cur)
        if u.path in ("/store/install", "/store/uninstall"):
            app = data.get("app"); installed = _load("installed.json", [a["id"] for a in APPS])
            if app not in [a["id"] for a in APPS]:
                return self.send_json(404, {"error": "no such app"})
            if u.path.endswith("install") and app not in installed: installed.append(app)
            if u.path.endswith("uninstall") and app in installed: installed.remove(app)
            _save("installed.json", installed); event("store", u.path + " " + str(app))
            svc = [a for a in APPS if a["id"] == app][0]["service"]
            return self.send_json(200, {"installed": installed,
                "start": f"docker compose up {svc}" if u.path.endswith("install") else f"docker compose stop {svc}"})
        if u.path == "/files/write":
            try:
                full = safe_path(data.get("path", ""))
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w") as f: f.write(str(data.get("content", ""))[:500000])
                event("files", "write " + str(data.get("path")))
                return self.send_json(200, {"ok": True, "path": data.get("path")})
            except Exception as e:
                return self.send_json(400, {"error": str(e)})
        if u.path == "/files/mkdir":
            try:
                os.makedirs(safe_path(data.get("path", "")), exist_ok=True)
                return self.send_json(200, {"ok": True})
            except Exception as e:
                return self.send_json(400, {"error": str(e)})
        if u.path == "/files/delete":
            try:
                full = safe_path(data.get("path", ""))
                if os.path.isdir(full): shutil.rmtree(full)
                elif os.path.exists(full): os.remove(full)
                event("files", "delete " + str(data.get("path")))
                return self.send_json(200, {"ok": True})
            except Exception as e:
                return self.send_json(400, {"error": str(e)})
        if u.path == "/notes":
            notes = _load("notes.json", [])
            note = {"id": uuid.uuid4().hex[:8], "text": str(data.get("text", ""))[:5000],
                    "t": int(time.time())}
            notes.append(note); _save("notes.json", notes)
            return self.send_json(200, {"note": note, "notes": notes})
        if u.path == "/notes/delete":
            notes = [n for n in _load("notes.json", []) if n["id"] != data.get("id")]
            _save("notes.json", notes); return self.send_json(200, {"notes": notes})
        if u.path == "/chat":
            msg = str(data.get("message", "")).strip()
            if not msg: return self.send_json(400, {"error": "send {message}"})
            try:
                body = json.dumps({"messages": [{"role": "user", "content": msg}],
                                   "temperature": 0.7}).encode()
                req = urllib.request.Request(service_url("colet-agent") + "/v1/chat/completions",
                    data=body, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=3) as r:
                    d = json.loads(r.read())
                return self.send_json(200, {"reply": d["choices"][0]["message"]["content"],
                                            "via": "colet-agent Qwen"})
            except Exception as e:
                low = msg.lower()
                if "hello" in low or low.startswith("hi"):
                    reply = "Hello Christopher. Backend agent running; big Qwen brain starts with: docker compose up colet-agent"
                elif "time" in low or "date" in low:
                    reply = time.strftime("%Y-%m-%d %H:%M:%S")
                elif "status" in low or "running" in low:
                    reply = "OS backend running. Big Qwen brain: docker compose up colet-agent"
                else:
                    reply = "Backend agent got it: " + msg + " (big Qwen brain: docker compose up colet-agent)"
                return self.send_json(200, {"reply": reply, "via": "backend-agent fallback", "detail": str(e)})
        if u.path.startswith("/route/"):
            return self.proxy(u, raw)
        return self.send_json(404, {"error": "no such endpoint", "path": u.path})
    def proxy(self, u, raw=None):
        parts = u.path.split("/", 3)  # ['', 'route', name, rest]
        name = parts[2] if len(parts) > 2 else ""
        if name not in SERVICES:
            return self.send_json(403, {"error": "not an OS service, route blocked",
                                        "allowed": sorted(SERVICES)})
        rest = "/" + parts[3] if len(parts) > 3 else "/"
        target = service_url(name) + rest + (("?" + u.query) if u.query else "")
        headers = {k: v for k, v in self.headers.items()
                   if k.lower() not in ("host", "connection", "content-length")}
        req = urllib.request.Request(target, data=raw if raw else None,
                                     headers=headers, method=self.command)
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                body, code, ctype = r.read(), r.status, r.headers.get("Content-Type", "text/plain")
        except urllib.error.HTTPError as e:
            body, code, ctype = e.read(), e.code, e.headers.get("Content-Type", "text/plain")
        except Exception as e:
            return self.send_json(502, {"error": f"{name} not reachable", "detail": str(e),
                "fix": f"docker compose up {name}"})
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("X-Routed-By", "backend-agent")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8090"))
    print(f"backend-agent scan/inspect/route/translate on :{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
