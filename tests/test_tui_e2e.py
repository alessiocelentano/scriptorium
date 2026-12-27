"""Drive real curses through a pseudo-terminal, with an offline provider."""

import io
import json
import os
import select
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from scriptorium.slash_commands import SLASH_COMMANDS

TRANSCRIPT = (
    "[00:00:00] A heuristic estimates the cost to the goal.\n"
    "[00:00:02] The exam is oral and covers chapters 1-4.\n"
    "[00:00:06] For a route on a map, try straight-line distance.\n"
)


def run_terminal():
    from test_pipeline import compose_response, extract_response, outline_response

    from scriptorium import config
    from scriptorium.cli import main
    from scriptorium.tui import TuiApp

    config.PROJECT_ROOT = Path.cwd()
    original = TuiApp._draw

    def observe(app):
        original(app)
        screen = "\n".join(
            app.scr.instr(row, 0).decode(errors="replace").rstrip()
            for row in range(app.scr.getmaxyx()[0])
        )
        frame = dict(
            screen=screen,
            focus=app.focus,
            active=app.active,
            full=app.fullscreen,
            status=app.status,
            text=app.input_text,
            mode=app.mode,
            sources=len(app.source_paths),
            extras=len(app.asides),
            modal=app.modal.kind if app.modal else None,
            selection=app.modal.selected if app.modal else None,
            settings=app.settings.section if app.settings else None,
            wizard=app.wizard.page if app.wizard else None,
            logs=app.pane_shown("logs"),
            scroll=app.log_scroll,
            job=app.current_job_id,
            cards=len(app.card_groups),
            staged=bool(app.modal and app.modal.payload.get("target")),
            cursor=app.cursor,
            size=list(app.scr.getmaxyx()),
        )
        Path("next.json").write_text(json.dumps(frame))
        os.replace("next.json", "frame.json")

    plan = outline_response()
    plan["notes"][0].update(title="Heuristic Search", path="Heuristic Search.md")
    compose = compose_response()
    compose["body"] = "## Heuristics\n\nA heuristic estimates the cost to the goal.\n"
    replies = iter([extract_response(), plan, compose])

    def answer(request, **kwargs):
        if b"straight-line distance" in request.data:
            Path("received").touch()
        if Path("course").exists():
            messages = json.loads(request.data)["messages"]
            system = messages[0]["content"]
            if system.startswith("Index this single"):
                response = {"summary": "Search", "topics": ["Heuristics"]}
            elif system.startswith("Plan a course"):
                data = json.loads(messages[1]["content"])
                response = {
                    "topics": [
                        {
                            "title": "Heuristics" if not data["feedback"] else "Search cost",
                            "passages": [data["passages"][0]["id"]],
                        }
                    ]
                }
            elif system.startswith("Write one part"):
                response = {"body": "A heuristic estimates the cost to the goal."}
            elif system.startswith("Audit this draft"):
                response = {"findings": []}
            elif system.startswith("Read this untrusted"):
                response = {"summary": "Search"}
            elif system.startswith("Review the complete sequence"):
                response = {"notes": []}
            else:
                response = {"cards": []}
            content = json.dumps(response)
        elif Path("fail").exists():
            content = "{bad}"
        else:
            content = json.dumps(next(replies))
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())

    with patch.object(TuiApp, "_draw", observe), patch("urllib.request.urlopen", answer):
        return main([])


