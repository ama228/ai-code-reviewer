"""ai-code-reviewer - automated code review with pattern detection and LLM analysis."""

from .analyzer import CodeAnalyzer, Issue
from .patterns import check_python_patterns
from .reviewer import CodeReviewer, ReviewResult

__version__ = "0.1.0"
