---
name: github-writing
description: Use when writing GitHub issues, pull request titles and descriptions, commit messages, review comments or thread replies, and before running git commit, gh pr create, gh issue create, gh pr review or gh pr comment. Produces clear English that leads with the point and gives every decision its reason.
---

# GitHub writing

Everything written with this skill is in English, even if the conversation with the user is in another language.

The reader is a human reviewer who wants to understand which decisions were made and why. The diff already shows every change, so the text must not narrate it. Explain intent, trade-offs and consequences. Use precise technical terms when they help the reviewer grasp a major change or its intent (for example "moves validation to the API layer", "replaces polling with a webhook"), but keep the text easy to read.

## Lead with the key sentence

Before writing, decide the one or two sentences the reader must take away: what was done and the main reason for it. Write those first. Everything after them develops the point with the why and the details a reviewer needs, and stops as soon as the reader has enough.

Concise means fewer sentences that each carry weight. A string of short sentences that each end in a period is not concise, because the reader has to rebuild the connection between them and the point gets lost. Let one sentence carry an idea together with its reason or condition, joined with words such as "because", "so that", "when" or "which". Avoid the opposite failure too: a sentence that piles clause on clause until the point is buried.

Choppy, the point is never stated: "Moves validation to the API layer. The UI validated before. Some requests skip the UI. Invalid rows reached the database."

Clear, the point comes first with its reason: "Moves validation to the API layer, because requests that skip the UI were writing invalid rows to the database."

## Style rules

- Impersonal voice. Describe what changes, with no "I" or "we": "Moves validation to the API layer because...".
- Start with the point. No greeting, no preamble, no "This PR aims to".
- Say why, not only what. Every decision gets its reason.
- Write for a person. Human-facing text (commit messages, the visible sections of a PR or an issue, review comments) carries no references meant for an agent: no dates, no ADR or design-document numbers, no section references, and no file, class or function names unless the reader cannot follow without one. Those references belong in the details block. A commit has no details block, so they stay out of it.
- No code anywhere. No diffs, no code blocks, no fenced blocks of any kind, no pasted snippets, no GitHub suggestion blocks, no before/after code. This holds in every section, including the details block. Describe changes in words. When a path, a symbol or a command does appear, wrap it in inline backticks (`src/api/validate.ts`, `UserService.create`).
- No bold and no italics, anywhere.
- No Oxford comma. Write lists as "A, B and C".
- Mention only the changes a reviewer needs to understand. Skip file-by-file lists in human-facing sections.
- Do not describe how the change was tested in human-facing sections. Testing notes belong only in the details block.
- Avoid typical AI writing patterns:
  - no em dashes or en dashes used as punctuation
  - no semicolons
  - no ", and" or ", but" chains that join two full clauses
  - no "not X, but Y" or "it's not just X, it's Y" constructions
  - no lists of exactly three adjectives or examples used for rhythm
  - no filler openers or closers ("Overall", "In summary", "It's worth noting", "Let's")
  - no hype words ("robust", "seamless", "comprehensive", "leverage")
  - no emojis
- Format: mixed. Use prose for context and motivation. Use a short bullet list for the main decisions, each bullet with its reason. Do not use bullets for things that are not parallel.
- Do not aim for a specific length. Be as short as the content allows while keeping every decision and its reason.
- PR titles take the same form as a commit subject: a Conventional Commits type prefix, then a simple imperative in lower case, no trailing period (see Commit messages). Example: `fix(api): move validation to the API layer`. The type describes the change as a whole, because a squash merge can turn the title into the commit subject that release tooling reads.
- Issue titles: simple imperative, short, no trailing period, no type prefix. Example: `Move validation to the API layer`.

The templates below show the structure only. Their text describes what goes in each section and is never copied into the output, which contains no fenced block.

## Pull request

Use exactly these sections, in this order.

