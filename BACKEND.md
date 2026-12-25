# Backend agent — scan, inspect, route, translate

Everything in the OS has a backend agent in front of it.

    docker compose up backend-agent translator
    # agent: http://127.0.0.1:8090   (localhost-only)

- **Scan** `GET /scan` — probes every OS service (desktop, terminal, RuView,
  colet-agent, full-os, data-container, os, translator): DNS, TCP, HTTP, up/down.
- **Inspect** `GET /inspect` — agent/OS info, routes, request headers; secret
  env values are hidden. `POST /inspect` — inspect any JSON body (size, SHA-256, keys).
- **Route** `GET /route` — the route table. `/route/<service>/<path>` proxies to
  that OS service. Allowlist only — anything else is blocked (403), no open proxy.
  Websocket displays (desktop/terminal) still open direct on their own ports.
- **Translate** `POST /translate {"text":"hello","target":"es"}` — LibreTranslate
  service first, Colet 6GB Qwen agent as fallback. `GET /languages` lists languages.

Translator (first start downloads language models, needs internet once):

    docker compose up translator    # http://127.0.0.1:5000

Buttons for all of it are on os.html ("Backend agent" section).
Firewall file also puts backend-agent + translator on the internal network —
start translator once with internet first so its models download, then firewall on.

## Colet OS Desktop (desktop.html)
Full OS shell: window manager, Start menu + search, taskbar, 20 apps —
Agent Center, Security Center, Store, Files, Settings, Browser, Terminal,
Desktop Display, Translate, Colet Chat, Notes, System Monitor, Firewall,
OS Booter, RuView, Sealed Vault, Calculator, Paint, Calendar, Features.
Backend endpoints behind it: /apps /store/install /settings /files
/files/read /files/write /security /system /notes /chat /events /features.
Settings/notes/files/installed-apps persist in the agent-data volume.
