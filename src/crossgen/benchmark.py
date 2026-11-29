"""Equal-cost-ceiling baseline/ablation experiments with blind review export.

Without --execute this writes the protocol only and performs no model calls.
"""
import argparse
import asyncio
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import random
import time

from .llm.budget import ACTIVE_BUDGET, RunBudget
from .llm.client import call_claude_json, DEFAULT_MODEL
from .pipeline import run_pipeline

ARMS = ("simple_prompt", "full_pipeline", "omit_abstraction", "omit_ranking")


async def run_arm(problem, arm, *, model, budget_usd, call_budget_usd):
    tracker = RunBudget(Decimal(str(budget_usd)), Decimal(str(call_budget_usd)))
    token = ACTIVE_BUDGET.set(tracker)
    started = time.perf_counter()
    output, error = None, None
    try:
        if arm == "simple_prompt":
            output = await call_claude_json(
                f"Propose practical solutions to this problem: {problem}\n"
                'Return JSON {"ideas": [{"approach": str, "limitations": str, "test": str}]}.',
                model=model)
        elif arm in ARMS:
            result = await run_pipeline(problem, model=model,
                omit_abstraction=arm == "omit_abstraction", omit_ranking=arm == "omit_ranking")
            output = result.model_dump()
        else:
            raise ValueError("unknown experimental arm")
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        ACTIVE_BUDGET.reset(token)
    warnings = output.get("diagnostics", {}).get("quality_warnings", []) if output else []
    has_ideas = bool(output.get("ideas") if arm == "simple_prompt" else output.get("synthesis", {}).get("solutions")) if output else False
    return {"arm": arm, "model": model, "status": "failed" if error else
            ("partial" if tracker.blocked or warnings or not has_ideas else "completed"),
            "output": output, "error": error, "wall_seconds": time.perf_counter() - started,
            "cost_ceiling_usd": str(tracker.limit_usd),
            "reported_or_reserved_usd": str(tracker.charged_or_reserved), "calls": tracker.calls}


def export_review(runs, out: Path, seed=2026):
    """Export blinded candidate text and blank ratings, keeping the key separate."""
    items = []
    for run in runs:
        output = run.get("output") or {}
        candidates = output.get("ideas", []) if run["arm"] == "simple_prompt" else output.get("synthesis", {}).get("solutions", [])
        for candidate in candidates:
            # Normalise presentation so field names do not disclose the arm.
            text = {"approach": candidate.get("approach", candidate.get("concrete_approach", "")),
                    "limitations": candidate.get("limitations", candidate.get("feasibility_notes", "")),
                    "test": candidate.get("test", candidate.get("key_predictions", []))}
            items.append((run["arm"], text))
    random.Random(seed).shuffle(items)
    blinded, key = [], []
    for index, (arm, text) in enumerate(items):
        identity = f"candidate-{index + 1:03d}"
        blinded.append({"id": identity, **text})
        key.append({"id": identity, "arm": arm})
    (out / "review-candidates.json").write_text(json.dumps(blinded, indent=2) + "\n")
    (out / "review-key.json").write_text(json.dumps(key, indent=2) + "\n")
    with (out / "ratings.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "reviewer", "usefulness_1_to_5", "feasibility_1_to_5", "notes"])
        writer.writeheader()
        writer.writerows({"id": item["id"]} for item in blinded)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--problem-file", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--arm-budget-usd", type=Decimal, default=Decimal("3.20"))
    parser.add_argument("--call-budget-usd", type=Decimal, default=Decimal("0.10"))
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.arm_budget_usd <= 0 or not 0 < args.call_budget_usd <= args.arm_budget_usd:
        parser.error("budgets must be positive and call budget must fit arm budget")
    problem = args.problem_file.read_text().strip()
    if not problem:
        parser.error("problem file is empty")
    if args.out.exists():
        parser.error("output directory must be new to preserve previous experiments")
    args.out.mkdir(parents=True)
    protocol = {"schema_version": 1, "problem": problem,
                "problem_sha256": hashlib.sha256(problem.encode()).hexdigest(),
                "model": args.model, "arms": list(ARMS),
                "arm_budget_usd": str(args.arm_budget_usd), "call_budget_usd": str(args.call_budget_usd),
                "total_cost_ceiling_usd": str(args.arm_budget_usd * len(ARMS)),
                "comparison": "equal USD ceilings, not equal realised token usage",
                "human_review": "pending; ratings remain blank"}
    (args.out / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    if not args.execute:
        print("Protocol written. No model calls. Use --execute for the declared experiment.")
        return
    runs = []
    for arm in ARMS:
        run = asyncio.run(run_arm(problem, arm, model=args.model,
                        budget_usd=args.arm_budget_usd, call_budget_usd=args.call_budget_usd))
        runs.append(run)
        (args.out / f"{arm}.json").write_text(json.dumps(run, indent=2) + "\n")
    export_review(runs, args.out)


if __name__ == "__main__":
    main()
