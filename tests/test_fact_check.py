import io
import json
import os
import unittest
from unittest.mock import Mock, patch

from scriptorium.fact_check import SearchHit, check_note, check_sentence, search

HIT = SearchHit(url="https://example.org/sky", content="Earth has one natural satellite.")
VERDICT = {
    "verdict": "contradicted",
    "reason": "Count differs",
    "evidence": [{"index": 0, "quote": "one natural satellite"}],
    "replacement": "Earth has one moon.",
}


class WebChecks(unittest.TestCase):
    def test_exact_quote_and_order_preserve_structure(self):
        client = Mock()
        client.chat_json.side_effect = [{"query": "Earth moon count"}, VERDICT, {"query": ""}]
        text = (
            "---\ntags: []\n---\n# Sky\n> Earth has two moons. Look up!\n"
            "~~~\nleave this alone\n~~~\n## Flashcards\ncard\n"
        )
        with patch("scriptorium.fact_check.search", return_value=[HIT]) as lookup:
            note, new = check_note(client, "Sky.md", text, 8)
        lookup.assert_called_once_with("Earth moon count")
        self.assertEqual(new, text.replace("two moons", "one moon"))
        self.assertEqual([x.line for x in note.findings], [5, 5])
        self.assertEqual(note.findings[0].citations, [(HIT.url, "one natural satellite")])
        self.assertEqual(note.findings[1].verdict, "skipped")

    def test_no_correction_from_unmatched_or_inconclusive_results(self):
        for result in [
            dict(VERDICT, evidence=[]),
            dict(VERDICT, verdict="uncertain"),
            dict(VERDICT, evidence=[{"index": 0, "quote": "made up quotation"}]),
            dict(VERDICT, evidence=[{"index": 9, "quote": "one natural satellite"}]),
        ]:
            client = Mock()
            client.chat_json.side_effect = [{"query": "moons"}, result]
            with patch("scriptorium.fact_check.search", return_value=[HIT]):
                item = check_sentence(client, "Earth has two moons.", 1)
            self.assertEqual(item.verdict, "uncertain")
            self.assertFalse(item.replacement)

    def test_private_identifiers_skip_search(self):
        with patch("scriptorium.fact_check.search") as lookup:
            item = check_sentence(Mock(), "Email me at reader@example.org.", 1)
            self.assertEqual(item.verdict, "skipped")
            lookup.assert_not_called()

    def test_search_transport(self):
        reply = io.BytesIO(json.dumps({"results": [HIT.model_dump()]}).encode())
        with (
            patch.dict(os.environ, TAVILY_API_KEY="dummy"),
            patch("urllib.request.urlopen", return_value=reply) as http,
        ):
            self.assertEqual(search("moons"), [HIT])
            request = http.call_args.args[0]
            self.assertEqual(request.full_url, "https://api.tavily.com/search")
            self.assertEqual(json.loads(request.data)["query"], "moons")
            self.assertNotIn(b"dummy", request.data)
