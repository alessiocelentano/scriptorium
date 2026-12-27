"""Rearrange only unpublished Markdown sections. Never send source files to the editor."""

import json
import re

from pydantic import Field

from ..errors import StageError
from ..llm.client import DeepSeekClient
from ..models import Contract
from ..prompting import load_prompt
from .outline import Topic
from .writer import Draft, Manuscript, Section


class Placement(Contract):
    title: str
    blocks: list[int] = Field(min_length=1)


class Arrangement(Contract):
    reason: str = ""
    notes: list[Placement]


def blocks(text: str) -> list[str]:
    parts = []
    current = []
    fence = ""
    for line in text.splitlines(keepends=True):
        if line.startswith(("```", "~~~")):
            if not fence:
                fence = line[:3]
            elif line.startswith(fence):
                fence = ""
        if not fence and re.match(r"^##\s", line) and current:
            parts.append("".join(current))
            current = []
        current.append(line)
    if current:
        parts.append("".join(current))
    return parts


def edit(book: Manuscript, client: DeepSeekClient) -> tuple[Manuscript, str]:
    entries = [(d, block) for d in book.drafts for part in d.parts for block in blocks(part.body)]
    if not entries:
        return book, ""
    summaries = []
    for i, (draft, block) in enumerate(entries):
        pieces = []
        for start in range(0, len(block), 8000):
            item = Summary.model_validate(
                client.chat_json(
                    load_prompt("course-read.md"), block[start : start + 8000], phase="course_read"
                )
            )
            pieces.append(item.summary)
        summaries.append((i, draft.topic.title, " ".join(pieces)[:500]))
    proposal = Arrangement.model_validate(
        client.chat_json(
            load_prompt("course-editor.md"),
            json.dumps(summaries, ensure_ascii=False),
            phase="course_editor",
        )
    )
    if not proposal.notes:
        return book, ""
    if not proposal.reason.strip() or sorted(
        n for note in proposal.notes for n in note.blocks
    ) != list(range(len(entries))):
        raise StageError("Editorial proposal lost or duplicated a section")
    if len({n.title.casefold() for n in proposal.notes}) != len(proposal.notes):
        raise StageError("Duplicate editorial destination")
    revised = []
    for placement in proposal.notes:
        members = [entries[n] for n in placement.blocks]
        docs = [d for d, _ in members]
        topic = Topic(
            title=placement.title,
            module=docs[0].topic.module,
            passages=list(dict.fromkeys(p for d in docs for p in d.topic.passages)),
            requires=list(
                dict.fromkeys(r for d in docs for r in d.topic.requires if r != placement.title)
            ),
        )
        parts = [Section(body=b) for _, b in members]
        revised.append(
            Draft(
                topic=topic,
                parts=parts,
                bibliography=list(dict.fromkeys(u for d in docs for u in d.bibliography)),
            )
        )
    return Manuscript(drafts=revised), proposal.reason


class Summary(Contract):
    summary: str = Field(max_length=500)
