"""Run scripted learner sessions against an isolated local copy of the tutor."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import platform
from secrets import token_urlsafe
import socket
from statistics import median
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, perf_counter, sleep

import uvicorn

import app as tutor
from pilot_invites import digest
from pilot_summary import summarize


PRE = "SELECT m.name,l.title FROM members m LEFT JOIN loans l ON m.id=l.member_id AND l.status='open'"
PRACTICE = "SELECT c.name,o.item FROM customers c LEFT JOIN orders o ON c.id=o.customer_id AND o.status='paid'"
WRONG_PRACTICE = PRACTICE.replace("LEFT JOIN", "JOIN")
POST = "SELECT p.name,s.label FROM products p LEFT JOIN shipments s ON p.id=s.product_id AND s.status='verified'"
WRONG_POST = POST.replace("LEFT JOIN", "JOIN")


def request(client, method, path, status, payload=None, *, invite=None):
    body = json.dumps(payload) if payload is not None else None
    started = perf_counter()
    headers = {"Content-Type": "application/json", "Connection": "close"}
    if invite is not None:
        headers["X-Pilot-Invite"] = invite
    client.request(method, path, body, headers)
    response = client.getresponse()
    raw = response.read()
    if response.status != status:
        raise RuntimeError(f"Expected HTTP {status}, received HTTP {response.status}.")
    decoded = json.loads(raw)
    return decoded, (perf_counter() - started) * 1000


@contextmanager
def local_server(database, allowlist=None):
    original = tutor.DATABASE
    original_allowlist = os.environ.pop("TUTOR_PILOT_INVITE_FILE", None)
    if allowlist is not None:
        os.environ["TUTOR_PILOT_INVITE_FILE"] = str(allowlist)
    tutor.DATABASE = database
    try:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(tutor.app, log_level="warning", access_log=False))
            thread = Thread(target=server.run, kwargs={"sockets": [listener]})
            thread.start()
            try:
                deadline = monotonic() + 8
                while monotonic() < deadline and thread.is_alive():
                    probe = HTTPConnection("127.0.0.1", port, timeout=0.5)
                    try:
                        ready, _ = request(probe, "GET", "/readyz", 200)
                        if ready == {"status": "ready"}:
                            break
                    except (OSError, HTTPException):
                        sleep(0.05)
                    finally:
                        probe.close()
                else:
                    raise RuntimeError("The local tutor did not report readiness.")
                yield port
            finally:
                server.should_exit = True
                thread.join()
    finally:
        tutor.DATABASE = original
        if original_allowlist is None:
            os.environ.pop("TUTOR_PILOT_INVITE_FILE", None)
        else:
            os.environ["TUTOR_PILOT_INVITE_FILE"] = original_allowlist


def run_session(port, final_pass, invite=None):
    client = HTTPConnection("127.0.0.1", port, timeout=10)
    timings = []

    def post(path, status=200, payload=None, *, enrollment_code=None):
        data, elapsed = request(client, "POST", path, status, payload, invite=enrollment_code)
        timings.append(elapsed)
        return data

    try:
        created = post("/api/sessions/pilot", 201, enrollment_code=invite)
        path = f"/api/session/{created['id']}"
        pre = post(f"{path}/attempt", payload={"stage": "pre", "query": PRE})
        wrong = post(f"{path}/attempt", payload={"stage": "practice", "query": WRONG_PRACTICE})
        correct = post(f"{path}/attempt", payload={"stage": "practice", "query": PRACTICE})
        post_stage = post(f"{path}/advance")
        final = post(f"{path}/attempt", payload={"stage": "post", "query": POST if final_pass else WRONG_POST})
        if (created["stage"] != "pre" or pre["session"]["stage"] != "practice" or "feedback" in pre
                or wrong["feedback"]["correct"] or not wrong["feedback"]["hint"]
                or not correct["feedback"]["correct"] or post_stage["stage"] != "post"
                or "feedback" in final or final["session"]["stage"] != "done"):
            raise RuntimeError("The learner workflow or unaided assessment returned an unexpected result.")
        return created["id"], timings
    finally:
        client.close()


def verify_restart(database, allowlist, completed_id, redeemed_code, export):
    with local_server(database, allowlist) as port:
        client = HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            restored, _ = request(client, "GET", f"/api/session/{completed_id}", 200)
            if restored.get("stage") != "done":
                raise RuntimeError("The completed learner session did not survive restart.")
            request(client, "POST", "/api/sessions/pilot", 403, invite=redeemed_code)
            tutor.export_pilot(export)
        finally:
            client.close()


def measure(sessions, workers, invite_only=False):
    with TemporaryDirectory(prefix="tutor-load-") as temp:
        database = Path(temp) / "pilot.sqlite3"
        export = Path(temp) / "pilot.csv"
        codes = [token_urlsafe(18) if invite_only else None for _ in range(sessions)]
        allowlist = Path(temp) / "invite-digests.txt" if invite_only else None
        if allowlist is not None:
            allowlist.write_text("".join(f"{digest(code)}\n" for code in codes), encoding="ascii")
        with local_server(database, allowlist) as port:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [pool.submit(run_session, port, index % 2 == 0, code)
                           for index, code in enumerate(codes)]
                completed = [future.result() for future in futures]
            if not invite_only:
                tutor.export_pilot(export)
        if invite_only:
            verify_restart(database, allowlist, completed[0][0], codes[0], export)
        samples = [sample for _, timings in completed for sample in timings]
        with export.open(encoding="utf-8", newline="") as stream:
            groups = summarize(stream)["groups"]
        totals = {key: sum(group[key] for group in groups.values())
                  for key in ("assigned", "completed", "pre_passes", "final_passes")}
        expected = {"assigned": sessions, "completed": sessions, "pre_passes": sessions,
                    "final_passes": (sessions + 1) // 2}
        if totals != expected:
            raise RuntimeError(f"Pilot export did not reconcile: {totals}")
    ordered = sorted(samples)
    return {
        "concurrent_workers": workers, "scripted_sessions": sessions, "http_requests": len(samples),
        "failed_requests": 0, "exported": totals,
        "restart_probe_requests": 2 if invite_only else 0,
        "completed_session_resumed": True if invite_only else None,
        "redeemed_invitation_rejected": True if invite_only else None,
        "client_latency_ms": {
            "median": round(median(samples), 2),
            "p95": round(ordered[math.ceil(0.95 * len(ordered)) - 1], 2),
            "max": round(ordered[-1], 2),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sessions", type=int, default=24, help="Scripted sessions per worker setting")
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 4, 8])
    parser.add_argument("--invite-only", action="store_true", help="Require one code per session and verify restart")
    args = parser.parse_args()
    if args.sessions < 1 or any(workers < 1 for workers in args.workers):
        parser.error("Session and worker counts must be positive.")
    try:
        results = [measure(args.sessions, workers, args.invite_only) for workers in args.workers]
    except (OSError, RuntimeError, HTTPException, ValueError, KeyError) as error:
        parser.exit(1, f"Pilot load check failed: {error}\n")
    print(json.dumps({
        "mode": "synthetic_local",
        "invite_only": args.invite_only,
        "runtime": {"python": platform.python_version(), "fastapi": version("fastapi"), "uvicorn": version("uvicorn")},
        "runs": results,
    }, indent=2))


if __name__ == "__main__":
    main()
