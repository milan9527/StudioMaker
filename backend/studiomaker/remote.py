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


class RemoteModel:
    def __init__(self, model: ModelId):
        self.model = model

    def _invoke(self, **kwargs):
        try:
            response = runtime.invoke_agent_runtime(
                agentRuntimeArn=config.AGENT_RUNTIME_ARN,
                runtimeSessionId=str(uuid.uuid4()), contentType="application/json",
                accept="application/json", payload=json.dumps(dict(model=self.model, **kwargs)).encode())
            body = json.loads(response["response"].read())
        except (BotoCoreError, ClientError, ValueError) as exc:
            raise ModelError(f"AgentCore 请求失败：{exc}") from exc
        if "error" in body:
            raise ModelError(body["error"])
        return body["result"]

    def parse(self, *, output_format, **kwargs):
        return output_format.model_validate(self._invoke(output_format=output_format.__name__, **kwargs))

    def complete(self, **kwargs):
        text, content = self._invoke(**kwargs)
        return text, content
