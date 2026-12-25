# God's Eye View — real one, in Data Container

Real repo: https://github.com/bilawalsidhu/gods-eye-view
Official site: https://godseyeview.ai
Live page: https://alien-servant.github.io/data-container/gods-eye.html
Sealed container: https://alien-servant.github.io/data-container/sealed.html

## Run in container
```bash
git clone https://github.com/alien-servant/data-container.git
cd data-container
docker compose up --build gods-eye data-container
```
Open http://127.0.0.1:4173 (God's Eye) and http://127.0.0.1:8080/sealed.html (sealed container).

Original way:
```bash
git clone https://github.com/bilawalsidhu/gods-eye-view.git
cd gods-eye-view
docker compose up
# open http://localhost:4173
```
No API keys needed to start; keys are optional upgrades inside the app.

## How satellites connect — plain
It does NOT talk to satellites. It downloads public TLE orbit lists from CelesTrak,
SGP4 math predicts each satellite's position now, and draws it on the globe.
Real public data. No fake satellite talk.

GitHub Pages only hosts the instructions page; the real app server runs in Docker.
