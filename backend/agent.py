#!/usr/bin/env python3
"""Backend agent for the container OS: scan, inspect, route, translate.

Stdlib only. Localhost-published by compose (127.0.0.1:8090).
Routing is allowlist-only to the OS's own container services — no open proxy.
Inspect never returns secret-looking env values.
"""
import hashlib, json, os, platform, socket, sys, urllib.request, urllib.error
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
