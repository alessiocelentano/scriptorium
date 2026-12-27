import tempfile
import unittest
from pathlib import Path

from scriptorium.config import Config
from scriptorium.course.profile import Profiles, assignments
from scriptorium.errors import ConfigurationError


class Preferences(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = Profiles(Config(notes_root=root, artifacts_dir=root / "data"))

    def test_precedence_and_no_job_leak(self):
        self.store.update("AI", assignments(["goal=textbook"]))
        self.store.update("", {"style": "academic"})
        self.assertEqual(self.store.load("AI", {"goal": "exam"}).goal, "exam")
        self.assertEqual(self.store.load("AI").goal, "textbook")
        self.assertEqual(self.store.load("AI").style, "academic")

    def test_reject_unsafe_names_and_invalid_updates(self):
        for name, value in [("../a", {}), ("AI", {"folder": "../bad"}), ("AI", {"workers": 0})]:
            with self.assertRaises(ConfigurationError):
                self.store.update(name, value)
        self.assertFalse(self.store.path("AI").exists())
