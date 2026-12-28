"""The short-drama studio: from an idea to finished episodes, step by step or in one go. Runs in the worker.

  develop   idea -> bible (cast, places, plan of episodes)        write      plan -> script, reviewed and improved once
  draw      candidates for characters and places                  speak      recordings of the lines
  shoot     candidates for shots, scored, the best one chosen     finish     full render of chosen 3D shots, which are stills until then
  audit     checks by machine and model                           assemble   chosen takes -> episode with music and effects
  auto      all of the above
Steps can be repeated for single targets; people may change any choice or text in between.
"""
import hashlib
import json
import logging
import shutil
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
from pydantic import BaseModel

from . import catalog, cast, compose, config, drama, figures, gpu, models, narration, series, soundtrack, studio, studio3d
from .genres import GENRE_BY_ID
from .series import Audit, Bible, Episode, Note, ScriptReview, Series, Take
from .storyboard import SYSTEM_PROMPT, Shot, Storyboard
from .store import RenderSettings

log = logging.getLogger("production")
_s3 = boto3.client("s3", region_name=config.AWS_REGION)
AI_LABEL = "AI 生成"              # rules on micro-dramas require a visible mark
BUDGET = {"standard": 1, "fine": 2, "ultra": 3}      # candidates per target when nobody asks for a number
TAIL = 0.45                       # seconds after the last word of a shot before the cut
REVIEW_FRAMES = 6                 # of a rendered 3D shot, for the reviewers
RETAKE_ROUNDS = {"standard": 1, "fine": 2, "ultra": 2}      # after the final review of an automatic production
PASS_SCORE = 60                   # below this a candidate must be made again
_lock = threading.Lock()

COMPLIANCE = """The content must be suitable for release in mainland China and for a general audience: nothing that harms national security or unity, distorts history,
insults traditional culture, ethnic groups or religions, or harms minors; no gore, sexual content, gambling, drugs, or instructions for crimes; no real
people or brands. Do not build the story on domineering billionaires, rebirth or time travel for revenge, status fantasies, or sugary romance; regulators ask
producers to reduce them. The story and characters must be original, not taken from existing works."""

DEVELOP_PROMPT = """You are the head writer of a studio for animated short dramas. From an idea you develop the bible of a series: everything that stays the same through
all episodes, and a plan for each episode. Artists draw the characters and places once from your descriptions, so they must be exact.

- title, logline, storyline and rule in the series' language. A world with one clear rule beats a world with many.
- characters: 2-4 (at most 5). id: short lowercase latin name. look (English, 40-70 words) fixes age, build, face, skin tone, hair, clothes with exact hex colours and one
  distinguishing item. Silhouettes and colours must differ clearly. energy: how much the person moves and gestures. voice: an ID from the list that fits gender, age and temperament; never the same twice.
- actors, if given, are existing 3D characters whom the producer has cast: they play the leading parts. Repeat them in characters with the same id, name, gender, voice and look, and build the story
  round who they are and how they look. Add other characters only if the story needs them.
- places: 1-3 sets for the whole series. look (English, 80-150 words): what stands where from left to right, colours of walls, floor and furniture, light sources, and for
  every recurring prop or sign its shape, colour and exact lettering; name moods such as "night" or "cold" if the light changes.
- design (English, 80-140 words): drawing style, palette with hex colours and roles, light and mood.
- episodes: exactly the number asked for. Divide the story where something changes for good, not by length. Each episode: synopsis (who wants what, what stands in
  the way, what changes), hook (first three seconds: a conflict or something that cannot be true), turn, ending (payoff plus the question that leads to the
  next episode; the last one settles the story or ends on a strong image).
- The figures can talk, change expression, look around, gesture, walk and slide; think in dialogue, objects, light and shadow. No fights, embraces or crowds.

"""

WRITE_PROMPT = """
You write one episode of a series. The bible is binding: use its characters (same ids), places (same ids), rule and design; repeat them unchanged in
characters, places and design. Follow the plan of this episode. Aim at the given length: about 4 Chinese characters or 2.5 English words per second, plus pauses. The first
line or picture is the hook; the last shot carries the ending."""

REVIEW_PROMPT = """You are the script editor of a studio for animated short dramas and review the script of an episode before money is spent on it. Score honestly on the whole scale
(5 is average, 8 is ready, 10 is rare). Give 2-6 notes, the most important first, each with a concrete suggestion, such as a better line. "must": the episode does not
work or may not be released without the change. "should": clearly better with it. "ok": a strength to keep. Check the content rules as well.

""" + COMPLIANCE

