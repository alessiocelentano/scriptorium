"""Offline CLI journeys through the real planner, vault and job store."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_pipeline import compose_response, extract_response, outline_response

from scriptorium.cli import main


class CliJourney(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.vault = self.root / "vault"
        self.vault.mkdir()
        self.source = self.root / "lecture.md"
        self.source.write_bytes(b"A heuristic estimates the cost to the goal.\r\n")
        self.enterContext(
            mock.patch.dict(
                os.environ,
                {
                    "SCRIPTORIUM_NOTES_ROOT": str(self.vault),
                    "SCRIPTORIUM_ARTIFACTS_DIR": str(self.root / "jobs-home"),
                    "SCRIPTORIUM_LLM_API_KEY": "test-key",
                },
                clear=True,
            )
        )
        self.enterContext(
            mock.patch("scriptorium.config._config_path", return_value=self.root / "config.toml")
        )
        self.http = self.enterContext(mock.patch("urllib.request.urlopen"))
        self.answers = [extract_response(), outline_response(), compose_response()]
        self.http.side_effect = self.answer

    def answer(self, request, **kwargs):
        response = {"choices": [{"message": {"content": json.dumps(self.answers.pop(0))}}]}
        return io.BytesIO(json.dumps(response).encode())

    def invoke(self, *args, expected=0):
        log = io.StringIO()
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            code = main([*args, "--non-interactive"])
        self.assertEqual(code, expected, log.getvalue())
        return log.getvalue()

    def preview(self):
        self.invoke("run", str(self.source), "--course", "Search", "--dry-run")
        self.assertEqual(list(self.vault.iterdir()), [])
        return next((self.root / "jobs-home/jobs").iterdir())

    def test_preview_then_apply_indexes_new_course_once(self):
        job = self.preview()
        self.invoke("resume")
        note = self.vault / "Test Note.md"
        self.assertIn("Fresh", note.read_text())
        self.assertIn("<!--", note.read_text())
        self.assertIn("[[Test Note]]", (self.vault / "Search MOC.md").read_text())
        snapshot = note.read_bytes()
        self.invoke("resume", job.name)
        self.assertEqual(note.read_bytes(), snapshot)
        self.assertEqual(self.http.call_count, 3)
        self.assertEqual(
            self.source.read_bytes(), b"A heuristic estimates the cost to the goal.\r\n"
        )

    def test_applied_report_replaces_the_preview(self):
        job = self.preview()
        self.invoke("resume", job.name)
        self.assertIn("Status: complete", (job / "report.md").read_text())

    def test_resume_from_another_directory(self):
        with contextlib.chdir(self.root):
            self.invoke("run", self.source.name, "--course", "Search", "--dry-run")
        self.invoke("resume")

    def test_malformed_provider_reply_is_resumable(self):
        self.http.side_effect = [io.BytesIO(b'{"choices":[{"message":{"content":"{bad}"}}]}')]
        self.invoke("run", str(self.source), "--course", "Search", expected=1)
        self.http.side_effect = self.answer
        self.invoke("resume")
        self.assertTrue((self.vault / "Test Note.md").exists())

    def test_hosted_providers_use_only_their_own_key_and_request_fields(self):
        for host, key in (("openai", "openai-key"), ("anthropic", "claude-key")):
            with (
                self.subTest(host=host),
                mock.patch.dict(
                    os.environ,
                    {
                        "SCRIPTORIUM_LLM_API_KEY": "",
                        "OPENAI_API_KEY": "openai-key",
                        "ANTHROPIC_API_KEY": "claude-key",
                    },
                ),
            ):
                self.answers = [extract_response(), outline_response(), compose_response()]
                base = f"https://api.{host}.com/v1"
                self.invoke(
                    "run",
                    str(self.source),
                    "--llm-base-url",
                    base,
                    "--model",
                    "test-model",
                    "--dry-run",
                )
                request = self.http.call_args.args[0]
                self.assertEqual(request.full_url, base + "/chat/completions")
                self.assertEqual(request.get_header("Authorization"), f"Bearer {key}")
                body = json.loads(request.data)
                self.assertNotIn("temperature", body)
                if host == "openai":
                    self.assertIn("max_completion_tokens", body)
                else:
                    self.assertNotIn("response_format", body)

    def test_failed_report_can_be_retried_without_rewriting_notes(self):
        with mock.patch("scriptorium.pipeline.Pipeline._report", side_effect=OSError("disk")):
            self.invoke("run", str(self.source), "--course", "Search", expected=1)
        note = self.vault / "Test Note.md"
        before = note.read_bytes()
        self.invoke("resume")
        self.assertEqual(note.read_bytes(), before)
        self.assertEqual(self.http.call_count, 3)

    def test_cli_agents_use_piped_input_and_never_contact_the_api(self):
        for backend in ("claude", "codex"):
            with self.subTest(backend=backend):
                self.answers = [extract_response(), outline_response(), compose_response()]

                def agent(cmd, backend=backend, **kwargs):
                    if cmd[0] != backend:
                        self.fail("unexpected process")
                    self.assertNotIn("SCRIPTORIUM_LLM_API_KEY", kwargs["env"])
                    self.assertIn("JSON", kwargs["input"])
                    self.assertNotIn(str(self.source), cmd)
                    self.assertFalse(kwargs.get("shell", False))
                    self.assertFalse(list(Path(kwargs["cwd"]).iterdir()))
                    if backend == "claude":
                        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
                    else:
                        self.assertEqual(cmd[cmd.index("--sandbox") + 1], "read-only")
                    return mock.Mock(returncode=0, stdout=json.dumps(self.answers.pop(0)))

                with mock.patch("subprocess.run", side_effect=agent):
                    self.invoke("run", str(self.source), "--llm-backend", backend, "--dry-run")
                self.assertFalse(self.answers)
                self.http.assert_not_called()

    def test_custom_endpoint_does_not_inherit_keys(self):
        (self.root / "config.toml").write_text('llm_api_key = "private"\n')
        with mock.patch.dict(
            os.environ, {"SCRIPTORIUM_LLM_API_KEY": "", "OPENAI_API_KEY": "other"}
        ):
            self.invoke(
                "run", str(self.source), "--llm-base-url", "http://localhost/v1", "--dry-run"
            )
        self.assertIsNone(self.http.call_args.args[0].get_header("Authorization"))

    def test_granularity_controls_and_restored_logs(self):
        (self.root / "config.toml").write_text(
            'extras_granularity="off"\nnote_granularity="fine"\n'
        )
        job = self.preview()
        self.assertIn(
            "Note granularity: fine",
            json.loads(self.http.call_args_list[1].args[0].data)["messages"][1]["content"],
        )
        self.assertEqual(json.loads((job / "05.plan.json").read_text())["asides"], [])
        history = json.loads((job.parents[1] / "history" / f"{job.name}.json").read_text())
        self.assertTrue(any("compose" in line for line in history["logs"]))

    def test_compose_retries_once_on_length_and_discards_partial_output(self):
        (self.root / "config.toml").write_text("compose_max_tokens=1000\n")

        def respond(request, **kwargs):
            if self.http.call_count == 3:
                return io.BytesIO(
                    b'{"choices":[{"finish_reason":"length","message":{"content":"{"}}]}'
                )
            return self.answer(request)

        self.http.side_effect = respond
        self.preview()
        self.assertEqual(
            [json.loads(call.args[0].data)["max_tokens"] for call in self.http.call_args_list[2:]],
            [1000, 2000],
        )

    def test_second_truncation_splits_units_without_writing_fragments(self):
        self.answers[0]["units"].append(
            dict(self.answers[0]["units"][0], title="Cost", content="The cost is an estimate.")
        )
        self.answers[1]["notes"][0]["unit_ids"].append("u2")
        self.answers.append({"body": "## Cost\n\nSecond part", "flashcards": []})

        def respond(request, **kwargs):
            if self.http.call_count in (3, 4):
                return io.BytesIO(b'{"choices":[{"finish_reason":"length"}]}')
            return self.answer(request)

        self.http.side_effect = respond
        self.invoke("run", str(self.source))
        text = (self.vault / "Test Note.md").read_text()
        self.assertIn("Fresh", text)
        self.assertIn("Second part", text)
        self.assertEqual(self.http.call_count, 6)

    def test_explicit_revision_after_preview_is_recorded_once(self):
        (self.root / "config.toml").write_text('tidy_notes="review"\n')
        job = self.preview()
        note = self.vault / "Test Note.md"

        def propose(request, **kwargs):
            self.assertIn("Fresh", note.read_text())
            revised = note.read_text().replace("## Fresh", "## Overview")
            response = {"choices": [{"message": {"content": json.dumps({"body": revised})}}]}
            return io.BytesIO(json.dumps(response).encode())

        self.http.side_effect = propose
        with (
            mock.patch("sys.stdin", io.StringIO("y\n")),
            mock.patch("scriptorium.cli.ConsoleUI") as ui,
        ):
            from scriptorium.ui import ConsoleUI

            output = io.StringIO()
            ui.return_value = ConsoleUI(interactive=True, stdin=io.StringIO("y\n"), stdout=output)
            self.invoke("resume", job.name)
        self.assertIn("+## Overview", output.getvalue())
        self.assertIn("## Overview", note.read_text())
        self.assertIn("<!--DRAFT:", note.read_text())
        self.assertEqual(json.loads((job / "state.json").read_text())["stages"]["tidy"], "done")
        self.invoke("resume", job.name)
        self.assertEqual(self.http.call_count, 4)

    def test_writing_comparison_reuses_input_and_keeps_candidate_out_of_vault(self):
        self.answers.append({"body": "## Alternate\n\nExperimental content", "flashcards": []})
        self.invoke("run", str(self.source), "--compare-writing")
        self.assertEqual(list(self.vault.iterdir()), [])
        job = next((self.root / "jobs-home/jobs").iterdir())
        folder = job / "writing/g1"
        self.assertIn("Experimental content", (folder / "candidate.json").read_text())
        self.assertIn("Fresh", (folder / "baseline.json").read_text())
        baseline, candidate = [
            json.loads(c.args[0].data)["messages"] for c in self.http.call_args_list[-2:]
        ]
        self.assertEqual(baseline[1], candidate[1])
        self.assertNotEqual(baseline[0], candidate[0])
        self.invoke("resume", job.name)
        self.assertNotIn("Experimental content", (self.vault / "Test Note.md").read_text())

    def test_final_fact_check_waits_for_review_and_does_not_repeat(self):
        from test_fact_check import HIT, VERDICT

        from scriptorium.ui import ConsoleUI

        self.answers[-1]["body"] = "## Sky\n\nEarth has two moons."
        self.invoke("run", str(self.source), "--dry-run", "--fact-check", "review")
        job = next((self.root / "jobs-home/jobs").iterdir())
        self.assertFalse((job / "fact-check.json").exists())
        self.answers.extend([{"query": "Earth moon count"}, VERDICT])
        output = io.StringIO()
        with (
            mock.patch("scriptorium.fact_check.search", return_value=[HIT]) as lookup,
            mock.patch("scriptorium.cli.ConsoleUI") as ui,
        ):
            ui.return_value = ConsoleUI(interactive=True, stdin=io.StringIO("y\n"), stdout=output)
            self.invoke("resume", job.name)
            self.invoke("resume", job.name)
        lookup.assert_called_once()
        self.assertIn(HIT.url, output.getvalue())
        note = (self.vault / "Test Note.md").read_text()
        self.assertIn("Earth has one moon.", note)
        self.assertIn("<!--DRAFT:", note)
        audit = json.loads((job / "fact-check.json").read_text())
        self.assertEqual(audit["notes"][0]["outcome"], "accepted")
        self.assertIn("1 contradicted", (job / "report.md").read_text())

    def test_report_only_keeps_text(self):
        from test_fact_check import HIT, VERDICT

        self.answers[-1]["body"] = "Earth has two moons."
        self.answers.extend([{"query": "Earth moon count"}, VERDICT])
        with mock.patch("scriptorium.fact_check.search", return_value=[HIT]):
            self.invoke("run", str(self.source), "--fact-check", "report")
        self.assertIn("Earth has two moons.", (self.vault / "Test Note.md").read_text())

    def test_interrupted_search_resumes_without_reapplying_notes(self):
        from test_fact_check import HIT, VERDICT

        from scriptorium.errors import StageError

        self.answers[-1]["body"] = "Earth has two moons."
        self.answers.append({"query": "Earth moon count"})
        with mock.patch("scriptorium.fact_check.search", side_effect=StageError("no service")):
            self.invoke("run", str(self.source), "--fact-check", "review", expected=1)
        note = self.vault / "Test Note.md"
        original = note.read_bytes()
        self.answers.extend([{"query": "Earth moon count"}, VERDICT])
        with mock.patch("scriptorium.fact_check.search", return_value=[HIT]) as lookup:
            self.invoke("resume", "--yes")
        lookup.assert_called_once()
        self.assertEqual(original, note.read_bytes())
        job = next((self.root / "jobs-home/jobs").iterdir())
        self.assertEqual(
            json.loads((job / "state.json").read_text())["stages"]["fact_check"], "done"
        )
