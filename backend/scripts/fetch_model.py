"""Download the pinned Qwen3-TTS weights (Apache-2.0) into <dir>, verifying the large files (Docker build)."""
import hashlib
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
REVISION = "0c0e3051f131929182e2c023b9537f8b1c68adfe"
FILES = {
    "config.json": None, "generation_config.json": None, "merges.txt": None, "preprocessor_config.json": None,
    "tokenizer_config.json": None, "vocab.json": None,
    "model.safetensors": "38b1d5971bdbd982b561cccec982669a53b0537c3cf5e9bd4778ed07bb2f5137",
    "speech_tokenizer/config.json": None, "speech_tokenizer/configuration.json": None,
    "speech_tokenizer/preprocessor_config.json": None,
    "speech_tokenizer/model.safetensors": "836b7b357f5ea43e889936a3709af68dfe3751881acefe4ecf0dbd30ba571258",
}


def fetch(item: tuple[str, str | None]) -> None:
    name, expected = item
    path, digest = Path(sys.argv[1]) / name, hashlib.sha256()
    path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}", timeout=120) as source, \
            path.open("wb") as target:
        while chunk := source.read(1 << 20):
            digest.update(chunk)
            target.write(chunk)
    if expected and digest.hexdigest() != expected:
        raise SystemExit(f"checksum mismatch: {name}")


with ThreadPoolExecutor(4) as pool:
    list(pool.map(fetch, FILES.items()))
