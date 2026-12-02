# Educator review and learner pilot

## Review the lesson before inviting learners

Ask an educator or experienced SQL trainer to review the three exercises and practice hints in `lessons.json`. Preserve their comments and a dated record of what changed. This lesson targets learners who already know SELECT and basic join syntax.

| Review question | What to check | Decision or change |
|---|---|---|
| Learning objective | Can a learner preserve unmatched rows and explain what happens when a right-table filter is placed in WHERE? | Pending |
| Exercise equivalence | Do pre-test and post-test use the same skill, with comparable schema and reading difficulty? | Pending |
| Hint diagnosis | Does each hint use the most likely explanation of the submitted result? | Pending |
| Hint depth | Does the first hint prompt thinking? Does the second give useful direction without supplying the complete query? | Pending |
| Edge cases | Are duplicated matches, NULLs and parents with only excluded children represented correctly? | Pending |

Score sample hints for SQL correctness, match to the observed error, usefulness and answer leakage. Keep a few reviewed submissions aside for a final check. Capture the educator's suggested edits and the version used in the pilot.

## Validate an educator's edits

Edit the prompts, example rows and hint text in `lessons.json`. Run the content check and the test suite before recording the approved revision.

```bash
python evaluation.py
python -m unittest discover -s tests -v
```

The content check runs a reference query against the visible and alternate data in each stage. It checks the unmatched-row examples and the two hint levels for every supported mistake. An educator still reviews whether the wording teaches the intended concept. Record their approved changes in a commit and use that revision for every participant in the pilot.

For a standalone demo scenario, add a new slug under `practice_scenarios` in `lessons.json` using the inventory entry as a template. Supply the lesson, its fixtures and both hint banks. Keep existing scenario IDs available while sessions using them are active. The catalog exposes the new scenario after restart. The pilot uses its fixed Customers and paid orders scenario between the two assessments.

## Run the pilot

1. Use a fresh database and a fixed app version. Agree on the practice time and eligibility criteria before the session. Let participants know what the app records, that participation is voluntary, and how results will be reported.
2. Start one **learner pilot** session per participant. The app assigns adaptive or fixed hints independently, so small groups can differ in size. Keep the same instructions, exercises and time allowance in both groups. Avoid extra tutoring during the exercise.
3. Observe the pre-test, the practice exercise and the unaided final exercise in that order. Allow one assessment submission per stage. Handle a technical interruption consistently and record it separately, without names.
4. Export the CSV. Report assigned, completed and missing outcomes per group. Use the final exercise pass rate among completers as the primary descriptive outcome, with the relevant denominators. Compare pre-test rates to show baseline differences. Report a sensitivity view using all assigned participants as the denominator, with missing final scores explicitly counted as no recorded pass.
5. Ask the educator to interpret failures and decide what to change. Report sample size, any imbalance or dropout, and the limits of drawing conclusions from a small pilot. Keep participant records private and publish only aggregates.

## Summarize the export

From the same environment used to run the pilot, export the CSV and print its aggregate summary.

```bash
python app.py export pilot-results.csv
python pilot_summary.py pilot-results.csv
```

The summary shows pre-test and final pass counts, completion percentages, and missing outcomes. The main comparison is the **adaptive minus fixed** difference in final pass rates among completers, in percentage points. The assigned-denominator rates count missing outcomes as no recorded pass.

| Output | How to read it |
| --- | --- |
| `complete_case_95_percent_interval_pp` | Newcombe's 95% interval for the difference among completers, using separate Wilson intervals for the two groups. It describes sampling uncertainty conditional on the available outcomes. [Method reference](https://psiaims.github.io/CAMIS/SAS/ci_for_2indep_prop.html) |
| `assigned_difference_missing_outcome_bounds_pp` | The range across the most unfavorable and favorable pass/fail outcomes for all missing finals. The endpoints are sensitivity bounds. |

A comparison is `null` when a required group has a zero denominator. Report both ranges with group sizes and pre-test results. Attrition can change the comparison, and a small pilot is descriptive.

| Group | Assigned | Completed | Pre-test passes | Unaided final passes | Final pass rate among completers |
|---|---:|---:|---:|---:|---:|
| Adaptive | Pending | Pending | Pending | Pending | Pending |
| Fixed hint | Pending | Pending | Pending | Pending | Pending |

The app and automated fixtures show that the study can run. This table is reserved for observations from real learners.
