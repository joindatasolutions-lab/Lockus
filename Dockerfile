FROM node:24-slim AS web
WORKDIR /app
RUN corepack enable
COPY pnpm-workspace.yaml package.json pnpm-lock.yaml ./
COPY frontend/package.json ./frontend/package.json
RUN pnpm install --frozen-lockfile
COPY frontend/ ./frontend/
RUN if [ -f frontend/src/main.tsx ]; then \
        pnpm --filter lockus-web build; \
    else \
        mkdir -p frontend/dist; \
    fi

FROM python:3.14-slim-trixie AS build
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.14-slim-trixie
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY alembic.ini ./alembic.ini
COPY migrations/ ./migrations/
COPY --from=web /app/frontend/dist /app/static
ENV STATIC_DIR=/app/static
ENV PYTHONUNBUFFERED=1
ENV PATH=/app/.venv/bin:$PATH
RUN groupadd --system lockus \
    && useradd --system --gid lockus --no-create-home lockus
USER lockus
EXPOSE 8080
ENV PORT=8080
ENTRYPOINT ["lockus","serve","--host","0.0.0.0"]
