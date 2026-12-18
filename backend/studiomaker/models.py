"""Bedrock model choices shared by the API, saved jobs and worker."""
from enum import Enum

from . import config


class ModelId(str, Enum):
    CLAUDE = "anthropic.claude-opus-5-5"
    ASTRA = "openai.gpt-6.3-astra"


MODELS = [
    {"id": ModelId.CLAUDE, "name": "Claude Opus 5.5"},
    {"id": ModelId.ASTRA, "name": "GPT-6.3 Astra"},
]


class ModelError(RuntimeError):
    pass


def provider(model: ModelId):
    if config.AGENT_RUNTIME_ARN:
        from .remote import RemoteModel
        return RemoteModel(model)
    # Keep SDK initialization local to the selected provider.
    if model == ModelId.CLAUDE:
        from . import claude
        return claude
    if model == ModelId.ASTRA:
        from . import astra
        return astra
    raise ValueError(f"Unknown model: {model}")
