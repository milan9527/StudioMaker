"""One narration line with Amazon Polly. See narration.py for which videos use it."""
from pathlib import Path
from xml.sax.saxutils import escape

import boto3
from botocore.config import Config

from . import catalog, config

# The connection sits idle while shots are being built, so it is often closed by the time it is needed again
_polly = boto3.client("polly", region_name=config.POLLY_REGION,
                      config=Config(retries={"mode": "standard", "total_max_attempts": 6}, tcp_keepalive=True))

# language prefix -> (Polly LanguageCode, female voice, male voice); cmn-CN has one neural voice
DEFAULT_VOICES = {
    "zh": ("cmn-CN", "Zhiyu", "Zhiyu"),
    "yue": ("yue-CN", "Hiujin", "Hiujin"),
    "en-GB": ("en-GB", "Amy", "Arthur"),
    "en": ("en-US", "Ruth", "Matthew"),
    "ja": ("ja-JP", "Kazuha", "Takumi"),
    "ko": ("ko-KR", "Seoyeon", "Seoyeon"),
    "fr": ("fr-FR", "Lea", "Remi"),
    "de": ("de-DE", "Vicki", "Daniel"),
    "es": ("es-ES", "Lucia", "Sergio"),
    "pt": ("pt-BR", "Camila", "Thiago"),
    "it": ("it-IT", "Bianca", "Adriano"),
}


# Voices with the newer, more lifelike engine; there is none for Chinese or Japanese yet
GENERATIVE = {"Ruth", "Joanna", "Danielle", "Matthew", "Stephen", "Amy", "Arthur", "Seoyeon", "Lea", "Remi", "Vicki",
              "Daniel", "Lucia", "Sergio", "Camila", "Bianca"}


def pick_voice(language: str, gender: str, voice: str = "auto") -> tuple[str, str]:
    if voice in catalog.VOICE_BY_ID:
        return catalog.VOICE_BY_ID[voice]["polly_language"], voice
    for prefix, (code, female, male) in DEFAULT_VOICES.items():
        if language.lower().startswith(prefix.lower()):
            return code, female if gender == "female" else male
    code, female, male = DEFAULT_VOICES["en"]
    return code, female if gender == "female" else male


def synthesize(text: str, language: str, gender: str, out_path: Path,
               voice: str = "auto", rate: int = 100) -> Path:
    code, voice_id = pick_voice(language, gender, voice)
    ssml = f'<speak><prosody rate="{rate}%">{escape(text)}</prosody></speak>'
    resp = _polly.synthesize_speech(
        Text=ssml, TextType="ssml", OutputFormat="mp3", VoiceId=voice_id,
        Engine="generative" if voice_id in GENERATIVE else "neural",
        LanguageCode=code, SampleRate="24000",
    )
    out_path.write_bytes(resp["AudioStream"].read())
    return out_path
