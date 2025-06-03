# === Base Image with Python + UV ===
FROM python:3.11-slim

# === Install system deps ===
RUN apt-get update && apt-get install -y \
    curl \
    unzip \
    build-essential \
    chromium \
    chromium-driver \
    && rm -rf /var/lib/apt/lists/*

# === Install UV and project dependencies ===
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
RUN uv pip compile --generate-hashes pyproject.toml > requirements.txt && \
    uv pip install -r requirements.txt && \
    rm -f requirements.txt

# === Set environment variables ===
ENV PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1 \
    CHROME_BIN=/usr/bin/chromium \
    PATH="/root/.local/bin:$PATH"

# === Set Workdir ===
WORKDIR /advocare-dashboard

# === Copy project files ===
COPY . .

# === Streamlit specific ===
EXPOSE 8501

# === Entrypoint ===
CMD ["uv", "run", "streamlit", "run", "app.py"]
