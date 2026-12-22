"""Model adapter for ECS. Each independent request has an isolated AgentCore session."""
import json
import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from . import config
from .models import ModelError, ModelId

runtime = boto3.client("bedrock-agentcore", region_name=config.AWS_REGION,
                       config=Config(read_timeout=900, retries={"total_max_attempts": 1}))


def _decode_response(raw: bytes):
    # Older runtimes respond with JSON. Streaming runtimes send one final
    # data event after zero or more SSE comments.
    if raw.lstrip().startswith(b"{"):
        body = json.loads(raw)
    else:
        events = [line[5:] for line in raw.splitlines() if line.startswith(b"data:")]
        if len(events) != 1:
            raise ModelError("AgentCore 响应不完整，请重试")
        body = json.loads(events[0])
    if not isinstance(body, dict) or not ("error" in body or "result" in body):
        raise ModelError("AgentCore 返回格式异常")
    return body


class RemoteModel:
    def __init__(self, model: ModelId):
        self.model = model

    def _invoke(self, **kwargs):
        try:
            response = runtime.invoke_agent_runtime(
                agentRuntimeArn=config.AGENT_RUNTIME_ARN,
                runtimeSessionId=str(uuid.uuid4()), contentType="application/json",
                accept="text/event-stream",
                payload=json.dumps(dict(model=self.model, stream=True, **kwargs)).encode())
            body = _decode_response(response["response"].read())
        except ClientError as exc:
            error = exc.response.get("Error", {})
            message = error.get("Message", "")
            if "Runtime initialization time exceeded" in message:
                raise ModelError("AgentCore 等待模型首次响应超时，请重试") from exc
            raise ModelError(f"AgentCore 请求失败：{message or error.get('Code')}") from exc
        except (BotoCoreError, ValueError) as exc:
            raise ModelError(f"AgentCore 请求失败：{exc}") from exc
        if "error" in body:
            raise ModelError(body["error"])
        return body["result"]

    def parse(self, *, output_format, **kwargs):
        return output_format.model_validate(self._invoke(output_format=output_format.__name__, **kwargs))

    def complete(self, **kwargs):
        text, content = self._invoke(**kwargs)
        return text, content
