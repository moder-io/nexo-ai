FROM docker.io/library/node:22-bookworm-slim AS ui
WORKDIR /app/web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build
FROM docker.io/library/python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY nexo/ nexo/
COPY --from=ui /app/web/dist web/dist
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn","nexo.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
