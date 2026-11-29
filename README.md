# CrossGen

Explore a problem through mechanisms from other fields. CrossGen decomposes the
problem, develops several abstractions, finds candidate domains, maps analogies,
and turns them into proposals with limitations and testable predictions.

It is an experimental idea-generation tool. The model's scores are not evidence
of novelty or feasibility, and the pipeline has not been shown to outperform a
simple prompt under an independently reviewed comparison.

## Run

Python 3.11 or later, [uv](https://docs.astral.sh/uv/), and an authenticated Claude
CLI are required. Generation uses the CLI's configured account and can incur
usage charges or subscription limits.

```bash
uv sync --frozen --extra dev
uv run crossgen principles list
uv run crossgen solve "Reduce missed clinic appointments without replacing the booking system"
uv run pytest
```

`principles list` and the tests are offline. `solve` makes model calls.
For the local interface, run `uv run uvicorn web.app:app --port 8000`.

## Compare the method

The experiment harness compares a simple prompt, the full pipeline, and versions
without learned abstraction or ranking. Each arm receives the same declared
cost ceiling. It records subprocess latency, provider-reported token/cost usage,
failures, and conservative reservations when usage is unknown.

```bash
uv run python -m crossgen.benchmark \
  --problem-file examples/clinic.txt --out artifacts/clinic-plan
```

This writes the protocol without model calls. A separate new output directory
and `--execute` run the declared experiment. The defaults permit up to $3.20 per
arm ($12.80 across four arms); inspect or lower those limits first.
See [evaluation instructions](docs/evaluation.md) for accounting and review.

## Human assessment

Executed experiments export blinded candidate text and a blank ratings sheet.
Ask independent reviewers to rate usefulness and feasibility, then keep their
ratings alongside the protocol and raw outputs. No human ratings or successful
paid experiment have been fabricated for this repository.

## Limits

Analogy can suggest a useful experiment without transferring the source mechanism
correctly. Prior-work searches and engineering validation remain separate work.
A five-star model score does not substitute for either. See the
[tested failure modes](docs/failure-modes.md).

The related [agent skill](https://github.com/mohamedAtoui/crossgen-skill) has nine
instruction stages. This Python implementation has six and does not implement
all of the skill's prior-work and evolution steps.

## Structure

- `src/crossgen/` — typed stage models, pipeline, CLI, and experiment harness.
- `tests/` — mocked pipeline, mapping, scoring, and accounting checks.
- `web/` — local FastAPI interface.
- `examples/` — small problem inputs; `docs/` — evaluation details.

MIT licensed.