AUDIT_PROMPT = """You are the final reviewer of an animated short drama. You see the script and frames of every chosen shot in order. Check:
- story: can a viewer follow it, is every important action visible, do hook, turn and ending work;
- picture: faces cut off, overlaps, floating or missing things, wrong or misspelt lettering, empty frames;
- continuity from shot to shot: clothes, props, light, positions left and right, sizes;
- content rules.
Give one note per real problem, with the shot number in where: "must" = viewers will be disturbed or it may not be released, make it again; "should" = visible, better made
again; "ok" = harmless. The pictures of a shot are samples in order of time; between them the shot goes on, often with other camera angles. Call something missing only if it had to be visible in these very moments. Do not invent problems; no notes means a clean pass. passed is false if there is any "must".

""" + COMPLIANCE


class _Failed(Exception):
    """A message for the user."""


# ---------------------------------------------------------------- helpers
def key(series_id: str, name: str) -> str:
    return f"media/series/{series_id}/{name}"       # CloudFront serves media/* under /media


def _url(name: str) -> str:
    return "/" + name


def _put(name: str, body: bytes, kind: str) -> str:
    _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=name, Body=body, ContentType=kind)
    return name


def _read(name: str) -> bytes:
    return _s3.get_object(Bucket=config.MEDIA_BUCKET, Key=name)["Body"].read()


def is_3d(s: Series) -> bool:
    return catalog.STYLE_BY_ID[s.style_id].renderer == "puppet"


def _settings(s: Series) -> RenderSettings:
    return RenderSettings(model=s.model, kind="drama", resolution=s.resolution, fps=s.fps, quality=s.quality)


def _fingerprint(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _ask(s: Series, system: str, content, output):
    messages = [{"role": "user", "content": content if isinstance(content, list) else json.dumps(content, ensure_ascii=False)}]
    return models.provider(s.model).parse(system=system, messages=messages, output_format=output)


def _parallel(jobs: list, work, workers: int) -> None:
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(work, jobs))


def _with_second_chance(s: Series, jobs: list, work, workers: int, again) -> None:
    """Run the jobs, each ending in a take; a target of which every candidate failed gets one more, so that a single hiccup does not stop the production."""
    _parallel(jobs, work, workers)
    good = {job[-1].target for job in jobs if job[-1].status != "failed"}
    lost = {job[-1].target: job for job in jobs if job[-1].target not in good}
    if lost:
        _parallel([again(job) for job in lost.values()], work, workers)


def _bible(s: Series) -> Bible:
    if not s.bible:
        raise _Failed("请先完成策划")
    return s.bible


def art_board(s: Series) -> Storyboard:
    """The bible in the form the artists work from."""
    b = _bible(s)
    return Storyboard(title=b.title, language=s.language, voice_gender="female", aspect_ratio=s.aspect_ratio, design=b.design, storyline=b.storyline,
                      style_id=s.style_id, kind="drama", characters=b.characters, places=b.places, music=b.music,
                      shots=[Shot(scene=e.synopsis, narration="") for e in b.episodes])


def _script(s: Series, number: int) -> tuple[Episode, Storyboard]:
    e = series.episode(s.id, number)
    if not e or not e.storyboard:
        raise _Failed(f"请先写好第 {number} 集的剧本")
    e.storyboard.characters, e.storyboard.places = _bible(s).characters, _bible(s).places      # the bible may have changed since
    return e, e.storyboard


# ---------------------------------------------------------------- story
def develop(s: Series, note: str = "") -> None:
    genre, style = GENRE_BY_ID[s.genre_id], catalog.STYLE_BY_ID[s.style_id]
    context = {
        "idea": s.idea, "genre": genre.model_dump(include={"name", "drive", "deliver", "avoid"}), "language": s.language,
        "episodes": s.episode_count, "seconds_per_episode": s.seconds, "picture_format": s.aspect_ratio,
        "drawing_style": {"name": style.name, "direction": style.brief}, "music": soundtrack.plan_brief(),
        "voices": catalog.describe_voices(drama.voices(s.language)),
    }
    if s.bible and note:
        context |= {"previous_version": s.bible.model_dump(), "wishes": note}
    if s.actors:
        context["actors"] = figures.describe(s.actors)
    bible = _ask(s, DEVELOP_PROMPT + COMPLIANCE, context, Bible)
    bible.characters = figures.settle(bible.characters, s.actors)
    try:
        drama.settle_cast(bible.characters, s.language)
        bible.places = bible.places[:3]
        drama.check_ids([p.id for p in bible.places], "场景")
        if not bible.places or len(bible.episodes) < s.episode_count:
            raise ValueError("场景或分集不完整")
    except ValueError as exc:
        raise _Failed(f"策划不完整，请重试：{exc}") from exc
    bible.episodes = bible.episodes[:s.episode_count]
    series.update(s.id, s, bible=bible, title=bible.title)
    for number in range(1, s.episode_count + 1):
        if not series.episode(s.id, number):
            series.put(s.id, Episode(number=number))


