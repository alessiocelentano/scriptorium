"""Load only instructions relevant to this course and output format."""

from importlib.resources import files

from ..prompting import study_writing_guide
from .profile import Profile


def guide(profile: Profile) -> str:
    folder = files("scriptorium").joinpath("skills", "write-study-notes")
    modules = [
        f"goal-{profile.goal}",
        f"style-{profile.style}",
        profile.knowledge,
        profile.examples,
        profile.purpose,
        f"format-{profile.preset}",
        profile.discipline,
    ]
    return "\n\n".join(
        [
            study_writing_guide(),
            *(folder.joinpath(key + ".md").read_text(encoding="utf-8").strip() for key in modules),
        ]
    )
