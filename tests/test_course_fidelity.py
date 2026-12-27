import unittest
from unittest.mock import Mock

from test_course_outline import sample

from scriptorium.course.fidelity import verify
from scriptorium.course.outline import Topic
from scriptorium.course.profile import Profile
from scriptorium.course.writer import Draft, Section
from scriptorium.errors import StageError


class Fidelity(unittest.TestCase):
    def test_checks_original_and_rejects_unknown_passages(self):
        draft = Draft(topic=Topic(title="A", passages=["p"]), parts=[Section(body="Different")])
        client = Mock()
        client.chat_json.return_value = {"findings": [{"issue": "Missing", "passage": "p"}]}
        self.assertEqual(len(verify(draft, sample(), Profile(), client, [])), 1)
        self.assertIn("private original", client.chat_json.call_args.args[1])
        client.chat_json.return_value = {"findings": [{"issue": "Missing", "passage": "invented"}]}
        with self.assertRaises(StageError):
            verify(draft, sample(), Profile(), client, [])
