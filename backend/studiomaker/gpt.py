"""GPT Astra client (Amazon Bedrock Converse API). Same interface as claude.py."""
import base64
import json
import time

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from . import config
from .errors import ModelError

client = boto3.client("bedrock-runtime", region_name=config.GPT_REGION,
                      config=Config(read_timeout=900, retries={"max_attempts": 3, "mode": "standard"}))

_TRANSIENT = {"ThrottlingException", "InternalServerException", "ServiceUnavailableException",
              "ModelStreamErrorException", "ModelTimeoutException", "ModelNotReadyException"}
# Annotations and constraints strict mode may reject; pydantic still enforces them on the reply.
_DROP = {"default", "title", "minimum", "maximum", "minLength", "maxLength"}


def _strict(node):
    """Make a pydantic JSON schema acceptable to strict mode: every field required, no extras."""
    if isinstance(node, list):
        return [_strict(n) for n in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        if key in ("properties", "$defs"):  # keys here are field names, not schema keywords
            out[key] = {name: _strict(sub) for name, sub in value.items()}
        elif key not in _DROP:
            out[key] = _strict(value)
    if "properties" in out:
        out["required"] = list(out["properties"])
        out["additionalProperties"] = False
    return out


def _block(block: dict) -> dict:
    if block["type"] == "text":
        return {"text": block["text"]}
    source = block["source"]
    return {"image": {"format": source["media_type"].split("/")[1],
                      "source": {"bytes": base64.b64decode(source["data"])}}}


def _messages(messages: list) -> list:
    """The app keeps conversations in Claude's format; convert them to Converse's."""
    return [{"role": m["role"],
             "content": [{"text": m["content"]}] if isinstance(m["content"], str)
             else [_block(b) for b in m["content"]]} for m in messages]


def _wrap(e: Exception) -> ModelError:
    if isinstance(e, ClientError):
        error = e.response["Error"]
        if error["Code"] == "ThrottlingException":
            return ModelError("GPT is rate limited, please retry shortly")
        return ModelError(f"GPT API error {error['Code']}: {error['Message']}")
    return ModelError("Could not reach Amazon Bedrock")


def _check(stop_reason: str) -> None:
    if stop_reason == "max_tokens":
        raise ModelError("GPT's output was cut off (max_tokens)")
    if stop_reason != "end_turn":  # content_filtered, guardrail_intervened, ...
        raise ModelError("The request was declined by the model's safety policy; please rephrase it")


def parse(*, system, messages, output_format, effort: str | None = None, max_tokens: int = 16000):
    """Structured output: returns a validated instance of output_format."""
    schema = json.dumps(_strict(output_format.model_json_schema()))
    try:
        response = client.converse(
            modelId=config.GPT_MODEL, system=[{"text": system}], messages=_messages(messages),
            inferenceConfig={"maxTokens": max_tokens},
            outputConfig={"textFormat": {"type": "json_schema", "structure": {
                "jsonSchema": {"name": output_format.__name__, "schema": schema}}}},
            additionalModelRequestFields={"reasoning": {"effort": effort or config.GPT_EFFORT},
                                          "text": {"format": {"strict": True}}},
        )
    except (ClientError, BotoCoreError) as e:
        raise _wrap(e) from e
    _check(response["stopReason"])
    text = "".join(b.get("text", "") for b in response["output"]["message"]["content"])
    try:
        return output_format.model_validate_json(text)
    except ValidationError as e:
        raise ModelError("GPT returned an invalid plan, please retry") from e


def _stream(**params) -> tuple[str, str]:
    text, stop_reason = [], ""
    for event in client.converse_stream(**params)["stream"]:
        if "contentBlockDelta" in event:
            text.append(event["contentBlockDelta"]["delta"].get("text", ""))
        elif "messageStop" in event:
            stop_reason = event["messageStop"]["stopReason"]
    return "".join(text), stop_reason


def _retryable(e: Exception) -> bool:
    if isinstance(e, ClientError):
        code = e.response["Error"]["Code"]  # mid-stream errors use a lowercase first letter
        return code[:1].upper() + code[1:] in _TRANSIENT
    return True  # connection problems


def complete(*, system, messages, effort: str | None = None, max_tokens: int = 128000, attempts: int = 3):
    """Streamed completion. Returns (text, content); append `content` as the assistant turn."""
    for attempt in range(attempts):
        try:
            text, stop_reason = _stream(
                modelId=config.GPT_MODEL, system=[{"text": system}], messages=_messages(messages),
                inferenceConfig={"maxTokens": max_tokens},
                additionalModelRequestFields={"reasoning": {"effort": effort or config.GPT_EFFORT}},
            )
            break
        except (ClientError, BotoCoreError) as e:
            if attempt + 1 < attempts and _retryable(e):
                time.sleep(10 * (attempt + 1))
                continue
            raise _wrap(e) from e
    _check(stop_reason)
    return text, [{"type": "text", "text": text}]