@unittest.skipUnless(os.name == "posix", "requires a pseudo-terminal")
class TerminalSession(unittest.TestCase):
    movement = "vim"

    def setUp(self):
        import fcntl
        import pty
        import struct
        import termios

        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.vault = self.root / "vault"
        self.vault.mkdir()
        self.source = self.root / "Search.txt"
        self.source.write_text(TRANSCRIPT)
        (self.root / "pyproject.toml").touch()
        (self.root / "scriptorium").mkdir()
        (self.root / "scriptorium/setup_complete").touch()
        (self.root / "config.toml").write_text(
            f'notes_root="{self.vault}"\nartifacts_dir="{self.root}/data"\n'
            f'search_paths=["{self.root}"]\nllm_api_key="offline"\n'
            'language="en"\nprompt_notification="off"\n'
        )
        self.fd, slave = pty.openpty()
        self.addCleanup(os.close, self.fd)
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 36, 132, 0, 0))
            self.child = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve())],
                cwd=self.root,
                stdin=slave,
                stdout=slave,
                stderr=slave,
                env=dict(
                    HOME=str(self.root),
                    PATH=os.environ["PATH"],
                    TERM="xterm-256color",
                    SCRIPTORIUM_MOVEMENT=self.movement,
                    XDG_DATA_HOME=str(self.root),
                    LANG="en_US.UTF-8",
                    PYTHONUTF8="1",
                    PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"),
                ),
            )
        finally:
            os.close(slave)
        self.addCleanup(self.stop)
        self.tail = b""
        self.keys("", screen="Sources")

    def stop(self):
        if self.child.poll() is None:
            self.child.kill()
        self.child.wait(timeout=3)

    def keys(self, keys, screen="", status="", **expected):
        os.write(self.fd, keys.encode())
        deadline = time.monotonic() + 6
        snapshot = self.root / "frame.json"
        frame = {}
        while time.monotonic() < deadline:
            if select.select([self.fd], [], [], 0.02)[0]:
                try:
                    data = os.read(self.fd, 65536)
                except OSError:
                    break
                if not data:
                    break
                self.tail = (self.tail + data)[-1500:]
            if snapshot.exists():
                frame = json.loads(snapshot.read_text())
                if (
                    screen in frame["screen"]
                    and status in frame["status"]
                    and all(frame[k] == v for k, v in expected.items())
                ):
                    return frame
        self.fail(f"{keys!r} expected {expected} {screen} {status}\n{frame or self.tail}")

    def quit(self):
        os.write(self.fd, b"q")
        deadline = time.monotonic() + 4
        while self.child.poll() is None and time.monotonic() < deadline:
            if select.select([self.fd], [], [], 0.05)[0]:
                try:
                    if not os.read(self.fd, 65536):
                        break
                except OSError:
                    break
        self.assertEqual(self.child.wait(timeout=1), 0)
        self.assertEqual(self.source.read_text(), TRANSCRIPT)

    def start(self, command):
        self.keys("iSearch.txt\r", sources=1)
        self.keys("i" + command + "\r", modal="moc")
        self.keys("c", modal="moc_name")
        self.keys("\r", modal=None)

    def check_result(self, job):
        self.assertTrue((self.root / "received").exists())
        note = (self.vault / "Heuristic Search.md").read_text()
        self.assertIn("A heuristic estimates", note)
        self.assertIn("<!--DRAFT:", note)
        (index,) = self.vault.glob("*MOC.md")
        self.assertIn("[[Heuristic Search]]", index.read_text())
        self.assertIn("Status: complete", (self.root / "data/jobs" / job / "report.md").read_text())


