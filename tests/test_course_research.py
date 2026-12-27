import unittest
from unittest.mock import patch

from scriptorium.course.outline import Topic
from scriptorium.course.profile import Profile
from scriptorium.course.research import research
from scriptorium.errors import ConfigurationError
from scriptorium.fact_check import SearchHit


class Research(unittest.TestCase):
    def test_limit_to_topic_and_permitted_contributions(self):
        topic = Topic(title="Graphs", passages=["private-id"])
        hit = SearchHit(url="https://example.org", content="sample")
        with patch("scriptorium.course.research.search", return_value=[hit]) as lookup:
            self.assertEqual(research(topic, Profile()), ([], []))
            with self.assertRaises(ConfigurationError):
                research(topic, Profile(research="web", examples="source-only"))
            lookup.assert_not_called()
            self.assertEqual(research(topic, Profile(research="web")), (["[1] sample"], [hit.url]))
            lookup.assert_called_once_with("Graphs worked example")
