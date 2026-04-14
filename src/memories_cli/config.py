from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from memories_cli.errors import CliError

DEFAULT_V1_BASE_URL = "https://api.memories.ai"
DEFAULT_V2_BASE_URL = "https://mavi-backend.memories.ai/serve/api/v2"
DEFAULT_TIMEOUT_MS = 30000


@dataclass(frozen=True)
class ResolvedConfig:
    api_key: str
    v1_base_url: str
    v2_base_url: str
    timeout_ms: int


def _get_value(source: object | None, *names: str) -> Any:
    if source is None:
        return None

    if isinstance(source, Mapping):
        for name in names:
            if name in source and source[name] is not None:
                return source[name]
        return None

    for name in names:
        value = getattr(source, name, None)
        if value is not None:
            return value

    return None


def _parse_positive_int(value: Any, field_name: str) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise CliError(
            "config_error",
            f"{field_name} must be a positive integer",
            details={"field": field_name, "value": value},
        ) from exc

    if parsed <= 0:
        raise CliError(
            "config_error",
            f"{field_name} must be a positive integer",
            details={"field": field_name, "value": value},
        )

    return parsed


def _first_provided(*values: Any) -> Any:
    for value in values:
        if value is not None:
            return value

    return None


def load_file_config(home_dir: Path | None = None) -> dict[str, Any]:
    base_dir = Path.home() if home_dir is None else Path(home_dir)
    config_path = base_dir / ".openclaw" / "memories" / "config.json"

    try:
        if not config_path.exists():
            return {}

        parsed = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CliError(
            "config_error",
            f"Invalid JSON in config file at {config_path}",
            details={"path": str(config_path)},
        ) from exc
    except OSError as exc:
        raise CliError(
            "config_error",
            f"Unable to read config file at {config_path}",
            details={"path": str(config_path)},
        ) from exc

    if not isinstance(parsed, dict):
        raise CliError(
            "config_error",
            f"Invalid config file at {config_path}",
            details={"path": str(config_path)},
        )

    return parsed


def resolve_config(
    flags: object | None = None,
    env: Mapping[str, str] | None = None,
    file_config: Mapping[str, Any] | None = None,
) -> ResolvedConfig:
    resolved_env = os.environ if env is None else env
    resolved_file_config = {} if file_config is None else file_config

    api_key = _first_provided(
        _get_value(flags, "api_key", "apiKey"),
        _get_value(resolved_env, "MEMORIES_API_KEY", "MEMORIES_AI_API_KEY"),
        _get_value(resolved_file_config, "api_key", "apiKey"),
    )
    v1_base_url = _first_provided(
        _get_value(flags, "v1_base_url", "v1BaseUrl"),
        _get_value(resolved_env, "MEMORIES_V1_BASE_URL"),
        _get_value(resolved_file_config, "v1_base_url", "v1BaseUrl"),
        DEFAULT_V1_BASE_URL,
    )
    v2_base_url = _first_provided(
        _get_value(flags, "v2_base_url", "v2BaseUrl"),
        _get_value(resolved_env, "MEMORIES_V2_BASE_URL"),
        _get_value(resolved_file_config, "v2_base_url", "v2BaseUrl"),
        DEFAULT_V2_BASE_URL,
    )
    timeout_value = _first_provided(
        _get_value(flags, "timeout_ms", "timeoutMs"),
        _get_value(resolved_env, "MEMORIES_TIMEOUT_MS"),
        _get_value(resolved_file_config, "timeout_ms", "timeoutMs"),
        DEFAULT_TIMEOUT_MS,
    )
    timeout_ms = _parse_positive_int(timeout_value, "timeout_ms")

    if not api_key:
        raise CliError("config_error", "Missing required MEMORIES_API_KEY")

    return ResolvedConfig(
        api_key=api_key,
        v1_base_url=v1_base_url,
        v2_base_url=v2_base_url,
        timeout_ms=timeout_ms,
    )
