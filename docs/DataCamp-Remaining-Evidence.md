# DataCamp Principal AI Engineer – AI Creator
## Verified evidence and the remaining data to collect

### Adaptive SQL Tutor

The tutor changes its hints for different SQL errors and gives more specific guidance when the same error is repeated. Unaided assessments and aggregate reporting are implemented. The regular GitHub Actions run passed on Python 3.11 and 3.12, including the container test that preserved a submitted pre-test across container replacement. [Container and unit-test run](https://github.com/shah-hussain-bangash/adaptive-sql-tutor/actions/runs/46842475072)

A warmed Ollama model selected an approved hint on eight of eight scripted attempts, with zero fallbacks. Median attempt latency was 444.7 ms and maximum was 555.9 ms on that CI runner. These are integration-test observations. [Live model run](https://github.com/shah-hussain-bangash/adaptive-sql-tutor/actions/runs/46841782319)

| Remaining evidence | What to collect | Value |
|---|---|---|
| Educator collaboration | Review date, instructor role, feedback on hint accuracy and sequencing, and one change linked to a commit. | Pending independent review |
| Learning effectiveness | Pilot revision and dates, assigned and completed participants for each hint group, pre-test passes, unaided final passes, and missing final outcomes. | Pending real learner sessions |
| Hosted operation | Target environment and revision, measurement window, total attempts, request latency, error count, and hint fallback count when using a model. | Pending a private hosted trial |
| Workplace leadership | The decision owner, participating team roles, contribution to alignment or mentoring, and an approved metric measured over a stated period. | Existing technical decision evidence. Cross-team scope and measured rollout outcome remain pending. |

### Pilot preparation verified

The [educator packet](SQL-Tutor-Educator-Review-and-Pilot.md#record-the-educators-decision) includes a decision record. The [facilitator guide](../PILOT.md#record-the-learner-evidence) lists the aggregate learner evidence to capture. The [invitation-only rehearsal](SQL-Tutor-Local-Pilot-Load-Check.md#invitation-only-restart-rehearsal) verified local enrollment, restart and export. The review, learner outcomes and hosted results remain pending.

### Pilot result to report

Use the existing [pilot guide and reporting command](https://github.com/shah-hussain-bangash/adaptive-sql-tutor/blob/main/PILOT.md#summarize-the-export). Both groups receive the same exercises and time allowance. The final exercise uses a fresh scenario and is unaided.

| Group | Assigned | Pre-test passed / submitted | Final passed / completed | Missing final |
|---|---:|---:|---:|---:|
| Adaptive hints | Pending | Pending | Pending | Pending |
| Fixed hints | Pending | Pending | Pending | Pending |

For a small pilot, report the two final pass rates and their difference in percentage points alongside group sizes, completion rates, the completer confidence interval, and the missing-outcome sensitivity bounds. Record whether the educator reviewed the final lesson revision. Publish aggregate outcomes only.

### Zenith interview example to complete

**Situation.** A shared workspace needed to launch independent AI applications. A successful endpoint probe alone could leave users unsure whether authentication or access was available.

**Decision I owned.** I built a server-side connection layer that distinguishes expected health JSON, authentication required, blocked redirects, and invalid health responses. Each application keeps its own sign-in boundary. The shared workspace shows what the probe actually verified.

**Verified engineering result.** The connection suite passed 14 tests on controlled responses. Delivery verification also covered a fresh install, type check, build and HTTP smoke tests. [Zenith case study](https://github.com/shah-hussain-bangash/ENTERPRISE-AI-PRODUCTION-SYSTEMS/blob/main/docs/case-study/ZENITH_ENTERPRISE_AI_WORKSPACE_CASE_STUDY.md) · [Profile delivery evidence](https://github.com/shah-hussain-bangash/shah-hussain-bangash/blob/main/docs/ENTERPRISE_AI_DELIVERY_EVIDENCE.md)

**Complete before presenting it as a principal-level rollout example.** Add the teams and their roles, one decision you helped them agree on or a teammate you coached, and one verified result. For example, use the same definition of a connection incident before and after rollout and compare median time to identify and route it. Retain the date ranges, sample sizes, and an approved source. The existing tests establish the technical behavior. Live adoption and support-time impact are pending.

**Separate workplace evidence available.** The Zenith Developer Search Console export records 1,061 clicks and 84,366 impressions for the entire property from 22 August to 21 November 2026. Those numbers document measured website activity. Use them for a web delivery example and retain the property-wide scope. [Search Console evidence](https://github.com/shah-hussain-bangash/Zenith-Group-Web-Development-Portfolio-/blob/main/google-search-visibility/README.md#zenith-developer)
