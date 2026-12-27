# Scriptorium verification report

The integration suite covers 13 offline CLI journeys and seven pseudo-terminal
scenarios. The writing comparison test uses simulated responses to verify that
both versions receive the same input and only the baseline can reach the vault.

## Reproduce the checks

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m unittest discover -s tests -p test_end_to_end.py -v
PYTHONPATH=src python3 -m unittest discover -s tests -p test_tui_e2e.py -v
ruff check src tests
git diff --check
```

All test vaults and job directories are temporary. HTTP responses, ASR and agent
outputs are simulated. The offline suite checks request bodies, recovery, file
contents and review decisions. It cannot measure transcription or prose quality.

## Issue coverage

| Issue | Local change | Verification |
|---|---|---|
| #2, #6, #17 | Rank indexes after all sources are read and give the outline an explicit granularity preference. | Transcript query and prompt assertions. The ranking reuses transcripts from the same run. |
| #3, #13 | Color warnings and errors, restore the latest 400 visible log messages from snapshots. | Wrapped severity and history round trip. Old snapshots without logs load with an empty list. |
| #8 | Center the merge diff over the layout, keeping Changes visible underneath. | Curses screen doubles exercise wrapping, notification and approval. |
| #12 | Retry a truncated response once with a larger output budget, then split creation and append batches. | Inject two consecutive length stops. A merge stays atomic and fails for review if still truncated. |
| #16, #21 | Ring the terminal bell once per prompt, with a silent preference. | Mocked curses bell. Audible behavior depends on terminal settings. |
| #19 | Generate the README and template help from the TUI settings schema. Validate before saving and include the ASR rate in the settings snapshot. | Invalid layouts never reach the file writer. Settings opened in a pseudoterminal. |
| #22 | Offer an optional whole-note revision after all groups. Require an explicit diff decision and preserve protected content. | Preview, approval, rejection, concurrent edits, scheduling comments and repeat resume. |
| #23 | Composite visible PDF regions, handle external destinations and warn about failed copies. | Temporary PDF with a soft mask through Poppler, mocked extraction and publication after preview. Original affected documents remain unverified. |
| #24 | Add `/dry-run` and `/apply` to the TUI. | Check request flags, reject non-preview jobs, apply from a new working directory and verify the resulting report. |
| #25, #26 | Support borderless rendering and a progress chain in the header. | One-row rendering, group resets and completion marks in a fake screen. |
| #27 | Retain subtitles per recording and export without overwriting existing files outside the vault. | Keep, delete, preview, existing file, vault and timestamp boundary tests. |
| #28 | Set Extras to all, essential or off. | Exercise the off policy through the pipeline. Review relevance on real lectures separately. |

The checkout also lacked the tail-follow behavior from closed issue #1. The
existing local implementation and its regression tests were reused.

## Published bug reports

The fixes for these ten reports were merged in [PR #45](https://github.com/alessiocelentano/scriptorium/pull/45).

| Issue | Priority | Draft ID | Finding |
|---|---|---|---|
| [#35](https://github.com/alessiocelentano/scriptorium/issues/35) | high | `scope-provider-credentials` | Keep provider credentials scoped to the selected endpoint |
| [#36](https://github.com/alessiocelentano/scriptorium/issues/36) | high | `restore-preview-index` | Create the course index when applying a preview |
| [#37](https://github.com/alessiocelentano/scriptorium/issues/37) | medium | `refresh-preview-report` | Refresh the report when a preview is applied |
| [#38](https://github.com/alessiocelentano/scriptorium/issues/38) | medium | `resume-relative-sources` | Resolve relative sources before saving job state |
| [#39](https://github.com/alessiocelentano/scriptorium/issues/39) | high | `retry-final-stages` | Keep failed cleanup and reporting jobs resumable |
| [#40](https://github.com/alessiocelentano/scriptorium/issues/40) | high | `validate-settings-before-save` | Validate settings before replacing the local configuration |
| [#41](https://github.com/alessiocelentano/scriptorium/issues/41) | high | `protect-merge-metadata` | Preserve scheduling comments and unresolved conflicts during merges |
| [#42](https://github.com/alessiocelentano/scriptorium/issues/42) | high | `invalidate-stale-merge` | Reject a merge if the note changed during review |
| [#43](https://github.com/alessiocelentano/scriptorium/issues/43) | medium | `normalize-srt-boundaries` | Carry rounded subtitle times across minute boundaries |
| [#44](https://github.com/alessiocelentano/scriptorium/issues/44) | high | `forward-asr-rpm` | Pass the configured request rate to the transcription queue |

## Integration checks and remaining evidence

The launcher completed dry run and resume with temporary stand-ins for both CLI
executables. The installed clients were checked for their command-line options.
The terminal tests start the CLI in a child process with a temporary home,
configuration, vault and job store. The parent sends keystrokes to curses and
checks rendered screens, application state and files. A generated timestamped
transcript covers heuristic search, a route example and an exam announcement.
The fake HTTP provider checks for the route example in the request.

- Preview with `/dry-run`, clear with `/new`, restore via `/history` and use
  `/apply`. Check the index, note, draft and final report. Reject a second apply.
- Start with `/run`, inject malformed JSON and recover with `/resume`. Export
  Extras and logs and navigate Changes, Flashcards and Report.
- Accept and decline merge diffs in separate sessions. Check the declined
  note byte for byte.
- Check empty-session commands, the command picker, Vim undo and redo,
  bracketed paste, source removal, fullscreen, settings and `/wizard`.
- Check standard arrow keys and resize the terminal to 80×22 and 140×40.

The path fix anchors newly saved sources. Older jobs containing relative paths
may still need their original working directory. The merge check detects edits
during review, but the final filesystem read and write are separate operations.

Live accounts, paid inference, real speech recognition and long recordings were
not exercised. Scanned pages require local OCR when using a text CLI.

## Writing comparison protocol

Use only sources selected by the user. Run `scriptorium run <source> --compare-writing`
with the same provider, model and vault snapshot for each comparison. Retain the
source reference, guide version, job ID and group ID. Both variants share one
extraction and one outline. Flag missing extraction evidence separately.

1. Before reading the outputs, identify mandatory claims, conditions, worked
   examples and common mistakes with page or timestamp references.
2. Hide variant labels and compare each pair in alternating order. Mark each
   required claim as supported, omitted, distorted or unsupported. Treat a
   fabricated premise or a reversed conclusion as a blocking defect.
3. Check whether a reader can explain the causal steps, reproduce the example
   and distinguish exceptions without returning to the source. Record the
   passage that caused each failure and the user's preference.
4. Change one instruction at a time. Repeat on the same material and a held-out
   source. Keep a change only when the preference survives and fidelity holds.

No source-specific scores or preferences have been collected yet.
