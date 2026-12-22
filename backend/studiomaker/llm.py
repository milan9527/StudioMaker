"""Route model calls to the model the user picked for the video."""
from typing import Literal

from . import claude, config, gpt

ModelId = Literal["claude", "gpt"]
DEFAULT_MODEL: ModelId = "claude"
MODELS = [
    {"id": "claude", "name": config.CLAUDE_NAME},
    {"id": "gpt", "name": config.GPT_NAME},
]
_CLIENTS = {"claude": claude, "gpt": gpt}


def parse(model: ModelId, **params):
    return _CLIENTS[model].parse(**params)


def complete(model: ModelId, **params):
    return _CLIENTS[model].complete(**params)
