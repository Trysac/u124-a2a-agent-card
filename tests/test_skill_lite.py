"""Tests for the standalone script shipped with the agent skill (skill/a2a-agent-card)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from a2a_agent_card import Interface, Skill, build_card, validate_card, well_known_url

SCRIPT = Path(__file__).resolve().parents[1] / "skill" / "a2a-agent-card"
SCRIPT = SCRIPT / "scripts" / "a2a_agent_card.py"

SPEC: dict[str, Any] = {
    "name": "SearchAgent",
    "description": "Finds documents and code",
    "version": "1.0.0",
    "interfaces": [
        {
            "url": "https://agent.example.com/a2a",
            "protocolBinding": "JSONRPC",
            "protocolVersion": "1.0",
        }
    ],
    "skills": [
        {"id": "search", "name": "Search", "description": "Search docs", "tags": ["docs", "kb"]}
    ],
}


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("skill_a2a_agent_card", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_build_matches_package(tmp_path: Path) -> None:
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(SPEC), encoding="utf-8")
    out = tmp_path / "card.json"
    assert _load_script().main(["build", str(spec_file), "--output", str(out)]) == 0
    expected = build_card(
        name="SearchAgent",
        description="Finds documents and code",
        version="1.0.0",
        interfaces=[Interface("https://agent.example.com/a2a", "JSONRPC", "1.0")],
        skills=[Skill("search", "Search", "Search docs", ("docs", "kb"))],
    )
    assert json.loads(out.read_text(encoding="utf-8")) == expected
    assert validate_card(expected) == []


def test_validate_output_and_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = _load_script()
    good = tmp_path / "good.json"
    good.write_text(json.dumps(build_card_from(SPEC)), encoding="utf-8")
    assert script.main(["validate", str(good)]) == 0
    assert capsys.readouterr().out == "ok\n"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"name": 1}), encoding="utf-8")
    assert script.main(["validate", str(bad)]) == 1
    assert "error name type" in capsys.readouterr().out


def build_card_from(spec: dict[str, Any]) -> dict[str, Any]:
    return _load_script().card_from_spec(spec)


def test_well_known_matches_package(capsys: pytest.CaptureFixture[str]) -> None:
    url = "https://agent.example.com/base/"
    assert _load_script().main(["well-known", url]) == 0
    assert capsys.readouterr().out.strip() == well_known_url(url)


def test_usage_and_io_errors(tmp_path: Path) -> None:
    script = _load_script()
    assert script.main([]) == 2
    assert script.main(["validate"]) == 2
    assert script.main(["validate", str(tmp_path / "missing.json")]) == 2
    assert script.main(["well-known", "ftp://x"]) == 2
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    assert script.main(["validate", str(broken)]) == 2
