"""Full code reviewer combining static analysis with optional LLM review."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .analyzer import CodeAnalyzer, Issue
from .patterns import check_python_patterns


@dataclass
class ReviewResult:
    """Complete review of a code file."""

    filename: str
    issues: list[Issue]
    llm_feedback: str | None = None
    stats: dict[str, int] = field(default_factory=dict)

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "warning")

    @property
    def has_critical(self) -> bool:
        return self.error_count > 0

    def summary(self) -> str:
        lines = [f"Review: {self.filename}"]
        lines.append(f"  {len(self.issues)} issues ({self.error_count} errors, {self.warning_count} warnings)")

        by_category: dict[str, int] = {}
        for issue in self.issues:
            by_category[issue.category] = by_category.get(issue.category, 0) + 1
        for cat, count in sorted(by_category.items()):
            lines.append(f"  {cat}: {count}")

        if self.llm_feedback:
            lines.append(f"\nAI Feedback:\n{self.llm_feedback}")

        return "\n".join(lines)


class CodeReviewer:
    """Automated code reviewer.

    Combines:
    1. AST-based static analysis (bare except, mutable defaults, etc.)
    2. Pattern matching (hardcoded secrets, debug prints, TODOs)
    3. Optional LLM-powered review for higher-level feedback

    The LLM part is pluggable - just pass any function that takes
    code and returns feedback text.
    """

    def __init__(
        self,
        llm_review_fn: Callable[[str, str], str] | None = None,
        skip_categories: set[str] | None = None,
        min_severity: str = "info",
    ):
        self._analyzer = CodeAnalyzer()
        self._llm_fn = llm_review_fn
        self._skip = skip_categories or set()
        self._severity_order = {"info": 0, "warning": 1, "error": 2}
        self._min_severity = self._severity_order.get(min_severity, 0)

    def review(self, code: str, filename: str = "<string>") -> ReviewResult:
        """Review a piece of Python code."""
        # AST analysis
        ast_issues = self._analyzer.analyze(code, filename)

        # pattern matching
        pattern_issues = check_python_patterns(code)

        # combine and filter
        all_issues = ast_issues + pattern_issues
        filtered = [
            i for i in all_issues
            if i.category not in self._skip
            and self._severity_order.get(i.severity, 0) >= self._min_severity
        ]

        # deduplicate by line + message
        seen = set()
        unique = []
        for issue in filtered:
            key = (issue.line, issue.message)
            if key not in seen:
                seen.add(key)
                unique.append(issue)

        unique.sort(key=lambda i: (i.line, self._severity_order.get(i.severity, 0)))

        # optional LLM review
        llm_feedback = None
        if self._llm_fn:
            llm_feedback = self._llm_fn(code, filename)

        return ReviewResult(
            filename=filename,
            issues=unique,
            llm_feedback=llm_feedback,
            stats={
                "total_lines": len(code.splitlines()),
                "total_issues": len(unique),
                "errors": sum(1 for i in unique if i.severity == "error"),
                "warnings": sum(1 for i in unique if i.severity == "warning"),
            },
        )

    def review_files(self, files: dict[str, str]) -> list[ReviewResult]:
        """Review multiple files. Keys are filenames, values are code."""
        return [self.review(code, filename) for filename, code in files.items()]
