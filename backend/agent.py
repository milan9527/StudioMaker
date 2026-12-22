"""IAM-authenticated AgentCore HTTP runtime for StudioMaker model operations."""
import asyncio
import logging
from typing import Literal

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from studiomaker import models
from studiomaker.director import VideoPlan
from studiomaker.storyboard import Storyboard

app = FastAPI()
FORMATS = {cls.__name__: cls for cls in (VideoPlan, Storyboard)}
HEARTBEAT_SECONDS = 10
_active: set[asyncio.Task] = set()


class Invocation(BaseModel):
    model: models.ModelId
    system: str
    messages: list[dict]
    effort: str | None = None
    output_format: Literal["VideoPlan", "Storyboard"] | None = None
    stream: bool = False


@app.get("/ping")
async def ping():
    return {"status": "HealthyBusy" if _active else "Healthy"}


def _run(request: Invocation):
    args = request.model_dump(exclude={"model", "output_format", "stream"})
    try:
        provider = models.provider(request.model)
        if request.output_format:
            result = provider.parse(**args, output_format=FORMATS[request.output_format])
        else:
            result = provider.complete(**args)
        return {"result": result}
    except models.ModelError as exc:
        return {"error": str(exc)}
    except Exception as exc:
        logging.error("Model invocation failed (%s): %s", request.model, type(exc).__name__)
        return {"error": "模型执行异常，请稍后重试"}


async def _events(task: asyncio.Task):
    # Start the HTTP response immediately, even during long reasoning phases.
    while not task.done():
        yield b": keep-alive\n\n"
        await asyncio.wait({task}, timeout=HEARTBEAT_SECONDS)
    yield b"data: " + JSONResponse(jsonable_encoder(task.result())).body + b"\n\n"


@app.post("/invocations")
async def invoke(request: Invocation):
    task = asyncio.create_task(asyncio.to_thread(_run, request))
    _active.add(task)
    task.add_done_callback(_active.discard)
    if request.stream:
        return StreamingResponse(_events(task), media_type="text/event-stream")
    return await task
