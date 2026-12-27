# Course workspace

Run `scriptorium profile` to see vault defaults. Use `scriptorium profile --set style=academic`
to change a default or `scriptorium profile "Search" --set goal=textbook` to save a
course override. Repeat `--set` for several fields. Only explicit overrides are saved.
Profiles are private to the configured artifacts directory and vault.

## Start a course

```bash
scriptorium profile "Search" --set prerequisites="Discrete mathematics" --set language=English
scriptorium run lecture.mp4 slides.pdf --workspace "Search" --full-course --dry-run
scriptorium resume
scriptorium run week-two.txt --workspace "Search"
scriptorium integrate "Search" --dry-run
```

A workspace is opt-in. The original `--course` option still runs the single-job
workflow. Use `--workspace` without `--course` or `--moc`. The workspace name
selects a persistent catalog. An incremental job adds sources to that catalog.
A full import replaces the catalog after publication, leaving existing vault
notes untouched unless their changes are accepted. It never removes old files.
Input identity follows the absolute path and a digest of converted text. Moving
a file makes it a new source. Reusing the catalog with `integrate` requires no
access to original recordings. Keep the artifacts directory private and backed up.

In the terminal, enter `/course`, type a name and press Enter. Leave the name
empty to edit vault defaults. Use j/k to select fields, h/l to cycle options,
Enter to edit text and f to toggle full import. Save with s or cancel with q.
Add sources and run `/dry-run` then `/apply`. Use `/new` to clear the selection.
Use the CLI for conversion and temporary overrides.

## Planning and approval

After conversion, each source has a separate analyst. The default worker count
is three. Analysis is cached outside the vault. The planner sees descriptions
for up to 24 passages at a time. Every passage must have at least one topic.
Prerequisite cycles stop the job. Inspect the proposed topics, locations and
sections before approving. In the TUI scroll with movement keys, use e to
request changes in ordinary language and y to accept. Use q to pause and
resume later. A revision request replans the course, so inspect the full result.
For unattended imports choose `--set approval=automatic` explicitly.

Each topic writer reads up to four original passages per call. Initial
prerequisites and previously introduced concepts guide the explanation.
The fidelity reviewer records discrepancies in the plan for human review.
The editor sees newly drafted sections only. It can reorganize unpublished
material while preserving each block exactly once. Existing notes receive
reviewed additions, never automatic deletion or renaming. The final web check
is separate from fidelity and runs only when enabled.

Study notes default to `Courses/<name>/`. Knowledge integration reuses a unique
matching title outside the study folder or creates a note under `Knowledge/`.
Resolve ambiguous titles before retrying. Both modes use the ordinary diff
review path. Draft cards remain inactive.

## Writing controls

Choose `goal=exam` or `goal=textbook`. Style can be didactic, academic, textbook,
concise or custom. Put personal directions in `instructions`. Set
`knowledge=grounded` for source-based theory or `knowledge=enriched` for
additional background. Independently select `examples=source-only` or
`examples=generated`. Web enrichment is off by default. With `research=web`,
the topic title goes to Tavily and requires `TAVILY_API_KEY`. Avoid sensitive
titles. Search results can be incomplete. Inspect the bibliography.

Choose minimal, markdown, obsidian or academic as the preset. The profile
exposes overrides for individual formatting categories. These are instructions
to the writer, so inspect the output before publishing. Frontmatter is generated
locally. Use `cards=off`, `editorial=off` or `fidelity=off` to skip optional passes.

## Compare writing

Add `--compare-writing` to a workspace import to produce a preview. Review the
two Markdown files under the job's `drafts/<topic digest>/` before opening
`key.json`. The key identifies the candidate and lists source ranges. Only
the baseline enters the publication plan. Keep benchmark sources private.
Real-source scoring follows the [comparison protocol](AUDIT.md).