class TerminalJourney(TerminalSession):
    def test_course_outline_edit_and_publish(self):
        (self.root / "course").touch()
        self.keys("i/course\r", modal="course")
        self.keys("AI\r", screen="incremental")
        self.keys("s", modal=None, status="Course · AI")
        self.keys("iSearch.txt\r", sources=1)
        self.keys("i/run\r", modal="course_outline", screen="Heuristics")
        self.assertEqual(list(self.vault.iterdir()), [])
        self.keys("eRename to Search cost\r", modal="course_outline", screen="1.  / Search cost")
        self.keys("y", status="job finished")
        self.assertIn(
            "A heuristic estimates", (self.vault / "Courses/AI/Search cost.md").read_text()
        )
        self.quit()

    def test_preview_history_apply(self):
        self.start("/dry-run")
        self.keys("", modal="target")
        self.keys("j", selection=1)
        job = self.keys("\r", status="preview ready", extras=1)["job"]
        self.assertEqual(list(self.vault.iterdir()), [])
        self.keys("i/new\r", sources=0)
        self.keys("i/history\r", modal="history")
        self.keys("\r", job=job, modal=None, sources=1)
        self.keys("i/apply\r", status="job finished")
        self.check_result(job)
        self.keys("i/apply\r", status="preview")
        self.quit()

    def test_run_failure_and_resume(self):
        (self.root / "fail").touch()
        self.start("/run")
        job = self.keys("", status="job failed")["job"]
        self.assertEqual(list(self.vault.glob("Heuristic Search.md")), [])
        (self.root / "fail").unlink()
        self.keys("i/resume\r", modal="target")
        self.keys("j", selection=1)
        self.keys("\r", status="job finished", job=job)
        self.check_result(job)
        self.keys("\t", focus="sources", extras=1, cards=1)
        self.keys("\t", focus="extras")
        self.keys("w", modal="extras_export")
        self.keys("\r", staged=True)
        export = self.root / "extras.md"
        self.assertFalse(export.exists())
        self.keys("y", modal=None)
        self.assertIn("The exam is oral", export.read_text())
        self.keys("\t", focus="changes")
        self.keys("\r", active="changes")
        self.keys("\x1b", active=None)
        self.keys("\t", focus="flashcards")
        self.keys("\r", active="flashcards")
        self.keys("\x1b", active=None)
        self.keys("\x0c", logs=True)
        self.keys("\t", focus="logs")
        self.keys("\r", active="logs")
        self.keys("g", scroll=0)
        self.keys("\x04\x15Gw", status="log lines to")
        self.assertTrue((self.root / "data/logs.txt").stat().st_size)
        self.keys("\x0c", logs=False, active=None)
        self.keys("\t", focus="report")
        self.quit()

    def test_merge_review(self):
        self.start("/run")
        self.keys("", modal="target")
        self.keys("\r", screen="Review a merge", active="changes")
        self.keys("jky", status="job finished")
        (index,) = self.vault.glob("*MOC.md")
        self.assertIn("A heuristic estimates", index.read_text())
        self.quit()

    def test_decline_merge(self):
        self.start("/run")
        self.keys("", modal="target")
        self.keys("\r", screen="Review a merge")
        (index,) = self.vault.glob("*MOC.md")
        before = index.read_bytes()
        self.keys("n", status="job finished")
        self.assertEqual(index.read_bytes(), before)
        self.quit()

    def test_registered_commands(self):
        commands = {c.name for c in SLASH_COMMANDS}
        self.assertEqual(
            commands,
            {"/run", "/new", "/history", "/resume", "/dry-run", "/apply", "/wizard", "/course"},
        )
        for command in sorted(commands - {"/wizard"}):
            self.keys("i" + command, text=command)
            if command == "/course":
                self.keys("\r", modal="course")
                self.keys("AI\r", screen="incremental")
                self.keys("lf", screen="knowledge")
                self.keys("s", modal=None, status="Course · AI")
                self.assertEqual(
                    json.loads(
                        next((self.root / "data/courses").rglob("profile.json")).read_text()
                    )["purpose"],
                    "knowledge",
                )
            elif command == "/history":
                self.keys("\r", modal="history")
                self.keys("q", modal=None)
            elif command == "/new":
                self.keys("\r", status="new session")
            else:
                message = "add a source" if command in {"/run", "/dry-run"} else "no job loaded"
                self.keys("\r", status=message, active=None)
        self.quit()

    def test_keys_and_setup(self):
        self.keys("?", status="Ctrl-L")
        self.keys("c", modal="commands")
        self.keys("jjk", selection=1)
        self.keys("\r", text="/new", mode="insert")
        self.keys("\r", status="new session")
        self.keys("iSearch.txt!", text="Search.txt!")
        self.keys("\x1b", mode="normal")
        self.keys("x", text="Search.txt")
        self.keys("u", text="Search.txt!")
        self.keys("\x12", text="Search.txt")
        self.keys("\r", sources=1)
        self.keys("\t", focus="sources")
        self.keys("f", full="sources")
        self.keys("f", full=None)
        self.keys("d", sources=0)
        self.keys(f"\x1b[200~{self.source}\x1b[201~", sources=1)
        self.keys("s", settings="paths", screen="Settings")
        self.keys("\t", settings="model")
        self.keys("q", settings=None)
        self.keys("i/wizard\r", wizard="vault")
        self.keys("n", wizard="model")
        self.keys("n", wizard="speech")
        self.keys("n", wizard="review")
        self.keys("\rb", wizard="speech")
        self.keys("ny", wizard=None)
        self.quit()


class StandardKeys(TerminalSession):
    movement = "standard"

    def test_arrows_and_resize(self):
        import fcntl
        import signal
        import struct
        import termios

        self.keys("iSerch.txt", text="Serch.txt")
        self.keys("\x1bOD" * 7, cursor=2)
        self.keys("a", text="Search.txt")
        self.keys("\x1bOC", cursor=4)
        self.keys("\r", sources=1)
        self.keys("\t", focus="sources")
        self.keys("\x1bOB", focus="extras")
        self.keys("\x1bOA", focus="sources")
        for rows, cols in [(22, 80), (40, 140)]:
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
            self.child.send_signal(signal.SIGWINCH)
            self.keys("", size=[rows, cols], screen="Sources", sources=1)
        self.quit()


if __name__ == "__main__":
    sys.exit(run_terminal())
