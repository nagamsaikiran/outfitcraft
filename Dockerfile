# Builds the website into plain files, and serves them with the API.

FROM node:24-slim AS website
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
# Public settings, which become part of the website.
ARG WEB_ADDRESS NEXT_PUBLIC_GOOGLE_ANALYTICS_ID NEXT_PUBLIC_CLARITY_ID
RUN NEXT_PUBLIC_SITE_URL=$WEB_ADDRESS npm run build

FROM python:3.13-slim
RUN pip install --no-cache-dir uv
WORKDIR /app/api
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
COPY api/pyproject.toml api/uv.lock ./
RUN uv sync --locked --no-dev
ENV PATH=/app/api/.venv/bin:$PATH
# The model that finds clothing in photos changes rarely, so it has its own layer.
COPY api/app/__init__.py api/app/models.py api/app/storage.py api/app/cutout.py app/
RUN python -m app.cutout
COPY api/app app
COPY api/migrations migrations
COPY --from=website /web/out /app/web/out

# Big blocks of memory go back to the system right after use.
ENV MALLOC_ARENA_MAX=2 MALLOC_TRIM_THRESHOLD_=100000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"]
