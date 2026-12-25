"""Shared Claude Opus 5.6 client (Amazon Bedrock, Messages API via bedrock-runtime)."""
import time

import anthropic
from anthropic import AnthropicBedrock
from pydantic import ValidationError

from . import config
from .models import ModelError

client = AnthropicBedrock(aws_region=config.CLAUDE_REGION)

# Bedrock has no server-side refusal fallback, and the SDK's fallback middleware cannot read
# bedrock-runtime event streams, so declined requests are re-sent to the fallback model here.
MODELS = (config.CLAUDE_MODEL, config.CLAUDE_FALLBACK_MODEL)


class ClaudeError(ModelError):
    pass


def _check(response) -> None:
    if response.stop_reason == "refusal":
        raise ClaudeError("The request was declined by the model's safety policy; please rephrase it")
    if response.stop_reason == "max_tokens":
        raise ClaudeError("Claude's output was cut off (max_tokens)")


def _wrap(e: Exception) -> ClaudeError:
    if isinstance(e, anthropic.RateLimitError):
        return ClaudeError("Claude is rate limited, please retry shortly")
    if isinstance(e, anthropic.APIStatusError):
        return ClaudeError(f"Claude API error {e.status_code}: {e.message}")
    if isinstance(e, anthropic.APIConnectionError):
        return ClaudeError("Could not reach Amazon Bedrock")
    return ClaudeError(str(e))


def parse(*, system, messages, output_format, effort: str | None = None, max_tokens: int = 16000):
    """Structured output: returns a validated instance of output_format."""
    for model in MODELS:
        try:
            response = client.beta.messages.parse(
                model=model,
                max_tokens=max_tokens,
                thinking={"type": "adaptive"},
                output_config={"effort": effort or config.CLAUDE_EFFORT},
                system=system,
                messages=messages,
                output_format=output_format,
            )
        except anthropic.APIError as e:
            raise _wrap(e) from e
        except ValidationError as e:  # a refusal or max_tokens can cut the JSON short
            if model != MODELS[-1]:
                continue
            raise ClaudeError("Claude returned incomplete structured output") from e
        if response.stop_reason != "refusal":
            break
    _check(response)
    if response.parsed_output is None:
        raise ClaudeError("Claude returned no structured output")
    return response.parsed_output


# Errors that Bedrock and the Messages API report inside a stream that began with status 200
TRANSIENT = {"api_error", "overloaded_error", "internalServerException", "serviceUnavailableException", "throttlingException",
             "modelStreamErrorException", "modelTimeoutException"}


def _retryable(e: anthropic.APIError) -> bool:
    """Transient failures, including errors that arrive mid-stream after a 200 response."""
    if isinstance(e, (anthropic.APIConnectionError, anthropic.RateLimitError, anthropic.InternalServerError)):
        return True
    if isinstance(e, anthropic.APIStatusError):
        body = e.body if isinstance(e.body, dict) else {}
        kind = (body.get("error") or {}).get("type") if isinstance(body.get("error"), dict) else body.get("type")
        return e.status_code >= 500 or kind in TRANSIENT
    return False


def _stream(model: str, *, attempts: int, **params):
    for attempt in range(attempts):
        try:
            with client.beta.messages.stream(model=model, **params) as stream:
                return stream.get_final_message()
        except anthropic.APIError as e:
            if attempt + 1 < attempts and _retryable(e):
                time.sleep(10 * (attempt + 1))
                continue
            raise _wrap(e) from e


def complete(*, system, messages, effort: str | None = None, max_tokens: int = 128000, attempts: int = 3):
    """Streamed completion for long outputs such as full HTML documents.

    Returns (text, content): append `content` unchanged as the assistant turn when continuing
    the conversation, so thinking blocks are replayed exactly as produced.
    """
    for model in MODELS:
        response = _stream(
            model,
            attempts=attempts,
            max_tokens=max_tokens,
            thinking={"type": "adaptive"},
            output_config={"effort": effort or config.CLAUDE_EFFORT},
            system=system,
            messages=messages,
        )
        if response.stop_reason != "refusal":
            break
    _check(response)
    text = "".join(b.text for b in response.content if b.type == "text")
    return text, [b.model_dump(exclude_none=True) for b in response.content]
