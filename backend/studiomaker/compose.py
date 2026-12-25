"""Assemble shots into the final video with ffmpeg.

Each shot becomes a normalized segment (same resolution, fps, codecs) with the
narration mixed in and subtitles burned in; segments are then concatenated
losslessly with the concat demuxer.
"""
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg

from . import config

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
NARRATION_DELAY = 0.3   # seconds of silence before each line
TAIL_PADDING = 0.7      # seconds after the line ends before cutting
FADE = 0.25


class ComposeError(RuntimeError):
    pass


def _run(args: list[str], cwd: Path | None = None) -> str:
    proc = subprocess.run([FFMPEG, "-hide_banner", "-y", *args], cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise ComposeError(proc.stderr[-2000:])
    return proc.stderr


def probe_duration(path: Path) -> float:
    proc = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", proc.stderr)
    if not m:
        raise ComposeError(f"Cannot read duration of {path.name}")
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


def _is_cjk(text: str) -> bool:
    return any("぀" <= ch <= "鿿" or "가" <= ch <= "힯" for ch in text)


def split_subtitle(text: str) -> list[str]:
    """Split narration into subtitle lines at punctuation, keeping lines short."""
    limit = 18 if _is_cjk(text) else 42
    pieces = [p.strip() for p in re.split(r"(?<=[，。！？；、,.!?;:：])\s*", text) if p.strip()]
    lines: list[str] = []
    for piece in pieces:
        if lines and len(lines[-1]) + len(piece) <= limit:
            lines[-1] += piece if _is_cjk(text) else " " + piece
        else:
            while len(piece) > limit * 1.5:  # hard-wrap very long pieces
                lines.append(piece[:limit])
                piece = piece[limit:]
            lines.append(piece)
    # Trailing sentence punctuation looks noisy in subtitles
    return [re.sub(r"[，。、,;；]$", "", line) for line in lines]


def _srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def write_srt(spoken: list, path: Path, colors: dict[str, str] | None = None) -> None:
    """spoken: narration.Spoken lines. colors: subtitle colour of each character."""
    entries = []
    for part in spoken:
        lines = split_subtitle(part.text)
        total, t = sum(len(line) for line in lines) or 1, part.start
        for line in lines:
            span = (part.end - part.start) * len(line) / total
            if color := (colors or {}).get(part.speaker):
                line = f'<font color="{color}">{line}</font>'
            entries.append(f"{len(entries) + 1}\n{_srt_time(t)} --> {_srt_time(t + span)}\n{line}\n")
            t += span
    path.write_text("\n".join(entries), encoding="utf-8")


SPEAKER_COLORS = ("#FFFFFF", "#FFE9A8", "#BFE3FF", "#FFC9D6", "#CFF5C8")      # one per character, in order
SUBTITLE_SIZES = {"s": 0.8, "m": 1.0, "l": 1.25}


def render_segment(visual: Path, speech, out_path: Path, *, width: int, height: int, fps: int, subtitles: bool = True,
                   subtitle_size: str = "m", colors: dict[str, str] | None = None, tail: float = TAIL_PADDING,
                   fade_in: float = FADE, fade_out: float = FADE, label: str = "") -> Path:
    """Put speech (narration.Speech, or None for silence) under the clip, burn subtitles and add fades. label: small text at the top left."""
    seg = max(probe_duration(visual), speech.end + tail if speech else 0.0)

    # libass sizes are relative to a 288px-high script, so they scale with the video
    base = 18 if width > height else 12
    font_size = round(base * SUBTITLE_SIZES[subtitle_size])
    burn = ""
    if subtitles and speech:
        srt = out_path.with_suffix(".srt")
        write_srt(speech.lines, srt, colors)
        style = (f"FontName={config.FONT_NAME},FontSize={font_size},PrimaryColour=&H00FFFFFF,"
                 f"OutlineColour=&H28101010,BorderStyle=1,Outline=1.8,Shadow=0,MarginV=24")
        burn = f"subtitles={srt.name}:force_style='{style}',"

    if label:
        mark = out_path.with_suffix(".label.srt")
        mark.write_text(f"1\n{_srt_time(0)} --> {_srt_time(seg)}\n{{\\an7}}{label}\n", encoding="utf-8")
        burn += (f"subtitles={mark.name}:force_style='FontName={config.FONT_NAME},FontSize={round(base * 0.55)},PrimaryColour=&H30FFFFFF,"
                 f"OutlineColour=&H80000000,BorderStyle=1,Outline=0.8,Shadow=0,MarginV=10,MarginL=12',")

    # Freeze the last frame if the narration runs longer than the clip.
    video = (f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
             f"fps={fps},tpad=stop_mode=clone:stop_duration={seg},trim=duration={seg}")
    if speech:
        delay_ms = int(NARRATION_DELAY * 1000)
        audio_in = ["-i", str(speech.path)]
        audio = (f"[1:a]aresample=48000,aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms},"
                 f"apad,atrim=duration={seg:.3f}[a]")
    else:
        audio_in = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        audio = f"[1:a]atrim=duration={seg:.3f}[a]"
    fades = ",".join([f"fade=t=in:st=0:d={fade_in}"] * bool(fade_in)
                     + [f"fade=t=out:st={seg - fade_out:.3f}:d={fade_out}"] * bool(fade_out)) or "null"
    filters = f"{video},setsar=1,format=yuv420p,{burn}{fades}[v];{audio}"
    _run(["-i", str(visual), *audio_in, "-filter_complex", filters, "-map", "[v]", "-map", "[a]",
          "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(fps),
          "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", f"{seg:.3f}", out_path.name],
         cwd=out_path.parent)
    return out_path


def concat_segments(segments: list[Path], out_path: Path) -> Path:
    listing = out_path.parent / "segments.txt"
    listing.write_text("".join(f"file '{s.resolve()}'\n" for s in segments), encoding="utf-8")
    _run(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
          "-movflags", "+faststart", str(out_path)])
    return out_path


def sample_frames(video: Path, count: int, work: Path, width: int = 540) -> list[bytes]:
    """JPEGs from the middle of count equal parts of a clip."""
    length, frames = probe_duration(video), []
    for i in range(count):
        picture = work / f"{video.stem}-sample-{i}.jpg"
        _run(["-ss", f"{length * (i + 0.5) / count:.3f}", "-i", str(video), "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(picture)])
        frames.append(picture.read_bytes())
        picture.unlink()
    return frames


def make_thumbnail(video: Path, out_path: Path) -> Path:
    _run(["-ss", "1", "-i", str(video), "-frames:v", "1", "-q:v", "3", str(out_path)])
    return out_path