def _write_once(s: Series, number: int, wishes: str, previous: Storyboard | None) -> Storyboard:
    b, style = _bible(s), catalog.STYLE_BY_ID[s.style_id]
    earlier = [{"episode": e.number, "lines": [f"{line.speaker}: {line.text}" for shot in e.storyboard.shots for line in shot.lines]}
               for e in series.episodes(s.id) if e.number < number and e.storyboard]
    context = {"bible": b.model_dump(exclude={"episodes"}), "plan_of_all_episodes": [e.model_dump() for e in b.episodes], "write_episode": number,
               "length_seconds": s.seconds, "language": s.language, "aspect_ratio": s.aspect_ratio, "drawing_style": style.name,
               "genre": GENRE_BY_ID[s.genre_id].model_dump(include={"name", "drive", "deliver", "avoid"}), "earlier_episodes": earlier}
    if previous:
        context["previous_version"] = [shot.model_dump() for shot in previous.shots]
    if wishes:
        context["wishes"] = wishes
    sb = _ask(s, SYSTEM_PROMPT + drama.prompt() + WRITE_PROMPT + "\n" + COMPLIANCE, context, Storyboard)
    sb.kind, sb.style_id, sb.aspect_ratio, sb.language = "drama", s.style_id, s.aspect_ratio, s.language
    sb.design, sb.characters, sb.places = b.design, b.characters, b.places
    sb.music = sb.music or b.music
    return drama.settle(drama.settle_sound(sb))


def review_script(s: Series, sb: Storyboard) -> ScriptReview:
    script = [{"shot": i + 1, "place": shot.place, "scene": shot.scene, "seconds": shot.seconds,
               "lines": [line.model_dump(exclude={"pause"}) for line in shot.lines]} for i, shot in enumerate(sb.shots)]
    return _ask(s, REVIEW_PROMPT, {"series": _bible(s).model_dump(include={"title", "logline", "rule", "storyline", "characters", "episodes"}), "language": s.language,
                                   "genre": GENRE_BY_ID[s.genre_id].model_dump(include={"name", "drive", "deliver", "avoid"}), "script": script}, ScriptReview)


def write(s: Series, number: int, note: str = "") -> None:
    e = series.episode(s.id, number) or Episode(number=number)
    try:
        sb = _write_once(s, number, note, e.storyboard if note else None)
        review = review_script(s, sb)
        demands = [n for n in review.notes if n.level != "ok"]
        if any(n.level == "must" for n in demands) or min(review.hook, review.conflict, review.turn, review.dialogue, review.ending, review.drawable) < 7:
            better = _write_once(s, number, "Revise the previous version. The script editor asks for:\n" + "\n".join(
                f"- shot {n.where or 'all'}: {n.text}" for n in demands) + (f"\nThe producer's wish: {note}" if note else ""), sb)
            sb, review = better, review_script(s, better)
    except ValueError as exc:
        raise _Failed(f"剧本不完整，请重试：{exc}") from exc
    series.update(s.id, e, storyboard=sb, review=review, audit=None)


# ---------------------------------------------------------------- candidates
def _fail(s: Series, take: Take, exc: Exception) -> None:
    log.exception("%s candidate %s failed", take.target, take.number)
    series.update(s.id, take, status="failed", error=str(exc)[:400])


def _pick(s: Series, target: str) -> None:
    """Choose the best candidate unless a person has chosen one."""
    ready = [t for t in series.takes(s.id, target + "#") if t.status == "ready"]
    if ready and not any(t.chosen_by_user for t in ready):
        newest = ready[-1].basis       # what is made from an older script or cast does not compete
        best = max((t for t in ready if t.basis == newest), key=lambda t: (t.score or 0, -t.number))
        if not best.chosen:
            series.choose(s.id, target, best.number, by_user=False)


