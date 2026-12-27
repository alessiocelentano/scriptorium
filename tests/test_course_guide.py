import unittest
from itertools import product

from scriptorium.course.guide import guide
from scriptorium.course.profile import Profile


class WritingGuide(unittest.TestCase):
    def test_combinations_load_only_requested_instructions(self):
        p = Profile()
        for goal, style, examples, knowledge in product(
            *(p.choices(k) for k in ("goal", "style", "examples", "knowledge"))
        ):
            text = guide(Profile(style=style, goal=goal, examples=examples, knowledge=knowledge))
            self.assertEqual("No invented analogies" in text, examples == "source-only")
            self.assertEqual("Never fill gaps" in text, knowledge == "grounded")
            self.assertEqual("examinable" in text, goal == "exam")
