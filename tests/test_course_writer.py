import json
import unittest
from unittest.mock import Mock

from test_course_outline import sample

from scriptorium.course.outline import Topic
from scriptorium.course.profile import Profile
from scriptorium.course.writer import Concept, write_topic
from scriptorium.errors import StageError


class Writer(unittest.TestCase):
    def test_raw_passages_and_prerequisite_scope(self):
        client = Mock()
        client.chat_json.return_value = {"body": "Explanation"}
        t = Topic(title="B", requires=["A"], passages=["p"])
        write_topic(t, sample(), Profile(), client, {"A": [Concept(term="Cost", definition="Sum")]})
        payload = json.loads(client.chat_json.call_args.args[1])
        self.assertEqual(payload["passages"]["p"], "private original")
        self.assertEqual(payload["prerequisites"]["A"][0]["term"], "Cost")
        client.chat_json.return_value = {"body": "<!--DRAFT: bad -->"}
        with self.assertRaises(StageError):
            write_topic(t, sample(), Profile(), client, {})
