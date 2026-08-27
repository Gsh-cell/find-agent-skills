# Find Agent Skills

Find, inspect, compare, and recommend Agent Skills without installing unreviewed code.

`find-agent-skills` searches local and public skill sources, reads the primary `SKILL.md` files, checks compatibility and review-worthy behavior, and explains why one candidate is the best match. It supports non-English requests by expanding them into ecosystem-friendly English queries.

## What makes it different

- Checks already available skills before suggesting another installation.
- Uses official/vendor sources, skills.sh, and targeted GitHub search.
- Reviews real skill files instead of ranking by popularity alone.
- Includes a dependency-free, read-only static inspector.
- Treats installation as a separate, explicitly authorized action.
- Packages the workflow as a Codex skill-only plugin while retaining the standard Agent Skills layout.

## Repository layout

```text
.codex-plugin/plugin.json
skills/find-agent-skills/SKILL.md
skills/find-agent-skills/agents/openai.yaml
skills/find-agent-skills/references/evaluation-rubric.md
skills/find-agent-skills/scripts/inspect_skills.py
tests/test_inspect_skills.py
evals/trigger-cases.json
```

## Install

With the open Agent Skills CLI:

```bash
npx skills add Gsh-cell/find-agent-skills --skill find-agent-skills
```

Or ask Codex's built-in skill installer to install the [`skills/find-agent-skills`](https://github.com/Gsh-cell/find-agent-skills/tree/main/skills/find-agent-skills) directory from this repository.

## Static inspection

Inspect standard local skill locations:

```bash
python3 skills/find-agent-skills/scripts/inspect_skills.py --format json
```

Inspect a downloaded candidate or repository without running its code:

```bash
python3 skills/find-agent-skills/scripts/inspect_skills.py /path/to/candidate --format text
```

Use `--strict` in CI to return a nonzero status for invalid skills or unresolved high-severity patterns. Findings are heuristics and require manual review; a clean result is not a security guarantee.

## Test

```bash
python3 -m unittest discover -s tests -v
```

Trigger and boundary prompts are kept in `evals/trigger-cases.json` for repeatable forward testing.

## 中文简介

这个 Skill 用于查找、核验和比较适合 Codex 及兼容 Agent 的 Skills。它会先检查本地能力，再搜索公开来源，阅读候选的真实文件并说明推荐理由。默认只读，不会未经确认自动安装第三方 Skill。

## License

MIT
