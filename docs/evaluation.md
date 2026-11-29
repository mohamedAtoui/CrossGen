# Baseline and ablation evaluation

## Freeze the comparison

Use a fixed problem set before running. The harness writes the problem hash,
model label, four arms, and cost ceilings before inference. Run several problems
and repeat runs if variance matters; the CLI does not expose a deterministic
sampling seed, so results are not guaranteed deterministic. Capture the CLI
version and exact model version when the provider makes one available.

Arms are simple-prompt brainstorming, the six-stage pipeline, the pipeline
without learned abstraction lenses, and the pipeline without final model ranking.
The abstraction ablation supplies neutral empty lens data to domain expansion.
The ranking ablation retains synthesized solutions in their generated order.
These are specific component removals, not every possible stage ablation.

## Cost and timing

Each arm receives an equal USD ceiling. This is not a claim of equal realised
input/output tokens or equal runtime. Every concurrent CLI request reserves its
full per-call cap before dispatch. The CLI receives `--max-budget-usd`; once a
completion reports valid cost, the unused reservation is released. Failed calls
or missing usage retain the reservation. Exhausting the cap marks a run partial
or failed; hidden retries do not receive a separate budget.

Usage comes from the CLI JSON envelope. Missing values stay null rather than
being guessed. Wall time includes subprocess overhead. Check provider billing
separately before treating reported costs as reconciled spend. This accounting
is per process run, not a durable crash-recovery ledger; do not resume a partially
executed experiment into the same output directory.

During benchmark calls, built-in tools and inherited MCP servers are disabled.
Regular interactive `solve` retains its existing CLI behaviour. The harness is
opt-in: without `--execute` it makes no model calls. Its default four-arm ceiling
is $12.80, and no execution is included in committed results.

## Independent assessment

`review-candidates.json` normalises approach, limitations, and test fields and
shuffles their order. Share it with `ratings.csv`, keeping `review-key.json`
separate. Writing style can still reveal an arm, so this is presentation blinding,
not guaranteed reviewer blinding.

Ask at least two people who did not generate the outputs to score usefulness and
feasibility from 1 to 5, with concrete reasons. Agree on the rubric beforehand.
Report reviewer counts, disagreements, missing ratings, and arm failures. Preserve
all candidates rather than selecting only the best-looking examples. No external
reviewers have been contacted and the exported rating fields start blank.

Model self-scores are pipeline diagnostics. They are not independent outcome
measurements and should not be used to establish superiority over the baseline.
