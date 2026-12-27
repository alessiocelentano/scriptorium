import tempfile
import unittest
from pathlib import Path

from scriptorium.apply import _merged_text
from scriptorium.course.outline import Topic
from scriptorium.course.profile import Profile
from scriptorium.course.publication import resolve
from scriptorium.course.writer import Draft, Manuscript, Section
from scriptorium.vault import Vault


class Publication(unittest.TestCase):
    def test_isolate_study_and_extend_existing_knowledge_before_cards(self):
        vault = Vault(Path(self.enterContext(tempfile.TemporaryDirectory())))
        tail = "## Flashcards\n<!--SR:kept-->\n"
        vault.write_new("Graphs.md", "Old\n" + tail)
        book = Manuscript(
            drafts=[Draft(topic=Topic(title="Graphs", passages=["a"]), parts=[Section(body="New")])]
        )
        study = resolve("AI", Profile(), book, vault)
        self.assertEqual(study.notes[0].path, "Courses/AI/Graphs.md")
        kb = resolve("AI", Profile(purpose="knowledge"), book, vault)
        self.assertEqual(kb.notes[0].path, "Graphs.md")
        self.assertEqual(_merged_text(vault, kb.notes[0]), "Old\nNew\n\n" + tail)
