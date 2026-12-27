"""Write in dependency order from actual evidence with bounded request sizes."""

import json
from collections.abc import Iterator

from pydantic import Field

from ..errors import StageError
from ..llm.client import DeepSeekClient
from ..models import Contract
from ..prompting import load_prompt
from .catalog import Catalog
from .guide import guide
from .outline import Topic
from .profile import Profile


class Concept(Contract):
    term: str
    definition: str
    aliases: list[str] = []
    notation: str = ""
    depth: str = ""
    properties: list[str] = []


class Section(Contract):
    body: str = Field(min_length=1)
    concepts: list[Concept] = []
    derived: list[str] = []
    generated: list[str] = []
    external: list[str] = []


class Draft(Contract):
    topic: Topic
    parts: list[Section]
    bibliography: list[str] = []

    def body(self) -> str:
        body = "\n\n".join(p.body.strip() for p in self.parts)
        if self.bibliography:
            body += "\n\n## References\n\n" + "\n".join(f"- {url}" for url in self.bibliography)
        return body


class Manuscript(Contract):
    drafts: list[Draft] = []

    def register(self) -> dict[str, list[Concept]]:
        return {d.topic.title: [c for part in d.parts for c in part.concepts] for d in self.drafts}


def batches(topic: Topic, catalog: Catalog) -> Iterator[dict[str, str]]:
    index = catalog.index()
    for i in range(0, len(topic.passages), 4):
        yield {key: index[key].text for key in topic.passages[i : i + 4]}


def write_topic(
    topic: Topic,
    catalog: Catalog,
    profile: Profile,
    client: DeepSeekClient,
    register: dict[str, list[Concept]],
    *,
    evidence: list[str] | None = None,
    targets: list[str] | None = None,
    experimental: bool = True,
) -> Draft:
    parts = []
    prerequisites = {
        name: [c.model_dump() for c in register.get(name, [])[:15]] for name in topic.requires
    }
    for passages in batches(topic, catalog):
        request = {
            "profile": profile.model_dump(),
            "assignment": topic.model_dump(exclude={"passages"}),
            "introduced": list(register)[-100:],
            "prerequisites": prerequisites,
            "prior_section": parts[-1].body[-1600:] if parts else "",
            "passages": passages,
            "web": evidence or [],
            "related": targets or [],
        }
        instructions = load_prompt("course-write.md")
        if experimental:
            instructions += "\n" + guide(profile)
        part = Section.model_validate(
            client.chat_json(instructions, json.dumps(request, ensure_ascii=False), phase="compose")
        )
        if not part.body.strip() or any(
            mark in part.body
            for mark in (
                "<!--DRAFT:",
                "<!--SR:",
                "<<<<<<<",
                ">>>>>>>",
                "## Flashcards",
                ";;;",
                "???",
                "{{c",
            )
        ):
            raise StageError("Unsafe or empty draft from the writer")
        if part.external and not evidence:
            raise StageError("External claims require retrieved sources")
        parts.append(part)
    return Draft(topic=topic, parts=parts)
