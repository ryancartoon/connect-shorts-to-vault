"""Shared pytest fixtures.

Rule: tests MUST NOT read user config dirs or any real user state.
See Agent.md §6.6.9.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr

from connected_shorts.config import AsrConfig, Config, OutputConfig


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return Config(
        output=OutputConfig(dir=tmp_path / "output"),
        asr=AsrConfig(
            provider="dashscope_qwen", model="qwen3-asr-flash", api_key=SecretStr("sk-test")
        ),
        work_dir=tmp_path / "work",
    )
