import re
import runpy
from pathlib import Path


def test_ci_workflow_fails_closed_on_lint_and_test_errors() -> None:
    """Require the lint/test steps to run their commands without shell fallbacks."""
    workflow_path = (
        Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"
    )
    workflow = workflow_path.read_text(encoding="utf-8")

    # Match the complete run command attached to each named step. Substring-only
    # assertions would miss suppressions such as "ruff check . || :".
    for step_name, expected_command in (
        ("Lint", "ruff check ."),
        ("Test", "pytest -q"),
    ):
        step = re.search(
            rf"(?ms)^\s*- name: {re.escape(step_name)}\s*\n"
            rf"(?P<body>(?:^[ \t]+.*\n)*)",
            workflow,
        )
        assert step is not None, f"missing {step_name} step"
        run_command = re.search(r"(?m)^\s+run:\s*(.*?)\s*$", step.group("body"))
        assert run_command is not None, f"{step_name} step has no run command"
        assert run_command.group(1) == expected_command

    assert "continue-on-error: true" not in workflow


def _load_benchmark_module() -> dict:
    """Load benchmark definitions without running its CLI benchmark."""
    bench_path = Path(__file__).resolve().parents[1] / "bench" / "bench_core.py"
    return runpy.run_path(str(bench_path))


def test_benchmark_permission_fixture_has_exactly_200_rules() -> None:
    """P3 regression: fixture must contain exactly 200 rules."""
    module = _load_benchmark_module()
    rules = module["_naive_permission_rules"]
    assert len(rules) == 200


def test_benchmark_permission_match_is_unique_and_last() -> None:
    """Matching rule must be unique and at the end (worst-case linear scan)."""
    module = _load_benchmark_module()
    rules = module["_naive_permission_rules"]
    matching_rule = ("agent:planner", "read", "repo:x4-core")
    assert rules[-1] == matching_rule
    assert rules.count(matching_rule) == 1
    assert all(rule != matching_rule for rule in rules[:-1])


def test_naive_permission_check_visits_all_200_rules() -> None:
    """P2 regression: successful lookup must traverse all 200 rules."""
    module = _load_benchmark_module()
    fn = module["naive_permission_check"]

    class CountingRules(list):
        def __init__(self, values):
            super().__init__(values)
            self.visited = 0

        def __iter__(self):
            for item in super().__iter__():
                self.visited += 1
                yield item

    rules = CountingRules(module["_naive_permission_rules"])
    # Bind through the function's own globals so the for-loop sees the wrapper.
    fn.__globals__["_naive_permission_rules"] = rules
    fn()
    assert len(rules) == 200
    assert rules.visited == 200
