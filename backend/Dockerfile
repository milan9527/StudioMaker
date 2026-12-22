FROM public.ecr.aws/docker/library/python:3.12-slim

# CJK + emoji fonts for animations and burned-in subtitles; libatomic1 for Playwright's Node; ffmpeg ships with imageio-ffmpeg
RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-noto-cjk fonts-noto-color-emoji fontconfig libatomic1 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Headless Chromium for rendering model-written HTML animations
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/*

COPY studiomaker ./studiomaker
COPY app.py worker.py ./

RUN useradd --create-home --uid 1000 app && mkdir -p /tmp/studiomaker && chown app /tmp/studiomaker
USER app
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
# API by default; the worker service overrides the command with ["python", "worker.py"]
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--timeout-keep-alive", "75"]
