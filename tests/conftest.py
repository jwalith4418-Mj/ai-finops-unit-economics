from copy import deepcopy

import pytest

from ai_finops.catalog import load_catalog
from ai_finops.config import BudgetPolicy, Workload


@pytest.fixture
def catalog():
    return load_catalog()


@pytest.fixture
def make_workload():
    def build(**updates):
        data = {
            "workload_id": "alpha",
            "name": "Synthetic traffic",
            "project_id": "project-a",
            "provider": "azure.ai.openai",
            "monthly_requests": 100,
            "routine_share": "0.80",
            "routine": {"input_tokens": 1000, "output_tokens": 100},
            "complex": {"input_tokens": 2000, "output_tokens": 200},
            "routing": {"balanced_share_of_routine": "0.50", "fast_mini_share_of_routine": "0.25"},
            "cache": {"hit_rate": "0.50", "input_share_reused_on_hit": "0.50"},
        }
        return Workload.model_validate({**data, **updates})

    return build


@pytest.fixture
def make_policy():
    def build(*, project_cap="1000", team_cap="1000", ceiling=5000, **updates):
        project = {
            "team_id": "team-a",
            "monthly_cap_usd": project_cap,
            "max_tokens_per_request": ceiling,
            "requests_per_minute": 60,
            **updates,
        }
        return BudgetPolicy.model_validate(
            {
                "version": 1,
                "teams": {"team-a": {"cost_center": "CC-DEMO", "monthly_cap_usd": team_cap}},
                "projects": {"project-a": project, "project-b": deepcopy(project)},
            }
        )

    return build


@pytest.fixture
def uncached_frontier(make_workload):
    def build(**updates):
        return make_workload(
            **{
                "monthly_requests": 4,
                "routine_share": "1",
                "routing": {"balanced_share_of_routine": "0", "fast_mini_share_of_routine": "0"},
                "cache": {"hit_rate": "0", "input_share_reused_on_hit": "0"},
                **updates,
            }
        )

    return build
