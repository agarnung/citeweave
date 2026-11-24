from __future__ import annotations

import json

from citeweave import cli


def test_cli_ingest_and_stats(tiny_json, tmp_path, capsys):
    store = str(tmp_path / "cli-store")
    assert cli.main(["ingest", str(tiny_json), "--store", store]) == 0
    output = capsys.readouterr().out
    assert "papers" in output

    assert cli.main(["stats", "--store", store, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["papers"] == 5


def test_cli_search_json(tiny_json, tmp_path, capsys):
    store = str(tmp_path / "cli-store")
    cli.main(["ingest", str(tiny_json), "--store", store])
    capsys.readouterr()
    assert cli.main(["search", "link prediction", "--store", store, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0]["key"] == "W1"


def test_cli_paper_cite_and_verify(tiny_json, tmp_path, capsys):
    store = str(tmp_path / "cli-store")
    cli.main(["ingest", str(tiny_json), "--store", store])
    capsys.readouterr()

    assert cli.main(["paper", "W1", "--store", store, "--json"]) == 0
    paper = json.loads(capsys.readouterr().out)
    assert paper["key"] == "W1"

    assert cli.main(["cite", "W1", "--store", store, "--json"]) == 0
    graph = json.loads(capsys.readouterr().out)
    assert len(graph["nodes"]) == 5

    assert cli.main(["verify", "--store", store, "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is True


def test_cli_export_writes_file(tiny_json, tmp_path, capsys):
    store = str(tmp_path / "cli-store")
    output = tmp_path / "graph.json"
    cli.main(["ingest", str(tiny_json), "--store", store])
    capsys.readouterr()
    assert cli.main(["export", "--store", store, "--output", str(output)]) == 0
    assert output.is_file()
    data = json.loads(output.read_text())
    assert len(data["nodes"]) == 14


def test_cli_missing_store_returns_error(tmp_path, capsys):
    store = str(tmp_path / "missing-store")
    assert cli.main(["search", "graph", "--store", store]) == 1
    assert "empty" in capsys.readouterr().err.lower()


def test_cli_missing_paper_returns_error(tiny_json, tmp_path, capsys):
    store = str(tmp_path / "cli-store")
    cli.main(["ingest", str(tiny_json), "--store", store])
    capsys.readouterr()
    assert cli.main(["paper", "nope", "--store", store]) == 1
    assert "not found" in capsys.readouterr().err.lower()


def test_cli_spectral_commands(tiny_json, tmp_path, capsys):
    store = str(tmp_path / "cli-store")
    cli.main(["ingest", str(tiny_json), "--store", store])
    capsys.readouterr()

    assert cli.main(["search", "link prediction", "--store", store,
                     "--smooth", "0.8", "--json"]) == 0
    smoothed = json.loads(capsys.readouterr().out)
    assert smoothed[0]["scores"]["smoothed"] is not None

    assert cli.main(["communities", "--store", store, "--json"]) == 0
    communities = json.loads(capsys.readouterr().out)
    assert communities

    assert cli.main(["simplify", "W1", "--store", store, "--json"]) == 0
    simplified = json.loads(capsys.readouterr().out)
    assert simplified["center"] == "W1"

    assert cli.main(["path", "W1", "W3", "--store", store, "--json"]) == 0
    path = json.loads(capsys.readouterr().out)
    assert path["path"] == ["W1", "W3"]

    assert cli.main(["closeness", "--store", store, "--limit", "3", "--json"]) == 0
    closeness = json.loads(capsys.readouterr().out)
    assert len(closeness) == 3

    assert cli.main(["path", "W1", "missing", "--store", store]) == 1
    assert "no citation path" in capsys.readouterr().err.lower()
