"""Record the preview clip of each voice for the voice picker: frontend/voice-<id>.mp3.

Run from backend/ with TTS_POOLS and MEDIA_BUCKET set as for the worker:  python -m scripts.voice_samples [voice-id ...]
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from studiomaker import catalog, compose, config, gpu, narration, tts

OUT = Path(__file__).resolve().parents[2] / "frontend"
TEXT = {
    "zh-CN": "你好，很高兴为你讲述这个故事。让我们从清晨的第一束光开始，慢慢往下看。",
    "yue-CN": "你好，好開心為你講呢個故事。我哋由清晨第一道光開始，慢慢睇落去。",
    "en": "Hello, I'm glad to tell you this story. Let's begin with the first light of the morning.",
    "ja-JP": "こんにちは。この物語をお届けできてうれしいです。朝いちばんの光から、始めましょう。",
    "ko-KR": "안녕하세요. 이 이야기를 들려드리게 되어 기쁩니다. 아침의 첫 햇살부터 시작해 볼까요?",
    "fr-FR": "Bonjour, je suis ravi de vous raconter cette histoire. Commençons par la première lueur du matin.",
    "de-DE": "Hallo, ich freue mich, Ihnen diese Geschichte zu erzählen. Beginnen wir mit dem ersten Licht des Morgens.",
    "es-ES": "Hola, me alegra contarte esta historia. Empecemos con la primera luz de la mañana.",
    "pt-BR": "Olá, que bom contar esta história para você. Vamos começar com a primeira luz da manhã.",
}

voices = [v for v in catalog.VOICES if not sys.argv[1:] or v["id"] in sys.argv[1:]]
text = {v["id"]: TEXT.get(v["language"]) or TEXT[v["language"][:2]] for v in voices}
with tempfile.TemporaryDirectory() as folder:
    work, clips = Path(folder), {}
    for voice in [v for v in voices if v.get("role")]:       # characters show their range: calm, angry, tender
        takes = [Path(catalog.__file__).parent / "voices" / f"{voice['id']}{mood}.flac" for mood in ("", ".angry", ".tender")]
        clips[voice["id"]] = work / f"{voice['id']}.wav"
        subprocess.run([compose.FFMPEG, "-v", "error", "-y", *sum((["-i", str(take)] for take in takes), []), "-filter_complex",
                        "[0:a]apad=pad_dur=0.4[a];[1:a]apad=pad_dur=0.4[b];[a][b][2:a]concat=n=3:v=0:a=1[o]", "-map", "[o]",
                        str(clips[voice["id"]])], check=True)
    generated = [v for v in voices if v.get("engine") == "qwen" and not v.get("role")]
    if generated:
        session = gpu.Session(config.TTS_POOLS, "voice-previews", "work/voice-previews")
        try:
            files = session.run(lines=[{
                "text": text[v["id"]], "voice": v["id"], "language": narration.LANGUAGES[v["language"][:2]]} for v in generated])["files"]
        finally:
            session.close()
        for voice, file in zip(generated, files, strict=True):
            clips[voice["id"]] = work / f"{voice['id']}.wav"
            narration._s3.download_file(config.MEDIA_BUCKET, file["key"], str(clips[voice["id"]]))
    for voice in voices:
        if voice["id"] not in clips:
            clips[voice["id"]] = tts.synthesize(text[voice["id"]], voice["language"], voice["gender"],
                                                work / f"{voice['id']}.mp3", voice=voice["id"])
    for name, clip in clips.items():
        level = work / f"{name}.level.wav"
        narration.master(clip, level)
        subprocess.run([compose.FFMPEG, "-v", "error", "-y", "-i", str(level), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "80k",
                        str(OUT / f"voice-{name}.mp3")], check=True)
        print(name)
