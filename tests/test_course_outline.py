import unittest
from unittest.mock import Mock

from scriptorium.course.catalog import Catalog, Description, Document, Passage
from scriptorium.course.outline import Outline, Topic, organize
from scriptorium.course.profile import Profile
from scriptorium.errors import StageError


def sample():
    p = Passage(
        id="p",
        text="private original",
        start=0,
        end=16,
        description=Description(summary="Overview", topics=["A", "B"]),
    )
    return Catalog(documents=[Document(key="d", digest="v", name="Lecture", passages=[p])])


class Planning(unittest.TestCase):
    def test_many_topics_one_passage(self):
        client = Mock()
        client.chat_json.return_value = {
            "topics": [
                {"title": "B", "requires": ["A"], "passages": ["p"]},
                {"title": "A", "passages": ["p"]},
            ]
        }
        outline = organize(client, sample(), Profile(), Outline())
        self.assertEqual([t.title for t in outline.topics], ["A", "B"])
        self.assertNotIn("private original", client.chat_json.call_args.args[1])
        self.assertEqual(outline, organize(client, sample(), Profile(), outline))
        self.assertEqual(client.chat_json.call_count, 1)

    def test_unknown_missing_and_circular_dependencies(self):
        for req, ids in [(["A"], ["p"]), (["B"], ["p"]), ([], ["bad"])]:
            with self.assertRaises(StageError):
                Outline(topics=[Topic(title="A", requires=req, passages=ids)]).ordered(sample())
