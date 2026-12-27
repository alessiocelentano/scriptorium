"""Resolve a manuscript to safe note destinations using only local vault paths."""

from ..errors import StageError
from ..models import Plan, PlannedNote
from ..vault import Vault
from .profile import Profile, safe_name
from .writer import Manuscript


def folder(course: str, profile: Profile) -> str:
    return (
        f"{profile.folder}/{safe_name(course)}"
        if profile.purpose == "study"
        else profile.knowledge_folder
    )


def index_path(course: str, profile: Profile) -> str:
    return f"{folder(course, profile)}/{safe_name(course)} MOC.md"


def resolve(course: str, profile: Profile, book: Manuscript, vault: Vault) -> Plan:
    root = folder(course, profile)
    plan = Plan(course=course, moc_path=index_path(course, profile))
    used = {str(plan.moc_path).casefold()}
    for draft in book.drafts:
        title = safe_name(draft.topic.title)
        path = f"{root}/{title}.md"
        if profile.purpose == "knowledge":
            matches = [
                n.path
                for n in vault.inventory()
                if n.title.casefold() == title.casefold()
                and not n.path.startswith(profile.folder + "/")
            ]
            if len(matches) == 1:
                path = matches[0]
            elif len(matches) > 1:
                raise StageError(f"Ambiguous knowledge destination for {title}")
        if path.casefold() in used:
            raise StageError(f"Conflicting destination for {title}")
        used.add(path.casefold())
        vault.resolve(path)
        existing = vault.exists(path)
        body = draft.body()
        if existing and body.strip() in vault.read(path):
            continue
        if not existing:
            body = f"# {title}\n\n" + body
            if profile.frontmatter == "on" or (
                profile.frontmatter == "preset" and profile.preset == "obsidian"
            ):
                body = f"---\ntags: [{profile.purpose}]\n---\n\n" + body
        plan.notes.append(
            PlannedNote(
                path=path,
                title=title,
                body=body,
                action="append" if existing else "create",
                unit_ids=draft.topic.passages,
                course_content=True,
            )
        )
    return plan
