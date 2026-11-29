from decimal import Decimal
import json
from unittest.mock import AsyncMock, patch
import pytest
from crossgen.llm.budget import RunBudget
from crossgen.benchmark import run_arm, export_review


def test_concurrent_reservations_and_unknown_usage():
    budget = RunBudget(Decimal("0.20"), Decimal("0.10"))
    first, second = budget.reserve(), budget.reserve()
    with pytest.raises(RuntimeError, match="ceiling"):
        budget.reserve()
    budget.finish(first, {"total_cost_usd": "0.03", "usage": {"input_tokens": 10}}, 1, False)
    budget.finish(second, None, 1, True)
    assert budget.charged_or_reserved == Decimal("0.13")
    assert budget.calls[0]["input_tokens"] == 10


@pytest.mark.asyncio
async def test_failed_arm_is_saved_as_failure():
    with patch("crossgen.benchmark.call_claude_json", new=AsyncMock(side_effect=RuntimeError("fixture failure"))):
        run = await run_arm("test", "simple_prompt", model="fixture", budget_usd="1", call_budget_usd="0.1")
    assert run["status"] == "failed" and "fixture failure" in run["error"]


def test_human_export_has_no_fabricated_ratings(tmp_path):
    export_review([{"arm": "simple_prompt", "output": {"ideas": [{"approach": "fixture"}]}}], tmp_path)
    candidates = json.loads((tmp_path / "review-candidates.json").read_text())
    assert "arm" not in candidates[0]
    assert (tmp_path / "ratings.csv").read_text().splitlines()[1] == "candidate-001,,,,"


@pytest.mark.asyncio
async def test_cli_usage_is_recorded_without_real_provider():
    from crossgen.llm.client import call_claude
    from crossgen.llm.budget import ACTIVE_BUDGET
    budget = RunBudget(Decimal('0.20'), Decimal('0.10'))
    process = AsyncMock()
    process.returncode = 0
    process.communicate.return_value = (json.dumps({
        'result': 'fixture', 'total_cost_usd': 0.02,
        'usage': {'input_tokens': 12, 'output_tokens': 3}
    }).encode(), b'')
    token = ACTIVE_BUDGET.set(budget)
    try:
        with patch('crossgen.llm.client.asyncio.create_subprocess_exec', return_value=process) as spawn:
            assert await call_claude('fixture') == 'fixture'
        assert '--max-budget-usd' in spawn.call_args.args
        assert budget.charged_or_reserved == Decimal('0.02')
        assert budget.calls[0]['output_tokens'] == 3
    finally:
        ACTIVE_BUDGET.reset(token)
