"""Review the instructional sequence before any writers run."""

from pathlib import Path

from ..errors import StageError
from ..llm.client import DeepSeekClient
from ..ui import ConsoleUI
from .catalog import Catalog
from .outline import Outline, organize
from .profile import Profile, save


def approve(
    plan: Outline,
    source: Catalog,
    profile: Profile,
    ui: ConsoleUI,
    client: DeepSeekClient,
    path: Path,
) -> Outline:
    while True:
        plan = plan.ordered(source)
        save(path, plan)
        if profile.approval == "automatic":
            return plan
        response = ui.course_outline(plan.preview(source))
        if response == "y":
            return plan
        if not response:
            raise StageError("Outline awaiting approval. Resume interactively to review.")
        plan = organize(client, source, profile, plan, response)
