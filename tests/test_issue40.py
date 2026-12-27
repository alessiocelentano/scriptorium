"""Regression tests for configuration validation before a TUI save."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scriptorium.config import load_config, write_config_values
from scriptorium.errors import ConfigurationError
from scriptorium.tui import TuiApp


class ConfigSaveValidationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.settings_path = self.root / "config.toml"
        self.notes_root = self.root / "vault"
        self.notes_root.mkdir()
        self.enterContext(mock.patch.dict(os.environ, {}, clear=True))
        for name in ("_config_path", "_config_write_path"):
            self.enterContext(
                mock.patch(f"scriptorium.config.{name}", return_value=self.settings_path)
            )
        write_config_values(
            {
                "notes_root": self.notes_root,
                "artifacts_dir": self.root / "artifacts",
                "tui_layout": "input | sources",
                "llm_model": "original-model",
            }
        )
        self.original_bytes = self.settings_path.read_bytes()
        self.config = load_config()
        self.app = TuiApp(config=self.config)

    def test_invalid_layout_keeps_file_and_running_config_until_corrected(self):
        self.app.open_settings()
        state = self.app.settings
        assert state is not None
        state.values["tui_layout"] = "input | unknown_pane"
        state.values["llm_model"] = "updated-model"

        self.app._handle_settings_key("s")

        self.assertIn("invalid settings", state.message)
        self.assertIn("unknown_pane", state.message)
        self.assertIs(self.app.settings, state)
        self.assertIs(self.app.config, self.config)
        self.assertEqual(self.settings_path.read_bytes(), self.original_bytes)

        state.values["tui_layout"] = "input / sources"
        self.app._handle_settings_key("s")

        self.assertIsNone(self.app.settings)
        saved = load_config()
        self.assertEqual(saved.llm_model, "updated-model")
        self.assertEqual(saved.tui_layout, self.app.config.tui_layout)
        self.assertNotEqual(saved.tui_layout, self.config.tui_layout)

    def test_settings_rechecks_notes_root_at_save(self):
        candidate = self.root / "other-vault"
        candidate.mkdir()
        self.app.open_settings()
        state = self.app.settings
        assert state is not None
        self.app._handle_settings_key("e")
        assert state.editor is not None
        state.editor.set_text(str(candidate))
        self.app._handle_settings_key("\n")
        self.assertEqual(state.values["notes_root"], str(candidate))
        candidate.rmdir()

        self.app._handle_settings_key("s")

        self.assertIn("notes_root directory does not exist", state.message)
        self.assertIs(self.app.settings, state)
        self.assertIs(self.app.config, self.config)
        self.assertEqual(self.settings_path.read_bytes(), self.original_bytes)

    def test_wizard_validates_before_creating_notes_root_or_writing_config(self):
        candidate = self.root / "new-vault"
        self.app.open_setup_wizard()
        state = self.app.wizard
        assert state is not None
        state.values["notes_root"] = str(candidate)
        state.values["llm_api_key"] = "test-key"
        self.app._handle_wizard_key("b")

        with (
            mock.patch.object(
                type(self.config),
                "with_overrides",
                side_effect=ConfigurationError("configuration rejected"),
            ),
            mock.patch("scriptorium.tui.mark_setup_complete") as mark_setup_complete,
        ):
            self.app._handle_wizard_key("y")

        mark_setup_complete.assert_not_called()
        self.assertIn("configuration rejected", state.message)
        self.assertIs(self.app.wizard, state)
        self.assertIs(self.app.config, self.config)
        self.assertFalse(candidate.exists())
        self.assertEqual(self.settings_path.read_bytes(), self.original_bytes)
