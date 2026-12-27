import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scriptorium.apply import apply_plan
from scriptorium.log import Logger
from scriptorium.models import Plan, PlannedNote
from scriptorium.ui import ConsoleUI
from scriptorium.vault import Vault
from scriptorium.warnings import WarningCode


class StaleMergeTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.vault = Vault(root)
        self.path = root / "Example.md"
        self.conflicts = root / "conflicts"
        self.note = PlannedNote(
            action="merge",
            path=self.path.name,
            title="Example",
            anchor="Section",
            body="## Section\n\nproposed\n",
        )
        self.path.write_bytes(b"## Section\n\noriginal\n")

    def apply_with_review(self, review):
        plan = Plan(course="Course", notes=[self.note])
        ui = ConsoleUI()
        with patch.object(ui, "review_merge", side_effect=review) as review_merge:
            result = apply_plan(
                plan,
                self.vault,
                ui,
                Logger(),
                accept_merges=False,
                conflict_dir=self.conflicts,
            )
        review_merge.assert_called_once()
        return result

    def assert_refused(self, result):
        self.assertEqual(result.refused, [self.note.path])
        self.assertEqual(result.applied_paths, [])
        self.assertEqual(result.conflicts, [])
        warning, = result.warnings
        self.assertEqual(warning.code, WarningCode.WRITE_REFUSED)
        self.assertEqual(warning.source, self.note.path)

    def test_removing_an_empty_note_during_review_does_not_recreate_it(self):
        self.note.anchor = None
        self.path.write_bytes(b"")

        def review(note, preview):
            self.path.unlink()
            return "apply"

        self.assert_refused(self.apply_with_review(review))
        self.assertFalse(self.path.exists())

    def test_invalid_utf8_saved_during_review_refuses_the_merge(self):
        saved = b"## Section\n\noriginal\xff\n"

        def review(note, preview):
            self.path.write_bytes(saved)
            return "apply"

        self.assert_refused(self.apply_with_review(review))
        self.assertEqual(self.path.read_bytes(), saved)

    def test_manual_merge_discards_preview_after_line_endings_change(self):
        saved = self.path.read_bytes().replace(b"\n", b"\r\n")

        def review(note, preview):
            self.path.write_bytes(saved)
            return "manual"

        self.assert_refused(self.apply_with_review(review))
        self.assertEqual(self.path.read_bytes(), saved)
        self.assertFalse(self.conflicts.exists())