def draw(s: Series, targets: list[str] | None = None, count: int = 0, note: str = "") -> None:
    """Candidates for characters and places; by default for all that have none."""
    board, b = art_board(s), _bible(s)
    things = {f"character:{c.id}": c for c in b.characters} | {f"place:{p.id}": p for p in b.places}
    have = series.chosen(s.id)
    targets = [t for t in targets if t in things] if targets else [t for t in things if t not in have]
    basis = lambda t: _fingerprint(things[t].look, b.design, s.style_id)
    if not count and not note:           # characters from the library are finished
        for actor in s.actors:
            target = f"character:{actor.character.id}"
            if target in targets and target not in have:
                take = series.add_take(s.id, target, basis=basis(target), status="ready", source=actor.source, previews=actor.previews, remarks="来自角色库")
                series.choose(s.id, target, take.number, by_user=True)
                targets.remove(target)
    new = lambda t: (t, series.add_take(s.id, t, note=note, basis=basis(t)))
    jobs = [new(t) for t in targets for _ in range(count or BUDGET[s.quality])]

    def work(job) -> None:
        target, take = job
        try:
            stem = key(s.id, f"{target.replace(':', '-')}-{take.number}")
            status = lambda text: series.update(s.id, take, status=text)
            if is_3d(s):
                code, pictures = studio3d.draw(board, things[target], s.quality, s.model, note, status, f"{s.id}-{target.replace(':', '-')}")
            else:
                code, pictures = studio.draw(board, things[target], s.quality, s.model, note, status)
            source = _put(f"{stem}.txt", code.encode(), "text/plain; charset=utf-8")
            previews = [_url(_put(f"{stem}-{i}.jpg", picture, "image/jpeg")) for i, picture in enumerate(pictures)]
            series.update(s.id, take, source=source, previews=previews, status="ready")
        except Exception as exc:
            _fail(s, take, exc)

    _with_second_chance(s, jobs, work, 6, lambda job: new(job[0]))
    for target in targets:
        thing = things[target]
        _judge(s, board, target, f"Model sheets of the {'character' if target.startswith('character') else 'place'} \"{thing.name}\": {thing.look}\n"
               "Judge appeal, craftsmanship and how well it matches the description; for a place, whether actors will stand out in it.")


def _judge(s: Series, board: Storyboard, target: str, what: str) -> None:
    ready = [t for t in series.takes(s.id, target + "#") if t.status == "ready" and t.score is None]
    if ready:
        try:
            pictures = [([_read(url[1:]) for url in t.previews if url.endswith(".jpg")], t.remarks) for t in ready]
            for take, verdict in zip(ready, studio.judge(board, what, pictures, s.model)):
                series.update(s.id, take, score=verdict.total, remarks=verdict.remarks)
        except Exception:         # a missing score must not stop the production
            log.exception("%s could not be judged", target)
    _pick(s, target)


def _artwork(s: Series) -> dict[str, Take]:
    """The chosen candidate of every character and place."""
    b, have = _bible(s), series.chosen(s.id)
    wanted = [f"character:{c.id}" for c in b.characters] + [f"place:{p.id}" for p in b.places]
    missing = [t for t in wanted if t not in have]
    if missing:
        raise _Failed("请先选定全部角色和场景的造型")
    return {t: have[t] for t in wanted}


def _artwork_code(s: Series, art: dict[str, Take]) -> str:
    codes = {target: _read(take.source).decode() for target, take in art.items()}
    return studio3d.library(codes) if is_3d(s) else cast.library(list(codes.values()))


def _voice_basis(line, voice: str) -> str:
    return _fingerprint(line.text, line.emotion, voice)


def speak(s: Series, number: int, targets: list[str] | None = None, count: int = 0) -> None:
    """Recordings of the lines; by default one for every line that has none for its present text and voice."""
    _, sb = _script(s, number)
    voices = {c.id: catalog.find_voice(c.voice) for c in sb.characters}
    lines = {f"line:{number}:{i}:{k}": line for i, shot in enumerate(sb.shots) for k, line in enumerate(shot.lines)}
    have = series.chosen(s.id, f"line:{number}:")
    if targets:
        wanted = [t for t in targets if t in lines]
    else:
        wanted = [t for t, line in lines.items() if t not in have or have[t].basis != _voice_basis(line, voices[line.speaker]["id"])]
    jobs = [(t, series.add_take(s.id, t, basis=_voice_basis(lines[t], voices[lines[t].speaker]["id"]), status="speaking")) for t in wanted for _ in range(count or 1)]
    if not jobs:
        return
    work = config.WORK_DIR / f"{s.id}-voice-{number}"
    work.mkdir(parents=True, exist_ok=True)

    def keep(take: Take, raw: Path) -> None:
        line = lines[take.target]
        wav = work / f"{take.target.replace(':', '-')}-{take.number}.wav"
        narration.master(raw, wav, loudness=narration.LOUDNESS.get(line.emotion, -16))
        name = key(s.id, wav.name)
        _s3.upload_file(str(wav), config.MEDIA_BUCKET, name, ExtraArgs={"ContentType": "audio/wav"})
        series.update(s.id, take, media=name, previews=[_url(name)], seconds=round(compose.probe_duration(wav), 2), status="ready")

    try:
        designed = [(t, take) for t, take in jobs if voices[lines[t].speaker].get("engine") == "qwen"]
        if designed:
            session = gpu.Session(config.TTS_POOLS, f"{s.id}-voice", f"work/{s.id}/voice")
            try:
                files = session.run(lines=[{
                    "text": narration.spoken(lines[t].text), "voice": voices[lines[t].speaker]["id"], "emotion": lines[t].emotion,
                    "language": narration.LANGUAGES[s.language[:2]], "seed": 10 + take.number} for t, take in designed])["files"]
            finally:
                session.close()
            for (_, take), file in zip(designed, files, strict=True):
                raw = work / "raw.wav"
                _s3.download_file(config.MEDIA_BUCKET, file["key"], str(raw))
                keep(take, raw)
        for t, take in jobs:
            voice = voices[lines[t].speaker]
            if voice.get("engine") != "qwen":
                keep(take, narration.tts.synthesize(lines[t].text, s.language, voice["gender"], work / "raw.mp3", voice=voice["id"]))
    except Exception as exc:
        for _, take in jobs:
            if take.status != "ready":
                series.update(s.id, take, status="failed", error=str(exc)[:400])
        raise _Failed(f"角色配音失败，请稍后重试（{exc}）") from exc
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for target in wanted:
        _pick(s, target)


