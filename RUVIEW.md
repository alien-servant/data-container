# Real RuView in Data Container
Real repo https://github.com/ruvnet/RuView — image `ruvnet/wifi-densepose:latest`
Live instructions https://alien-servant.github.io/data-container/ruview.html
Sealed https://alien-servant.github.io/data-container/sealed.html
```bash
git clone https://github.com/alien-servant/data-container.git && cd data-container
export RUVIEW_API_TOKEN=$(openssl rand -hex 32)
docker compose up
# RuView http://127.0.0.1:3000  sealed http://127.0.0.1:8080/sealed.html
```
Real ESP32: `CSI_SOURCE=esp32 RUVIEW_UDP_ALLOW=<node-ip-or-cidr> docker compose up`
No ESP32-S3 = simulated demo. Real sensing own WiFi only. Token required, container exits without it.
