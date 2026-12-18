"""GPT-6.3 Astra through Amazon Bedrock Runtime's Responses API."""
import logging

import openai
from openai.providers import bedrock
from pydantic import ValidationError

from . import config
from .models import ModelError, ModelId

client = openai.OpenAI(provider=bedrock(region=config.ASTRA_REGION, endpoint="runtime"))


def _input(messages: list) -> list:
    """Convert the animator's text and JPEG blocks, excluding Claude cache hints."""
    turns = []
    for message in messages:
        if isinstance(message["content"], str):
            turns.append(message)
            continue
        content = []
        for block in message["content"]:
            if block["type"] == "text":
                content.append({"type": "input_text", "text": block["text"]})
            elif block["type"] == "image":
                source = block["source"]
                content.append({"type": "input_image", "detail": "auto",
                                "image_url": f"data:{source['media_type']};base64,{source['data']}"})
            else:
                raise ModelError("Unsupported content block for GPT-6.3 Astra")
        turns.append({"role": message["role"], "content": content})
    return turns


def _format(output_format) -> dict:
    # Strict structured output requires every field, including those with local defaults.
    schema = output_format.model_json_schema()
    for obj in [schema, *schema.get("$defs", {}).values()]:
        if "properties" in obj:
            obj["additionalProperties"] = False
            obj["required"] = list(obj["properties"])
            for field in obj["properties"].values():
                field.pop("default", None)
    return {"type": "json_schema", "name": output_format.__name__, "strict": True, "schema": schema}


def _generate(system, messages, effort, max_tokens, output_format=None):
    params = dict(model="us." + ModelId.ASTRA.value, instructions=system, input=_input(messages),
                  reasoning={"effort": effort or "high"}, max_output_tokens=max_tokens, store=False)
    try:
        if output_format:
            response = client.responses.create(**params, text={"format": _format(output_format)})
        else:
            with client.responses.stream(**params) as stream:
                response = stream.get_final_response()
    except openai.APIStatusError as exc:
        if exc.status_code in (401, 403):
            logging.warning("Bedrock Runtime denied access: %s", exc.message)
            raise ModelError("Bedrock 拒绝访问 GPT-6.3 Astra，请检查账号的模型访问权限或改选 Claude。") from exc
        raise ModelError(f"GPT-6.3 Astra API error {exc.status_code}: {exc.message}") from exc
    except openai.OpenAIError as exc:
        raise ModelError(f"GPT-6.3 Astra request failed: {exc}") from exc
    if response.status != "completed" or not response.output_text:
        raise ModelError(f"GPT-6.3 Astra 未返回完整内容（{response.status}）")
    return response.output_text


def parse(*, system, messages, output_format, effort=None, max_tokens=16000):
    text = _generate(system, messages, effort, max_tokens, output_format)
    try:
        return output_format.model_validate_json(text)
    except ValidationError as exc:
        raise ModelError("GPT-6.3 Astra 返回的视频方案格式无效，请重试。") from exc


def complete(*, system, messages, effort=None, max_tokens=128000):
    text = _generate(system, messages, effort, max_tokens)
    # Reuse the visible assistant text in follow-up requests without server-side storage.
    return text, text