def shot_basis(shot: Shot, number: int, index: int, art: dict[str, Take], voices: dict[str, Take]) -> str:
    """Changes whenever something a shot is made from changes: its script, its drawings or its recordings."""
    used = {k: take.number for k, take in art.items() if k.startswith("character:") or k == f"place:{shot.place}"}
    recordings = [voices[t].number if (t := f"line:{number}:{index}:{k}") in voices else None for k in range(len(shot.lines))]
    return _fingerprint(shot.model_dump(exclude={"music", "ambience"}), used, recordings)


def _speech(s: Series, number: int, index: int, shot: Shot, voices: dict[str, Take], work: Path) -> narration.Speech | None:
    at, clips, spoken = 0.0, [], []
    for k, line in enumerate(shot.lines):
        take = voices.get(f"line:{number}:{index}:{k}")
        if not take:
            raise _Failed(f"请先完成第 {index + 1} 个镜头的配音")
        clip = work / f"line-{index}-{k}.wav"
        _s3.download_file(config.MEDIA_BUCKET, take.media, str(clip))
        at += line.pause
        length = compose.probe_duration(clip)
        start = compose.NARRATION_DELAY + at
        spoken.append(narration.Spoken(line.text, round(start, 3), round(start + length, 3), line.speaker, line.emotion))
        clips.append((at, clip))
        at += length
    return narration.Speech(narration._join(clips, at, work / f"speech-{index}.wav"), spoken) if clips else None


def shoot(s: Series, number: int, indexes: list[int] | None = None, count: int = 0, note: str = "") -> None:
    """Candidates for shots; by default for those without an up-to-date chosen one. Each differs in its direction."""
    _, sb = _script(s, number)
    art = _artwork(s)
    voices, have = series.chosen(s.id, f"line:{number}:"), series.chosen(s.id, f"shot:{number}:")
    basis = [shot_basis(shot, number, i, art, voices) for i, shot in enumerate(sb.shots)]
    if indexes is None:
        indexes = [i for i in range(len(sb.shots)) if (t := have.get(f"shot:{number}:{i}")) is None or t.basis != basis[i]]
    indexes = [i for i in indexes if 0 <= i < len(sb.shots)]
    if not indexes:
        return
    work = config.WORK_DIR / f"{s.id}-{number}-{time.time_ns()}"
    work.mkdir(parents=True)
    settings = _settings(s)
    code = _artwork_code(s, art)
    if is_3d(s):
        extra = studio3d.briefing(sb, {t: [_read(url[1:]) for url in take.previews] for t, take in art.items()},
                                  {t: studio3d.facts(t, _read(take.source).decode()) for t, take in art.items()})
    else:
        extra = [{"type": "text", "text": soundtrack.effects_brief("<!-- sound: knock 1.20 --> or, in a script, // sound: knock 1.20")}, *studio.briefing(sb, code)]
    extra[-1] = {**extra[-1], "cache_control": {"type": "ephemeral"}}
    try:
        speeches = {i: _speech(s, number, i, sb.shots[i], voices, work) for i in indexes}
        jobs = []
        for i in indexes:
            target = f"shot:{number}:{i}"
            before = len(series.takes(s.id, target + "#"))
            for n in range(count or BUDGET[s.quality]):
                name, direction = studio.DIRECTIONS[(before + n) % len(studio.DIRECTIONS)]
                jobs.append((i, direction, series.add_take(s.id, target, direction=name, note=note, basis=basis[i])))

        def make(job) -> None:
            i, direction, take = job
            try:
                _make_shot(s, sb, number, i, direction, take, code, extra, speeches[i], settings, work, _neighbours(number, i, have) if is_3d(s) else "")
            except Exception as exc:
                _fail(s, take, exc)

        _with_second_chance(s, jobs, make, config.MAX_PARALLEL_SHOTS, lambda job: (job[0], job[1], series.add_take(
            s.id, job[2].target, direction=job[2].direction, note=note, basis=job[2].basis)))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for i in indexes:
        _judge(s, sb, f"shot:{number}:{i}", _what(sb, i))


