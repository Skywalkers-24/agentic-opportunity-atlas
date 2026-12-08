# Everything runs in Docker (no Python on the host): the dashboard, the tests and the static build.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
