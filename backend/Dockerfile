FROM python:3.12-alpine
WORKDIR /app
COPY agent.py /app/agent.py
EXPOSE 8090
USER nobody
CMD ["python3", "/app/agent.py"]
