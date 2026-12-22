"""Bedrock model choices shared by the API, saved jobs and worker."""
from enum import Enum

from . import config


class ModelId(str, Enum):
    CLAUDE = "anthropic.claude-opus-5-6"
    ASTRA = "openai.gpt-6.2-astra"

    @classmethod
    def _missing_(cls, value):
        return cls.__members__.get(_ALIASES.get(value))


# IDs in jobs, drafts and app versions from earlier releases; they now run on the current model.
_ALIASES = {
    "anthropic.claude-opus-5-5": "CLAUDE", "claude": "CLAUDE",
    "openai.gpt-6.3-astra": "ASTRA", "gpt": "ASTRA",
}


MODELS = [
    {"id": ModelId.CLAUDE, "name": "Claude Opus 5.6"},
    {"id": ModelId.ASTRA, "name": "GPT-6.2 Astra"},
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
