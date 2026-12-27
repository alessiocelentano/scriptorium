"""Keep the template and README in sync with the settings modal."""

import os
import re
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from scriptorium.config import DEFAULT_MAX_SCANNED_PAGES, load_config
from scriptorium.settings import FIELD_BY_KEY, SECTIONS

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
TEMPLATE = ROOT / "config.toml.example"
MARKER = "<!-- generated settings reference -->"


def readme_text():
    prefix, start, rest = README.read_text().partition(MARKER)
    end = "<!-- end settings reference -->"
    _, closed, suffix = rest.partition(end)
    if start and not closed:
        raise ValueError("Missing end marker for the settings reference")
    rows = [
        prefix.rstrip(),
        "",
        MARKER,
        "## Settings reference",
        "",
        "Refresh this table and the template with "
        "`PYTHONPATH=src python3 tests/test_settings_reference.py --write`.",
        "",
    ]
    for section in SECTIONS:
        rows.extend([f"### {section.label}", "", "| Setting | Behavior |", "|---|---|"])
        for field in section.fields:
            help_text = field.help.replace("|", r"\|")
            rows.append(f"| `{field.key}` | {help_text} |")
        rows.append("")
    return "\n".join(rows) + end + (suffix or "\n")


def template_text():
    rows = []
    for line in TEMPLATE.read_text().splitlines():
        if line.startswith("# TUI help: "):
            continue
        match = re.match(r"^(?:# )?(\w+) =", line)
        if match and match[1] in FIELD_BY_KEY:
            rows.append("# TUI help: " + FIELD_BY_KEY[match[1]].help)
        rows.append(line)
    return "\n".join(rows) + "\n"


class SettingsReferenceTests(unittest.TestCase):
    def test_documentation_matches_settings(self):
        self.assertEqual(README.read_text(), readme_text())
        self.assertEqual(TEMPLATE.read_text(), template_text())
        self.assertEqual(template_text().count("# TUI help: "), len(FIELD_BY_KEY))
        self.assertEqual(
            tomllib.loads(template_text())["max_scanned_pages"], DEFAULT_MAX_SCANNED_PAGES
        )

    def test_zero_page_limit_survives_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "config.toml"
            path.write_text("max_scanned_pages = 0\n")
            with (
                mock.patch.dict(os.environ, clear=True),
                mock.patch("scriptorium.config._config_path", return_value=path),
            ):
                self.assertEqual(load_config(notes_root=root).max_scanned_pages, 0)


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        unittest.main()
    README.write_text(readme_text())
    TEMPLATE.write_text(template_text())
