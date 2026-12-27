import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scriptorium.config import load_config
from scriptorium.tui import TuiApp


class AsrRateLimitSettingsTests(unittest.TestCase):
    def test_settings_displays_saved_asr_request_budget(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config_path = root / "config.toml"
            config_path.write_text("asr_api_rpm = 7\n", encoding="utf-8")
            with (
                mock.patch.dict(os.environ, clear=True),
                mock.patch("scriptorium.config._config_path", return_value=config_path),
            ):
                config = load_config(notes_root=root, artifacts_dir=root / "artifacts")

            app = TuiApp(config=config)
            app.open_settings()

            self.assertIsNotNone(app.settings)
            self.assertEqual(app.settings.values["asr_api_rpm"], "7")