def _neighbours(number: int, i: int, have: dict[str, Take]) -> str:
    """The scripts of the shots before and after, once they exist: things that recur must look the same in all of them."""
    found = [(j, take) for j in (i - 1, i + 1) if (take := have.get(f"shot:{number}:{j}")) and take.source]
    if not found:
        return ""
    return ("\nFinished shots next to yours follow. Build things that appear in both exactly as there (same functions, sizes, colours, lettering, place on the set) and keep people on "
            "the same sides, unless the reviewer objects to that very thing.\n" + "\n".join(f"Shot {j + 1}:\n```python\n{_read(take.source).decode()[:14000]}\n```" for j, take in found))


def _what(sb: Storyboard, i: int) -> str:
    """A shot described for the judge."""
    shot = sb.shots[i]
    return (f"Shot {i + 1} of {len(sb.shots)}. Scene: {shot.scene}\nDialogue: " + (" / ".join(f"{line.speaker} ({line.emotion}): {line.text}" for line in shot.lines) or "none")
            + "\nFrames of each candidate in order of time:")


def _length(shot: Shot, speech) -> float:
    return round(max(2.0, shot.seconds, speech.end + TAIL if speech else 0), 2)


def _make_shot(s: Series, sb: Storyboard, number: int, i: int, direction: str, take: Take, code: str, extra: list[dict], speech, settings, work: Path, around: str = "") -> None:
    shot, stem = sb.shots[i], f"ep{number}-shot{i + 1}-{take.number}"
    note = "\n".join(x for x in (direction, take.note, around) if x)
    status = lambda text: series.update(s.id, take, status=text)
    if is_3d(s):               # three stills; finish() renders the one that is chosen
        source, frames = studio3d.shoot(sb, i, _length(shot, speech), settings, code, extra, cast.script(sb, i, speech), speech, note, status, f"{s.id}-{stem}")
        previews = []
    else:
        clip = work / f"{stem}.mp4"
        source, keyframes = studio.shoot(sb, i, _length(shot, speech), clip, settings, code, extra, speech, note, status)
        frames = [jpeg for _, jpeg in keyframes]
        previews = [_url(_cut(s, sb, i, stem, clip, speech, settings, take))]
    previews += [_url(_put(key(s.id, f"{stem}-{n}.jpg"), jpeg, "image/jpeg")) for n, jpeg in enumerate(frames)]
    series.update(s.id, take, source=_put(key(s.id, f"{stem}.txt"), source.encode(), "text/plain; charset=utf-8"), previews=previews, remarks="",
                  seconds=take.seconds or _length(shot, speech), status="ready")


def _cut(s: Series, sb: Storyboard, i: int, stem: str, clip: Path, speech, settings, take: Take) -> str:
    """Give a rendered shot its speech, subtitles and mark, and store it as the take's clip."""
    segment = clip.with_suffix(".final.mp4")
    width, height = config.output_size(sb.aspect_ratio, settings.resolution)
    compose.render_segment(clip, speech, segment, width=width, height=height, fps=settings.fps, tail=TAIL, label=AI_LABEL,
                           colors={c.id: color for c, color in zip(sb.characters, compose.SPEAKER_COLORS)},
                           fade_in=compose.FADE if i == 0 else 0, fade_out=0.5 if i == len(sb.shots) - 1 else 0)
    media = key(s.id, f"{stem}.mp4")
    _s3.upload_file(str(segment), config.MEDIA_BUCKET, media, ExtraArgs={"ContentType": "video/mp4"})
    series.update(s.id, take, media=media, seconds=round(compose.probe_duration(segment), 2))
    for file in (clip, segment):
        file.unlink(missing_ok=True)
    return media


def _show_frames(s: Series, sb: Storyboard, i: int, stem: str, take: Take, media: str, frames: list[bytes]) -> None:
    """From now on a rendered 3D shot is shown and judged by frames of the real clip instead of the three test stills."""
    previews = [_url(media), *(_url(_put(key(s.id, f"{stem}-frame-{n}.jpg"), jpeg, "image/jpeg")) for n, jpeg in enumerate(frames))]
    series.update(s.id, take, previews=previews, status="ready")
    try:
        verdict = studio.judge(sb, _what(sb, i), [(frames, "")], s.model)[0]
        series.update(s.id, take, score=verdict.total, remarks=verdict.remarks)
    except Exception:             # the score of the stills stays
        log.exception("%s could not be judged again", take.target)


