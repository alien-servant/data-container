FROM ruvnet/wifi-densepose:latest AS native
FROM python:3.12-slim-bookworm
WORKDIR /orbit
COPY --from=native /app/sensing-server ./sensing-server
COPY container.py index.html amsat.html LICENSE ./
ENV BIND=0.0.0.0
USER 65534:65534
EXPOSE 8787
CMD ["python","-B","container.py"]
