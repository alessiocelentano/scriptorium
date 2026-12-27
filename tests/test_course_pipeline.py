import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scriptorium.cli import main
from scriptorium.config import load_config
from scriptorium.course.profile import Profiles


class CourseJourney(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.vault = self.root / "vault"
        self.vault.mkdir()
        self.source = self.root / "lecture.txt"
        self.source.write_text("A graph contains vertices.")
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "SCRIPTORIUM_NOTES_ROOT": str(self.vault),
                    "SCRIPTORIUM_ARTIFACTS_DIR": str(self.root / "data"),
                    "SCRIPTORIUM_LLM_API_KEY": "offline",
                },
                clear=True,
            )
        )
        self.enterContext(
            patch("scriptorium.config._config_path", return_value=self.root / "config.toml")
        )
        self.calls = []
        self.enterContext(patch("scriptorium.llm.client.DeepSeekClient.chat_json", self.answer))
        self.home = Profiles(load_config()).root("AI")

    def answer(self, system, user, *, phase, **kwargs):
        self.calls.append(phase)
        if phase == "course_analysis":
            return {"summary": "Graphs", "topics": ["Graphs"]}
        if phase == "course_outline":
            return {
                "topics": [
                    {"title": "Graphs", "passages": [p["id"] for p in json.loads(user)["passages"]]}
                ]
            }
        if phase == "compose":
            return {"body": "## Graphs\n\n" + next(iter(json.loads(user)["passages"].values()))}
        if phase == "course_fidelity":
            return {"findings": []}
        if phase == "course_read":
            return {"summary": "Graphs"}
        if phase == "course_editor":
            return {"notes": []}
        if phase == "course_cards":
            return {"cards": [{"front": "What does a graph contain?", "back": "Vertices."}]}
        raise AssertionError(phase)

    def invoke(self, *args, expected=0):
        stream = io.StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            code = main([*map(str, args), "--non-interactive"])
        self.assertEqual(code, expected, stream.getvalue())

    def run_course(self, *args, expected=0):
        self.invoke(
            "run",
            self.source,
            "--workspace",
            "AI",
            "--set",
            "approval=automatic",
            *args,
            expected=expected,
        )

    def test_preview_apply_then_increment_and_repeat(self):
        self.run_course("--dry-run", "--full-course")
        self.assertFalse((self.home / "current.json").exists())
        self.assertFalse(list(self.vault.iterdir()))
        self.assertLess(self.calls.index("course_editor"), self.calls.index("course_cards"))
        self.calls.clear()
        self.invoke("resume")
        self.assertEqual(self.calls, [])
        note = self.vault / "Courses/AI/Graphs.md"
        self.assertIn("<!--DRAFT:", note.read_text())
        self.assertIn("[[Graphs]]", (note.parent / "AI MOC.md").read_text())
        self.source = self.root / "second.txt"
        self.source.write_text("Edges connect vertices.")
        self.run_course("--accept-merges")
        self.assertIn("Edges connect", note.read_text())
        self.assertEqual(note.read_text().count("A graph contains"), 1)
        self.assertEqual(self.calls.count("course_analysis"), 1)
        before = note.read_bytes()
        self.calls.clear()
        self.run_course("--accept-merges")
        self.assertEqual(self.calls, [])
        self.assertEqual(before, note.read_bytes())

    def test_pause_before_composition(self):
        self.invoke("run", self.source, "--workspace", "AI", expected=1)
        self.assertEqual(self.calls, ["course_analysis", "course_outline"])
        self.assertFalse(list(self.vault.iterdir()))

    def test_integration_uses_saved_catalog_when_lecture_is_unavailable(self):
        self.run_course()
        study = self.vault / "Courses/AI/Graphs.md"
        original = study.read_bytes()
        self.source.rename(self.root / "archived.txt")
        self.calls.clear()
        self.invoke("integrate", "AI", "--set", "approval=automatic")
        self.assertNotIn("course_analysis", self.calls)
        self.assertIn("A graph contains", (self.vault / "Knowledge/Graphs.md").read_text())
        self.assertEqual(study.read_bytes(), original)

    def test_blind_comparison_retains_guide_and_evidence(self):
        self.run_course("--compare-writing")
        key = next((self.root / "data/jobs").glob("*/drafts/*/key.json"))
        meta = json.loads(key.read_text())
        self.assertIn(meta["candidate"], ["A", "B"])
        self.assertTrue(meta["sources"])
        self.assertEqual(len(meta["guide_digest"]), 64)
        self.assertEqual(self.calls.count("compose"), 2)
        for label in ["A", "B"]:
            self.assertIn("vertices", (key.parent / f"{label}.md").read_text())
        self.assertEqual(list(self.vault.iterdir()), [])
