"""Runtime configuration, overridable via environment variables."""
import os
from pathlib import Path

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

# Bedrock models
AGENT_RUNTIME_ARN = os.getenv("AGENT_RUNTIME_ARN", "")
CLAUDE_REGION = os.getenv("CLAUDE_REGION", "us-east-1")
ASTRA_REGION = os.getenv("ASTRA_REGION", CLAUDE_REGION)
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "us.anthropic.claude-opus-5-6")
CLAUDE_FALLBACK_MODEL = os.getenv("CLAUDE_FALLBACK_MODEL", "us.anthropic.claude-opus-5")  # when declined
CLAUDE_EFFORT = os.getenv("CLAUDE_EFFORT", "high")

# Shot animation (the model writes HTML, headless Chromium renders it)
MAX_PARALLEL_SHOTS = int(os.getenv("MAX_PARALLEL_SHOTS", "4"))
MAX_FIX_ATTEMPTS = int(os.getenv("MAX_FIX_ATTEMPTS", "2"))      # render errors sent back to the model
MIN_SHOT_SECONDS = 3.0

# Text-to-speech
POLLY_REGION = os.getenv("POLLY_REGION", "us-east-1")

# Shared state (DynamoDB, SQS and S3)
JOBS_TABLE = os.getenv("JOBS_TABLE", "studiomaker-jobs")
SERIES_TABLE = os.getenv("SERIES_TABLE", "studiomaker-series")
JOBS_QUEUE_URL = os.getenv("JOBS_QUEUE_URL", "")
# AgentCore runtimes with GPUs for photorealistic (Blender) shots, in order of preference:
# "<runtime ARN>=<capacity provider id>,...". Empty hides that style and its templates.
RENDER_POOLS = [tuple(pool.split("=", 1)) for pool in os.getenv("RENDER_POOLS", "").split(",") if pool]
# The same for the narration service (Qwen3-TTS). Empty leaves all narration to Amazon Polly.
TTS_POOLS = [tuple(pool.split("=", 1)) for pool in os.getenv("TTS_POOLS", "").split(",") if pool]
# 3D characters are modelled on a GPU of its own (infra/lib/gpu-stack.ts) with a queue of its own. Empty hides the character library.
MODEL_QUEUE_URL = os.getenv("MODEL_QUEUE_URL", "")
GPU_RUNTIME_ARN = os.getenv("GPU_RUNTIME_ARN", "")
GPU_SESSION = os.getenv("GPU_SESSION", "")        # the disk with the model weights belongs to this session id
LOCAL_GPU = os.getenv("LOCAL_GPU") == "1"         # set on that GPU: Blender runs in this very container instead of a render pool
UNTIL_EMPTY = os.getenv("UNTIL_EMPTY") == "1"     # set there too: the worker ends when the queue is empty, so that the instance can go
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
