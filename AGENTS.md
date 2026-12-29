# Repository guidance

Use Python 3.11 or newer, the `src/ai_finops/` layout, and deterministic local fixtures. Keep source files below 25 KB. Use direct executive prose and avoid em dashes in documentation, comments, and reports.

## Code Review Rules

- [P0] Flag any path that admits spend beyond either cap, skips a token ceiling, or permits fallback to bypass a limit.
- [P0] Flag credentials, live cloud calls, or proprietary employer or client material in the repository or any output.
- [P1] Flag mixed scenario totals, incorrect token or currency units, cache reads counted twice, and unit cost calculated with the wrong denominator.
- [P1] Flag nondeterministic admission order, uncited catalog changes, and discrepancies between validated policies and gateway exports.
- [P1] Flag CLI regressions, stale checked-in reports, and changes that break the Python 3.11 floor.

## Local verification

```sh
python -m pip install -e ".[dev]"
python -m pytest
ruff check .
ruff format --check .
ai-finops report --policy examples/policy.yaml --workload examples/workloads/*.yaml \
  --html-out examples/sample_report.html
git diff --check
```
