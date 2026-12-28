# The director's runtime (linux/arm64). Build context: the repository root.
FROM public.ecr.aws/docker/library/python:3.12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-noto-cjk fonts-noto-color-emoji fontconfig libatomic1 git curl jq procps ripgrep util-linux poppler-utils \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY director/requirements.txt /tmp/req/
RUN pip install --no-cache-dir -r /tmp/req/requirements.txt
COPY backend/requirements.txt /tmp/req/backend.txt
RUN pip install --no-cache-dir -r /tmp/req/backend.txt
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN playwright install --with-deps --only-shell chromium && chmod -R a+rX /ms-playwright && rm -rf /var/lib/apt/lists/*
COPY backend/studiomaker ./studiomaker
COPY director/agent ./agent
COPY director/workspace ./workspace
RUN chmod -R a+rX /app && chmod 755 workspace/.claude/bin/*
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app/agent
EXPOSE 8080
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080", "--loop", "asyncio"]
