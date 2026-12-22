"""Runtime configuration, overridable via environment variables."""
import os
from pathlib import Path

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

# Claude (storyboard / script writer)
CLAUDE_REGION = os.getenv("CLAUDE_REGION", "us-east-1")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "us.anthropic.claude-opus-5-6")
CLAUDE_FALLBACK_MODEL = os.getenv("CLAUDE_FALLBACK_MODEL", "us.anthropic.claude-opus-5")
CLAUDE_EFFORT = os.getenv("CLAUDE_EFFORT", "high")
CLAUDE_NAME = "Claude Opus 5.6"

# GPT, selectable per video. When changing the version, also update GPT_MODEL in infra (env + IAM).
GPT_REGION = os.getenv("GPT_REGION", "us-east-1")
GPT_MODEL = os.getenv("GPT_MODEL", "us.openai.gpt-6.2-astra")
GPT_EFFORT = os.getenv("GPT_EFFORT", "high")
GPT_NAME = "GPT-6.2 Astra"

# Shot animation (the model writes HTML, headless Chromium renders it)
MAX_PARALLEL_SHOTS = int(os.getenv("MAX_PARALLEL_SHOTS", "4"))
MAX_FIX_ATTEMPTS = int(os.getenv("MAX_FIX_ATTEMPTS", "2"))      # render errors sent back to the model
MIN_SHOT_SECONDS = 3.0

# Text-to-speech
POLLY_REGION = os.getenv("POLLY_REGION", "us-east-1")

# Shared state (provisioned by the CDK stack)
JOBS_TABLE = os.getenv("JOBS_TABLE", "studiomaker-jobs")
JOBS_QUEUE_URL = os.getenv("JOBS_QUEUE_URL", "")
# Finished videos, served by CloudFront under /media/*; resumable segments under work/
MEDIA_BUCKET = os.getenv("MEDIA_BUCKET", "")
MEDIA_URL_PREFIX = "/media"

# User sign-in (Amazon Cognito); empty pool id disables auth for local development
COGNITO_REGION = os.getenv("COGNITO_REGION", AWS_REGION)
COGNITO_USER_POOL_ID = os.getenv("COGNITO_USER_POOL_ID", "")
COGNITO_CLIENT_ID = os.getenv("COGNITO_CLIENT_ID", "")

# Scratch space for rendering
WORK_DIR = Path(os.getenv("WORK_DIR", "/tmp/studiomaker"))
FPS = 24
FONT_NAME = os.getenv("SUBTITLE_FONT", "Noto Sans CJK SC")

RESOLUTIONS = {
    # (aspect_ratio) -> (width, height) at 720p
    "16:9": (1280, 720),
    "9:16": (720, 1280),
    "1:1": (960, 960),
}


def output_size(aspect_ratio: str, resolution: str) -> tuple[int, int]:
    width, height = RESOLUTIONS[aspect_ratio]
    if resolution == "1080p":
        return round(width * 1.5), round(height * 1.5)
    return width, height
