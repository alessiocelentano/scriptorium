import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scriptorium.apply import apply_revision
from scriptorium.errors import LLMError
from scriptorium.models import Revision
from scriptorium.ui import ConsoleUI
from scriptorium.vault import Vault


class RevisionTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.vault = Vault(root)
        self.path = root / "Topic.md"
        self.original = "---\r\ntags: []\r\n---\r\nOld\r\n## Flashcards\r\n<!--SR:kept-->\r\n"
        self.path.write_bytes(self.original.encode())
        self.updated = self.original.replace("Old", "New")
        self.output = io.StringIO()
        self.ui = ConsoleUI(
            accept_merges=True, interactive=True, stdout=self.output, stdin=io.StringIO("y\n")
        )

    def apply(self, body):
        return apply_revision(
            self.vault, self.ui, self.path.name, self.original, Revision(body=body)
        )

    def test_explicit_approval_applies_only_the_previewed_text(self):
        self.apply(self.updated.replace("\r\n", "\n"))
        self.assertIn("+New", self.output.getvalue())
        self.assertEqual(self.path.read_bytes(), self.updated.encode())

    def test_automatic_merge_consent_does_not_authorize_revisions(self):
        self.ui.interactive = False
        self.assertIsNone(self.apply(self.updated))
        self.assertEqual(self.path.read_bytes(), self.original.encode())

    def test_revision_cannot_touch_scheduling_metadata_or_introduce_conflicts(self):
        for value in (
            self.updated.replace("kept", "lost"),
            self.updated.replace("[]", "[x]"),
            "<<<<<<< existing\n" + self.updated,
        ):
            with self.assertRaises(LLMError):
                self.apply(value)
        self.assertEqual(self.path.read_bytes(), self.original.encode())

    def test_concurrent_edit_invalidates_review(self):
        def edit(*args):
            self.path.write_bytes(b"human edit")
            return True

        with (
            mock.patch.object(self.ui, "review_revision", side_effect=edit),
            self.assertRaises(LLMError),
        ):
            self.apply(self.updated)
        self.assertEqual(self.path.read_bytes(), b"human edit")
