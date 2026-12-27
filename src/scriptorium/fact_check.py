"""Read-only web research for individual sentences in the final note body."""

import json
import os
import re
import urllib.request
from urllib.parse import urlsplit

from pydantic import ValidationError

from .errors import LLMError, StageError
from .llm.client import DeepSeekClient
from .models import Assessment, Contract, FactQuery, Finding, NoteCheck
from .prompting import load_prompt


class SearchHit(Contract):
    url: str
    content: str


class SearchResponse(Contract):
    results: list[SearchHit]


def search(query: str) -> list[SearchHit]:
    key = os.getenv("TAVILY_API_KEY", "").strip()
    if not key:
        raise StageError("Set TAVILY_API_KEY or turn off fact checking.")
    request = urllib.request.Request(
        "https://api.tavily.com/search",
        data=json.dumps({"query": query, "max_results": 5, "include_answer": False}).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            hits = SearchResponse.model_validate_json(reply.read()).results
        return [
            SearchHit(url=h.url, content=h.content[:3000])
            for h in hits[:5]
            if urlsplit(h.url).scheme == "https" and urlsplit(h.url).hostname
        ]
    except (OSError, ValueError) as exc:
        raise StageError("Web search failed. Check Tavily access and resume the job.") from exc


def check_sentence(client: DeepSeekClient, sentence: str, line: int) -> Finding:
    item = Finding(sentence=sentence, line=line, verdict="uncertain", reason="No usable evidence")
    if re.search(r"@|://|\[\[|[/\\]|\d{7,}", sentence) or len(sentence) > 2400:
        item.verdict = "skipped"
        item.reason = "Protected link, identifier or oversized passage"
        return item
    try:
        query = FactQuery.model_validate(
            client.chat_json(load_prompt("fact-query.md"), sentence, phase="fact_query")
        ).query.strip()
        if not query or re.search(r"@|://|[/\\]|\d{7,}|[\r\n]", query):
            item.verdict = "skipped"
            item.reason = "No public query"
            return item
        item.query = query
        hits = search(query)
        if not hits:
            return item
        payload = json.dumps({"sentence": sentence, "results": [h.model_dump() for h in hits]})
        assessment = Assessment.model_validate(
            client.chat_json(load_prompt("fact-verdict.md"), payload, phase="fact_verdict")
        )
    except (ValidationError, LLMError):
        item.reason = "Model could not provide a valid assessment"
        return item
    if not assessment.evidence or any(
        e.index >= len(hits) or e.quote not in hits[e.index].content or not e.quote.strip()
        for e in assessment.evidence
    ):
        item.reason = "Missing or unmatched evidence"
        return item
    item.citations = [(hits[e.index].url, e.quote) for e in assessment.evidence]
    item.reason = assessment.reason
    item.verdict = assessment.verdict
    replacement = assessment.replacement.strip()
    if (
        item.verdict == "contradicted"
        and replacement
        and replacement != sentence
        and not re.search(r"[\r\n<>]|\[\[|://|\]\(|^#|^---", replacement)
    ):
        item.replacement = replacement
    return item


def check_note(
    client: DeepSeekClient, path: str, original: str, cards: int | None
) -> tuple[NoteCheck, str]:
    report = NoteCheck(path=path)
    lines = original.splitlines(keepends=True)
    front = False
    fence = ""
    for index, line in enumerate(lines[:cards]):
        stripped = line.strip()
        if index == 0 and stripped == "---":
            front = True
            continue
        if front:
            if stripped in {"---", "..."}:
                front = False
            continue
        if fence:
            if stripped.startswith(fence):
                fence = ""
            continue
        if stripped.startswith(("```", "~~~", "$$")):
            fence = stripped[:3] if not stripped.startswith("$$") else "$$"
            if len(stripped) > len(fence) and stripped.endswith(fence):
                fence = ""
            continue
        if (
            not stripped
            or stripped.startswith(("#", "<!--", "---", "|"))
            or any(token in line for token in ("<!--", ";;;", "???", "{{c", "`"))
        ):
            continue
        prefix = re.match(r"^(?:[ \t]*>[ \t]*)*[ \t]*(?:(?:[-*+]|\d+\.)[ \t]+)?", line)
        start = prefix.end() if prefix else 0
        if line[start:].startswith("[!"):
            continue

        def assess(match: re.Match[str], number: int = index + 1) -> str:
            sentence = match.group()
            item = check_sentence(client, sentence, number)
            report.findings.append(item)
            return item.replacement or sentence

        lines[index] = line[:start] + re.sub(
            r"\S.*?(?:[.!?。！？](?=\s|$)|(?=\s*$))", assess, line[start:]
        )
    return report, "".join(lines)
