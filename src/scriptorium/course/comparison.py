"""Prepare blind review packets in the private job directory."""

import secrets
from pathlib import Path

from ..models import Contract
from .catalog import Catalog, fingerprint
from .guide import guide
from .profile import Profile, save
from .writer import Draft


class Comparison(Contract):
    topic: str
    sources: dict[str, str]
    model: str
    backend: str
    guide_digest: str
    candidate: str


def packet(
    location: Path,
    base: Draft,
    candidate: Draft,
    catalog: Catalog,
    profile: Profile,
    model: str,
    backend: str,
) -> None:
    key = location / "key.json"
    label = (
        Comparison.model_validate_json(key.read_bytes()).candidate
        if key.exists()
        else secrets.choice(["A", "B"])
    )
    refs = catalog.references()
    save(
        key,
        Comparison(
            topic=base.topic.title,
            sources={k: refs[k] for k in base.topic.passages},
            model=model,
            backend=backend,
            guide_digest=fingerprint(guide(profile)),
            candidate=label,
        ),
    )
    for variant in ("A", "B"):
        draft = candidate if variant == label else base
        (location / f"{variant}.md").write_text(draft.body() + "\n", encoding="utf-8")
