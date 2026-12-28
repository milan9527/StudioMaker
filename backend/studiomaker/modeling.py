"""The GPU that models 3D characters (infra/lib/gpu-stack.ts). Jobs wait in a queue of its own; a call to the AgentCore session starts the instance, which works
through the queue and goes 15 minutes after the last job."""
import json
import logging
import threading
import time

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from . import config

log = logging.getLogger("modeling")
_sqs = boto3.client("sqs", region_name=config.AWS_REGION)
# The answer comes at once when the GPU is up. A call that meets an instance on its way out is never answered, so it is made again after a minute.
_core = boto3.client("bedrock-agentcore", region_name=config.AWS_REGION, config=Config(connect_timeout=20, read_timeout=60, retries={"total_max_attempts": 1}))
PATIENCE = 6 * 3600          # how long to keep asking for a GPU when none is free
PAUSE = 30
HOPELESS = {"ValidationException", "AccessDeniedException", "ResourceNotFoundException"}
_calling = threading.Lock()
_last = 0.0


def submit(message: dict) -> None:
    _sqs.send_message(QueueUrl=config.MODEL_QUEUE_URL, MessageBody=json.dumps(message))
    wake(force=True)


def wake(force: bool = False) -> None:
    """Have the GPU look into the queue. Also called whenever somebody looks at a waiting job, in case an earlier call was lost. A start takes minutes, so nobody waits for it."""
    global _last
    if not config.GPU_RUNTIME_ARN or (not force and time.time() - _last < PAUSE) or not _calling.acquire(blocking=False):
        return
    _last = time.time()
    threading.Thread(target=_call, daemon=True).start()


def _call() -> None:
    try:
        until = time.time() + PATIENCE
        while True:
            try:
                _core.invoke_agent_runtime(agentRuntimeArn=config.GPU_RUNTIME_ARN, runtimeSessionId=config.GPU_SESSION, contentType="application/json", accept="application/json",
                                           payload=json.dumps({"op": "queue"}).encode())["response"].read()
                return
            except (ClientError, BotoCoreError) as exc:          # mostly: no GPU free in this zone, or still starting
                log.warning("modelling GPU not started yet: %s", exc)
                if isinstance(exc, ClientError) and exc.response["Error"]["Code"] in HOPELESS or time.time() > until:
                    return
            time.sleep(PAUSE)
    finally:
        _calling.release()
