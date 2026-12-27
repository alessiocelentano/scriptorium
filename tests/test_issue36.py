import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_pipeline import compose_response, extract_response, outline_response
from test_planning import FakeClient

from scriptorium.config import Config
from scriptorium.log import Logger
from scriptorium.pipeline import Pipeline, RunOptions
from scriptorium.ui import ConsoleUI


class PreviewCourseIndexTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.vault = root / "vault"
        self.vault.mkdir()
        self.moc = self.vault / "Search MOC.md"
        self.source = root / "lecture.md"
        self.source.write_text("A heuristic estimates the cost to the goal.\n", encoding="utf-8")
        self.config = Config(notes_root=self.vault, artifacts_dir=root / "home")
        self.client = FakeClient([extract_response(), outline_response(), compose_response()])
        self.enterContext(
            mock.patch("scriptorium.pipeline.DeepSeekClient", return_value=self.client)
        )

    def pipeline(self):
        ui = ConsoleUI(yes=True, interactive=False, stdout=io.StringIO())
        return Pipeline(self.config, ui, Logger(sink=lambda _: None))

    def preview(self):
        state = self.pipeline().run([self.source], RunOptions(course="Search", dry_run=True))
        self.assertEqual(list(self.vault.iterdir()), [])
        return state.job_id

    def test_apply_preserves_index_created_after_preview(self):
        job_id = self.preview()
        before = b"# My Search Index\n\n## Contents\n- [[Earlier Note]]\n"
        after = b"\n## About\n\nMy course notes.\n"
        self.moc.write_bytes(before + after)

        self.pipeline().resume(job_id, RunOptions())

        contents = self.moc.read_bytes()
        self.assertTrue(contents.startswith(before))
        self.assertTrue(contents.endswith(after))
        self.assertEqual(contents.count(b"[[Test Note]]"), 1)

    def test_repeated_preview_restores_index_in_each_sandbox(self):
        job_id = self.preview()
        for _ in range(2):
            pipeline = self.pipeline()
            pipeline.resume(job_id, RunOptions(dry_run=True))
            self.assertEqual(list(self.vault.iterdir()), [])
            result = json.loads(pipeline.store.artifact(job_id, "apply.json").read_text())
            self.assertEqual(len(result["moc"]), 1)
            self.assertIn("[[Test Note]]", result["moc"][0]["diff"])

        self.pipeline().resume(job_id, RunOptions())
        contents = self.moc.read_bytes()
        self.assertEqual(contents.count(b"[[Test Note]]"), 1)

        self.pipeline().resume(job_id, RunOptions())
        self.assertEqual(self.moc.read_bytes(), contents)
        self.assertEqual(len(self.client.prompts), 3)
