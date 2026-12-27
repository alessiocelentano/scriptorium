"""Restrict optional web enrichment to the requested kinds of material."""

import re

from ..errors import ConfigurationError
from ..fact_check import search
from .outline import Topic
from .profile import Profile


def research(topic: Topic, profile: Profile) -> tuple[list[str], list[str]]:
    if profile.research == "off":
        return [], []
    if profile.knowledge == "grounded" and profile.examples == "source-only":
        raise ConfigurationError("Enable enriched theory or generated examples before web research")
    if re.search(r"@|://|\d{7,}", topic.title):
        raise ConfigurationError("Remove private identifiers from topic titles before web research")
    suffix = " worked example" if profile.knowledge == "grounded" else " reference"
    hits = search(topic.title + suffix)
    return ([f"[{i}] {hit.content}" for i, hit in enumerate(hits, 1)], [h.url for h in hits])