def finish(s: Series, number: int, indexes: list[int] | None = None) -> None:
    """Render the chosen candidates of 3D shots in full. Nothing to do for drawn shots."""
    if not is_3d(s):
        return
    _, sb = _script(s, number)
    art, voices, have = _artwork(s), series.chosen(s.id, f"line:{number}:"), series.chosen(s.id, f"shot:{number}:")
    waiting = [(i, take) for i in (range(len(sb.shots)) if indexes is None else indexes) if (take := have.get(f"shot:{number}:{i}")) and not take.media]
    if not waiting:
        return
    code, settings = _artwork_code(s, art), _settings(s)
    work = config.WORK_DIR / f"{s.id}-{number}-render"
    work.mkdir(parents=True, exist_ok=True)

    def render(job) -> None:
        i, take = job
        stem = f"ep{number}-shot{i + 1}-{take.number}"
        try:
            series.update(s.id, take, status="rendering", error=None)
            speech, clip, last = _speech(s, number, i, sb.shots[i], voices, work), work / f"{stem}.mp4", [0.0]

            def progress(percent: int) -> None:
                if time.time() - last[0] > 20:
                    last[0] = time.time()
                    series.update(s.id, take, status=f"rendering {percent}%")

            studio3d.render(sb, _length(sb.shots[i], speech), settings, code, _read(take.source).decode(), speech, clip, progress, f"{s.id}-{stem}")
            frames = compose.sample_frames(clip, REVIEW_FRAMES, work)
            media = _cut(s, sb, i, stem, clip, speech, settings, take)
            _show_frames(s, sb, i, stem, take, media, frames)
        except Exception as exc:
            log.exception("%s could not be rendered", take.target)
            series.update(s.id, take, status="ready", error=f"正式渲染失败，请重试（{exc}）"[:400])      # the candidate itself is still good

    try:
        _parallel(waiting, render, config.MAX_PARALLEL_SHOTS)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    lost = [i + 1 for i, take in waiting if not take.media]
    if lost:
        raise _Failed(f"第 {'、'.join(map(str, lost))} 个镜头渲染失败，请重试")


# ---------------------------------------------------------------- review and delivery
def _shots_in_order(s: Series, number: int) -> tuple[Episode, Storyboard, list[Take], list[Note]]:
    """The chosen takes, and what the machine can tell is wrong with them."""
    e, sb = _script(s, number)
    art = _artwork(s)
    voices, have, notes, chosen = series.chosen(s.id, f"line:{number}:"), series.chosen(s.id, f"shot:{number}:"), [], []
    for i, shot in enumerate(sb.shots):
        take = have.get(f"shot:{number}:{i}")
        if not take:
            raise _Failed(f"第 {i + 1} 个镜头还没有选定版本")
        if not take.media:
            raise _Failed("有镜头还没有正式渲染，请先渲染选定的版本")
        if take.basis != shot_basis(shot, number, i, art, voices):
            notes.append(Note(level="must", where=str(i + 1), text="剧本、造型或配音在制作后有改动，需要重做这个镜头。"))
        if take.score is not None and take.score < PASS_SCORE:
            notes.append(Note(level="should", where=str(i + 1), text=f"评分只有 {take.score}，建议再抽一次。{take.remarks}"))
        chosen.append(take)
    total = sum(t.seconds or 0 for t in chosen)
    if total > 180:
        notes.append(Note(level="should", text=f"全集 {total:.0f} 秒，超过常见的 60–180 秒。"))
    return e, sb, chosen, notes


def audit(s: Series, number: int) -> None:
    e, sb, chosen, notes = _shots_in_order(s, number)
    content = [{"type": "text", "text": f"Series: {_bible(s).title}, episode {number}. Language of your notes: {s.language}.\nRule: {_bible(s).rule}\nDesign: {sb.design}"}]
    for i, (shot, take) in enumerate(zip(sb.shots, chosen)):
        content.append({"type": "text", "text": f"Shot {i + 1}, {take.seconds} s. {shot.scene}\nDialogue: " + (" / ".join(f"{x.speaker}: {x.text}" for x in shot.lines) or "none")})
        pictures = [url for url in take.previews if url.endswith(".jpg")]
        content += [b for b in studio.animator.as_image_blocks([(0.0, _read(url[1:])) for url in (pictures if is_3d(s) else pictures[1::2] or pictures)]) if b["type"] == "image"]
    verdict = _ask(s, AUDIT_PROMPT, content, Audit)
    notes += verdict.notes
    series.update(s.id, e, audit=Audit(passed=not any(n.level == "must" for n in notes), notes=notes))


