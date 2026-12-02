"""Optional local model selection among authored hints."""

from http.client import HTTPConnection, HTTPException
import json
import os
from threading import BoundedSemaphore

MODEL_SLOT = BoundedSemaphore(1)
MAX_RESPONSE_BYTES = 8192


def request_choice(model, diagnosis, level, options):
    request = {
        "model": model,
        "prompt": (
            "Choose the clearer instructional hint for this SQL misconception. "
            "Use the supplied choices exactly by returning only their index. "
            + json.dumps({"diagnosis": diagnosis, "level": level + 1, "choices": options})
        ),
        "stream": False,
        "format": {
            "type": "object",
            "properties": {"index": {"type": "integer", "enum": [0, 1]}},
            "required": ["index"],
            "additionalProperties": False,
        },
        "options": {"temperature": 0, "num_predict": 32},
    }
    connection = HTTPConnection("127.0.0.1", 11434, timeout=2)
    try:
        connection.request("POST", "/api/generate", json.dumps(request),
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Model request failed.")
        body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            raise ValueError("Model response exceeded the size limit.")
        envelope = json.loads(body)
        selection = json.loads(envelope["response"])
        if envelope.get("done") is not True or not isinstance(selection, dict) or set(selection) != {"index"}:
            raise ValueError("Invalid model response.")
        index = selection["index"]
        if type(index) is not int or index not in (0, 1):
            raise ValueError("Invalid hint selection.")
        return index
    finally:
        connection.close()


def choose_hint(diagnosis, level, default, alternate):
    model = os.environ.get("TUTOR_OLLAMA_MODEL", "").strip()
    if not model:
        return default, "rule"
    if not MODEL_SLOT.acquire(blocking=False):
        return default, "model_busy"
    options = [default, alternate]
    try:
        return options[request_choice(model, diagnosis, level, options)], "model"
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        return default, "model_fallback"
    finally:
        MODEL_SLOT.release()
