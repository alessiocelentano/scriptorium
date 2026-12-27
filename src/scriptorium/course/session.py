"""Private per-job workspace and committed course history."""

from pathlib import Path

from ..config import Config
from ..errors import StageError
from ..llm.client import DeepSeekClient
from ..log import Logger
from ..models import Contract, Plan, TodoItem
from ..sources import TextSource
from ..ui import ConsoleUI
from ..vault import Vault
from .cards import generate
from .catalog import Catalog, catalog, fingerprint
from .comparison import packet
from .editor import edit
from .fidelity import verify
from .outline import Outline, organize
from .profile import Profile, Profiles, save
from .publication import resolve
from .research import research
from .review import approve
from .writer import Draft, Manuscript, write_topic


class CourseSnapshot(Contract):
    job: str = ""
    catalog: Catalog = Catalog()
    outline: Outline = Outline()
    manuscript: Manuscript = Manuscript()
    profile: Profile = Profile()
    published: dict[str, list[str]] = {}


class Workspace:
    def __init__(self, config: Config, name: str, job: Path, profile: Profile):
        self.name = name
        self.job = job
        self.root = Profiles(config).root(name)
        self.file = self.root / "current.json"
        self.config = config
        self.profile = profile

    def current(self) -> CourseSnapshot:
        if self.file.exists():
            return CourseSnapshot.model_validate_json(self.file.read_bytes())
        return CourseSnapshot()

    def snapshot(self) -> CourseSnapshot:
        return CourseSnapshot.model_validate_json((self.job / "course.json").read_bytes())

    def analyze(self, texts: list[TextSource], logger: Logger, full: bool) -> None:
        current = self.current()
        base = Catalog() if full else current.catalog
        current.catalog = catalog(
            texts,
            base,
            self.root,
            lambda: DeepSeekClient(self.config, logger),
            self.profile.workers,
        )
        if full:
            current.outline = Outline()
            current.manuscript = Manuscript()
            current.published = {}
        save(self.job / "course.json", current)

    def plan(self, client: DeepSeekClient, ui: ConsoleUI) -> None:
        snapshot = self.snapshot()
        path = self.job / "course-outline.json"
        proposal = (
            Outline.model_validate_json(path.read_bytes())
            if path.exists()
            else organize(client, snapshot.catalog, self.profile, snapshot.outline)
        )
        snapshot.outline = approve(proposal, snapshot.catalog, self.profile, ui, client, path)
        save(self.job / "course.json", snapshot)

    def compose(self, client: DeepSeekClient, vault: Vault, compare: bool = False) -> Plan:
        snapshot = self.snapshot()
        profile = self.profile
        published = snapshot.published.get(profile.purpose, [])
        originals = {d.topic.title: d for d in snapshot.manuscript.drafts}
        register = snapshot.manuscript.register()
        pending = []
        findings = []
        changed = []
        titles = [t.title for t in snapshot.outline.topics]
        for topic in snapshot.outline.topics:
            old = originals.get(topic.title)
            if (
                topic.title in published
                and old
                and old.topic == topic
                and snapshot.profile == profile
                and not compare
            ):
                continue
            delta = topic
            if old and topic.title in published and snapshot.profile == profile:
                ids = [key for key in topic.passages if key not in old.topic.passages]
                if ids:
                    delta = topic.model_copy(update={"passages": ids})
            location = self.job / "drafts" / fingerprint(topic.title)
            evidence, urls = research(delta, profile)
            if (location / "candidate.json").exists():
                draft = Draft.model_validate_json((location / "candidate.json").read_bytes())
            else:
                draft = write_topic(
                    delta,
                    snapshot.catalog,
                    profile,
                    client,
                    register,
                    evidence=evidence,
                    targets=titles,
                )
                draft.bibliography = urls
                save(location / "candidate.json", draft)
            if compare:
                baseline = write_topic(
                    delta,
                    snapshot.catalog,
                    profile,
                    client,
                    register,
                    evidence=evidence,
                    targets=titles,
                    experimental=False,
                )
                baseline.bibliography = urls
                save(location / "baseline.json", baseline)
                packet(
                    location,
                    baseline,
                    draft,
                    snapshot.catalog,
                    profile,
                    self.config.llm_model,
                    self.config.llm_backend,
                )
                draft = baseline
            if profile.fidelity == "on":
                for issue in verify(draft, snapshot.catalog, profile, client, evidence):
                    findings.append(
                        TodoItem(
                            kind="review", text=f"{topic.title} [{issue.passage}] {issue.issue}"
                        )
                    )
            pending.append(draft)
            changed.append(topic.title)
            cumulative = draft.model_copy(update={"topic": topic})
            if old and delta is not topic:
                cumulative.parts = old.parts + draft.parts
                cumulative.bibliography = list(dict.fromkeys(old.bibliography + urls))
            originals[topic.title] = cumulative
            register[topic.title] = [c for p in cumulative.parts for c in p.concepts]
        book = Manuscript(drafts=pending)
        if profile.editorial == "on" and pending:
            book, reason = edit(book, client)
            if reason:
                findings.append(TodoItem(kind="restructure", text=reason))
        save(self.job / "edited.json", book)
        result = resolve(self.name, profile, book, vault)
        result.todos.extend(findings)
        if profile.cards == "draft":
            generate(result, client, self.config.flashcard_max_per_note)
        snapshot.profile = profile
        snapshot.manuscript = Manuscript(drafts=[originals[t] for t in titles])
        snapshot.published[profile.purpose] = sorted(set(published + changed))
        save(self.job / "next-course.json", snapshot)
        return result

    def check_version(self) -> None:
        if self.current().job not in (self.snapshot().job, self.job.name):
            raise StageError(
                "A newer course import was published. Replan against the current course."
            )

    def commit(self) -> None:
        self.check_version()
        snapshot = CourseSnapshot.model_validate_json((self.job / "next-course.json").read_bytes())
        snapshot.job = self.job.name
        save(self.file, snapshot)
