"""Execute and grade queries against isolated, immutable lesson fixtures."""

from collections import Counter
from contextlib import closing
import json
import math
from pathlib import Path
import re
import sqlite3
import time

CONTENT = json.loads(Path(__file__).with_name("lessons.json").read_text(encoding="utf-8"))
STAGES = ("pre", "practice", "post")
DEFAULT_SCENARIO = "customers"
SECOND_PARENTS = [(11, "Rowan"), (12, "Mika"), (13, "Riley"), (14, "Sam")]
SAFE_FUNCTIONS = {
    "abs", "avg", "coalesce", "count", "ifnull", "iif", "instr", "length",
    "lower", "ltrim", "max", "min", "nullif", "replace", "round", "rtrim",
    "substr", "substring", "sum", "total", "trim", "typeof", "upper",
}
MAX_ROWS = 100


def dataset(lesson, alternate=False):
    if not alternate:
        return lesson["parents"], lesson["children"]
    status = lesson["status"]
    return SECOND_PARENTS, [
        (11, 11, "Delta", status), (12, 11, "Delta", status),
        (13, 11, "Draft", "excluded"), (14, 12, "Echo", "excluded"),
        (15, 14, "Foxtrot", status), (16, 14, "Golf", None),
    ]


def practice_catalog(content):
    return {
        DEFAULT_SCENARIO: {"lesson": content["practice"], "hints": content["hints"],
                           "alternate_hints": content["alternate_hints"]},
        **content.get("practice_scenarios", {}),
    }


PRACTICE = practice_catalog(CONTENT)


def exercise(stage, scenario=DEFAULT_SCENARIO):
    return PRACTICE[scenario]["lesson"] if stage == "practice" else CONTENT[stage]


def tables(stage, scenario=DEFAULT_SCENARIO):
    lesson = exercise(stage, scenario)
    parents, children = dataset(lesson)
    return [
        {"name": lesson["parent_table"], "columns": ["id", "name"], "rows": parents},
        {"name": lesson["child_table"],
         "columns": ["id", lesson["child_key"], lesson["item"], "status"], "rows": children},
    ]


def expected_rows(lesson, alternate, mistake=None):
    parents, children = dataset(lesson, alternate)
    rows = []
    for parent_id, name in parents:
        related = [child for child in children if child[1] == parent_id]
        matching = related if mistake == "unfiltered" else [
            child for child in related if child[3] == lesson["status"]
        ]
        rows.extend((name, child[2]) for child in matching)
        if not matching and mistake != "dropped_unmatched":
            rows.append((name, None))
    return Counter(rows)


def execute(lesson, query, alternate=False):
    parents, children = dataset(lesson, alternate)
    parent, child = lesson["parent_table"], lesson["child_table"]
    key, item = lesson["child_key"], lesson["item"]
    # All identifiers come from the bundled lesson configuration.
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute(f"CREATE TABLE {parent} (id INTEGER, name TEXT)")
        conn.execute(f"CREATE TABLE {child} (id INTEGER, {key} INTEGER, {item} TEXT, status TEXT)")
        conn.executemany(f"INSERT INTO {parent} VALUES (?, ?)", parents)
        conn.executemany(f"INSERT INTO {child} VALUES (?, ?, ?, ?)", children)
        conn.execute("PRAGMA query_only = ON")
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 65536)
        conn.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 4096)

        def authorize(action, target, column, database, _trigger):
            if action in {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE}:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and target in {parent, child} and database == "main":
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and column.lower() in SAFE_FUNCTIONS:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        deadline = time.monotonic() + 0.1
        conn.set_authorizer(authorize)
        conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 250)
        cursor = conn.execute(query)
        if not cursor.description:
            raise ValueError("Submit a SELECT query.")
        rows = cursor.fetchmany(MAX_ROWS + 1)
        if len(rows) > MAX_ROWS:
            raise ValueError("The query returned too many rows.")
        if any(isinstance(cell, bytes) or (isinstance(cell, float) and not math.isfinite(cell))
               for row in rows for cell in row):
            raise ValueError("Return text or NULL in the result columns.")
        return [col[0] for col in cursor.description], rows


