"""Local adaptive SQL practice and pilot service."""

from contextlib import contextmanager
import csv
import os
from pathlib import Path
from secrets import choice, token_hex
import sqlite3
import sys

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from evaluation import CONTENT, STAGES, grade, tables

ROOT = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("TUTOR_DATABASE", ROOT / "tutor.sqlite3"))
HINTS = CONTENT["hints"]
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
                diagnosis_streak INTEGER NOT NULL DEFAULT 0
            )
        """)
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
        lesson = CONTENT[stage]
        data["lesson"] = {key: lesson[key] for key in ("title", "objective", "prompt")}
        data["lesson"]["tables"] = tables(stage)
    return data


class Attempt(BaseModel):
    stage: str
    query: str = Field(min_length=1, max_length=4096)


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/api/sessions/{mode}", status_code=201)
def start(mode: str):
    if mode not in {"demo", "pilot"}:
        raise HTTPException(404, "Unknown mode.")
    arm = "adaptive" if mode == "demo" else choice(("adaptive", "fixed"))
    stage = "practice" if mode == "demo" else "pre"
    session_id = token_hex(16)
    with database(write=True) as conn:
        conn.execute("INSERT INTO sessions (id, mode, arm, stage) VALUES (?, ?, ?, ?)",
                     (session_id, mode, arm, stage))
        return view(session(conn, session_id))


@app.get("/api/session/{session_id}")
def get_session(session_id: str):
    with database() as conn:
        return view(session(conn, session_id))


@app.post("/api/session/{session_id}/attempt")
def submit(session_id: str, attempt: Attempt):
    with database() as conn:
        original = session(conn, session_id)
        if original["stage"] != attempt.stage or attempt.stage not in STAGES:
            raise HTTPException(409, "The exercise has changed. Refresh your session.")
    result = grade(attempt.stage, attempt.query)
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
            diagnosis = result["diagnosis"]
            streak = row["diagnosis_streak"] + 1 if row["last_diagnosis"] == diagnosis else 1
            hint = None
            if diagnosis == "invalid":
                hint = HINTS["invalid"]
            elif not result["correct"]:
                hint = HINTS["fixed"] if row["arm"] == "fixed" else HINTS[diagnosis][min(streak - 1, 1)]
            conn.execute("""
                UPDATE sessions SET practice_attempts = practice_attempts + 1,
                practice_correct = MAX(practice_correct, ?),
                last_diagnosis = ?, diagnosis_streak = ? WHERE id = ?
            """, (result["correct"], diagnosis, streak, session_id))
            return {"session": view(session(conn, session_id)),
                    "feedback": {"correct": result["correct"], "hint": hint,
                                 "columns": result["columns"], "rows": result["rows"]}}
        # Assessment submissions advance immediately and disclose no grading feedback.
        return {"session": view(session(conn, session_id))}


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
