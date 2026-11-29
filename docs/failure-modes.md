# Tested failure modes

These are reproducible mocked software scenarios, not observations from a paid
comparison or externally assessed idea-generation run.

| Scenario | Expected behaviour | Regression |
|---|---|---|
| Provider raises an error | Save a failed arm with its error and elapsed time | `test_failed_arm_is_saved_as_failure` |
| Concurrent calls exhaust reservations | Reject the next call before dispatch | `test_concurrent_reservations_and_unknown_usage` |
| Provider usage is missing | Keep the full reservation; do not invent token counts | Same accounting regression |
| Human review has not happened | Export empty ratings, never inferred scores | `test_human_export_has_no_fabricated_ratings` |
| Mining yields few analogies | Retry eligible domains, then retain quality warnings | Existing pipeline gate tests |

Content failures can include an invalid analogy, a familiar idea presented as new,
or a proposed effect size without evidence. Publish raw unsuccessful outputs from
future real experiments with the protocol and reviewer notes. No synthetic idea
has been labelled a real failure just to populate a results section.
