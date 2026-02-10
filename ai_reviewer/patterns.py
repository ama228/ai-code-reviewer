"""Regex-based pattern detection for common Python issues.

Catches things that AST analysis misses - hardcoded secrets,
TODO comments, debug prints, etc.
"""

from __future__ import annotations

import re
from .analyzer import Issue


_PATTERNS = [
    {
        "name": "hardcoded_password",
        "pattern": re.compile(
            r"""(?:password|passwd|pwd|secret|api_key|apikey|token|auth)\s*=\s*['\"][^'"]{4,}['\"]""",
            re.IGNORECASE,
        ),
        "severity": "error",
        "category": "security",
        "message": "Possible hardcoded credential",
        "suggestion": "Use environment variables or a secrets manager",
    },
    {
        "name": "debug_print",
        "pattern": re.compile(r"^\s*print\s*\(.*(?:debug|TODO|FIXME|HACK)", re.IGNORECASE),
        "severity": "info",
        "category": "style",
        "message": "Debug print statement",
        "suggestion": "Use logging module instead of print for debugging",
    },
    {
        "name": "commented_code",
        "pattern": re.compile(r"^\s*#\s*(?:def |class |import |from |if |for |while |return )"),
        "severity": "info",
        "category": "style",
        "message": "Commented-out code",
        "suggestion": "Remove dead code or use version control to track old code",
    },
    {
        "name": "todo_comment",
        "pattern": re.compile(r"#\s*(?:TODO|FIXME|HACK|XXX)\b", re.IGNORECASE),
        "severity": "info",
        "category": "style",
        "message": "TODO/FIXME comment found",
        "suggestion": "Track these in an issue tracker",
    },
    {
        "name": "broad_exception",
        "pattern": re.compile(r"except\s+Exception\s*:"),
        "severity": "info",
        "category": "bug",
        "message": "Catching broad Exception class",
        "suggestion": "Catch more specific exception types when possible",
    },
    {
        "name": "empty_except",
        "pattern": re.compile(r"except.*:\s*\n\s*pass\s*$", re.MULTILINE),
        "severity": "warning",
        "category": "bug",
        "message": "Empty except block (silently swallowing errors)",
        "suggestion": "At minimum, log the exception",
    },
]


def check_python_patterns(code: str) -> list[Issue]:
    """Run regex pattern checks on Python source code."""
    issues = []
    lines = code.splitlines()

    for line_num, line in enumerate(lines, 1):
        for pat_def in _PATTERNS:
            if pat_def["pattern"].search(line):
                issues.append(Issue(
                    line=line_num,
                    column=0,
                    severity=pat_def["severity"],
                    category=pat_def["category"],
                    message=pat_def["message"],
                    suggestion=pat_def["suggestion"],
                    code_snippet=line.strip(),
                ))

    return issues
