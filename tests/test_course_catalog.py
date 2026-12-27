import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from scriptorium.course.catalog import Catalog, catalog
from scriptorium.sources import TextSource


class SourceAnalysis(unittest.TestCase):
    def test_isolation_order_chunks_and_incremental_reuse(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        sources = [
            TextSource("s1", "a", "document", root / "a", "x" * 12001),
            TextSource("s2", "b", "media", root / "b", "[00:02] limits"),
        ]
        client = Mock()
        client.chat_json.return_value = {"summary": "Bound", "topics": ["limits"]}
        factory = Mock(return_value=client)
        first = catalog(sources, Catalog(), root, factory, 2)
        self.assertEqual(factory.call_count, 2)
        self.assertEqual([d.name for d in first.documents], ["a", "b"])
        self.assertEqual("".join(p.text for p in first.documents[0].passages), sources[0].text)
        self.assertEqual(len(first.index()), 4)
        self.assertEqual(first, catalog(sources[:1], first, root, factory, 1))
        self.assertEqual(client.chat_json.call_count, 4)