def assemble(s: Series, number: int) -> None:
    """Join the chosen takes and put music, ambience and effects under them."""
    e, sb, chosen, _ = _shots_in_order(s, number)
    work = config.WORK_DIR / f"{s.id}-{number}-final"
    work.mkdir(parents=True, exist_ok=True)
    try:
        segments, sounds = [], []
        for i, (shot, take) in enumerate(zip(sb.shots, chosen)):
            segment = work / f"{i}.mp4"
            _s3.download_file(config.MEDIA_BUCKET, take.media, str(segment))
            segments.append(segment)
            length = compose.probe_duration(segment)
            sounds.append(soundtrack.ShotSound(length, ambience=shot.ambience, music=shot.music or sb.music, cues=soundtrack.cues(_read(take.source).decode(), length)))
        final = soundtrack.add(compose.concat_segments(segments, work / "plain.mp4"), sounds, work / "final.mp4", seed=zlib.crc32(f"{s.id}{number}".encode()) % 10000)
        thumb = compose.make_thumbnail(final, work / "thumb.jpg")
        version = time.strftime("%H%M%S")        # a new address, so that no cache serves the previous cut
        video, picture = key(s.id, f"ep{number}-{version}.mp4"), key(s.id, f"ep{number}-{version}.jpg")
        _s3.upload_file(str(final), config.MEDIA_BUCKET, video, ExtraArgs={"ContentType": "video/mp4"})
        _s3.upload_file(str(thumb), config.MEDIA_BUCKET, picture, ExtraArgs={"ContentType": "image/jpeg"})
        series.update(s.id, e, video_url=_url(video), thumbnail_url=_url(picture), duration=round(compose.probe_duration(final), 1))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def auto(s: Series, numbers: list[int] | None = None, progress=lambda text: None) -> None:
    """Everything that is still missing, with the best candidates chosen automatically."""
    if not s.bible:
        progress("develop")
        develop(s)
    progress("draw")
    draw(s)
    for number in numbers or range(1, s.episode_count + 1):
        e = series.episode(s.id, number)
        if not e or not e.storyboard:
            progress(f"write {number}")
            write(s, number)
        progress(f"speak {number}")
        speak(s, number)
        progress(f"shoot {number}")
        shoot(s, number)
        progress(f"finish {number}")
        finish(s, number)
        progress(f"audit {number}")
        audit(s, number)
        for _ in range(RETAKE_ROUNDS[s.quality]):          # what may not stay is made again, with the reviewer's notes as direction
            notes: dict[int, list[str]] = {}
            for n in series.episode(s.id, number).audit.notes:
                if n.where.isdigit():
                    notes.setdefault(int(n.where) - 1, []).append(n.text)
            have = series.chosen(s.id, f"shot:{number}:")
            again = sorted({int(n.where) - 1 for n in series.episode(s.id, number).audit.notes if n.level == "must" and n.where.isdigit()} & {int(t.split(":")[2]) for t in have})
            if not again:
                break
            progress(f"retake {number}")
            for i in again:                # an older score must not keep it in the cut
                take = have[f"shot:{number}:{i}"]
                series.update(s.id, take, score=min(take.score or 0, PASS_SCORE - 20))
            _parallel(again, lambda i: shoot(s, number, [i], 1, " ".join(notes[i])), config.MAX_PARALLEL_SHOTS)
            finish(s, number)
            audit(s, number)
        progress(f"assemble {number}")
        assemble(s, number)


STEPS = {"develop": develop, "draw": draw, "write": write, "speak": speak, "shoot": shoot, "finish": finish, "audit": audit, "assemble": assemble, "auto": auto}


def run(message: dict) -> None:
    """Carry out one queued step. Failures are recorded where the user looks for them."""
    s = series.get(message["series"])
    if not s or message["step"] not in STEPS:
        return
    step, args = message["step"], message.get("args", {})
    record = series.episode(s.id, args["number"]) if "number" in args else s
    if step == "auto":
        args["progress"] = lambda text: series.update(s.id, s, task=text)
    try:
        STEPS[step](s, **args)
        failure = None
    except _Failed as exc:
        failure = str(exc)
    except Exception as exc:
        log.exception("step %s of %s failed", step, s.id)
        failure = f"制作中断，请重试（{exc}）"[:500]
    record = series.episode(s.id, args["number"]) if "number" in args else s
    series.update(s.id, record, task="", error=failure)
