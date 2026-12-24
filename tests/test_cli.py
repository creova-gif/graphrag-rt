"""CLI end-to-end: persistent snapshot + journal across invocations."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from graphrag_rt.cli import main


@pytest.fixture()
def state(tmp_path: Path) -> tuple[Path, Path]:
    return tmp_path / "idx.json", tmp_path / "audit.jsonl"


def _run(idx: Path, journal: Path, *argv: str) -> int:
    return main(["--index", str(idx), "--journal", str(journal), *argv])


def test_add_then_query_roundtrip(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc = tmp_path / "doc.txt"
    doc.write_text("alpha paragraph\n\nbeta paragraph about bridges")
    assert _run(idx, journal, "add", "doc-1", str(doc), "--at", "1.0") == 0
    capsys.readouterr()

    assert _run(idx, journal, "query", "bridges") == 0
    out = capsys.readouterr().out
    assert "doc-1" in out
    assert "beta paragraph" in out


def test_history_shows_superseded_versions(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc = tmp_path / "doc.txt"
    doc.write_text("version one")
    _run(idx, journal, "add", "d", str(doc), "--at", "1.0")
    doc.write_text("version two")
    _run(idx, journal, "add", "d", str(doc), "--at", "2.0")
    capsys.readouterr()

    payload = json.loads(idx.read_text())
    sha = next(iter(payload["chunks"]))
    assert _run(idx, journal, "history", sha) == 0
    out = capsys.readouterr().out
    assert "version" in out


def test_time_travel_query(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc = tmp_path / "doc.txt"
    doc.write_text("old fact alpha")
    _run(idx, journal, "add", "d", str(doc), "--at", "1.0")
    doc.write_text("new fact beta")
    _run(idx, journal, "add", "d", str(doc), "--at", "2.0")
    capsys.readouterr()

    assert _run(idx, journal, "query", "fact", "--at", "1.0") == 0
    assert "old fact" in capsys.readouterr().out


def test_audit_verify_detects_tampering(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc = tmp_path / "doc.txt"
    doc.write_text("audited content")
    _run(idx, journal, "add", "d", str(doc), "--at", "1.0")
    _run(idx, journal, "query", "audited")

    assert _run(idx, journal, "audit-verify") == 0
    assert "OK" in capsys.readouterr().out

    lines = journal.read_text().splitlines()
    entry = json.loads(lines[-1])
    entry["detail"]["query"] = "forged"
    lines[-1] = json.dumps(entry)
    journal.write_text("\n".join(lines) + "\n")

    # from_jsonl re-verifies the chain on load — a forged entry aborts.
    with pytest.raises(SystemExit):
        _run(idx, journal, "audit-verify")


def test_sync_directory(state, tmp_path, capsys) -> None:
    idx, journal = state
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "a.txt").write_text("first document alpha")
    (docs / "b.txt").write_text("second document beta")
    assert _run(idx, journal, "sync", str(docs)) == 0
    out = capsys.readouterr().out
    assert "seen" in out

    assert _run(idx, journal, "query", "alpha") == 0
    assert "a.txt" in capsys.readouterr().out or "alpha" in capsys.readouterr().out


def test_corrupt_snapshot_rejected(state) -> None:
    idx, journal = state
    idx.write_text('{"checksum": "deadbeef", "chunks": {}}')
    with pytest.raises(SystemExit):
        _run(idx, journal, "query", "x")


def test_missing_state_starts_empty(state, capsys) -> None:
    idx, journal = state
    assert _run(idx, journal, "query", "anything") == 0
    assert "no hits" in capsys.readouterr().out


def test_verify_command(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc = tmp_path / "d.txt"
    doc.write_text("content")
    _run(idx, journal, "add", "d", str(doc), "--at", "1.0")
    assert _run(idx, journal, "verify") == 0
    assert "checksum OK" in capsys.readouterr().out


def test_sync_accepts_archive_file(state, tmp_path, capsys) -> None:
    import zipfile

    idx, journal = state
    zp = tmp_path / "corpus.zip"
    with zipfile.ZipFile(zp, "w") as zf:
        zf.writestr("pack/a.txt", "archived alpha document")
        zf.writestr("pack/b.txt", "archived beta document")

    assert _run(idx, journal, "sync", str(zp)) == 0
    capsys.readouterr()
    assert _run(idx, journal, "query", "archived") == 0
    out = capsys.readouterr().out
    assert "archive:pack/a.txt" in out or "archived" in out


def test_docs_and_stats(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc_dir = tmp_path / "docs"
    doc_dir.mkdir()
    (doc_dir / "a.txt").write_text("alpha content")
    (doc_dir / "b.txt").write_text("beta content")
    _run(idx, journal, "sync", str(doc_dir), "--at", "1.0")
    (doc_dir / "b.txt").unlink()
    _run(idx, journal, "sync", str(doc_dir), "--at", "2.0")

    assert _run(idx, journal, "docs") == 0
    out = capsys.readouterr().out
    assert "fs:a.txt: 1 live chunks" in out
    assert "fs:b.txt: removed" in out

    assert _run(idx, journal, "stats") == 0
    out = capsys.readouterr().out
    assert out.startswith("docs=1")
    assert "audit_events=" in out


def test_json_output_stats_and_docs(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc_dir = tmp_path / "docs"
    doc_dir.mkdir()
    (doc_dir / "a.txt").write_text("alpha content")
    _run(idx, journal, "sync", str(doc_dir), "--at", "1.0")

    capsys.readouterr()
    argv = ["--index", str(idx), "--journal", str(journal), "--json"]
    assert main(argv + ["stats"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["docs"] == 1
    assert payload["audit_events"] >= 1

    assert main(argv + ["docs"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == [{"doc_id": "fs:a.txt", "live_chunks": 1}]

    assert main(argv + ["query", "alpha"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["query"] == "alpha"
    assert payload["hits"][0]["doc_id"] == "fs:a.txt"


def test_json_sync_report(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc_dir = tmp_path / "docs"
    doc_dir.mkdir()
    (doc_dir / "a.txt").write_text("alpha content")
    capsys.readouterr()
    argv = ["--index", str(idx), "--journal", str(journal), "--json"]
    assert main(argv + ["sync", str(doc_dir), "--at", "1.0"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["docs_seen"] == 1
    assert payload["chunks_added"] == 1


def test_diff_shows_chunk_changes(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc = tmp_path / "d.txt"
    doc.write_text("original paragraph one\n\noriginal paragraph two")
    _run(idx, journal, "add", "d", str(doc), "--at", "1.0")
    doc.write_text("original paragraph one\n\nrevised paragraph two")
    _run(idx, journal, "add", "d", str(doc), "--at", "2.0")

    capsys.readouterr()
    assert _run(idx, journal, "diff", "--from", "1.0", "--to", "2.0") == 0
    out = capsys.readouterr().out
    assert "d: +1/-1 chunks" in out
    assert "+ revised paragraph two" in out
    assert "- original paragraph two" in out

    # Unchanged time window shows nothing.
    assert _run(idx, journal, "diff", "--from", "0.0", "--to", "0.5") == 0
    assert "no changes" in capsys.readouterr().out


def test_compact_prunes_superseded_versions(state, tmp_path, capsys) -> None:
    idx, journal = state
    doc = tmp_path / "d.txt"
    doc.write_text("v1 text")
    _run(idx, journal, "add", "d", str(doc), "--at", "1.0")
    doc.write_text("v2 text")
    _run(idx, journal, "add", "d", str(doc), "--at", "2.0")

    capsys.readouterr()
    assert _run(idx, journal, "compact", "--before", "2.5") == 0
    assert "pruned" in capsys.readouterr().out

    # v1 history is gone: current queries still work, as-of before the
    # supersede no longer sees the pruned generation.
    assert _run(idx, journal, "query", "v2") == 0
    assert "v2 text" in capsys.readouterr().out
    assert _run(idx, journal, "query", "v1", "--at", "1.0") == 0
    assert "no hits" in capsys.readouterr().out
