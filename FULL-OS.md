# Full OS in the container

Live page: https://alien-servant.github.io/data-container/os.html

## In the browser (os.html)
- **Colet OS v3** — full OS, loads in 8 chunks from `os-images/`, unpacks, boots in the tab.
- Test OS, FreeDOS, KolibriOS, Buildroot Linux, OpenBSD — press and boot.
- **Upload any size ISO/IMG** — read in 8 MB chunks with progress.
- **Stream an ISO from a link** — chunked download with progress (site must allow browser streaming/CORS; if not, download then upload).
- **Memory picker** — 64 MB up to 2 GB (browser max).

Plain limit: a browser tab only has your device's RAM, and this in-browser
loader is 32-bit. Being in a container does not give a tab more RAM than the
phone/computer has. 64-bit / big OSes run full-size in QEMU below.

## In the container, any size (QEMU, 64-bit)
Android-x86 9.0-r2 (921 MB) by default:

    docker compose up full-os
    # open http://127.0.0.1:8006

Linux full (Debian): get an ISO link from https://www.debian.org/distrib/netinst then:

    FULL_OS_ISO=<debian-iso-link> docker compose up full-os

Bigger machine: `FULL_OS_RAM=8G FULL_OS_CPUS=4 FULL_OS_DISK=32G docker compose up full-os`
Needs `/dev/kvm` on the host for speed; without it QEMU still runs, slower.
The host computer's RAM/disk is the real limit here — that is what makes
"no matter how big" true in the container, not in a browser tab.

## Massive Colet: Colet OS v3 + 6GB Qwen agent
Colet OS v3 boots in the browser (button on os.html) and in QEMU.
Its big brain beside it: Qwen2.5-7B-Instruct Q6_K, 6.25 GB model file:

    docker compose up colet-agent
    # open http://127.0.0.1:8082  (first start downloads the 6GB model)

Big memory: 12 GB limit for the agent, full-os defaults to 8 GB RAM.
Host wants 16 GB RAM best. Plain limit: the 6GB model cannot live inside
a browser tab — it lives in the container on the host, Colet OS talks to it.
Model: https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF/resolve/main/Qwen2.5-7B-Instruct-Q6_K.gguf

HF model as the OS brain: Qwen2.5-7B-Instruct is installed as Colet OS v3's
kernel/agent (colet-agent service). If a Hugging Face token is needed, set it
inside the host/container only: `HF_TOKEN=<token> docker compose up colet-agent`
or type `hf-token <paste>` inside Colet OS itself. Never paste it in chat.

## Full desktop OS — display, browser, terminal, firewall
Ubuntu XFCE desktop in the container (display + Firefox browser + terminal + files),
plus a separate web terminal:

    docker compose up desktop terminal
    # desktop display: http://127.0.0.1:3002   terminal: http://127.0.0.1:7681

Or press the Desktop / Terminal buttons on os.html — they frame those local
addresses. Localhost-only: ports bind 127.0.0.1, never publish them to the
internet (the desktop has passwordless sudo inside).

Firewall ON (block internet for desktop + terminal, internal network):

    docker compose -f docker-compose.yml -f docker-compose.firewall.yml up desktop terminal

The firewall controls on os.html generate these rules (block internet,
localhost-only, read-only terminal, allowed ports + host nftables lines).
Plain limit: a web page cannot change the host firewall by itself — the
container/compose file enforces it when started that way. With internet
blocked, the browser inside the desktop has no internet either; that is the
firewall doing its job. Turn it off by starting without the firewall file.
