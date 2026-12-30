import csv
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from ai_finops.ledger import LedgerRecord, write_ledger_csv
from ai_finops.report import render_html
from ai_finops.simulator import simulate

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "examples" / "policy.yaml"
WORKLOADS = sorted((ROOT / "examples" / "workloads").glob("*.yaml"))
INPUTS = ("--policy", str(POLICY), "--workload", *map(str, WORKLOADS))


def cli(*args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "ai_finops.cli", *map(str, args)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_simulate_and_ledger_exports(tmp_path):
    json_path, csv_path = tmp_path / "ledger.json", tmp_path / "ledger.csv"
    result = cli(
        "simulate", *INPUTS, "--ledger-json", json_path, "--ledger-csv", csv_path, cwd=tmp_path
    )
    assert result.returncode == 0, result.stderr
    summary = json.loads(result.stdout)
    assert summary["baseline"]["served"] == summary["tiered_cached"]["served"] == 480_000
    assert summary["guarded"]["blocked"] > 0
    assert summary["guardrail_events"]
    data = json.loads(json_path.read_text(encoding="utf-8"))
    rows = [LedgerRecord.model_validate(row) for row in data]
    for scenario in ("baseline", "tiered_cached", "guarded"):
        assert sum(row.estimated_cost_usd for row in rows if row.scenario == scenario) == Decimal(
            summary[scenario]["monthly_usd"]
        )
    required = {
        "gen_ai.system",
        "gen_ai.provider.name",
        "gen_ai.request.model",
        "gen_ai.usage.input_tokens",
        "gen_ai.usage.output_tokens",
        "gen_ai.usage.cache_read.input_tokens",
        "cost_center",
        "project_id",
        "estimated_cost_usd",
    }
    assert required <= data[0].keys()
    assert {row["gen_ai.provider.name"] for row in data} == {
        "aws.bedrock",
        "azure.ai.openai",
        "gcp.vertex_ai",
    }
    with csv_path.open(encoding="utf-8", newline="") as file:
        csv_rows = list(csv.DictReader(file))
    assert len(csv_rows) == len(data)
    for csv_row, json_row in zip(csv_rows, data, strict=True):
        assert csv_row == {key: str(value) for key, value in json_row.items()}


@pytest.mark.parametrize(
    "values",
    [
        {"gen_ai.usage.cache_read.input_tokens": 40_001},
        {"gen_ai.usage.input_tokens": -1},
        {"gen_ai.usage.output_tokens": 2.5},
        {"gen_ai.system": "aws.bedrock"},
        {"estimated_cost_usd": "-0.01"},
        {"cost_center": "=2+2"},
        {"budget_fallback": True},
    ],
)
def test_ledger_rejects_invalid_fields(catalog, make_policy, make_workload, values):
    result = simulate(catalog, make_policy(), [make_workload()])
    data = result.ledger[0].model_dump(mode="json", by_alias=True)
    with pytest.raises(ValidationError):
        LedgerRecord.model_validate({**data, **values})


def test_empty_csv_has_stable_schema(tmp_path):
    file = tmp_path / "empty.csv"
    write_ledger_csv(file, ())
    with file.open(encoding="utf-8", newline="") as rows:
        reader = csv.DictReader(rows)
        assert "gen_ai.request.model" in reader.fieldnames
        assert list(reader) == []


def test_validate_and_export_gateway(tmp_path):
    valid = cli("validate-policy", "--policy", POLICY, cwd=tmp_path)
    assert valid.returncode == 0, valid.stderr
    assert "3 projects, 2 teams" in valid.stdout
    blueprint = tmp_path / "gateway.yaml"
    result = cli("export-gateway", "--policy", POLICY, "--yaml-out", blueprint, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    exported = yaml.safe_load(blueprint.read_text(encoding="utf-8"))
    assert exported["kind"] == "GatewayPolicyBlueprint"
    spec = exported["spec"]
    assert spec["on_missing_policy_or_budget_state"] == "deny"
    assert spec["budget_window"] == "utc_calendar_month"
    source = yaml.safe_load(POLICY.read_text(encoding="utf-8"))
    assert spec["teams"] == source["teams"]
    for project_id, project in spec["projects"].items():
        expected = source["projects"][project_id]
        for key in ("team_id", "monthly_cap_usd", "max_tokens_per_request", "on_budget_breach"):
            assert project[key] == expected[key]
        assert project["rate_limit"] == {
            "requests": expected["requests_per_minute"],
            "window_seconds": 60,
        }
        assert project["on_token_ceiling"] == "deny"
    assert spec["projects"]["customer-triage"]["fallback"]["recheck_caps"] is True


def test_report_is_standalone_and_reproducible(tmp_path):
    file = tmp_path / "report.html"
    outcome = cli("report", *INPUTS, "--html-out", file, cwd=tmp_path)
    assert outcome.returncode == 0, outcome.stderr
    expected = file.read_bytes()
    html = expected.decode()
    for text in (
        "Portfolio comparison",
        "Workload economics",
        "Guardrail triggers",
        "AWS Bedrock",
        "Azure OpenAI / Foundry",
        "Google Cloud Vertex AI",
    ):
        assert text in html
    assert "\u2014" not in html
    assert "https://" not in html
    assert "<style>" in html
    reversed_inputs = ("--policy", POLICY, "--workload", *reversed(WORKLOADS))
    assert cli("report", *reversed_inputs, "--html-out", file, cwd=tmp_path).returncode == 0
    assert file.read_bytes() == expected


def test_report_escapes_yaml_text(catalog, make_policy, make_workload):
    result = simulate(catalog, make_policy(), [make_workload(name="<script>alert(1)</script>")])
    report = render_html(result)
    assert "&lt;script&gt;" in report
    assert "<script>" not in report


def test_cli_invalid_policy_and_output_paths(tmp_path):
    invalid = tmp_path / "invalid.yaml"
    invalid.write_text("version: 42\n", encoding="utf-8")
    result = cli("validate-policy", "--policy", invalid, cwd=tmp_path)
    assert result.returncode == 2
    assert "validation error" in result.stderr
    result = cli("export-gateway", "--policy", POLICY, "--yaml-out", POLICY, cwd=tmp_path)
    assert result.returncode == 2
    assert "differ from input paths" in result.stderr


def test_simulate_small_costs_use_fixed_point(tmp_path):
    pricing = yaml.safe_load((ROOT / "catalog/pricing.yaml").read_text())
    for provider in pricing["providers"].values():
        for tier in provider["tiers"].values():
            for key in ("input_per_million", "output_per_million", "cached_input_per_million"):
                tier[key] = "0.00001"
    catalog = tmp_path / "pricing.yaml"
    catalog.write_text(yaml.safe_dump(pricing))
    workload = yaml.safe_load(WORKLOADS[0].read_text())
    workload["monthly_requests"] = 1
    sample = tmp_path / "tiny.yaml"
    sample.write_text(yaml.safe_dump(workload))
    ledger = tmp_path / "ledger.json"
    result = cli(
        "simulate",
        "--policy",
        POLICY,
        "--workload",
        sample,
        "--catalog",
        catalog,
        "--ledger-json",
        ledger,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    cost = json.loads(result.stdout)["baseline"]["monthly_usd"]
    rows = json.loads(ledger.read_text())
    total = sum(Decimal(row["estimated_cost_usd"]) for row in rows if row["scenario"] == "baseline")
    assert 0 < total < Decimal("0.000001")
    assert cost == format(total, "f")
