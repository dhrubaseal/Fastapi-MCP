FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY shared/ ./shared/
COPY agents/ ./agents/
COPY gateway/ ./gateway/

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -e .

EXPOSE 8001

CMD ["python", "-m", "agents.orchestrator.server"]
