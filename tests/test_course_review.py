import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from test_course_outline import sample

from scriptorium.course.outline import Outline, Topic
from scriptorium.course.profile import Profile
from scriptorium.course.review import approve
from scriptorium.errors import StageError
from scriptorium.ui import ConsoleUI


class Approval(unittest.TestCase):
    def test_revision_and_explicit_confirmation(self):
        client = Mock()
        client.chat_json.return_value = {"topics": [{"title": "After", "passages": ["p"]}]}
        initial = Outline(topics=[Topic(title="Before", passages=["p"])])
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "plan.json"
        ui = ConsoleUI(
            stdin=io.StringIO("Rename it to After\ny\n"), stdout=io.StringIO(), interactive=True
        )
        result = approve(initial, sample(), Profile(), ui, client, path)
        self.assertEqual(result.topics[0].title, "After")
        self.assertIn("Rename it to After", client.chat_json.call_args.args[1])
        ui.interactive = False
        with self.assertRaises(StageError):
            approve(initial, sample(), Profile(), ui, client, path)
