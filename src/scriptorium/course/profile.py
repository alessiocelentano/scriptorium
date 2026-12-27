"""Course preferences are local to a vault and independent of individual jobs."""

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ..config import Config
from ..errors import ConfigurationError


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    purpose: Literal["study", "knowledge"] = "study"
    folder: str = "Courses"
    knowledge_folder: str = "Knowledge"
    prerequisites: str = ""
    language: str = "source"
    granularity: Literal["balanced", "fine", "coarse"] = "balanced"
    approval: Literal["review", "automatic"] = "review"
    goal: Literal["exam", "textbook"] = "exam"
    style: Literal["didactic", "academic", "textbook", "concise", "custom"] = "didactic"
    knowledge: Literal["grounded", "enriched"] = "grounded"
    examples: Literal["generated", "source-only"] = "generated"
    research: Literal["off", "web"] = "off"
    attribution: Literal["bibliography", "inline"] = "bibliography"
    instructions: str = ""
    discipline: Literal[
        "auto", "mathematics", "computer-science", "physics", "engineering", "humanities"
    ] = "auto"
    preset: Literal["obsidian", "minimal", "markdown", "academic"] = "obsidian"
    callouts: Literal["preset", "off", "minimal", "balanced", "extensive"] = "preset"
    links: Literal["preset", "off", "minimal", "contextual", "extensive"] = "preset"
    diagrams: Literal["preset", "on", "off"] = "preset"
    tables: Literal["preset", "on", "off"] = "preset"
    mathematics: Literal["latex", "plain"] = "latex"
    emphasis: Literal["preset", "minimal", "standard", "off"] = "preset"
    headings: Literal["preset", "numbered", "plain"] = "preset"
    lists: Literal["preset", "minimal", "standard"] = "preset"
    frontmatter: Literal["preset", "on", "off"] = "preset"
    exercises: Literal["on", "off"] = "on"
    cards: Literal["draft", "off"] = "draft"
    fidelity: Literal["on", "off"] = "on"
    editorial: Literal["on", "off"] = "on"
    workers: int = Field(default=3, ge=1, le=12)

    @field_validator("folder", "knowledge_folder")
    @classmethod
    def relative_folder(cls, value: str) -> str:
        for part in value.split("/"):
            safe_name(part)
        return value

    def choices(self, key: str) -> tuple[str, ...]:
        return get_args(type(self).model_fields[key].annotation)


def safe_name(name: str) -> str:
    if (
        not name.strip()
        or name.startswith(".")
        or name.endswith((".", " "))
        or len(name.encode()) > 160
        or re.search(r'[\\/:*?"<>|\[\]#^\x00-\x1f]', name)
    ):
        raise ConfigurationError("Use a short plain name without path or Markdown delimiters")
    return name


def save(path: Path, model: BaseModel, *, exclude_unset: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, delete=False, encoding="utf-8"
    ) as f:
        f.write(model.model_dump_json(indent=2, exclude_unset=exclude_unset) + "\n")
    os.replace(f.name, path)


def parse(values: dict[str, object]) -> Profile:
    try:
        return Profile.model_validate(values)
    except ValidationError as exc:
        raise ConfigurationError(str(exc)) from exc


class Profiles:
    def __init__(self, config: Config):
        vault_id = hashlib.sha256(str(config.notes_root.resolve()).encode()).hexdigest()[:20]
        self.home = config.artifacts_dir / "courses" / vault_id

    def root(self, name: str) -> Path:
        return self.home / "library" / safe_name(name)

    def path(self, name: str = "") -> Path:
        return self.root(name) / "profile.json" if name else self.home / "defaults.json"

    def load(self, name: str = "", overrides: dict[str, object] | None = None) -> Profile:
        values = {}
        for path in [self.path(), self.path(name)] if name else [self.path()]:
            if path.exists():
                try:
                    values.update(json.loads(path.read_text(encoding="utf-8")))
                except (ValueError, TypeError, OSError) as exc:
                    raise ConfigurationError(f"Cannot read course settings in {path}") from exc
        return parse({**values, **(overrides or {})})

    def update(self, name: str, changes: dict[str, object]) -> Profile:
        profile = self.load(name, changes)
        path = self.path(name)
        previous = json.loads(path.read_text()) if path.exists() else {}
        save(path, Profile.model_validate({**previous, **changes}), exclude_unset=True)
        return profile


def assignments(entries: list[str]) -> dict[str, object]:
    values = {}
    for entry in entries:
        name, sep, value = entry.partition("=")
        if not sep or name not in Profile.model_fields:
            raise ConfigurationError("Use a known course setting in key=value form")
        values[name] = value
    return values
