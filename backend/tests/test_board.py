"""The cut of a film writes the board (director/workspace/.claude/lib/cut.py). Needs ffmpeg from imageio-ffmpeg and a CJK font."""
import glob
import json
import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

LIB = str(Path(__file__).parents[2] / "director/workspace/.claude/lib")


@unittest.skipUnless(glob.glob("/usr/share/fonts/**/*CJK*", recursive=True), "no CJK font")
class BoardTests(unittest.TestCase):
    def test_a_draft_becomes_a_board(self):
        with patch.object(sys, "path", [LIB, *sys.path]):
            import cut
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder)
        for shot, frames, where in (("s01", 16, "dr"), ("s02", 48, "fr")):
            os.makedirs(f"{where}/{shot}")
            for i in range(frames):
                Image.new("RGB", (64, 36), (i * 4, 90, 60)).save(f"{where}/{shot}/{i + 1:04d}.jpg")
        os.makedirs("film"), os.makedirs("snd"), os.makedirs("stages")
        Path("stages/x.glb").write_bytes(b"glTF")
        keys = [{"t": 0, "p": [0, -9, 2], "q": [0, 0, 2], "lens": 35}]
        Path("film/cameras.json").write_text(json.dumps({"s01": {"blend": "scenes/x.blend", "look": "late", "seconds": 2, "keys": keys}, "s02": {"blend": "scenes/y.blend", "look": "noon", "seconds": 2, "keys": [{"t": 0, "p": [0, 0, 0], "q": "level", "lens": 35}]}}))
        with wave.open("snd/n01.wav", "wb") as f:
            f.setnchannels(1), f.setsampwidth(2), f.setframerate(48000), f.writeframes((np.sin(np.arange(48000) / 20) * 9000).astype("<i2").tobytes())
        film = cut.Film(size=(320, 180))
        film.clip("s01", 2.0), film.clip("s02", 2.0, dissolve=.5), film.card("end", 1.0, "完")
        film.voice("n01", "snd/n01.wav", "第一句。", at=("s02", .6))
        with patch.object(sys, "argv", ["edit.py", "draft"]):
            film.go({"s01": "开头", "s02": "中间", "end": "片尾"})
        board = json.loads(Path("out/board.json").read_text())
        first, second, end = board["shots"]
        self.assertEqual((board["stage"], board["size"], [s["state"] for s in board["shots"]]), ("draft", [160, 90], ["draft", "final", "final"]))
        self.assertEqual((first["look"], first["camera"], first["stage"], first["seconds"]), ("late", keys, "stages/x.glb", 2.0))
        self.assertNotIn("camera", second)          # a level camera for matching old pictures is not chosen in 3D
        self.assertEqual([(line["id"], line["text"], line["at"]) for line in second["lines"]], [("n01", "第一句。", .6)])
        for s in board["shots"]:
            self.assertTrue(os.path.getsize(s["video"]) and os.path.getsize(s["poster"]))


if __name__ == "__main__":
    unittest.main()
