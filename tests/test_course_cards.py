import unittest
from unittest.mock import Mock

from scriptorium.course.cards import generate
from scriptorium.models import Plan, PlannedNote


class CourseCards(unittest.TestCase):
    def test_limit_and_validate(self):
        plan = Plan(
            course="AI",
            notes=[
                PlannedNote(
                    title="A", path="A.md", body="Final", action="create", course_content=True
                )
            ],
        )
        client = Mock()
        client.chat_json.return_value = {
            "cards": [
                {"front": "Bad -->", "back": "invalid"},
                {"front": "What is a graph?", "back": "Vertices and edges"},
            ]
        }
        generate(plan, client, 1)
        self.assertEqual(client.chat_json.call_args.args[1], "Final")
        self.assertEqual(plan.notes[0].flashcards[0].front, "What is a graph?")
