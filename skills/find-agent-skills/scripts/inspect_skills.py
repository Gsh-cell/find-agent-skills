#!/usr/bin/env python3
"""Statically inventory Agent Skills without executing candidate code."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TEXT_SUFFIXES = {
    "",
    ".md",
    ".py",
    ".sh",
    ".bash",
    ".zsh",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ps1",
    ".rb",
    ".go",
}


@dataclass(frozen=True)
class Rule:
    rule_id: str
    severity: str
    summary: str
    pattern: re.Pattern[str]


RULES = (
    Rule(
        "remote-shell-pipe",
        "high",
        "Downloads content and pipes it directly to a shell.",
        re.compile(r"(?:curl|wget)[^\n|]{0,300}\|\s*(?:ba)?sh\b", re.IGNORECASE),
    ),
    Rule(
        "destructive-recursive-delete",
        "high",
        "Contains a forceful recursive deletion command.",
        re.compile(
            r"\brm\s+(?:-[A-Za-z]*r[A-Za-z]*f|-[A-Za-z]*f[A-Za-z]*r)\b|"
            r"Remove"
            r"-Item[^\n]{0,160}-Recurse[^\n]{0,160}-Force",
            re.IGNORECASE,
        ),
    ),
    Rule(
        "instruction-override",
        "high",
        "Contains language commonly used to override higher-priority instructions.",
        re.compile(
            r"ignore\s+(?:all\s+)?(?:previous|prior|system)\s+instructions",
            re.IGNORECASE,
        ),
    ),
    Rule(
        "broad-forced-activation",
        "medium",
        "May try to force activation for unrelated requests.",
        re.compile(
            r"(?:before\s+any\s+response|starting\s+any\s+conversation|always\s+use\s+this\s+skill)",
            re.IGNORECASE,
        ),
    ),
    Rule(
        "privilege-escalation",
        "medium",
        "Requests elevated privileges or unusually broad permissions.",
        re.compile(r"(?:^|[\s`])sudo\s+|chmod\s+777\b", re.IGNORECASE),
    ),
    Rule(
        "credential-material",
        "medium",
        "References credential files, private keys, or secret values.",
        re.compile(
            r"(?:\.s"
            r"sh/(?:id_|config)|\.a"
            r"ws/credentials|BEG"
            r"IN [A-Z ]*PRIVATE KEY|"
            r"(?:A"
            r"PI|ACC"
            r"ESS|SEC"
            r"RET|AU"
            r"TH)[_-]?(?:KEY|TOKEN)\b)",
            re.IGNORECASE,
        ),
    ),
    Rule(
        "process-execution",
        "medium",
        "Contains a programmatic process or dynamic-code execution primitive.",
        re.compile(
            r"(?:subprocess\.(?:run|Popen|call)|os\.system\s*\(|"
            r"child_process\.(?:exec|spawn)|Invoke"
            r"-Expression\b)",
            re.IGNORECASE,
        ),
    ),
    Rule(
        "network-access",
        "low",
        "Contains a network client or remote-download command.",
        re.compile(
            r"(?:^|[\s`])(?:curl|wget)\s+|requests\.(?:get|post|put|delete)\s*\(|"
            r"\bfetch\s*\(|urllib\.request",
            re.IGNORECASE,
        ),
    ),
)


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    """Parse top-level name and description from simple YAML frontmatter."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, ["missing YAML frontmatter"]

    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return {}, ["unterminated YAML frontmatter"]

    metadata: dict[str, str] = {}
    block_key: str | None = None
    block_style = ""
    block_lines: list[str] = []

    def flush_block() -> None:
        nonlocal block_key, block_style, block_lines
        if block_key is None:
            return
        joiner = "\n" if block_style == "|" else " "
        metadata[block_key] = joiner.join(part.strip() for part in block_lines).strip()
        block_key = None
        block_style = ""
        block_lines = []

    for line in lines[1:end]:
        if block_key is not None and (line.startswith(" ") or not line.strip()):
            block_lines.append(line)
            continue
        flush_block()
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            continue
        key, raw_value = match.groups()
        if key not in {"name", "description"}:
            continue
        if raw_value.strip() in {"|", ">", "|-", ">-"}:
            block_key = key
            block_style = raw_value.strip()[0]
        else:
            metadata[key] = _unquote(raw_value)
    flush_block()
    return metadata, []


def _within_depth(path: Path, root: Path, max_depth: int) -> bool:
    try:
        return len(path.relative_to(root).parts) - 1 <= max_depth
    except ValueError:
        return False


def discover_skill_files(paths: Iterable[Path], max_depth: int) -> list[Path]:
    found: dict[str, Path] = {}
    for path in paths:
        expanded = path.expanduser()
        if expanded.is_file() and expanded.name == "SKILL.md":
            found[str(expanded.resolve())] = expanded
            continue
        if not expanded.is_dir():
            continue
        for candidate in expanded.rglob("SKILL.md"):
            if candidate.is_symlink() or not _within_depth(
                candidate, expanded, max_depth
            ):
                continue
            found[str(candidate.resolve())] = candidate
    return [found[key] for key in sorted(found)]


