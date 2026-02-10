"""Tests for code reviewer."""

import pytest
from ai_reviewer import CodeAnalyzer, Issue, check_python_patterns, CodeReviewer, ReviewResult


class TestCodeAnalyzer:
    def test_bare_except(self):
        code = "try:\n    pass\nexcept:\n    pass"
        issues = CodeAnalyzer().analyze(code)
        assert any("Bare except" in i.message for i in issues)

    def test_mutable_default(self):
        code = "def foo(x=[]):\n    return x"
        issues = CodeAnalyzer().analyze(code)
        assert any("Mutable default" in i.message for i in issues)

    def test_mutable_default_dict(self):
        code = "def foo(x={}):\n    return x"
        issues = CodeAnalyzer().analyze(code)
        assert any("Mutable default" in i.message for i in issues)

    def test_eval_usage(self):
        code = "result = eval('1+1')"
        issues = CodeAnalyzer().analyze(code)
        assert any("eval()" in i.message for i in issues)
        assert any(i.severity == "error" for i in issues)

    def test_exec_usage(self):
        code = "exec('print(1)')"
        issues = CodeAnalyzer().analyze(code)
        assert any("exec()" in i.message for i in issues)

    def test_star_import(self):
        code = "from os import *"
        issues = CodeAnalyzer().analyze(code)
        assert any("Wildcard import" in i.message for i in issues)

    def test_syntax_error(self):
        code = "def broken(:"
        issues = CodeAnalyzer().analyze(code)
        assert issues[0].severity == "error"
        assert "Syntax error" in issues[0].message

    def test_clean_code(self):
        code = "def add(a, b):\n    return a + b"
        issues = CodeAnalyzer().analyze(code)
        # should have no errors or warnings (maybe assert info)
        errors = [i for i in issues if i.severity == "error"]
        assert len(errors) == 0


class TestPatterns:
    def test_hardcoded_password(self):
        code = 'password = "supersecret123"'
        issues = check_python_patterns(code)
        assert any("credential" in i.message.lower() for i in issues)

    def test_api_key(self):
        code = 'api_key = "sk-abcdef123456"'
        issues = check_python_patterns(code)
        assert any("credential" in i.message.lower() for i in issues)

    def test_todo_comment(self):
        code = "# TODO: fix this later"
        issues = check_python_patterns(code)
        assert any("TODO" in i.message for i in issues)

    def test_commented_code(self):
        code = "# def old_function():"
        issues = check_python_patterns(code)
        assert any("Commented-out" in i.message for i in issues)

    def test_clean_code_no_patterns(self):
        code = "x = 42\ny = x + 1"
        issues = check_python_patterns(code)
        assert len(issues) == 0


class TestCodeReviewer:
    def test_full_review(self):
        code = '''
password = "secret123"

def process(data=[]):
    try:
        eval(data[0])
    except:
        pass
'''
        reviewer = CodeReviewer()
        result = reviewer.review(code, "bad_code.py")

        assert result.filename == "bad_code.py"
        assert result.error_count >= 2  # eval + hardcoded password
        assert result.warning_count >= 1  # bare except or mutable default
        assert result.has_critical is True

    def test_clean_code_review(self):
        code = "def add(a: int, b: int) -> int:\n    return a + b\n"
        result = CodeReviewer().review(code, "clean.py")
        assert result.error_count == 0

    def test_with_llm_review(self):
        def fake_llm(code, filename):
            return "This code looks fine but consider adding type hints."

        reviewer = CodeReviewer(llm_review_fn=fake_llm)
        result = reviewer.review("x = 1", "test.py")
        assert result.llm_feedback is not None
        assert "type hints" in result.llm_feedback

    def test_skip_categories(self):
        code = "# TODO: fix this\npassword = 'secret123'"
        reviewer = CodeReviewer(skip_categories={"style"})
        result = reviewer.review(code)
        # should skip TODO (style) but keep password (security)
        assert not any(i.category == "style" for i in result.issues)
        assert any(i.category == "security" for i in result.issues)

    def test_min_severity_filter(self):
        code = "# TODO fix\neval('bad')"
        reviewer = CodeReviewer(min_severity="warning")
        result = reviewer.review(code)
        assert not any(i.severity == "info" for i in result.issues)

    def test_summary_output(self):
        code = "eval('x')"
        result = CodeReviewer().review(code, "test.py")
        summary = result.summary()
        assert "test.py" in summary
        assert "error" in summary.lower()

    def test_review_multiple_files(self):
        files = {
            "a.py": "x = 1",
            "b.py": "eval('bad')",
        }
        results = CodeReviewer().review_files(files)
        assert len(results) == 2

    def test_stats(self):
        code = "eval('x')\npassword = 'abc123'"
        result = CodeReviewer().review(code)
        assert result.stats["total_lines"] == 2
        assert result.stats["errors"] >= 1


class TestIssue:
    def test_str_format(self):
        i = Issue(line=10, column=5, severity="error", category="security", message="bad stuff")
        assert str(i) == "L10:5 [error] bad stuff"
