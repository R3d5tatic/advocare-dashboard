# === Base Image with Python + UV ===
FROM python:3.11-slim

# === Install system dependencies ===
RUN apt-get update && apt-get install -y \
    curl \
    unzip \
    build-essential \
    chromium \
    chromium-driver \
    && rm -rf /var/lib/apt/lists/*

# === Set environment variables ===
ENV PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    CHROME_BIN=/usr/bin/chromium \
    PATH="/root/.local/bin:$PATH"

# === Install UV ===
RUN curl -LsSf https://astral.sh/uv/install.sh | sh

# === Set working directory ===
WORKDIR /advocare-dashboard

# === Sync only dependencies using BuildKit mounts ===
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    uv sync --locked --no-install-project --no-dev

# === Copy full source code ===
COPY . /advocare-dashboard

# === Install project after dependencies (for optimal caching) ===
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# === Add app venv to PATH ===
ENV PATH="/advocare-dashboard/.venv/bin:$PATH"

# === Streamlit specific ===
EXPOSE 8501

# === Entrypoint and command ===
ENTRYPOINT []
CMD ["uv", "run", "streamlit", "run", "app.py"]
