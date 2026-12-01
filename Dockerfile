# Trace viewer and CLI in one image. Offline systems work as is; live systems need .env keys.
FROM python:3.12-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --frozen --no-dev --extra llm --extra web --extra ui --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --extra llm --extra web --extra ui

FROM python:3.12-slim-bookworm
RUN useradd --create-home app
WORKDIR /app
COPY --from=build --chown=app:app /app /app
COPY --chown=app:app app ./app
COPY --chown=app:app configs ./configs
COPY --chown=app:app data ./data
COPY --chown=app:app evals ./evals
RUN mkdir -p runs .cache && chown app:app runs .cache
USER app
ENV PATH="/app/.venv/bin:$PATH" STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
EXPOSE 8501
CMD ["streamlit", "run", "app/trace_viewer.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
