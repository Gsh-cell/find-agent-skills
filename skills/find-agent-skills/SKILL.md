---
name: find-agent-skills
description: Find, inspect, compare, and recommend installable Agent Skills for Codex and compatible agents. Use when the user explicitly asks to find, search for, recommend, compare, or evaluate a skill, or asks whether a suitable skill exists. Do not trigger for ordinary task execution, and never install a skill without explicit user confirmation.
---

# Find Agent Skills

Find the smallest trustworthy set of Agent Skills that fits the user's actual task. Search broadly enough to avoid obvious misses, inspect primary skill files before recommending anything, and keep discovery read-only unless the user explicitly asks to install.

## Core Contract

- Treat an ordinary task request as a request to do the task, not to search for a skill.
- Prefer an already available local skill when it fits; do not recommend duplicate installation.
- Translate non-English requests into concise English search terms while preserving the original constraints.
- Inspect the candidate's real `SKILL.md` and relevant bundled files. Do not recommend from a title, snippet, leaderboard position, install count, or star count alone.
- Treat popularity and automated audits as supporting signals, never as proof of quality or safety.
- Do not execute candidate scripts, hooks, installers, or copied commands during discovery.
- Do not install, enable, or modify a candidate unless the user explicitly requested that state change.
- Separate verified facts from inferences and unavailable evidence.

## Discovery Workflow

### 1. Define the need

Extract:

1. The domain and concrete task.
2. The target host or agent, defaulting to the current host.
3. Environment constraints such as operating system, language, framework, file type, network policy, or required tools.
4. Whether the user wants discovery only, comparison, evaluation of a supplied candidate, or installation after evaluation.

Infer reasonable defaults. Ask a question only when a missing choice would materially change the search.

Build three to six short query variants. For a Chinese or other non-English request, include English ecosystem terms and useful synonyms rather than searching only a literal translation.

### 2. Check local availability first

Use the skills exposed by the current host, then inspect local skill locations when the visible catalog may be incomplete. Resolve `<skill-dir>` to the directory containing this file and run:

```bash
python3 <skill-dir>/scripts/inspect_skills.py --format json
```

Pass explicit paths when the user points to a repository, plugin, downloaded candidate, or nonstandard skill directory:

```bash
python3 <skill-dir>/scripts/inspect_skills.py /path/to/candidate --format json
```

The inspector is static and read-only. Use its findings as triage evidence, not as a security guarantee.

### 3. Search remote sources

Search in this order unless the user restricts sources:

1. Current official or vendor-owned skill/plugin repositories relevant to the task.
2. The open Agent Skills ecosystem through `skills.sh` or `npx skills find <query>`.
3. Targeted GitHub repository or code search for valid `SKILL.md` files.

Prefer browser or API reads that expose primary repository content. If using a CLI would download or run third-party package code, prefer an available read-only browser/API route. Obey a request not to browse.

Stop when there is one strong candidate and at most two meaningful alternatives, or when additional searching is unlikely to change the recommendation. Do not flood the user with loosely related results.

### 4. Inspect candidates safely

For each shortlisted candidate:

1. Read its complete `SKILL.md`.
2. Inspect referenced files required by its workflow.
3. Inventory scripts, hooks, manifests, dependencies, network calls, credential expectations, external writes, destructive commands, telemetry, and broad instruction-taking behavior.
4. Check source ownership, license, recent maintenance, compatibility claims, and available security audits.
5. If a local read-only copy is available, run `inspect_skills.py` against it. Never run the candidate's code merely to evaluate it.

Label a candidate `partially verified` when source files, history, dependencies, or audit evidence cannot be opened. Do not silently fill missing evidence with assumptions.

### 5. Evaluate and rank

Before recommending a candidate, read [references/evaluation-rubric.md](references/evaluation-rubric.md). Apply its hard-stop checks before calculating a score.

Recommend one best match whenever one skill covers the requested outcome. If no single candidate covers independently necessary parts of the task, recommend the smallest complementary combination and explain why each member is required. Include up to two alternatives only when they offer a real tradeoff, such as broader coverage, lower operational risk, or better compatibility. A niche but well-matched and transparent skill may outrank a popular generic skill.

### 6. Report the result

Use this compact structure:

```text
Best match or minimal combination: <skill name(s)> — <source(s)>
Why it fits: <task-specific explanation>
Verified: <files and evidence actually inspected>
Requirements: <tools, accounts, permissions, network, platform>
Risks/limits: <specific findings or missing evidence>
Install: <exact command or host-native method, not executed>
Alternatives: <zero to two options with tradeoffs>
Checked: <date>
```

Link to the candidate's skill directory or primary repository, not a search-results page. State explicitly when the best answer is to use an already-installed skill.

If no candidate passes the hard-stop checks, say that no trustworthy match was verified. Offer to perform the task directly or create a narrowly scoped skill; do not recommend the least-bad unsafe result.

## Installation Boundary

Discovery and recommendation are read-only. When the user explicitly asks to install:

1. Reconfirm the selected candidate, source, destination, and project/global scope from the request and current environment.
2. Prefer the host's supported installer or a documented repository path.
3. Avoid piping remote content into a shell.
4. Report files and configuration changed, and whether a restart or new turn is needed.

If the user's original request already explicitly says to find and install a skill, that request is sufficient authorization after evaluation. Otherwise, present the command and wait for confirmation.

## Resources

- `scripts/inspect_skills.py`: statically inventory local skill folders and flag review-worthy patterns without executing candidate code.
- `references/evaluation-rubric.md`: apply the evidence, scoring, hard-stop, and reporting rules used for recommendations.
