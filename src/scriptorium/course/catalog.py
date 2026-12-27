"""One independent analyst per converted source with stable passage references."""

import hashlib
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import Field

from ..errors import StageError
from ..llm.client import DeepSeekClient
from ..models import Contract
from ..prompting import load_prompt
from ..sources import TextSource
from .profile import save


class Description(Contract):
    summary: str = Field(min_length=1, max_length=900)
    topics: list[str] = Field(min_length=1, max_length=30)
    prerequisites: list[str] = []
    examples: list[str] = []
    exam: list[str] = []


class Passage(Contract):
    id: str
    start: int
    end: int
    text: str
    description: Description


class Document(Contract):
    key: str
    name: str
    digest: str
    passages: list[Passage]


class Catalog(Contract):
    documents: list[Document] = []

    def index(self) -> dict[str, Passage]:
        return {p.id: p for d in self.documents for p in d.passages}

    def references(self) -> dict[str, str]:
        return {
            p.id: f"{d.name} characters {p.start + 1}-{p.end}"
            for d in self.documents
            for p in d.passages
        }


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def spans(text: str, limit: int = 6000):
    start = 0
    while start < len(text):
        end = min(start + limit, len(text))
        if end < len(text):
            split = text.rfind("\n", start + limit // 2, end)
            if split > start:
                end = split + 1
        yield start, end
        start = end


def analyze(source: TextSource, root: Path, factory: Callable[[], DeepSeekClient]) -> Document:
    key = fingerprint(str(Path(source.path).resolve()))[:20]
    digest = fingerprint(source.text)
    if not source.text.strip():
        raise StageError(f"No usable text in {source.name}. Check extraction before planning.")
    cache = root / "analysis" / key / f"{digest}.json"
    if cache.exists():
        return Document.model_validate_json(cache.read_bytes())
    client = factory()
    parts = []
    for start, end in spans(source.text):
        text = source.text[start:end]
        if not text.strip():
            continue
        description = Description.model_validate(
            client.chat_json(load_prompt("course-analyze.md"), text, phase="course_analysis")
        )
        parts.append(
            Passage(
                id=f"{key}-{digest[:12]}-{start}",
                start=start,
                end=end,
                text=text,
                description=description,
            )
        )
    document = Document(key=key, digest=digest, name=source.name, passages=parts)
    save(cache, document)
    return document


def catalog(
    sources: Sequence[TextSource],
    prior: Catalog,
    root: Path,
    factory: Callable[[], DeepSeekClient],
    workers: int,
) -> Catalog:
    by_key = {d.key: d for d in prior.documents}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for document in pool.map(lambda s: analyze(s, root, factory), sources):
            by_key[document.key] = document
    return Catalog(documents=list(by_key.values()))
