import json
from pathlib import Path

import pytest

from memories_cli.config import load_file_config, resolve_config
from memories_cli.errors import CliError


def test_resolve_config_prefers_flags_over_env_over_file_config():
    config = resolve_config(
        flags={
            "api_key": "flag-key",
            "v1_base_url": "https://flag-v1.example",
            "v2_base_url": "https://flag-v2.example",
            "timeout_ms": "1234",
        },
        env={
            "MEMORIES_API_KEY": "env-key",
            "MEMORIES_V1_BASE_URL": "https://env-v1.example",
            "MEMORIES_V2_BASE_URL": "https://env-v2.example",
            "MEMORIES_TIMEOUT_MS": "5678",
        },
        file_config={
            "api_key": "file-key",
            "v1_base_url": "https://file-v1.example",
            "v2_base_url": "https://file-v2.example",
            "timeout_ms": 9999,
        },
    )

    assert config.api_key == "flag-key"
    assert config.v1_base_url == "https://flag-v1.example"
    assert config.v2_base_url == "https://flag-v2.example"
    assert config.timeout_ms == 1234


def test_resolve_config_accepts_memories_ai_api_key_alias():
    config = resolve_config(env={"MEMORIES_AI_API_KEY": "alias-key"})

    assert config.api_key == "alias-key"


def test_load_file_config_reads_openclaw_memories_config(tmp_path):
    config_path = tmp_path / ".openclaw" / "memories" / "config.json"
    config_path.parent.mkdir(parents=True)
    config_path.write_text(
        json.dumps({"api_key": "file-key", "timeout_ms": 4444}), encoding="utf-8"
    )

    loaded = load_file_config(home_dir=tmp_path)

    assert loaded == {"api_key": "file-key", "timeout_ms": 4444}


def test_resolve_config_requires_api_key():
    with pytest.raises(CliError) as exc_info:
        resolve_config(flags={}, env={}, file_config={})

    assert exc_info.value.code == "config_error"


def test_resolve_config_requires_positive_timeout_ms():
    with pytest.raises(CliError) as exc_info:
        resolve_config(
            flags={"api_key": "test-key", "timeout_ms": 0}, env={}, file_config={}
        )

    assert exc_info.value.code == "config_error"


def test_load_file_config_wraps_file_read_failures(tmp_path, monkeypatch):
    config_path = tmp_path / ".openclaw" / "memories" / "config.json"
    config_path.parent.mkdir(parents=True)
    config_path.write_text("{}", encoding="utf-8")

    def broken_read_text(self, encoding="utf-8"):
        raise PermissionError("denied")

    monkeypatch.setattr(Path, "read_text", broken_read_text)

    with pytest.raises(CliError) as exc_info:
        load_file_config(home_dir=tmp_path)

    assert exc_info.value.code == "config_error"