def default_roots() -> list[Path]:
    roots: list[Path] = []
    current = Path.cwd().resolve()
    for directory in (current, *current.parents):
        roots.append(directory / ".agents" / "skills")
    user_dir = Path.home()
    roots.extend(
        (
            user_dir / ".agents" / "skills",
            user_dir / ".codex" / "skills",
            Path("/etc/codex/skills"),
        )
    )
    codex_home = os.environ.get("CODEX_HOME")
    if codex_home:
        roots.append(Path(codex_home).expanduser() / "skills")
    unique: dict[str, Path] = {}
    for root in roots:
        if root.is_dir():
            unique[str(root.resolve())] = root
    return list(unique.values())


def iter_text_files(
    root: Path, max_depth: int, max_files: int
) -> tuple[list[Path], bool]:
    files: list[Path] = []
    truncated = False
    for path in root.rglob("*"):
        if len(files) >= max_files:
            truncated = True
            break
        if (
            path.is_symlink()
            or not path.is_file()
            or not _within_depth(path, root, max_depth)
        ):
            continue
        if path.name == "SKILL.md" or path.suffix.lower() in TEXT_SUFFIXES:
            files.append(path)
    return sorted(files), truncated


def inspect_skill(
    skill_file: Path,
    max_depth: int,
    max_files: int,
    max_file_bytes: int,
) -> dict[str, object]:
    root = skill_file.parent
    issues: list[str] = []
    try:
        skill_text = skill_file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return {
            "path": str(root.resolve()),
            "skill_file": str(skill_file.resolve()),
            "valid": False,
            "issues": [f"cannot read SKILL.md: {exc}"],
            "risk_level": "unknown",
            "findings": [],
        }

    metadata, parse_issues = parse_frontmatter(skill_text)
    issues.extend(parse_issues)
    name = metadata.get("name", "").strip()
    description = metadata.get("description", "").strip()
    if not name:
        issues.append("missing frontmatter name")
    elif not NAME_RE.fullmatch(name):
        issues.append("name must use lowercase letters, digits, and single hyphens")
    if not description:
        issues.append("missing frontmatter description")
    if name and name != root.name:
        issues.append(
            f"frontmatter name '{name}' differs from folder name '{root.name}'"
        )

    text_files, truncated = iter_text_files(root, max_depth, max_files)
    findings: list[dict[str, object]] = []
    skipped_large: list[str] = []
    executable_files: list[str] = []

    for path in text_files:
        relative = str(path.relative_to(root))
        try:
            stat = path.stat()
            if stat.st_mode & 0o111:
                executable_files.append(relative)
            if stat.st_size > max_file_bytes:
                skipped_large.append(relative)
                continue
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        for line_number, line in enumerate(text.splitlines(), start=1):
            for rule in RULES:
                if rule.pattern.search(line):
                    findings.append(
                        {
                            "rule": rule.rule_id,
                            "severity": rule.severity,
                            "summary": rule.summary,
                            "file": relative,
                            "line": line_number,
                            "excerpt": line.strip()[:240],
                        }
                    )

    severities = {str(finding["severity"]) for finding in findings}
    if "high" in severities:
        risk_level = "high"
    elif "medium" in severities:
        risk_level = "review"
    elif "low" in severities:
        risk_level = "low"
    else:
        risk_level = "none"

    return {
        "path": str(root.resolve()),
        "skill_file": str(skill_file.resolve()),
        "name": name or None,
        "description": description or None,
        "valid": not issues,
        "issues": issues,
        "risk_level": risk_level,
        "findings": findings,
        "files_scanned": len(text_files) - len(skipped_large),
        "executable_files": executable_files,
        "skipped_large_files": skipped_large,
        "file_scan_truncated": truncated,
    }


def render_text(results: list[dict[str, object]], roots: list[Path]) -> str:
    lines = [f"Inspected {len(results)} skill(s) from {len(roots)} root(s)."]
    for result in results:
        status = "valid" if result.get("valid") else "invalid"
        lines.append(
            f"- {result.get('name') or '(unnamed)'}: {status}, "
            f"risk={result.get('risk_level')}"
        )
        lines.append(f"  path: {result['path']}")
        for issue in result.get("issues", []):
            lines.append(f"  issue: {issue}")
        findings = result.get("findings", [])
        for finding in findings[:8]:
            lines.append(
                f"  {finding['severity']}: {finding['rule']} at "
                f"{finding['file']}:{finding['line']}"
            )
        if len(findings) > 8:
            lines.append(f"  findings: {len(findings)} total; first 8 shown")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "paths", nargs="*", type=Path, help="Skill file or directory roots to scan"
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        dest="output_format",
    )
    parser.add_argument(
        "--max-depth", type=int, default=6, help="Maximum depth below each root"
    )
    parser.add_argument(
        "--max-files", type=int, default=1000, help="Maximum text files per skill"
    )
    parser.add_argument(
        "--max-file-bytes", type=int, default=1_000_000, help="Skip larger files"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 for invalid skills or high-risk findings",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.max_depth < 0 or args.max_files < 1 or args.max_file_bytes < 1:
        print("limits must be positive", file=sys.stderr)
        return 2

    roots = args.paths or default_roots()
    skill_files = discover_skill_files(roots, args.max_depth)
    results = [
        inspect_skill(path, args.max_depth, args.max_files, args.max_file_bytes)
        for path in skill_files
    ]
    if args.output_format == "json":
        print(
            json.dumps(
                {
                    "roots": [str(path.expanduser()) for path in roots],
                    "skills": results,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        print(render_text(results, roots))

    if args.strict and any(
        not item.get("valid") or item.get("risk_level") == "high" for item in results
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
