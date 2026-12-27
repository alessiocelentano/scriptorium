"""Offline checks for endpoint-scoped language model credentials."""

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scriptorium import wizard
from scriptorium.config import (
    ANTHROPIC_URL,
    DEFAULT_LLM_BASE_URL,
    OPENAI_URL,
    ConfigurationError,
    llm_api_key,
    load_config,
    write_config_values,
)
from scriptorium.llm.client import DeepSeekClient
from scriptorium.log import Logger
from scriptorium.tui import TuiApp


class EndpointCredentialTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.settings = root / "config.toml"
        self.settings.write_text(
            f'llm_base_url = "{OPENAI_URL}"\nllm_api_key = "file-key"\n', encoding="utf-8"
        )
        self.enterContext(
            mock.patch.dict(
                os.environ,
                {
                    "SCRIPTORIUM_NOTES_ROOT": str(root),
                    "SCRIPTORIUM_ARTIFACTS_DIR": str(root / "artifacts"),
                    "OPENAI_API_KEY": "openai-key",
                    "ANTHROPIC_API_KEY": "anthropic-key",
                },
                clear=True,
            )
        )
        for name in ("_config_path", "_config_write_path"):
            self.enterContext(mock.patch(f"scriptorium.config.{name}", return_value=self.settings))

    def test_custom_endpoint_does_not_inherit_keys_from_in_memory_config(self):
        endpoint = "https://example.test/v1"
        config = load_config().with_overrides(llm_base_url=endpoint)
        response = io.BytesIO(b'{"choices":[{"message":{"content":"{}"}}]}')
        with mock.patch("urllib.request.urlopen", return_value=response) as urlopen:
            DeepSeekClient(config, Logger()).chat_json("system", "user")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, f"{endpoint}/chat/completions")
        self.assertIsNone(request.get_header("Authorization"))

    def test_endpoint_overrides_resolve_the_matching_credential(self):
        with mock.patch.dict(os.environ, {"SCRIPTORIUM_LLM_BASE_URL": ANTHROPIC_URL}):
            self.assertEqual(llm_api_key(load_config()), "anthropic-key")
            self.assertEqual(llm_api_key(load_config(llm_base_url=f"{OPENAI_URL}/")), "file-key")
            config = load_config(llm_base_url="")
        self.assertEqual(config.llm_base_url, DEFAULT_LLM_BASE_URL)
        with self.assertRaises(ConfigurationError):
            llm_api_key(config)

    def test_explicit_replacement_key_is_used_for_custom_endpoint(self):
        config = load_config().with_overrides(
            llm_base_url="https://example.test/v1", llm_api_key="replacement"
        )
        self.assertEqual(llm_api_key(config), "replacement")
        with mock.patch.dict(os.environ, {"SCRIPTORIUM_LLM_API_KEY": "explicit"}):
            self.assertEqual(llm_api_key(config), "explicit")

    def test_persisting_an_endpoint_change_retires_the_previous_file_key(self):
        write_config_values({"llm_base_url": f"{OPENAI_URL}/"})
        self.assertEqual(llm_api_key(load_config()), "file-key")
        write_config_values({"llm_base_url": ANTHROPIC_URL})
        self.assertEqual(llm_api_key(load_config()), "anthropic-key")

    def test_wizard_switches_to_the_new_providers_credential(self):
        app = TuiApp(config=load_config(llm_model="test-model"))
        app.open_setup_wizard()
        app._handle_wizard_key("\t")
        app._handle_wizard_key(" ")
        state = app.wizard
        assert state is not None
        self.assertEqual(state.values["llm_provider"], wizard.LLM_CLAUDE)
        state.values["llm_model"] = "test-model"
        with mock.patch("scriptorium.tui.mark_setup_complete"):
            app._save_wizard()
        self.assertIsNone(app.wizard)
        self.assertEqual(llm_api_key(app.config), "anthropic-key")
        self.assertEqual(llm_api_key(load_config()), "anthropic-key")

    def test_wizard_review_uses_credentials_for_an_exact_hosted_url(self):
        values = wizard.default_values(load_config())
        values.update(llm_provider=wizard.LLM_CUSTOM, llm_api_key="", llm_model="test-model")
        row = next(row for row in wizard.review(values) if row.label == "API key")
        self.assertEqual(row.status, wizard.REVIEW_OK)
        self.assertEqual(row.value, "(from environment)")
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "", "LLM_API_KEY": "other"}):
            row = next(row for row in wizard.review(values) if row.label == "API key")
        self.assertEqual(row.status, wizard.REVIEW_ERROR)
