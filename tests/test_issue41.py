import tempfile
import unittest
from pathlib import Path

from scriptorium.apply import apply_plan
from scriptorium.log import Logger
from scriptorium.models import Plan, PlannedNote
from scriptorium.ui import ConsoleUI
from scriptorium.vault import Vault
from scriptorium.warnings import WarningCode


class MergeMetadataTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.vault = Vault(root / "vault")
        self.vault.root.mkdir()
        self.note = self.vault.root / "Existing.md"
        self.conflicts = root / "conflicts"

    def merge(self, body, *, policy="apply", anchor="Section"):
        plan = Plan(
            course="Course",
            notes=[
                PlannedNote(
                    action="merge",
                    path=self.note.name,
                    title="Existing",
                    anchor=anchor,
                    body=body,
                )
            ],
        )
        return apply_plan(
            plan,
            self.vault,
            ConsoleUI(),
            Logger(),
            accept_merges=False,
            conflict_dir=self.conflicts,
            merge_policy=policy,
        )

    def test_merge_preserves_matching_scheduling_comments(self):
        prefix = b"## Earlier\r\n<!--SR:earlier-->\r\n\r\n"
        suffix = b"## Later\r\n<!--SR:later-->\r\n"
        schedule = "<!--SR:scheduled\nnext review-->"
        self.note.write_bytes(prefix + f"## Section\n\nOld text\n{schedule}\n\n".encode() + suffix)

        result = self.merge(f"New text\n{schedule}")

        self.assertEqual(result.applied_paths, [self.note.name])
        self.assertEqual(
            self.note.read_bytes(),
            prefix + f"## Section\n\nNew text\n{schedule}\n\n".encode() + suffix,
        )

    def test_merge_refuses_changes_to_scheduling_comments(self):
        first = "<!--SR:first-->"
        second = "<!--SR:second-->"
        original = f"## Section\n\nOld text\n{first}\n{second}\n".encode()
        replacements = (first, f"{second}\n{first}", f"{first}\n{second}\n{second}")
        for replacement in replacements:
            with self.subTest(replacement=replacement):
                self.note.write_bytes(original)

                result = self.merge(f"New text\n{replacement}")

                self.assertEqual(result.refused, [self.note.name])
                self.assertIn("scheduling comments", result.todos[0].text)
                self.assertEqual(self.note.read_bytes(), original)

    def test_manual_merge_preserves_existing_scheduling_comments(self):
        schedule = b"<!--SR:existing-->"
        suffix = b"## Later\r\nUntouched\r\n"
        self.note.write_bytes(b"## Section\n\nOld text\n" + schedule + b"\n\n" + suffix)

        result = self.merge("New text", policy="manual")

        self.assertEqual([record.path for record in result.conflicts], [self.note.name])
        self.assertEqual(
            self.note.read_bytes(),
            b"## Section\n\n<<<<<<< existing\nOld text\n"
            + schedule
            + b"\n=======\nNew text\n>>>>>>> scriptorium\n\n"
            + suffix,
        )

    def test_manual_merge_refuses_duplicate_scheduling_comments(self):
        original = b"## Section\n\nOld text\n<!--SR:existing-->\n"
        self.note.write_bytes(original)

        result = self.merge("New text\n<!--SR:existing-->", policy="manual")

        self.assertEqual(result.refused, [self.note.name])
        self.assertIn("scheduling comments", result.todos[0].text)
        self.assertEqual(self.note.read_bytes(), original)
        self.assertEqual(list(self.conflicts.glob("*.md")), [])

    def test_note_with_existing_conflict_is_skipped_when_anchor_is_missing(self):
        original = b"## Other\n<<<<<<< existing\nOld\n=======\nNew\n>>>>>>> scriptorium\n"
        self.note.write_bytes(original)

        result = self.merge("New text")

        self.assertEqual(result.skipped_merges, [self.note.name])
        self.assertEqual(
            [warning.code for warning in result.warnings], [WarningCode.UNRESOLVED_CONFLICT_MARKERS]
        )
        self.assertEqual(self.note.read_bytes(), original)

    def test_merge_refuses_proposed_conflict_markers(self):
        original = b"## Section\n\nOld text\n"
        self.note.write_bytes(original)
        for policy in ("apply", "manual"):
            with self.subTest(policy=policy):
                result = self.merge(
                    "<<<<<<< existing\nA\n=======\nB\n>>>>>>> proposal", policy=policy
                )

                self.assertEqual(result.refused, [self.note.name])
                self.assertIn("conflict markers", result.todos[0].text)
                self.assertEqual(self.note.read_bytes(), original)
                self.assertEqual(list(self.conflicts.glob("*.md")), [])
