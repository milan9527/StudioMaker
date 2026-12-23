"""GPU work in AgentCore Runtime: one session is one EC2 GPU instance, booted on first use and terminated by close()."""
import itertools
import json
import logging
import time
import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from . import config

START_TIMEOUT = 2700     # seconds to wait for a GPU instance to boot, or for capacity
FATAL = {"AccessDeniedException", "ValidationException", "ResourceNotFoundException"}
log = logging.getLogger("gpu")
_runtime = boto3.client("bedrock-agentcore", region_name=config.AWS_REGION,
                        config=Config(read_timeout=900, retries={"total_max_attempts": 1}))


class Session:
    """Runs tasks on one GPU instance. Results are exchanged under prefix in the media bucket. Always call close()."""

    def __init__(self, pools: list[tuple[str, str]], name: str, prefix: str, start_timeout: int = START_TIMEOUT):
        self.pools = pools                 # (runtime ARN, capacity provider id), in order of preference
        self.name = f"studiomaker-{name}"[:80]
        self.prefix = prefix
        self.start_timeout = start_timeout
        self.pool: tuple[str, str] | None = None     # the one that had capacity, once an instance runs
        self.session = ""

    def _call(self, pool: tuple[str, str], session: str, payload: dict) -> dict:
        response = _runtime.invoke_agent_runtime(
            agentRuntimeArn=pool[0], runtimeSessionId=session, contentType="application/json",
            accept="application/json", payload=json.dumps(payload).encode())
        return json.loads(response["response"].read())

    def _ensure_started(self) -> None:
        """Boot a GPU instance, going round the pools (and their Availability Zones) while types are sold out."""
        deadline = time.time() + self.start_timeout
        pools = itertools.cycle(self.pools)
        while self.pool is None:
            pool, session = next(pools), f"{self.name}-{uuid.uuid4().hex[:16]}"
            try:
                self._call(pool, session, {"op": "status"})
                self.pool, self.session = pool, session
            except (BotoCoreError, ClientError, ValueError) as exc:
                log.warning("no GPU from %s: %s", pool[1], exc)
                self._release(pool, session)
                if time.time() > deadline or (isinstance(exc, ClientError) and exc.response["Error"]["Code"] in FATAL):
                    raise RuntimeError("GPU 资源暂时紧张，请稍后重试") from exc
                time.sleep(5)

    def _invoke(self, **payload) -> dict:
        self._ensure_started()
        for attempt in range(8):
            try:
                return self._call(self.pool, self.session, payload)
            except (BotoCoreError, ClientError, ValueError) as exc:
                if attempt == 7:
                    raise RuntimeError(f"GPU 服务连接中断，请重试（{exc}）") from exc
                time.sleep(15)

    def run(self, on_progress=None, **task) -> dict:
        task_id = uuid.uuid4().hex
        task = dict(task, op="start", id=task_id, bucket=config.MEDIA_BUCKET, prefix=f"{self.prefix}/{task_id}")
        self._invoke(**task)
        last = time.time()
        while True:
            time.sleep(3)
            state = self._invoke(op="status", id=task_id)
            if state["state"] == "unknown":      # the instance was replaced: start the task again there
                if time.time() - last > START_TIMEOUT:
                    raise RuntimeError("GPU 任务中断，请重试")
                self._invoke(**task)
                continue
            last = time.time()
            if state["state"] == "done":
                return state
            if state["state"] == "failed":
                raise RuntimeError(state["error"])
            if on_progress and state["state"] == "running":
                on_progress(state["percent"])

    @staticmethod
    def _release(pool: tuple[str, str], session: str) -> None:
        try:
            _runtime.delete_capacity_provider_session(capacityProviderId=pool[1], sessionId=session)
        except (BotoCoreError, ClientError) as exc:
            log.warning("could not release GPU session %s: %s", session, exc)

    def close(self) -> None:
        """Terminate the GPU instance now, so it stops billing; the idle timeout is only the safety net."""
        if self.pool:
            self._release(self.pool, self.session)
