import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_pipeline import compose_response, extract_response, outline_response

from scriptorium.config import Config
from scriptorium.errors import StageError
from scriptorium.log import Logger
from scriptorium.pipeline import Pipeline, RunOptions
from scriptorium.state import Stage
from scriptorium.ui import ConsoleUI


class ReportRetryTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.vault = root / "vault"
        self.vault.mkdir()
        self.source = root / "lecture.md"
        self.source.write_text("A heuristic estimates the cost to the goal.", encoding="utf-8")
        self.events = []
        self.pipeline = Pipeline(
            Config(notes_root=self.vault, artifacts_dir=root / "home", llm_api_key="test-key"),
            ConsoleUI(yes=True, interactive=False, stdout=io.StringIO()),
            Logger(sink=lambda _: None),
            on_event=self.events.append,
        )
        self.chat = self.enterContext(
            mock.patch(
                "scriptorium.llm.client.DeepSeekClient.chat_json",
                side_effect=[extract_response(), outline_response(), compose_response()],
            )
        )

    def assert_report_resumes(self):
        state, = self.pipeline.store.resumable()
        self.assertEqual(state.status(Stage.REPORT), "failed")
        self.assertFalse(state.completed())
        self.assertEqual(state.status(Stage.CLEANUP), "done")
        note = self.vault / "Test Note.md"
        before = note.read_bytes()
        self.assertIn(b"<!--DRAFT:", before)
        report = self.pipeline.store.artifact(state.job_id, "report.md")
        self.assertFalse(report.exists())

        self.events.clear()
        resumed = self.pipeline.resume(state.job_id, RunOptions())

        self.assertTrue(resumed.completed())
        self.assertIsNone(resumed.error)
        self.assertIn("Status: complete", report.read_text(encoding="utf-8"))
        self.assertEqual(note.read_bytes(), before)
        self.assertEqual(self.chat.call_count, 3)
        self.assertEqual(
            [event["stage"] for event in self.events if event["type"] == "stage_start"],
            [Stage.REPORT.value],
        )
        self.assertEqual(self.pipeline.store.resumable(), [])

    def test_report_render_failure_leaves_the_job_resumable(self):
        with (
            mock.patch.object(self.pipeline, "_report_markdown", side_effect=ValueError("render")),
            self.assertRaisesRegex(StageError, "report: render"),
        ):
            self.pipeline.run([self.source], RunOptions(course="Search"))
        self.assert_report_resumes()

    def test_report_write_failure_keeps_the_stage_error(self):
        write_text = self.pipeline._write_text

        def write_with_report_failure(path, text):
            if path.name == "report.md":
                raise OSError("disk")
            write_text(path, text)

        with (
            mock.patch.object(self.pipeline, "_write_text", side_effect=write_with_report_failure),
            self.assertRaisesRegex(StageError, "report: disk"),
        ):
            self.pipeline.run([self.source], RunOptions(course="Search"))
        self.assert_report_resumes()
