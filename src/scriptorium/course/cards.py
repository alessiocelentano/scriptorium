"""Generate draft candidates only after editorial decisions are final."""

from ..flashcards import validate_flashcard
from ..llm.client import DeepSeekClient
from ..models import Contract, Flashcard, Plan
from ..prompting import load_prompt


class Cards(Contract):
    cards: list[Flashcard]


def generate(plan: Plan, client: DeepSeekClient, limit: int) -> None:
    for note in plan.notes:
        for i in range(0, len(note.body), 12000):
            response = Cards.model_validate(
                client.chat_json(
                    load_prompt("course-cards.md"), note.body[i : i + 12000], phase="course_cards"
                )
            )
            for card in response.cards:
                if validate_flashcard(card) or card in note.flashcards:
                    continue
                card.note_path = None
                note.flashcards.append(card)
                if len(note.flashcards) >= limit:
                    break
            if len(note.flashcards) >= limit:
                break
