# SQL Join Tutor

A local FastAPI and SQLite app that teaches how to keep unmatched rows while filtering the right-hand table. The browser provides a SQL editor, sample data, query results and hints that change with the learner's mistake and repeated attempts.

## Verified inventory walkthrough

The **Products and available stock** exercise uses synthetic inventory data. The corrected `LEFT JOIN` passes both datasets and keeps Pencil and Ruler in the results with `NULL` warehouses.

![SQL Join Tutor showing the verified inventory query and its results](./docs/images/inventory-verified-result.jpg)

When the availability filter is placed in `WHERE`, the tutor asks what happens to the status of an unmatched row.

![SQL Join Tutor showing an inventory-specific hint after an incorrect query](./docs/images/inventory-adaptive-hint.jpg)

## How the practice loop works

```mermaid
flowchart TD
    Query[Submit practice query] --> Grade[Grade on two datasets]
    Grade --> Correct{Correct?}
    Correct -->|Yes| Feedback[Show result and confirm]
    Correct -->|No| Hint[Choose a hint for the mistake]
    Hint --> Retry[Retry the query]
    Retry --> Query
```

## Practice scenarios

Choose **Customers and paid orders** or **Products and available stock**, then select **Start practice demo**. Both scenarios teach filtering a `LEFT JOIN` while retaining unmatched rows. Each has its own sample data and hints. The learner pilot continues to use the original fixed sequence.

## Run locally

Requires Python 3.11 or newer. From this folder, create and activate a virtual environment, then install the dependencies and start the server.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` and use `py` if your installation does not expose `python`. Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The app works without an AI provider or API key.

## Optional model-assisted hints

The default demo and both pilot groups use the original rule-based hints. To try the model-assisted demo, run Ollama locally, make a model available, set `TUTOR_OLLAMA_MODEL` to its installed name, and start the tutor as above. The tutor calls Ollama on `127.0.0.1:11434` and accepts only a choice between two prewritten hints at the same difficulty level. SQL grading, assessment results and group assignment stay deterministic where applicable. Learner text and identifiers are excluded from the model request. An unavailable model, invalid output or fully occupied model slot falls back to the original hint.

## Local operations

- `/healthz` reports that the service is running. `/readyz` checks that the session database is readable and writable.
- To collect operational evidence, start Uvicorn with `--no-access-log`. Application logs record attempt stage, hint path and elapsed milliseconds. They exclude queries, learner names, session IDs and assessment scores.
- GitHub Actions runs the automated suite on Python 3.11 and 3.12. The unit tests simulate model failures. A separate [live Ollama smoke test](https://github.com/shah-hussain-bangash/adaptive-sql-tutor/actions/runs/46841782319) verified 8 of 8 model selections with zero fallbacks. Median attempt latency was 444.7 ms after warm-up on that CI runner. Educator review and learner outcomes are pending.
- For a hosted trial, collect service latency, errors and hint fallback counts in the target environment. The current repo documents local verification.

## Run the container

Build the image and start the service with a named volume for pilot data. This command exposes the app only on the machine running Docker.

```bash
docker build -t adaptive-sql-tutor .
docker volume create sql-tutor-data
docker run --rm --read-only --name adaptive-sql-tutor \
  -p 127.0.0.1:8000:8000 -v sql-tutor-data:/data adaptive-sql-tutor
```

Check `http://127.0.0.1:8000/readyz` before opening the tutor. The container runs as UID 10001 and stores its SQLite database under `/data`. For a hosted trial, use a single app instance, a durable volume writable by that UID, and private access for the facilitator and learners. The image uses the rule-based tutor for the pilot. To summarize the active pilot in a second terminal, run:

```bash
docker exec adaptive-sql-tutor python app.py export /data/pilot-results.csv
docker exec adaptive-sql-tutor python pilot_summary.py /data/pilot-results.csv
```

## Reproduce the demo

Choose **Start practice demo** and submit each query in order.

1. Inner join. Expect a hint about which join keeps every customer.

   ```sql
   SELECT c.name, o.item
   FROM customers c JOIN orders o
     ON c.id = o.customer_id AND o.status = 'paid';
   ```

2. Left join with the status in WHERE. Expect a hint about NULL. Submit it again to get the more specific ON-clause hint.

   ```sql
   SELECT c.name, o.item
   FROM customers c LEFT JOIN orders o ON c.id = o.customer_id
   WHERE o.status = 'paid';
   ```

3. Correct query. Expect **Correct on both datasets**, including two rows for Dalia and a NULL item for Ben and Chen.

   ```sql
   SELECT c.name, o.item
   FROM customers c LEFT JOIN orders o
     ON c.id = o.customer_id AND o.status = 'paid';
   ```

4. Continue to the final unaided exercise. The same idea applies to products and verified shipments. The completion page confirms the submission.

## How it works

- `lessons.json` holds lesson prompts, fixtures and deterministic hints. Edit it with the educator and restart the service.
- `evaluation.py` compares result bags on the supplied and unseen datasets. This preserves duplicate rows and accepts supported equivalent SQL. Unseen data includes duplicate matching rows, a parent with no children, and a parent with only ineligible matches. Mistake detection combines known result shapes with recognizable join syntax. Other mismatches get a general hint.
- Learner queries run in fresh in-memory fixture databases, separate from the session database. The evaluator limits readable tables, SQL size, operation time and result size. The default listener is loopback for a facilitated local demo or pilot.
- `app.py` stores progress and randomly assigns each new pilot session to adaptive or fixed hints. The pre-test and post-test each accept one submission with no hints or grading feedback. The evaluator uses a limited SQL dialect and an allowlist of SQLite functions.
- Pilot records store scores, attempt counts and an opaque resume token. The CSV omits tokens, names and raw SQL. Use a fresh pilot database for each study by setting `TUTOR_DATABASE` to a new local path before launching and exporting.

## Educator review and learner pilot

Use the [educator review packet](docs/SQL-Tutor-Educator-Review-and-Pilot.md) to review the exercises and see the software rehearsal results. Follow the [pilot guide](PILOT.md) to run learner sessions and [issue one-use invitations](PILOT.md#restrict-pilot-enrollment).

The [DataCamp evidence packet](docs/DataCamp-Remaining-Evidence.md) links verified results and lists the remaining educator, learner, and hosted-trial evidence.

Export the records with the same database configuration used to launch the app.

```bash
python app.py export pilot-results.csv
```

## Verification

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The [local pilot load check](docs/SQL-Tutor-Local-Pilot-Load-Check.md) records 72 scripted sessions and 432 HTTP requests with zero failed requests, including runs with eight concurrent session workers.

Run the same workload against a fresh temporary pilot database with `python pilot_load.py`. The output includes per-run latency and checks that the exported assessments match the scripted outcomes.

The automated checks cover hint selection and escalation, both pilot arms, hidden feedback on assessments, CSV export, duplicate-aware scoring, and read-only execution. The browser walkthrough exercised the distinct hints, the escalation, the correct result and the unaided final exercise. Educator review and learner outcomes are pending.
