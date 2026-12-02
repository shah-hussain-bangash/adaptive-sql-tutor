# Adaptive SQL Tutor
## Educator review and pilot handoff

**Status** · Software rehearsal passed. Educator review and learner data are pending.  
**Reviewed revision** · [2839f2c](https://github.com/shah-hussain-bangash/adaptive-sql-tutor/commit/2839f2c71c898555166c73bd6501033186b6a72d)  
**Facilitator guide** · [PILOT.md](../PILOT.md)

## Review with a SQL instructor

**Learning objective for this pilot** · Given a parent table and a related child table, write a query that returns every parent and only qualifying child records, using NULL when a parent has no qualifying child. The app scores whether the query preserves the required rows. If you also want to assess whether learners can explain the role of ON and WHERE, ask for a short explanation and score it separately.

| Review item | What to try | Educator decision |
|---|---|---|
| Assessment comparability | Compare library loans in the pre-test with verified shipments in the final exercise. Both require the same join logic. Check whether the vocabulary or example data makes one substantially easier. | Pending |
| Diagnosis | Try an INNER JOIN, then a LEFT JOIN with the status in WHERE. The same missing rows can come from different query structures, so check whether the feedback matches the query the learner wrote. | Pending |
| Hint progression | Repeat the WHERE mistake. Check whether asking about NULL first gives learners room to reason before a second hint points to ON. | Pending |
| Fixed hint | Review whether the one fixed hint is credible and understandable. It should offer relevant guidance without adapting to the mistake or attempt history. | Pending |
| Edge cases | Check a parent with no children, one with only excluded children and one with multiple qualifying children. Confirm the expected rows and duplicates. | Pending |

**Suggested hint rubric** · For each sample, score SQL accuracy, match to the mistake, clarity, and answer leakage. Use pass or revise for each criterion. Record the suggested wording and why it helps. Ask the educator to record the review date and approve the lesson revision before the participant sessions.

## Record the educator's decision

Give the reviewer the lesson revision, both assessment prompts, and the fixed and adaptive hint sequences. Ask them to score the same three examples independently: an inner join, a right-table filter in WHERE after a left join, and a repeat of that mistake. Review the reference output against unmatched parents and duplicate matching rows.

| Record | Fill in after independent review |
| --- | --- |
| Review date, instructor role and lesson commit | Pending |
| Assessment equivalence and hint feedback | Pending |
| Approved or revise, with reason | Pending |
| Tutor change made in response and follow-up commit | Pending |

## Software rehearsal

A temporary test database was used with scripted SQL attempts. Each group included one passing and one failing final submission. One adaptive session stopped after the pre-test. Group assignment was forced for this rehearsal so both paths were exercised.

| Check | Observed result |
|---|---|
| Adaptive group | Distinct hints for two mistakes and a more specific hint when the WHERE mistake was repeated. |
| Fixed group | The same fixed hint appeared for both mistakes and the repeat. |
| Pre-test and final exercise | Both advanced without returning hints or the score to the learner. |
| Export | Five scripted pilot sessions appeared with the expected outcomes. The incomplete outcome was blank and the demo was excluded. The CSV contained no names, raw SQL or session IDs. |
| Automated suite | All five existing tests passed against a source copy verified against the GitHub revision above. |

## Run the learner pilot

1. Have the educator review and approve the lesson and hints. Record the final revision, instructions and practice window before starting.
2. Use a fresh pilot database and start one **Learner pilot** session per participant. Explain that participation is voluntary and what the app records. Use the same time allowance and instructions for both groups. The facilitator can track time outside the app.
3. Run the unaided pre-test, the practice lesson and the unaided final exercise. Export the CSV from the pilot database. Record interruptions and missing outcomes separately.
4. Report passing final submissions over completed final submissions for each group. Also show the assigned counts, missing outcomes and pre-test pass counts. For a small pilot, describe what happened and what you would change for the next run.

| Group | Assigned | Pre-test passes / submitted | Final exercise passes / completed | Missing final outcome |
|---|---:|---:|---:|---:|
| Adaptive | Pending | Pending | Pending | Pending |
| Fixed | Pending | Pending | Pending | Pending |

**Portfolio evidence to retain** · The educator's dated feedback, one lesson change you made in response, the tested revision, and the aggregate comparison of unaided final-exercise performance.
