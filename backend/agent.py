"""IAM-authenticated AgentCore HTTP runtime for StudioMaker model operations."""
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Literal

from studiomaker import models
from studiomaker.director import VideoPlan
from studiomaker.storyboard import Storyboard

app = FastAPI()
FORMATS = {cls.__name__: cls for cls in (VideoPlan, Storyboard)}


class Invocation(BaseModel):
    model: models.ModelId
    system: str
    messages: list[dict]
    effort: str | None = None
    output_format: Literal["VideoPlan", "Storyboard"] | None = None


@app.get("/ping")
def ping():
    return {"status": "Healthy"}


@app.post("/invocations")
def invoke(request: Invocation):
    provider = models.provider(request.model)
    args = request.model_dump(exclude={"model", "output_format"})
    try:
        if request.output_format:
            result = provider.parse(**args, output_format=FORMATS[request.output_format])
        else:
            result = provider.complete(**args)
        return {"result": result}
    except models.ModelError as exc:
        return {"error": str(exc)}
