"""Plan a complete video from free-form requirements, without a template."""
import json

from pydantic import BaseModel, Field, model_validator

from . import catalog, drama, figures, models
from .series import Actor
from .store import OutputSettings, RenderSettings
from .storyboard import REALISTIC_PROMPT, SYSTEM_PROMPT, Storyboard


class AutomaticRequest(BaseModel):
    idea: str = Field(min_length=2, max_length=4000)
    output: OutputSettings = Field(default_factory=OutputSettings)

    @model_validator(mode="after")
    def meaningful_idea(self):
        self.idea = self.idea.strip()
        if len(self.idea) < 2:
            raise ValueError("请写下至少两个字的视频要求")
        return self


class VideoPlan(BaseModel):
    storyboard: Storyboard
    style_id: str
    narration: bool
    voice: str = Field(description="An exact voice ID from the voice catalog, matching the video language")
    speech_rate: int = Field(ge=70, le=140)
    subtitles: bool

    @model_validator(mode="after")
    def validate_plan(self):
        sb = self.storyboard
        if not 1 <= len(sb.shots) <= 12:
            raise ValueError("视频需要 1–12 个镜头")
        if not sb.title.strip() or not sb.design.strip() or not sb.storyline.strip():
            raise ValueError("视频方案缺少标题、故事线或设计规范")
        if self.style_id not in catalog.STYLE_BY_ID:
            raise ValueError("视频方案选择了未知风格")
        drama.settle_sound(sb)
        if sb.kind == "drama":
            drama.settle(sb)
            sb.style_id, self.narration, self.voice, self.subtitles = self.style_id, True, "auto", self.subtitles
            return self
        if catalog.is_puppet(self.style_id):
            sb.places = sb.places[:3]
            if not sb.places:
                raise ValueError("视频方案缺少场景")
            drama.check_ids([p.id for p in sb.places], "场景")
            for shot in sb.shots:
                shot.place = shot.place if shot.place in {p.id for p in sb.places} else sb.places[0].id
        else:
            sb.characters, sb.places = [], []
        voices = [v for v in catalog.VOICES if v["language"] == sb.language]
        if not voices:
            raise ValueError("视频方案选择了暂不支持的语言")
        # Match the actual available voice, even when the model asks for an unavailable gender.
        voice = next((v for v in voices if v["id"] == (catalog.find_voice(self.voice) or {}).get("id")), None)
        voice = voice or next((v for v in voices if v["gender"] == sb.voice_gender), voices[0])
        self.voice, sb.voice_gender = voice["id"], voice["gender"]
        sb.style_id = self.style_id
        for shot in sb.shots:
            if not shot.scene.strip() or (self.narration and not shot.narration.strip()):
                raise ValueError("视频方案包含空白镜头或旁白")
            if not self.narration:
                shot.narration = ""
            shot.lines = []
            shot.seconds = min(15.0, max(3.0, shot.seconds))
        return self


DIRECTOR_PROMPT = """
You also own the complete production plan. The user supplies free-form requirements, possibly
including notes or a long script. Do not ask follow-up questions: organize the material, choose
a narrative arc, then write all the shots, narration, and a consistent design system.

Respect explicit requests in the requirements (language, duration, audience, aspect ratio,
style, tone, narration on/off, voice, speech rate, subtitles, brand facts). Infer sensible
defaults for missing information. Default to 30-60 seconds, 4-8 shots, narration and subtitles
on. For narration OFF, put the exact message on screen and set narration to "" in every shot;
use 3-15 seconds per shot, and keep total silent-video duration within 180 seconds.
For narration ON, budget words/characters for the requested duration AND the speech rate,
allowing about one second of padding per shot. Duration is approximate, not a guarantee.
Summarize long material into at most 12 shots. Include the story arc in storyboard.storyline.

Choose one style_id from the supplied catalog; incorporate its direction into storyboard.design.
Choose a supported language and matching voice ID; cast the voice whose description
best suits the content and audience, and put the same ID in storyboard.voice.
If the user requests an unsupported voice/language, use the closest supported language/voice
and state the adaptation briefly in storyline. Prefer the input language when unspecified.
Use the full input as source material, preserving names, numbers and intended meaning.
For fictional stories invent coherent characters and events. For factual/commercial content,
do not invent evidence, testimonials, statistics, sources, prices, addresses or URLs.
Missing business details can be omitted. Do not claim to have researched current facts.
The output resolution, frame rate and production quality are fixed by output settings.
"""


REALISTIC_CHOICE = """
Choose style_id "realistic" only when the requirements ask for a realistic, live-action, photographic, cinematic or
3D-rendered look (真实、写实、实拍、电影感、3D 建模); it takes far longer to produce.""" + REALISTIC_PROMPT


REALISTIC_REQUIRED = """
The user has chosen the realistic look for this video: use style_id "realistic".""" + REALISTIC_PROMPT

