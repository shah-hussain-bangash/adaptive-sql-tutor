# Adaptive SQL Tutor local pilot load check

The tutor completed **72 scripted pilot sessions and 432 HTTP requests with zero failed requests**. All 72 final submissions were retained in the CSV exports.

| Concurrent session workers | Completed sessions | Requests | Failed requests | Median HTTP latency | P95 HTTP latency | Max HTTP latency |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 24 | 144 | 0 | 1.38 ms | 1.60 ms | 2.79 ms |
| 4 | 24 | 144 | 0 | 4.55 ms | 11.03 ms | 37.15 ms |
| 8 | 24 | 144 | 0 | 6.77 ms | 37.14 ms | 234.83 ms |

## Test method

The local application files matched the GitHub blobs at [revision c3216f3](https://github.com/shah-hussain-bangash/adaptive-sql-tutor/commit/c3216f3d70d133e7cc6f2bb1666f1fe0b8af377f). A single Uvicorn process served requests on loopback using Python 3.12.16, FastAPI 0.141.1, and Uvicorn 0.52.1. Each concurrency level used a fresh temporary SQLite database. Pilot hints used the normal rule-based behavior.

Each scripted session made six requests. It started the pilot, passed the pre-test, submitted a wrong practice query, submitted a correct practice query, advanced, and submitted the unaided final exercise. Half the scripted final answers were deliberately wrong. The export had 24 completed sessions, 24 passing pre-tests and 12 passing final exercises at each concurrency level. Those counts verified scoring and storage.

Latency was measured at the local HTTP client from request to decoded response. Each row describes one run of 144 requests. P95 uses the nearest-rank method. The increase in tail latency at eight workers is a point to measure again during a hosted trial. These synthetic runs establish local behavior. Educator feedback, real learner results, and hosted measurements are pending.

## Reproduce the workload

After [installing the tutor requirements](../README.md#run-locally), run from the repository root:

```bash
python pilot_load.py --sessions 24 --workers 1 4 8
```

The [runner](../pilot_load.py) starts a loopback server on an available port, creates a temporary database for each worker setting, and checks both the response stages and the aggregate CSV export. It times fresh HTTP connections and outputs the runtime versions, counts, and client latency as JSON. A failed request or a mismatched export makes the command exit with an error.

A verification run of the script completed all 72 sessions and 432 requests with zero failures. It retained all 72 final submissions. P95 was 1.83 ms, 13.39 ms, and 59.98 ms for one, four, and eight workers on that run. Treat these as local measurements with run-to-run variation.

[Educator review and pilot guide](https://github.com/shah-hussain-bangash/adaptive-sql-tutor/blob/main/PILOT.md)