```
## Current state
How things work today and what is wrong or limiting. Enough context for a reviewer who does not know the area.

## What changes
The decisions taken and why. Prose for the reasoning, bullets for the main decisions. Mention risks and migrations here when they exist. A breaking change gets its own bullet that starts with "Breaking change:" and says what a user of the code has to do.

<details>
<summary>For the AI Agent</summary>

Detailed, specific notes for an AI agent that will read, review or continue the work. Reference repository files, symbols, dates and design documents, describe every relevant change in words, mention constraints, edge cases, tests added or missing, and anything non-obvious. Here it is fine to be long and exhaustive, but still no code.
</details>

Closes #42
```

Rules:
- The title carries a type prefix like a commit subject (see Style rules). A breaking change gets the `!` after the type or scope.
- After the details block comes the issue line with its number. Use `Closes #N` when the PR fully resolves the issue. Use `Refs #N` when it only touches or partially addresses it. If it relates to several issues, one line per issue.
- If an issue likely exists but its number is unknown, search for it first (`gh issue list --state all --search "<keywords>"`). Ask the user only when the search finds nothing that clearly matches. If there is no issue, write nothing: omit the line entirely and do not add any placeholder such as "No linked issue".
- The issue line is followed only by the attribution lines required by the session or by the user, if any. Nothing else comes after the issue line.
- Keep "Current state" and "What changes" readable on their own. Put file-level detail only inside the details block.
- Do not paste the diff or repeat the commit list.

## Issue

Always start with the problem.

```
## Problem statement
What is wrong or missing, who is affected, and why it matters. Expected versus actual behavior in plain sentences.

### Steps to reproduce
Only for bugs. A short numbered list of steps, described in words.
```

If planning has already been done, add these two sections after it:

```
## Proposed plan
The chosen approach, the main decisions and why they were taken over the alternatives. Mixed format as above.

<details>
<summary>For the AI Agent</summary>

Detailed implementation notes: files and symbols to touch, order of steps, settled decisions, constraints, edge cases, tests, documents to update, how to verify, and what is left for the user to decide. Written for an AI agent that will implement the plan. Can be long and specific, but no code.
</details>
```

If planning has not been done, write only the problem statement. Do not invent a plan.

## Commit messages

- Subject: a Conventional Commits type prefix, always, then a simple imperative in lower case, under about 72 characters in total, no trailing period. Example: `fix(auth): retry the token refresh once before signing out`. The scope in brackets is optional. Common types are `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `ci` and `build`. Release tooling reads the type to size a version bump, so pick the type that matches the change and never leave it out.
- Breaking change: add `!` after the type or scope (`feat(api)!: drop the v1 endpoints`) and a `BREAKING CHANGE:` footer that says in words what a user of the code has to do.
- Body: separate it from the subject with a blank line. Explain why the change was made, which decisions were taken and what trade-off was accepted, in one to three short paragraphs. Wrap at about 72 characters. Leave the body out only when the subject alone explains a trivial change, such as a typo, formatting or a version bump with no consequence.
- If the commit resolves an issue, the body ends with `Closes #N`, or `Refs #N` when it only touches one.
- Keep any attribution or trailer lines required by the session or by the user at the very end.

## Review comments and thread replies

- One comment, one point. State what to change and why in one to three sentences.
- Describe the proposed fix in words. Do not write code and do not use suggestion blocks.
- In replies, answer the question first. Say what was decided and why. No thanks, no apologies, no restating the comment.
- Same style rules and same English requirement as above.

## Final check

1. Is everything in English?
2. Do the first one or two sentences state the point and its main reason?
3. Does each decision have its reason?
4. Do sentences carry connected ideas, without a run of short fragments that never state the point?
5. Any code, diff, suggestion block, bold, italics, Oxford comma, em dash, semicolon, ", and" chain, emoji or hype word left? Remove it.
6. Do dates, design-document references and testing notes live only inside the details block, and are they absent from commit messages? Does human-facing text name a file or a symbol only where the reader cannot follow without it?
7. For a PR, does the issue line (`Closes #N` or `Refs #N`) come right after the details block, followed only by attribution lines? Is it absent if there is no issue?
8. For a commit, does the subject start with a type prefix, and is there a body unless the change is trivial? For a PR, does the title start with the type prefix of the change as a whole?
