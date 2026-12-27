"""Plan from source descriptions. Keep the full passages out of orchestration."""

import json
from graphlib import CycleError, TopologicalSorter

from pydantic import Field, field_validator

from ..errors import StageError
from ..llm.client import DeepSeekClient
from ..models import Contract
from ..prompting import load_prompt
from .catalog import Catalog
from .profile import Profile, safe_name


class Topic(Contract):
    title: str
    module: str = ""
    objective: str = ""
    sections: list[str] = []
    requires: list[str] = []
    passages: list[str] = Field(min_length=1)

    @field_validator("title")
    @classmethod
    def title_only(cls, value: str) -> str:
        return safe_name(value.strip())


class Outline(Contract):
    topics: list[Topic] = []

    def ordered(self, source: Catalog) -> "Outline":
        by_title = {t.title: t for t in self.topics}
        if len({t.title.casefold() for t in self.topics}) != len(self.topics):
            raise StageError("Duplicate course topic")
        if any(set(t.requires) - by_title.keys() for t in self.topics):
            raise StageError("Unknown topic prerequisite")
        refs = {p for t in self.topics for p in t.passages}
        if refs != set(source.index()):
            raise StageError("Course outline contains missing or unknown source passages")
        try:
            order = TopologicalSorter({t.title: t.requires for t in self.topics}).static_order()
            return Outline(topics=[by_title[k] for k in order])
        except CycleError as exc:
            raise StageError("Circular course prerequisites") from exc

    def preview(self, catalog: Catalog) -> str:
        refs = catalog.references()
        rows = []
        for i, t in enumerate(self.topics, 1):
            rows.extend(
                [
                    f"{i}. {t.module} / {t.title}",
                    t.objective,
                    "Requires: " + ", ".join(t.requires),
                    "Sections: " + " | ".join(t.sections),
                ]
            )
            rows.extend("  " + refs[key] for key in t.passages)
        return "\n".join(rows)


class Proposal(Contract):
    topics: list[Topic] = Field(min_length=1)


def organize(
    client: DeepSeekClient, source: Catalog, profile: Profile, previous: Outline, feedback: str = ""
) -> Outline:
    passages = source.index()
    known = {
        t.title: t.model_copy(update={"passages": [p for p in t.passages if p in passages]})
        for t in previous.topics
    }
    assigned = {pid for t in known.values() for pid in t.passages}
    pending = [p for p in passages if p not in assigned or feedback]
    names = {p.id: d.name for d in source.documents for p in d.passages}
    if not pending and not known:
        raise StageError("No passages to organize")
    if feedback:
        known = {}
    for i in range(0, len(pending), 24):
        batch = pending[i : i + 24]
        data = {
            "profile": profile.model_dump(),
            "feedback": feedback,
            "previous": [t.title for t in previous.topics] if feedback else [],
            "existing": [[t.title, t.module, t.requires] for t in known.values()],
            "passages": [
                {
                    "id": key,
                    "source": names[key],
                    "summary": passages[key].description.summary,
                    "topics": passages[key].description.topics,
                    "requires": passages[key].description.prerequisites,
                }
                for key in batch
            ],
        }
        proposal = Proposal.model_validate(
            client.chat_json(
                load_prompt("course-outline.md"),
                json.dumps(data, ensure_ascii=False),
                phase="course_outline",
            )
        )
        if {p for t in proposal.topics for p in t.passages} != set(batch):
            raise StageError("Every passage in the planning batch must have a destination")
        for topic in proposal.topics:
            old = known.get(topic.title)
            if old:
                for key in ("sections", "requires", "passages"):
                    setattr(
                        topic, key, list(dict.fromkeys(getattr(old, key) + getattr(topic, key)))
                    )
                topic.module = old.module or topic.module
                topic.objective = old.objective or topic.objective
            known[topic.title] = topic
    return Outline(topics=[t for t in known.values() if t.passages]).ordered(source)
