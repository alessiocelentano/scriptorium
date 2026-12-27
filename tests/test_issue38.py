import contextlib
import tempfile
import unittest
from pathlib import Path

from scriptorium.state import JobStore


class SourcePathPersistenceTests(unittest.TestCase):
    def test_job_store_persists_absolute_source_and_video_paths(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        store = JobStore(root / "artifacts")
        notes = root / "notes.md"
        video = root / "lecture.mp4"
        notes.write_text("Notes", encoding="utf-8")
        video.write_bytes(b"video")

        with contextlib.chdir(root):
            state = store.create([Path(notes.name), Path(video.name)], "Course")

        loaded = store.load(state.job_id)
        self.assertEqual(loaded.sources, [str(notes), str(video)])
        self.assertEqual(loaded.video, str(video))
