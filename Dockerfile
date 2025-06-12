# === Stage 1: Builder with system tools, Chromium, and Python deps ===
FROM python:3.11-slim AS builder

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    unzip \
    build-essential \
    tini \
    && rm -rf /var/lib/apt/lists/*

# Install uv
ENV UV_SYSTEM_PYTHON=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/root/.local/bin:$PATH"
RUN curl -LsSf https://astral.sh/uv/install.sh | sh

# Set working directory
WORKDIR /advocare-dashboard

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Sync dependencies only (no project code yet)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-dev

# Copy full source for app install
COPY . .

# Install full app (prod mode)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# === Stage 2: Final minimal runtime image ===
FROM python:3.11-slim AS final

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    CHROME_BIN=/usr/bin/chromium \
    PATH="/root/.local/bin:/advocare-dashboard/.venv/bin:$PATH"

# Install Chromium only (no build tools)
RUN apt-get update && apt-get install -y \
    chromium \
    chromium-driver \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /advocare-dashboard

# Copy app from builder stage
COPY --from=builder /advocare-dashboard /advocare-dashboard
COPY --from=builder /root/.local /root/.local

# Expose Streamlit port
EXPOSE 8501

# ENTRYPOINT ["/usr/bin/tini", "--"]

# Default run command
CMD ["uv", "run", "streamlit", "run", "app.py"]
