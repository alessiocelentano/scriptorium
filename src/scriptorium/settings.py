"""In-app settings schema.

A declarative description of every ``Config`` field the TUI settings modal can
edit.  ``tui.py`` renders one section in a left column and one field per row in
the right column, then maps each field back to a typed value when the user
saves.  ``config.py`` stays the single source of truth for resolution order and
validation; this module only describes *how* each value is presented and edited
inside the TUI.

The two ``Config`` tables that register custom panes (``tui_panes`` and
``tui_pane_keys``) are deliberately not exposed here: they are TOML tables with
a short-form/long-form syntax that does not map onto a single-line editor, and
a mistake there removes a box from the layout.  Edit those in ``config.toml``.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import MODEL_OPTIONS
from .warnings import known_codes

# Field kinds.
KIND_TEXT = "text"  # free text, one line
KIND_PASSWORD = "password"  # free text, masked while editing
KIND_INT = "int"  # integer, optional minimum/maximum
KIND_FLOAT = "float"  # float, optional minimum/maximum
KIND_CHOICE = "choice"  # cycles through ``choices``
KIND_PATH = "path"  # filesystem path; ``target`` picks the completion flavour
KIND_LIST = "list"  # ordered list of strings (one row per entry)
KIND_FLAGS = "flags"  # multi-select over ``choices``

# Path completion and existence-check targets.
PATH_DIR = "dir"
PATH_FILE = "file"


@dataclass(frozen=True)
class Choice:
    """One selectable value for a ``choice`` or ``flags`` field."""

    value: str
    label: str = ""

    @property
    def display(self) -> str:
        return self.label or self.value


def _choices(*pairs: tuple[str, str]) -> tuple[Choice, ...]:
    return tuple(Choice(value=value, label=label) for value, label in pairs)


@dataclass(frozen=True)
class SettingField:
    """How one ``Config`` field is presented in the settings modal."""

    key: str
    label: str
    kind: str
    help: str = ""
    choices: tuple[Choice, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    exclusive_min: bool = False
    target: str = PATH_DIR
    must_exist: bool = False
    empty_value: str = ""

    def display_value(self, value: object) -> str:
        """Render a stored value for the field row."""
        if self.kind == KIND_CHOICE:
            for choice in self.choices:
                if choice.value == value:
                    return choice.display
        return str(value)


@dataclass(frozen=True)
class SettingSection:
    key: str
    label: str
    fields: tuple[SettingField, ...]


@dataclass(frozen=True)
class SettingsRow:
    """One selectable row in the right column of the settings modal.

    A scalar field produces one row (``index == -1``); a ``list`` field produces
    one row per entry and a ``flags`` field one row per choice, both carrying
    the entry/choice ``index``.
    """

    field: SettingField
    index: int = -1


SECTIONS: tuple[SettingSection, ...] = (
    SettingSection(
        "paths",
        "Paths",
        (
            SettingField(
                "notes_root",
                "Notes root",
                KIND_PATH,
                "Required vault folder for notes. The wizard can create it.",
                target=PATH_DIR,
                must_exist=True,
            ),
            SettingField(
                "artifacts_dir",
                "Artifacts dir",
                KIND_PATH,
                "Jobs and history default to the Scriptorium folder under XDG data "
                "home. Keep them outside the vault.",
                target=PATH_DIR,
            ),
            SettingField(
                "search_paths",
                "Search paths",
                KIND_LIST,
                "Folders searched for sources (completion, MOC lookup, Extras export). "
                "An empty list searches only the notes root.",
                target=PATH_DIR,
                must_exist=True,
            ),
            SettingField(
                "attachment_dir",
                "Attachments dir",
                KIND_PATH,
                "Defaults to Attachments in the vault. An absolute path can point outside.",
                target=PATH_DIR,
            ),
            SettingField(
                "flashcard_skill",
                "Flashcard skill",
                KIND_PATH,
                "Defaults to the bundled draft writer. A failed script uses internal insertion.",
                target=PATH_FILE,
            ),
        ),
    ),
    SettingSection(
        "model",
        "Model",
        (
            SettingField(
                "llm_model",
                "LLM model",
                KIND_TEXT,
                "Defaults to deepseek-chat. Set the API model ID or leave the "
                "default for CLI agents to choose.",
            ),
            SettingField(
                "llm_base_url",
                "LLM base URL",
                KIND_TEXT,
                "Defaults to DeepSeek. Changing the endpoint clears the stored key.",
            ),
            SettingField(
                "llm_api_key",
                "LLM API key",
                KIND_PASSWORD,
                "Blank uses environment credentials. A local endpoint may need no key.",
            ),
            SettingField(
                "llm_timeout",
                "LLM timeout",
                KIND_FLOAT,
                "Seconds before an API or agent call times out. Default 240.",
                minimum=0.0,
                exclusive_min=True,
            ),
            SettingField(
                "llm_json_mode",
                "JSON mode",
                KIND_CHOICE,
                "Object requests JSON by default. None omits the format for older servers.",
                choices=_choices(
                    ("object", "object mode"),
                    ("none", "plain text"),
                ),
            ),
            SettingField(
                "llm_backend",
                "Model access",
                KIND_CHOICE,
                "Use API credentials by default or sign in with Claude Code or Codex CLI.",
                choices=tuple(Choice(x) for x in MODEL_OPTIONS["llm_backend"]),
            ),
            SettingField(
                "compose_max_tokens",
                "Compose tokens",
                KIND_INT,
                "API output budget per note. The default is 8192 tokens. Raise it for long notes.",
                minimum=1,
            ),
        ),
    ),
    SettingSection(
        "asr",
        "Speech-to-text",
        (
            SettingField(
                "asr_model",
                "ASR model",
                KIND_TEXT,
                "Local model directory or Hugging Face ID. Defaults to Whisper large v3.",
            ),
            SettingField(
                "asr_api_base_url",
                "ASR base URL",
                KIND_TEXT,
                "Endpoint base URL, e.g. https://api.groq.com/openai/v1. "
                "Empty runs the local pipeline",
            ),
            SettingField(
                "asr_api_model",
                "ASR API model",
                KIND_TEXT,
                "Model id on that server, e.g. whisper-large-v3. "
                "It reuses the local ASR model id if missing",
            ),
            SettingField(
                "asr_api_protocol",
                "ASR protocol",
                KIND_CHOICE,
                "OpenAI sends multipart audio by default. Hugging Face sends raw audio.",
                choices=_choices(
                    ("openai", "openai"),
                    ("huggingface", "huggingface"),
                ),
            ),
            SettingField(
                "asr_api_key",
                "ASR API key",
                KIND_PASSWORD,
                "Blank uses environment keys. SCRIPTORIUM_ASR_API_KEY overrides "
                "this field. ASR_API_KEY, "
                "OPENAI_API_KEY, GROQ_API_KEY, HF_TOKEN also work.",
            ),
            SettingField(
                "asr_api_timeout",
                "ASR timeout",
                KIND_FLOAT,
                "Seconds per remote transcription request. Default 600.",
                minimum=0.0,
                exclusive_min=True,
            ),
            SettingField(
                "asr_api_rpm",
                "ASR requests/min",
                KIND_INT,
                "Set a remote request limit per minute. "
                "Default 0 sends immediately. Positive limits queue excess requests.",
                minimum=0,
            ),
            SettingField(
                "language",
                "Language",
                KIND_TEXT,
                "English by default. Enter a language code, detect automatically or ask each run.",
                empty_value="detect",
            ),
            SettingField(
                "device",
                "Device",
                KIND_CHOICE,
                "Auto selects available hardware by default. Force CPU, CUDA or MPS "
                "for local speech.",
                choices=_choices(
                    ("auto", "auto (detect)"),
                    ("cpu", "cpu"),
                    ("cuda", "cuda"),
                    ("mps", "mps"),
                ),
            ),
            SettingField(
                "batch_size",
                "Batch size",
                KIND_INT,
                "Default 8 chunks per local batch. Lower this to use less memory.",
                minimum=1,
            ),
            SettingField(
                "transcript_retention",
                "Timed transcripts",
                KIND_CHOICE,
                "Keep SRT files by default. Delete removes only generated job copies.",
                choices=tuple(Choice(x) for x in MODEL_OPTIONS["transcript_retention"]),
            ),
        ),
    ),
    SettingSection(
        "reading",
        "Reading",
        (
            SettingField(
                "image_input",
                "Image input",
                KIND_CHOICE,
                "Auto probes by default. Enabled sends images without probing. "
                "Disabled uses text and captions.",
                choices=_choices(
                    ("auto", "auto (probe once)"),
                    ("enabled", "enabled"),
                    ("disabled", "disabled"),
                ),
            ),
            SettingField(
                "scanned_pdf",
                "Scanned PDFs",
                KIND_CHOICE,
                "Vision sends page images to the API by default. OCR runs Tesseract locally.",
                choices=_choices(
                    ("vision", "vision (model)"),
                    ("ocr", "ocr (Tesseract)"),
                ),
            ),
            SettingField(
                "ocr_languages",
                "OCR languages",
                KIND_TEXT,
                "Blank uses the OCR default. Join Tesseract language codes with +.",
            ),
            SettingField(
                "max_scanned_pages",
                "Max scanned pages",
                KIND_INT,
                "Read up to 60 scanned pages per PDF by default. Zero skips scanned pages.",
                minimum=0,
            ),
            SettingField(
                "extra_context_chars",
                "Context chars",
                KIND_INT,
                "Default 2600 characters per related note. Less context reduces prompt size.",
                minimum=0,
            ),
        ),
    ),
    SettingSection(
        "notes",
        "Notes & cards",
        (
            SettingField(
                "merge_policy",
                "Merge policy",
                KIND_CHOICE,
                "Ask shows a diff by default. Apply accepts it. Manual writes conflict markers.",
                choices=_choices(
                    ("ask", "ask (show diff)"),
                    ("apply", "apply every merge"),
                    ("manual", "manual (conflict markers)"),
                ),
            ),
            SettingField(
                "target_policy",
                "Target policy",
                KIND_CHOICE,
                "Ask shows candidates by default. Auto uses scores. Create always "
                "makes a new note.",
                choices=_choices(
                    ("ask", "ask (ranked candidates)"),
                    ("auto", "auto (above thresholds)"),
                    ("create", "create (always new note)"),
                ),
            ),
            SettingField(
                "target_auto_above",
                "Auto target above",
                KIND_FLOAT,
                "Auto requires this score from 0 to 1. Default 0.85.",
                minimum=0.0,
                maximum=1.0,
            ),
            SettingField(
                "target_min_gap",
                "Auto target gap",
                KIND_FLOAT,
                "Auto requires the best match to lead by this much from 0 to 1. Default 0.15.",
                minimum=0.0,
                maximum=1.0,
            ),
            SettingField(
                "flashcard_max_per_note",
                "Max cards per note",
                KIND_INT,
                "Keep up to 60 draft cards per note by default. Minimum 1.",
                minimum=1,
            ),
            SettingField(
                "note_granularity",
                "Note granularity",
                KIND_CHOICE,
                "Balanced groups concepts by default. Coarse favors overviews. Fine "
                "separates topics.",
                choices=tuple(Choice(x) for x in MODEL_OPTIONS["note_granularity"]),
            ),
            SettingField(
                "fact_check",
                "Web fact check",
                KIND_CHOICE,
                "Off by default. Report searches Tavily. Review also asks before correcting "
                "prose. Requires TAVILY_API_KEY and sends search queries externally.",
                choices=tuple(Choice(x) for x in MODEL_OPTIONS["fact_check"]),
            ),
            SettingField(
                "tidy_notes",
                "Final review",
                KIND_CHOICE,
                "Off by default. Review asks before applying each whole-note diff.",
                choices=_choices(("off", "off"), ("review", "review")),
            ),
            SettingField(
                "extras_granularity",
                "Extras",
                KIND_CHOICE,
                "All keeps every aside by default. Essential keeps actionable "
                "details. Off skips extras.",
                choices=tuple(Choice(x) for x in MODEL_OPTIONS["extras_granularity"]),
            ),
        ),
    ),
    SettingSection(
        "interface",
        "Interface",
        (
            SettingField(
                "movement",
                "Movement",
                KIND_CHOICE,
                "Vim uses modes by default. Standard uses arrow keys without modes.",
                choices=_choices(
                    ("vim", "vim"),
                    ("standard", "standard"),
                ),
            ),
            SettingField(
                "tui_layout",
                "Layout",
                KIND_TEXT,
                "Default layout has three columns above input. Use | for columns, / "
                "for rows and name:weight for size.",
            ),
            SettingField(
                "prompt_notification",
                "Prompt notification",
                KIND_CHOICE,
                "Bell rings once per prompt by default. Off keeps only the visual prompt.",
                choices=tuple(Choice(x) for x in MODEL_OPTIONS["prompt_notification"]),
            ),
        ),
    ),
    SettingSection(
        "warnings",
        "Warnings",
        (
            SettingField(
                "disabled_warnings",
                "Warnings to keep",
                KIND_FLAGS,
                "All are recorded by default. Uncheck a code to suppress it in reports.",
                choices=tuple(Choice(value=code, label=code) for code in known_codes()),
            ),
        ),
    ),
)

SECTION_BY_KEY: dict[str, SettingSection] = {section.key: section for section in SECTIONS}
ALL_FIELDS: tuple[SettingField, ...] = tuple(
    field for section in SECTIONS for field in section.fields
)
FIELD_BY_KEY: dict[str, SettingField] = {field.key: field for field in ALL_FIELDS}


def section_by_key(key: str) -> SettingSection:
    return SECTION_BY_KEY[key]


def cycle_choice(field: SettingField, current: str) -> str:
    """Advance a ``choice`` field to its next allowed value."""
    if not field.choices:
        return current
    for index, choice in enumerate(field.choices):
        if choice.value == current:
            return field.choices[(index + 1) % len(field.choices)].value
    return field.choices[0].value
