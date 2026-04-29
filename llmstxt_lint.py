#!/usr/bin/env python3
"""
llmstxt-lint — validate an llms.txt file against the open spec at https://llmstxt.org/

Usage:
    python3 llmstxt_lint.py path/to/llms.txt
    python3 llmstxt_lint.py https://example.com/llms.txt
    cat llms.txt | python3 llmstxt_lint.py -

Exits non-zero on errors; prints findings to stdout.
"""

from __future__ import annotations

import re
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


SPEC_URL = "https://llmstxt.org/"

LINK_RE = re.compile(r"^- \[([^\]]+)\]\(([^)]+)\)(?:\s*:\s*(.+))?\s*$")
H1_RE = re.compile(r"^#\s+(.+)\s*$")
H2_RE = re.compile(r"^##\s+(.+)\s*$")
BLOCKQUOTE_RE = re.compile(r"^>\s*(.+)\s*$")


@dataclass
class Finding:
    level: str  # "error" | "warning" | "info"
    line: int
    message: str

    def render(self) -> str:
        prefix = {
            "error": "ERROR",
            "warning": "WARN ",
            "info": "INFO ",
        }[self.level]
        return f"  [{prefix}] line {self.line}: {self.message}"


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)

    def error(self, line: int, msg: str) -> None:
        self.findings.append(Finding("error", line, msg))

    def warn(self, line: int, msg: str) -> None:
        self.findings.append(Finding("warning", line, msg))

    def info(self, line: int, msg: str) -> None:
        self.findings.append(Finding("info", line, msg))

    @property
    def errors(self) -> int:
        return sum(1 for f in self.findings if f.level == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f.level == "warning")


def load(source: str) -> str:
    """Read llms.txt from a path, URL, or stdin (-)."""
    if source == "-":
        return sys.stdin.read()
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(
            source, headers={"User-Agent": "llmstxt-lint/1.0"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8")
    return Path(source).read_text(encoding="utf-8")


def lint(text: str) -> Report:
    report = Report()
    lines = text.splitlines()

    if not lines:
        report.error(0, "file is empty")
        return report

    # Find first non-blank line
    first_idx = next((i for i, ln in enumerate(lines) if ln.strip()), -1)
    if first_idx == -1:
        report.error(0, "file contains no content")
        return report

    first = lines[first_idx]
    if not H1_RE.match(first):
        report.error(
            first_idx + 1,
            "spec requires the file to start with a single H1 heading "
            "(e.g. '# Project Name')",
        )

    # Walk: state machine for blockquote summary, sections, link lists
    in_optional_section = False
    seen_h2 = False
    seen_blockquote = False
    last_h2_line = -1
    h2_titles: list[str] = []

    for i, ln in enumerate(lines):
        stripped = ln.strip()
        line_no = i + 1

        # H1 — only the first one is the project name; later H1s are spec violations
        if H1_RE.match(ln) and i != first_idx:
            report.error(
                line_no,
                "second H1 found; the spec allows only one H1 (the project name) "
                "at the top of the file",
            )

        # Blockquote summary — should appear shortly after H1, before any H2
        if BLOCKQUOTE_RE.match(ln):
            if not seen_blockquote and not seen_h2:
                seen_blockquote = True
            # multiple blockquote lines are fine; spec is permissive
            continue

        # H2 sections
        if H2_RE.match(ln):
            seen_h2 = True
            last_h2_line = line_no
            title = H2_RE.match(ln).group(1).strip()
            if title in h2_titles:
                report.warn(
                    line_no,
                    f"duplicate H2 section '{title}' — readers may treat the "
                    f"second one as an override",
                )
            h2_titles.append(title)
            in_optional_section = title.lower() == "optional"
            continue

        # Inside an H2: list items are the canonical content
        if stripped.startswith("- ["):
            m = LINK_RE.match(stripped)
            if not m:
                report.error(
                    line_no,
                    "list item starts with '- [' but does not match the "
                    "spec format '- [name](url)' or '- [name](url): description'",
                )
                continue
            name, url, _desc = m.groups()
            if not url.startswith(("http://", "https://", "/", "mailto:")):
                report.warn(
                    line_no,
                    f"link '{name}' uses URL '{url}' that is not absolute, "
                    f"root-relative, or a mailto — readers may resolve incorrectly",
                )
            if not seen_h2:
                report.warn(
                    line_no,
                    f"list item '{name}' appears before any H2 section — "
                    f"readers expect list items inside a named section",
                )

    # Closing checks
    if not seen_blockquote:
        report.warn(
            first_idx + 1,
            "no '> summary' blockquote follows the H1 — the spec strongly "
            "recommends one for AI-readers",
        )
    if not seen_h2:
        report.info(
            last_h2_line if last_h2_line > 0 else first_idx + 1,
            "no H2 sections found — the file is valid but readers learn "
            "more from named sections",
        )

    return report


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv[1:] == ["-h"] or argv[1:] == ["--help"] else 2

    source = argv[1]
    try:
        text = load(source)
    except Exception as e:
        print(f"failed to load '{source}': {e}", file=sys.stderr)
        return 2

    report = lint(text)

    print(f"linting: {source}")
    print(f"spec:    {SPEC_URL}")
    print()

    if not report.findings:
        print("  no findings — file is well-formed")
    else:
        for f in report.findings:
            print(f.render())

    print()
    print(f"summary: {report.errors} error(s), {report.warnings} warning(s)")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
