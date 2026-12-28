"""Offline test of how a person is modelled when the mesh cannot be unwrapped in time (studiomaker/humans.py)."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_studio  # noqa: F401          sets the offline environment

from studiomaker import humans


class PersonTests(unittest.TestCase):
    def test_a_mesh_that_takes_too_long_is_made_again_with_fewer_faces(self):
        calls = []

        class Done(Exception):
            pass

        def run(script, *args, timeout=1800):
            calls.append((script, *args))
            if calls == [("model3d.py", "out/p1")]:
                raise subprocess.TimeoutExpired(script, timeout)
            return ""
        person = humans.Person(Path(self.enterContext(tempfile.TemporaryDirectory())), {"gender": "female"})
        with patch.object(person, "run", side_effect=lambda s, *a, **k: run(s, *a, **k) if s == "model3d.py" else ""), patch.object(person, "paint"), patch.object(person, "_face_box", return_value=[0, 0, 1, 1]), \
                patch.object(person, "_lay_clean_face", side_effect=Done), self.assertRaises(Done):
            person.model()
        self.assertEqual(calls, [("model3d.py", "out/p1"), ("model3d.py", "out/p1", 300000)])


if __name__ == "__main__":
    unittest.main()
