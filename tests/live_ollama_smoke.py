"""Exercise the tutor with a running Ollama model outside the unit suite."""

import json
import os
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest import TestCase
from unittest.mock import patch
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

import app
from evaluation import CONTENT

MODEL_DIGEST = "a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67"
CASES = {
    "inner_join": "SELECT c.name,o.item FROM customers c JOIN orders o ON c.id=o.customer_id AND o.status='paid'",
    "where_filter": "SELECT c.name,o.item FROM customers c LEFT JOIN orders o ON c.id=o.customer_id WHERE o.status='paid'",
    "unfiltered": "SELECT c.name,o.item FROM customers c LEFT JOIN orders o ON c.id=o.customer_id",
    "generic": "SELECT name,NULL FROM customers",
}


def main():
    model = os.environ["TUTOR_OLLAMA_MODEL"]
    with urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as response:
        installed = json.load(response)["models"]
    assert any(item["name"] == model and item["digest"] == MODEL_DIGEST for item in installed), "Model digest mismatch."

    elapsed, paths = [], []
    with TemporaryDirectory() as folder, patch.object(app, "DATABASE", Path(folder) / "smoke.sqlite3"):
        with TestClient(app.app) as client:
            for diagnosis, query in CASES.items():
                current = client.post("/api/sessions/demo")
                assert current.status_code == 201
                session_id = current.json()["id"]
                for level in range(2):
                    start = perf_counter()
                    with TestCase().assertLogs(app.LOGGER, level="INFO") as log:
                        result = client.post(f"/api/session/{session_id}/attempt",
                                             json={"stage": "practice", "query": query})
                    elapsed.append((perf_counter() - start) * 1000)
                    assert result.status_code == 200
                    feedback = result.json()["feedback"]
                    assert not feedback["correct"]
                    assert feedback["hint"] in (CONTENT["hints"][diagnosis][level],
                                                CONTENT["alternate_hints"][diagnosis][level])
                    paths.append(log.output[-1].split("hint_path=", 1)[1].split()[0])
    model_responses = paths.count("model")
    print(f"{model_responses}/{len(paths)} hints selected by the real model.")
    print(f"Median attempt latency: {median(elapsed):.1f} ms. Max: {max(elapsed):.1f} ms.")
    assert model_responses == len(paths), f"Unexpected hint paths: {paths}"


if __name__ == "__main__":
    main()
