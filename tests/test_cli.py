import json

import pytest

from german_meter import cli


def test_cli_json_output(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv",
        ["german_meter.cli", "Über allen Gipfeln ist Ruh", "--top-k", "2", "--json"],
    )

    cli.main()

    output = capsys.readouterr().out
    payload = json.loads(output)

    assert payload["line"] == "Über allen Gipfeln ist Ruh"
    assert isinstance(payload["tokens"], list)
    assert isinstance(payload["candidates"], list)
    if payload["candidates"]:
        first = payload["candidates"][0]
        assert "schema" in first
        assert "pattern" in first
        assert "score" in first
        assert "cadence" in first


@pytest.mark.parametrize(
    "line",
    [
        "Über allen Gipfeln ist Ruh",
        "Wer reitet so spät durch Nacht und Wind",
    ],
)
def test_cli_human_output(monkeypatch, capsys, line):
    monkeypatch.setattr(
        "sys.argv",
        ["german_meter.cli", line, "--top-k", "2"],
    )

    cli.main()

    output = capsys.readouterr().out
    assert f"Line: {line}" in output
    assert "1. " in output
    assert "score=" in output
    assert "pattern: " in output
