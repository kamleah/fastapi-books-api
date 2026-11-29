# Backend image (FastAPI). Also reused by the `outbox-worker` and `db-init` services.
# Build:  docker compose build api
# Small official Python image.
FROM python:3.13-slim

WORKDIR /app

# Node.js is needed because the MCP Inspector (ports 6274/6275) is started with npx.
# Install Node.js 22, npm and npx
RUN apt-get update && apt-get install -y \
    curl \
    ca-certificates \
    gnupg \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key \
       | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main" \
       > /etc/apt/sources.list.d/nodesource.list \
    && apt-get update \
    && apt-get install -y nodejs \
    && node --version \
    && npm --version \
    && npx --version \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
# Copy requirements first: Docker caches this layer, so dependencies are only
# reinstalled when requirements.txt changes (much faster rebuilds).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./alembic.ini
COPY scripts ./scripts

# Documentation only: the API listens on 8000.
EXPOSE 8000

# Production-safe start command. docker-compose.yml overrides it with --reload for development.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
