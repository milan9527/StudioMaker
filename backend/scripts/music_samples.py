"""Record the preview of each music mood for the composer: frontend/music-<id>.mp3.  Run from backend/: python -m scripts.music_samples"""
import subprocess
from pathlib import Path

from studiomaker import compose, music, synth

OUT = Path(__file__).resolve().parents[2] / "frontend"
for name in music.MOODS:
    sound = (music.compose(name, 20.0, seed=7) * 1.6).clip(-1, 1)
    subprocess.run([compose.FFMPEG, "-v", "error", "-y", "-f", "f32le", "-ar", str(synth.RATE), "-ac", "2", "-i", "-", "-c:a", "libmp3lame",
                    "-b:a", "96k", str(OUT / f"music-{name}.mp3")], input=sound.astype("float32").tobytes(), check=True)
    print(name)
