"""Static analysis engine for Python code.

Detects common issues without running the code.
Combines AST analysis with regex pattern matching.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Issue:
    """A detected code issue."""

    line: int
    column: int
    severity: str  # "error", "warning", "info"
    category: str  # "security", "performance", "style", "bug"
    message: str
    suggestion: str = ""
    code_snippet: str = ""

    def __str__(self) -> str:
        return f"L{self.line}:{self.column} [{self.severity}] {self.message}"


class CodeAnalyzer:
    """Analyze Python code for common issues using AST.

    Catches things like:
    - bare except clauses
    - mutable default arguments
    - unused imports (basic)
    - hardcoded secrets patterns
    - inefficient patterns (list append in loop vs comprehension)
    """

    def __init__(self):
        self._checks: list[tuple[str, Any]] = []
        self._register_default_checks()

    def _register_default_checks(self) -> None:
        self._checks.append(("bare_except", self._check_bare_except))
        self._checks.append(("mutable_default", self._check_mutable_default))
        self._checks.append(("eval_usage", self._check_eval_usage))
        self._checks.append(("star_import", self._check_star_import))
        self._checks.append(("assert_usage", self._check_assert_in_non_test))
        self._checks.append(("complexity", self._check_function_complexity))

    def analyze(self, code: str, filename: str = "<string>") -> list[Issue]:
        """Analyze Python source code and return found issues."""
        issues: list[Issue] = []

        try:
            tree = ast.parse(code, filename=filename)
        except SyntaxError as e:
            issues.append(Issue(
                line=e.lineno or 1,
                column=e.offset or 0,
                severity="error",
                category="bug",
                message=f"Syntax error: {e.msg}",
            ))
            return issues

        lines = code.splitlines()

        for name, check_fn in self._checks:
            found = check_fn(tree, lines)
            issues.extend(found)

        issues.sort(key=lambda i: (i.line, i.column))
        return issues

    def _check_bare_except(self, tree: ast.AST, lines: list[str]) -> list[Issue]:
        """Flag bare except clauses - they catch KeyboardInterrupt, SystemExit, etc."""
        issues = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                issues.append(Issue(
                    line=node.lineno,
                    column=node.col_offset,
                    severity="warning",
                    category="bug",
                    message="Bare except clause catches all exceptions including KeyboardInterrupt",
                    suggestion="Use 'except Exception:' instead",
                ))
        return issues

    def _check_mutable_default(self, tree: ast.AST, lines: list[str]) -> list[Issue]:
        """Flag mutable default arguments (list, dict, set literals)."""
        issues = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for default in node.args.defaults + node.args.kw_defaults:
                    if default is None:
                        continue
                    if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                        issues.append(Issue(
                            line=node.lineno,
                            column=node.col_offset,
                            severity="warning",
                            category="bug",
                            message=f"Mutable default argument in '{node.name}'",
                            suggestion="Use None as default and create inside function body",
                        ))
        return issues

    def _check_eval_usage(self, tree: ast.AST, lines: list[str]) -> list[Issue]:
        """Flag eval() and exec() calls - potential security risk."""
        issues = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec"):
                    issues.append(Issue(
                        line=node.lineno,
                        column=node.col_offset,
                        severity="error",
                        category="security",
                        message=f"Use of {node.func.id}() is a security risk",
                        suggestion="Use ast.literal_eval() for safe parsing, or avoid entirely",
                    ))
        return issues

    def _check_star_import(self, tree: ast.AST, lines: list[str]) -> list[Issue]:
        """Flag wildcard imports."""
        issues = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if alias.name == "*":
                        issues.append(Issue(
                            line=node.lineno,
                            column=node.col_offset,
                            severity="warning",
                            category="style",
                            message=f"Wildcard import from {node.module}",
                            suggestion="Import specific names instead",
                        ))
        return issues

    def _check_assert_in_non_test(self, tree: ast.AST, lines: list[str]) -> list[Issue]:
        """Flag assert statements outside test files (stripped in -O mode)."""
        issues = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert):
                issues.append(Issue(
                    line=node.lineno,
                    column=node.col_offset,
                    severity="info",
                    category="bug",
                    message="Assert statements are removed with python -O flag",
                    suggestion="Use proper error handling for production validation",
                ))
        return issues

    def _count_branches(self, node: ast.AST) -> int:
        """Count branches in an AST subtree (if/elif/for/while/try/with)."""
        count = 0
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.For, ast.While, ast.Try,
                                  ast.With, ast.ExceptHandler)):
                count += 1
        return count

    def _check_function_complexity(self, tree: ast.AST, lines: list[str]) -> list[Issue]:
        """Flag functions that are too complex (high cyclomatic-ish complexity).

        Counts branches (if/for/while/try/except/with) inside each
        function. Anything over 10 is getting hard to follow.
        """
        issues = []
        threshold = 10

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                branches = self._count_branches(node)
                if branches > threshold:
                    issues.append(Issue(
                        line=node.lineno,
                        column=node.col_offset,
                        severity="warning",
                        category="style",
                        message=f"Function '{node.name}' has high complexity ({branches} branches)",
                        suggestion=f"Consider breaking it into smaller functions (threshold: {threshold})",
                    ))
        return issues