ANIMATION_REQUIRED = """
The user has chosen 2D animation for this video. If the requirements mention a realistic, live-action or 3D look,
use the closest of the supplied styles."""


ACTORS_REQUIRED = """
The user has cast 3D characters from the library (actors in the input) for this video. It is an animated 3D film in which they appear; the rules above about code-drawn graphics, typography and layouts do not apply.
- Use exactly these people in storyboard.characters with the same id, name, gender, voice and look; add at most one more only if the material needs it. At least one of them is on screen in every shot.
- places: one to three sets, each with an id and look (English, 80-150 words): what stands where from left to right, colours of walls, floor and furniture, light sources, recurring props and signs with their
  exact lettering. Every shot names its place.
- scene (English, 50-100 words): time of day, framing (close, medium, full), who is where and does what, expression and gaze, the one action that matters. They can talk, change expression, look around, point, wave, think,
  hold something, walk. No fights, embraces, complicated hand work or crowds. Things that are explained are shown as objects on the set, large and clear, not as charts or on-screen text.
- 4-8 shots of 4-9 seconds. With kind "narrated" the narrator explains or tells while they act and react; nobody on screen speaks. With kind "drama" they speak for themselves.
- design describes the look of the 3D film in the given style: palette with hex colours, light, mood, lenses."""


VOICE_REQUIRED = """
The user has chosen the narrator voice {id}, which speaks {language}: write the title, narration and on-screen text in
that language and use this voice."""


def plan_video(idea: str, settings: RenderSettings, actors: list[Actor] = ()) -> tuple[Storyboard, RenderSettings]:
    realistic = [s for s in catalog.STYLES if s.renderer == "blender"]
    animated = [s for s in catalog.STYLES if s.renderer != "blender"]
    if not realistic:      # this site has no GPU renderer
        styles, choice = animated, ""
    else:
        styles, choice = {"auto": (catalog.STYLES, REALISTIC_CHOICE), "realistic": (realistic, REALISTIC_REQUIRED),
                          "animation": (animated, ANIMATION_REQUIRED)}[settings.look]
    context = {
        "requirements": idea,
        "output": {key: getattr(settings, key) for key in ("resolution", "fps", "quality")},
        "styles": [s.model_dump() for s in styles],
    }
    voices = catalog.CASTING
    chosen = catalog.find_voice(settings.voice) if settings.kind != "drama" else None      # characters have their own
    if settings.kind == "drama":       # characters are drawn, never path-traced
        styles, choice = animated, drama.REQUIRED + drama.prompt() + "\n" + drama.STYLE_HINT
    elif settings.kind == "auto" and settings.look != "realistic" and not chosen:
        choice += drama.CHOICE + drama.prompt() + "\n" + drama.STYLE_HINT
    else:
        choice += '\nThis is not a short drama: storyboard.kind is "narrated".'
    if actors:
        styles = [catalog.STYLE_BY_ID[actors[0].style_id]]
        choice = ACTORS_REQUIRED + {"drama": drama.REQUIRED + drama.prompt(), "narrated": '\nThis is not a short drama: storyboard.kind is "narrated".'}.get(settings.kind, drama.CHOICE + drama.prompt())
        context |= {"actors": figures.describe(actors), "styles": [s.model_dump() for s in styles]}
    if chosen:
        voices = [chosen]
        choice += VOICE_REQUIRED.format(**voices[0])
    context["voices"] = catalog.describe_voices(voices)
    if settings.kind == "drama" or "SHORT DRAMA" in choice:
        context["character_voices"] = catalog.describe_voices([v for v in catalog.VOICES if v.get("role")])
    plan = models.provider(settings.model).parse(
        system=SYSTEM_PROMPT + DIRECTOR_PROMPT + choice,
        messages=[{"role": "user", "content": json.dumps(context, ensure_ascii=False)}],
        output_format=VideoPlan,
    )
    if actors:
        plan.storyboard.characters = figures.settle(plan.storyboard.characters, actors)
        if plan.storyboard.kind == "drama":
            drama.settle(plan.storyboard)
    allowed = styles if actors or plan.storyboard.kind != "drama" else animated
    if plan.style_id not in {s.id for s in allowed}:     # the user's choice decides cost and time, so enforce it
        plan.style_id = plan.storyboard.style_id = allowed[0].id
    if settings.kind == "drama" and plan.storyboard.kind != "drama":
        raise models.ModelError("没有写出可用的短剧剧本，请重试")
    resolved = settings.model_copy(update={
        "narration": plan.narration,
        "kind": plan.storyboard.kind,
        "voice": chosen["id"] if chosen and chosen["language"] == plan.storyboard.language else plan.voice,
        "speech_rate": plan.speech_rate, "subtitles": plan.subtitles,
    })
    return plan.storyboard, resolved
