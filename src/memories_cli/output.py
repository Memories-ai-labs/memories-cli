from __future__ import annotations

import json
import sys
from typing import Any, TextIO


def _write_json(stream: TextIO, payload: dict[str, Any]) -> None:
    stream.write(json.dumps(payload))
    stream.write("\n")


def emit_success(payload: dict[str, Any], stream: TextIO | None = None) -> None:
    _write_json(sys.stdout if stream is None else stream, payload)


def emit_error(error_payload: dict[str, Any], stream: TextIO | None = None) -> None:
    _write_json(sys.stderr if stream is None else stream, error_payload)
