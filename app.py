"""Local adaptive SQL practice and pilot service."""

from contextlib import contextmanager
import csv
import logging
import os
from pathlib import Path
from secrets import choice, token_hex
import sqlite3
import sys
from time import perf_counter

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from evaluation import CONTENT, DEFAULT_SCENARIO, PRACTICE, STAGES, exercise, grade, tables
from hint_model import choose_hint
from pilot_invites import CODE, digest, load_allowlist

ROOT = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("TUTOR_DATABASE", ROOT / "tutor.sqlite3"))
HINTS = CONTENT["hints"]
LOGGER = logging.getLogger("uvicorn.error")
app = FastAPI(title="SQL Join Tutor", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@contextmanager
def database(write=False):
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                mode TEXT NOT NULL,
                arm TEXT NOT NULL,
                stage TEXT NOT NULL,
                pre_correct INTEGER,
                post_correct INTEGER,
                practice_correct INTEGER NOT NULL DEFAULT 0,
                practice_attempts INTEGER NOT NULL DEFAULT 0,
                last_diagnosis TEXT,
                diagnosis_streak INTEGER NOT NULL DEFAULT 0,
                scenario TEXT NOT NULL DEFAULT 'customers'
            )
        """)
        if "scenario" not in {column["name"] for column in conn.execute("PRAGMA table_info(sessions)")}:
            # Serialize upgrades of session databases created by earlier versions.
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                columns = {column["name"] for column in conn.execute("PRAGMA table_info(sessions)")}
                if "scenario" not in columns:
                    conn.execute("ALTER TABLE sessions ADD COLUMN scenario TEXT NOT NULL DEFAULT 'customers'")
        if write:
            conn.execute("BEGIN IMMEDIATE")
        with conn:
            yield conn
    finally:
        conn.close()


def session(conn, session_id):
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Session unavailable.")
    return row


def view(row):
    stage = row["stage"]
    data = {"id": row["id"], "mode": row["mode"], "stage": stage,
            "practice_correct": bool(row["practice_correct"]),
            "practice_attempts": row["practice_attempts"]}
    if stage in STAGES:
        scenario = row["scenario"]
        lesson = exercise(stage, scenario)
        data["lesson"] = {key: lesson[key] for key in ("title", "objective", "prompt")}
        data["lesson"]["tables"] = tables(stage, scenario)
    return data


class Attempt(BaseModel):
    stage: str
    query: str = Field(min_length=1, max_length=4096)


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/healthz")
def health():
    return {"status": "ok"}


def pilot_allowlist():
    path = os.environ.get("TUTOR_PILOT_INVITE_FILE")
    if path is None:
        return None
    try:
        return load_allowlist(path)
    except (OSError, ValueError):
        LOGGER.warning("tutor_pilot_invites_unavailable")
        raise HTTPException(503, "Pilot enrollment is unavailable.") from None


@app.get("/api/pilot-enrollment")
def pilot_enrollment():
    return {"invite_required": "TUTOR_PILOT_INVITE_FILE" in os.environ}


@app.get("/readyz")
def readiness():
    pilot_allowlist()
    try:
        with database(write=True) as conn:
            conn.execute("UPDATE sessions SET stage = stage WHERE 0")
    except sqlite3.Error:
        LOGGER.warning("tutor_database_unavailable")
        raise HTTPException(503, "Session database unavailable.") from None
    return {"status": "ready"}


@app.post("/api/sessions/{mode}", status_code=201)
def start(mode: str, scenario: str | None = None, x_pilot_invite: str | None = Header(default=None)):
    if mode not in {"demo", "pilot"}:
        raise HTTPException(404, "Unknown mode.")
    if mode == "pilot" and scenario is not None:
        raise HTTPException(422, "The learner pilot uses its fixed lesson sequence.")
    scenario = DEFAULT_SCENARIO if scenario is None else scenario
    if scenario not in PRACTICE:
        raise HTTPException(404, "Unknown practice scenario.")
    invite_hash = None
    if mode == "pilot":
        allowed = pilot_allowlist()
        if allowed is not None:
            if not x_pilot_invite or not CODE.fullmatch(x_pilot_invite):
                raise HTTPException(403, "A valid unused pilot code is required.")
            invite_hash = digest(x_pilot_invite)
            if invite_hash not in allowed:
                raise HTTPException(403, "A valid unused pilot code is required.")
    arm = "adaptive" if mode == "demo" else choice(("adaptive", "fixed"))
    stage = "practice" if mode == "demo" else "pre"
    session_id = token_hex(16)
    with database(write=True) as conn:
        if invite_hash is not None:
            conn.execute("CREATE TABLE IF NOT EXISTS redeemed_invites (digest TEXT PRIMARY KEY)")
            redeemed = conn.execute("INSERT OR IGNORE INTO redeemed_invites (digest) VALUES (?)", (invite_hash,))
            if not redeemed.rowcount:
                raise HTTPException(403, "A valid unused pilot code is required.")
        conn.execute("INSERT INTO sessions (id, mode, arm, stage, scenario) VALUES (?, ?, ?, ?, ?)",
                     (session_id, mode, arm, stage, scenario))
        return view(session(conn, session_id))


@app.get("/api/practice-scenarios")
def practice_scenarios():
    return [{"id": key, "title": entry["lesson"]["title"]} for key, entry in PRACTICE.items()]


@app.get("/api/session/{session_id}")
def get_session(session_id: str):
    with database() as conn:
        return view(session(conn, session_id))


@app.post("/api/session/{session_id}/attempt")
def submit(session_id: str, attempt: Attempt):
    started = perf_counter()
    with database() as conn:
        original = session(conn, session_id)
        if original["stage"] != attempt.stage or attempt.stage not in STAGES:
            raise HTTPException(409, "The exercise has changed. Refresh your session.")
    scenario = original["scenario"]
    result = grade(attempt.stage, attempt.query, scenario)
    hint = None
    hint_path = "none"
    diagnosis = result["diagnosis"]
    streak = original["diagnosis_streak"] + 1 if original["last_diagnosis"] == diagnosis else 1
    if attempt.stage == "practice" and not result["correct"]:
        if diagnosis == "invalid":
            hint, hint_path = HINTS["invalid"], "invalid"
        elif original["arm"] == "fixed":
            hint, hint_path = HINTS["fixed"], "fixed"
        else:
            level = min(streak - 1, 1)
            scenario_content = PRACTICE[scenario]
            hint, hint_path = scenario_content["hints"][diagnosis][level], "rule"
            if original["mode"] == "demo":
                alternate = scenario_content["alternate_hints"][diagnosis][level]
                hint, hint_path = choose_hint(diagnosis, level, hint, alternate)
    with database(write=True) as conn:
        row = session(conn, session_id)
        if row["stage"] != attempt.stage or row["practice_attempts"] != original["practice_attempts"]:
            raise HTTPException(409, "Another submission was recorded. Refresh your session.")
        if attempt.stage == "pre":
            conn.execute("UPDATE sessions SET pre_correct = ?, stage = 'practice' WHERE id = ?",
                         (result["correct"], session_id))
        elif attempt.stage == "post":
            conn.execute("UPDATE sessions SET post_correct = ?, stage = 'done' WHERE id = ?",
                         (result["correct"], session_id))
        else:
            conn.execute("""
                UPDATE sessions SET practice_attempts = practice_attempts + 1,
                practice_correct = MAX(practice_correct, ?),
                last_diagnosis = ?, diagnosis_streak = ? WHERE id = ?
            """, (result["correct"], diagnosis, streak, session_id))
        response = {"session": view(session(conn, session_id))}
    if attempt.stage == "practice":
        response["feedback"] = {"correct": result["correct"], "hint": hint,
                                "columns": result["columns"], "rows": result["rows"]}
    LOGGER.info("tutor_attempt stage=%s hint_path=%s elapsed_ms=%.2f",
                attempt.stage, hint_path, (perf_counter() - started) * 1000)
    return response


@app.post("/api/session/{session_id}/advance")
def advance(session_id: str):
    with database(write=True) as conn:
        row = session(conn, session_id)
        if row["stage"] != "practice" or row["practice_attempts"] == 0:
            raise HTTPException(409, "Submit a practice attempt before continuing.")
        conn.execute("UPDATE sessions SET stage = 'post' WHERE id = ?", (session_id,))
        return view(session(conn, session_id))


def export_pilot(path):
    with database() as conn:
        records = conn.execute("""
            SELECT arm, stage, pre_correct, practice_attempts, practice_correct, post_correct
            FROM sessions WHERE mode = 'pilot' ORDER BY rowid
        """)
        with Path(path).open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow([column[0] for column in records.description])
            writer.writerows(records)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "export":
        raise SystemExit("Usage: python app.py export pilot-results.csv")
    export_pilot(sys.argv[2])
