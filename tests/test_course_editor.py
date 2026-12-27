import unittest
from unittest.mock import Mock

from scriptorium.course.editor import edit
from scriptorium.course.outline import Topic
from scriptorium.course.writer import Draft, Manuscript, Section
from scriptorium.errors import StageError


class Editor(unittest.TestCase):
    def test_lossless_split_and_missing_section(self):
        book = Manuscript(
            drafts=[
                Draft(
                    topic=Topic(title="A", passages=["source-id"]),
                    parts=[Section(body="## One\nA\n## Two\nB")],
                )
            ]
        )
        client = Mock()
        client.chat_json.side_effect = [
            {"summary": "a"},
            {"summary": "b"},
            {
                "reason": "Independent",
                "notes": [{"title": "One", "blocks": [0]}, {"title": "Two", "blocks": [1]}],
            },
        ]
        updated, _ = edit(book, client)
        self.assertEqual([d.body() for d in updated.drafts], ["## One\nA", "## Two\nB"])
        self.assertNotIn("source-id", str(client.chat_json.call_args_list))
        client.chat_json.side_effect = [
            {"summary": "a"},
            {"summary": "b"},
            {"reason": "Dropped", "notes": [{"title": "One", "blocks": [0]}]},
        ]
        with self.assertRaises(StageError):
            edit(book, client)