def grade(stage, query, scenario=DEFAULT_SCENARIO):
    lesson = exercise(stage, scenario)
    try:
        columns, visible = execute(lesson, query)
        _, alternate = execute(lesson, query, alternate=True)
    except (sqlite3.Error, ValueError):
        return {"correct": False, "diagnosis": "invalid", "columns": [], "rows": []}
    outputs = [Counter(visible), Counter(alternate)]
    correct = len(columns) == 2 and outputs == [
        expected_rows(lesson, False), expected_rows(lesson, True)
    ]
    diagnosis = "correct" if correct else "generic"
    if not correct and stage == "practice":
        if outputs == [expected_rows(lesson, False, "unfiltered"),
                       expected_rows(lesson, True, "unfiltered")]:
            diagnosis = "unfiltered"
        if outputs == [expected_rows(lesson, False, "dropped_unmatched"),
                       expected_rows(lesson, True, "dropped_unmatched")]:
            # For this equivalent output shape, use recognizable syntax to choose a hint.
            syntax = re.sub(r'''--[^\n]*|/\*.*?\*/|'(?:''|[^'])*'|"(?:""|[^"])*"''',
                            " ", query, flags=re.DOTALL).lower()
            joins = re.findall(r"\bjoin\b", syntax)
            if len(joins) == 1 and re.search(r"\bleft\s+(?:outer\s+)?join\b", syntax):
                if re.search(r"\bwhere\b", syntax):
                    diagnosis = "where_filter"
            elif len(joins) == 1 and not re.search(r"\b(?:right|full|cross)\s+(?:outer\s+)?join\b", syntax):
                diagnosis = "inner_join"
    return {"correct": correct, "diagnosis": diagnosis, "columns": columns, "rows": visible}


def validate_content(content):
    """Check editable lesson fixtures and hints before starting a pilot."""
    scenarios = content.get("practice_scenarios", {})
    if DEFAULT_SCENARIO in scenarios or any(not re.fullmatch(r"[a-z][a-z0-9-]*", key) for key in scenarios):
        raise ValueError("Practice scenario identifiers must be distinct lowercase slugs.")
    catalog = practice_catalog(content)
    lessons = {stage: content[stage] for stage in STAGES if stage != "practice"}
    lessons.update({f"practice {key}": entry["lesson"] for key, entry in catalog.items()})
    for stage, lesson in lessons.items():
        for field in ("title", "objective", "prompt", "status"):
            if not isinstance(lesson[field], str) or not lesson[field].strip():
                raise ValueError(f"{stage}: {field} must contain text.")
        identifiers = [lesson[field] for field in ("parent_table", "child_table", "child_key", "item")]
        if any(not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", value)
               for value in identifiers):
            raise ValueError(f"{stage}: table and column names must be lowercase SQL identifiers.")
        parent, child, key, item = identifiers
        status = lesson["status"].replace("'", "''")
        reference = (f"SELECT p.name, c.{item} FROM {parent} p LEFT JOIN {child} c "
                     f"ON p.id = c.{key} AND c.status = '{status}'")
        for alternate in (False, True):
            parents, children = dataset(lesson, alternate)
            location = f"{stage} ({'alternate' if alternate else 'visible'} fixture)"
            parent_ids = {row[0] for row in parents}
            if len(parent_ids) != len(parents) or len({row[0] for row in children}) != len(children):
                raise ValueError(f"{location}: fixture identifiers must be unique within each table.")
            children_by_parent = {row[1] for row in children}
            qualifying = Counter(row[1] for row in children if row[3] == lesson["status"])
            if children_by_parent - parent_ids:
                raise ValueError(f"{location}: a child refers to a missing parent.")
            if not (parent_ids - children_by_parent and children_by_parent - qualifying.keys()
                    and any(count > 1 for count in qualifying.values())):
                raise ValueError(f"{location}: include no child, only excluded children, and multiple qualifying children.")
            _, rows = execute(lesson, reference, alternate)
            if Counter(rows) != expected_rows(lesson, alternate):
                raise ValueError(f"{location}: reference query disagrees with the expected rows.")

    for field in ("fixed", "invalid"):
        text = content["hints"][field]
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"hints: {field} must contain text.")
    for scenario, entry in catalog.items():
        for section in ("hints", "alternate_hints"):
            for diagnosis in ("inner_join", "where_filter", "unfiltered", "generic"):
                levels = entry[section][diagnosis]
                if (
                    not isinstance(levels, list)
                    or len(levels) != 2
                    or any(not isinstance(text, str) or not text.strip() for text in levels)
                    or levels[0].strip() == levels[1].strip()
                ):
                    raise ValueError(f"{scenario} {section}: {diagnosis} requires two distinct, nonempty hint levels.")


if __name__ == "__main__":
    try:
        validate_content(CONTENT)
    except (KeyError, TypeError, IndexError, ValueError, sqlite3.Error) as error:
        raise SystemExit(f"Lesson validation failed: {error}") from None
    print(f"Validated both assessments and {len(PRACTICE)} practice scenarios, including fixtures and hints.")
