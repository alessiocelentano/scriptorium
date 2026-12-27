"""Compare a draft with its original passages before editorial organization."""

import json

from ..errors import StageError
from ..llm.client import DeepSeekClient
from ..models import Contract
from ..prompting import load_prompt
from .catalog import Catalog
from .profile import Profile
from .writer import Draft, batches


class Finding(Contract):
    issue: str
    passage: str


class Review(Contract):
    findings: list[Finding]


def verify(
    draft: Draft, source: Catalog, profile: Profile, client: DeepSeekClient, web: list[str]
) -> list[Finding]:
    findings = []
    for part, passages in zip(draft.parts, batches(draft.topic, source), strict=True):
        request = {
            "profile": profile.model_dump(),
            "draft": part.model_dump(),
            "passages": passages,
            "web": web,
        }
        result = Review.model_validate(
            client.chat_json(
                load_prompt("course-fidelity.md"),
                json.dumps(request, ensure_ascii=False),
                phase="course_fidelity",
            )
        )
        if any(f.passage not in passages for f in result.findings):
            raise StageError("Fidelity reviewer referenced unknown evidence")
        findings.extend(result.findings)
    return findings
