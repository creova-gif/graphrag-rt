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


def test_forget_tombstones_doc_and_shared_chunks_survive(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    state = tmp_path / "idx.json"
    journal = tmp_path / "audit.jsonl"
    shared = "shared paragraph about caches"
    (tmp_path / "a.txt").write_text(f"{shared}\n\nalpine marmot text")
    (tmp_path / "b.txt").write_text(f"{shared}\n\nbirch swallow text")
    assert _run(state, journal, "add", "a", str(tmp_path / "a.txt"), "--at", "1.0") == 0
    assert _run(state, journal, "add", "b", str(tmp_path / "b.txt"), "--at", "1.0") == 0
    capsys.readouterr()

    assert _run(state, journal, "forget", "a", "--at", "2.0") == 0
    assert "1 chunks superseded" in capsys.readouterr().out

    # Present: doc a is gone, doc b keeps the shared paragraph live.
    assert _run(state, journal, "query", "alpine", "--channels", "bm25") == 0
    assert "no hits" in capsys.readouterr().out
    assert _run(state, journal, "query", "caches", "--channels", "bm25") == 0
    assert "shared paragraph about caches" in capsys.readouterr().out
    # Past: the doc's chunks are still visible before the tombstone.
    assert _run(state, journal, "query", "alpine", "--at", "1.5",
                "--channels", "bm25") == 0
    assert "alpine marmot text" in capsys.readouterr().out
    # And the erasure pair works: compact destroys the history entirely.
    assert _run(state, journal, "compact", "--before", "2.0") == 0
    capsys.readouterr()
    assert _run(state, journal, "query", "alpine", "--at", "1.5",
                "--channels", "bm25") == 0
    assert "no hits" in capsys.readouterr().out


def test_forget_unknown_doc_is_noop(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    state = tmp_path / "idx.json"
    journal = tmp_path / "audit.jsonl"
    assert _run(state, journal, "forget", "missing") == 0
    assert "0 chunks superseded" in capsys.readouterr().out


def test_state_saves_are_atomic_and_leave_no_tmp(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    state = tmp_path / "idx.json"
    journal = tmp_path / "audit.jsonl"
    doc = tmp_path / "d.txt"
    doc.write_text("atomic write text")
    assert _run(state, journal, "add", "d", str(doc)) == 0
    capsys.readouterr()
    # Both state files exist, no torn tmp files linger, and both verify.
    assert not list(tmp_path.glob("*.tmp"))
    assert _run(state, journal, "verify") == 0
    assert _run(state, journal, "audit-verify") == 0
    capsys.readouterr()
    # A second write replaces cleanly rather than appending or corrupting.
    doc.write_text("atomic write text v2")
    assert _run(state, journal, "add", "d", str(doc)) == 0
    assert _run(state, journal, "verify") == 0
    assert "checksum OK" in capsys.readouterr().out
    assert not list(tmp_path.glob("*.tmp"))


def test_bare_invocation_prints_brand_banner(capsys):
    from graphrag_rt.cli import main as bare_main
    assert bare_main([]) == 0
    out = capsys.readouterr().out
    assert "graphrag-rt" in out
    assert "retrieval that keeps the edges intact" in out
    assert "\u2591\u2591" in out  # lattice mark, plain-text fallback
    assert "\033[" not in out  # no ANSI when not a TTY


def test_bare_invocation_json(capsys):
    from graphrag_rt.cli import main as bare_main
    assert bare_main(["--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["name"] == "graphrag-rt"
    assert "version" in out


def test_state_paths_from_env(tmp_path, monkeypatch):
    idx = tmp_path / "env-index.json"
    journal = tmp_path / "env-audit.jsonl"
    monkeypatch.setenv("GRAPHRAG_INDEX", str(idx))
    monkeypatch.setenv("GRAPHRAG_JOURNAL", str(journal))
    doc = tmp_path / "d.txt"
    doc.write_text("env-path coverage doc")
    assert main(["add", "d1", str(doc), "--at", "1.0"]) == 0
    assert idx.exists() and journal.exists()


def test_cli_arg_overrides_env(tmp_path, monkeypatch):
    env_idx = tmp_path / "env-index.json"
    monkeypatch.setenv("GRAPHRAG_INDEX", str(env_idx))
    monkeypatch.setenv("GRAPHRAG_JOURNAL", str(tmp_path / "env-audit.jsonl"))
    arg_idx = tmp_path / "arg-index.json"
    arg_jrn = tmp_path / "arg-audit.jsonl"
    doc = tmp_path / "d.txt"
    doc.write_text("arg override doc")
    argv = ["--index", str(arg_idx), "--journal", str(arg_jrn)]
    assert main([*argv, "add", "d1", str(doc), "--at", "1.0"]) == 0
    assert arg_idx.exists() and arg_jrn.exists()
    assert not env_idx.exists()


def _run_acl(idx: Path, journal: Path, acl: Path, *argv: str) -> int:
    return main(
        ["--index", str(idx), "--journal", str(journal), "--acl", str(acl), *argv]
    )


def test_sync_jsonl_manifest(tmp_path, capsys) -> None:
    idx = tmp_path / "i.json"
    journal = tmp_path / "j.jsonl"
    manifest = tmp_path / "export.jsonl"
    manifest.write_text(
        '{"id": "t1", "text": "refund dispute runbook for chargebacks"}\n'
        '{"id": "t2", "text": "unrelated deploy notes"}\n'
    )
    assert _run(idx, journal, "sync", str(manifest)) == 0
    out = capsys.readouterr().out
    assert "2 seen" in out
    assert _run(idx, journal, "query", "dispute") == 0
    assert "jsonl:t1" in capsys.readouterr().out


def test_embedder_openai_without_key_errors(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    idx = tmp_path / "i.json"
    journal = tmp_path / "j.jsonl"
    with pytest.raises(SystemExit, match="api_key"):
        main(
            [
                "--index", str(idx), "--journal", str(journal),
                "--embedder", "openai", "query", "x",
            ]
        )


def test_acl_grant_show_offboard(tmp_path, capsys) -> None:
    pytest.importorskip("ee.acl")
    idx = tmp_path / "i.json"
    journal = tmp_path / "j.jsonl"
    acl = tmp_path / "acl.json"

    assert _run_acl(idx, journal, acl, "acl", "grant", "alice", "fs:d") == 0
    assert _run_acl(idx, journal, acl, "acl", "show") == 0
    out = capsys.readouterr().out
    assert "grant alice fs:d" in out

    # store persisted + journaled
    assert json.loads(acl.read_text())["grants"]["alice"] == ["fs:d"]
    assert "acl.grant" in journal.read_text()

    assert _run_acl(idx, journal, acl, "acl", "offboard", "alice") == 0
    capsys.readouterr()
    assert _run_acl(idx, journal, acl, "--json", "acl", "show") == 0
    data = json.loads(capsys.readouterr().out)
    assert data["grants"] == {}
    assert "acl.offboard" in journal.read_text()


def test_acl_role_grant_flow(tmp_path, capsys) -> None:
    pytest.importorskip("ee.acl")
    idx = tmp_path / "i.json"
    journal = tmp_path / "j.jsonl"
    acl = tmp_path / "acl.json"

    assert _run_acl(idx, journal, acl, "acl", "grant-role", "readers", "fs:a") == 0
    assert _run_acl(idx, journal, acl, "acl", "assign", "bob", "readers") == 0
    capsys.readouterr()
    assert _run_acl(idx, journal, acl, "--json", "acl", "show", "bob") == 0
    data = json.loads(capsys.readouterr().out)
    assert data["roles"]["bob"] == ["readers"]
    assert data["role_grants"]["readers"] == ["fs:a"]


def test_query_principal_unlicensed_denies_all(
    tmp_path, monkeypatch, capsys
) -> None:
    pytest.importorskip("ee.acl")
    monkeypatch.delenv("SORVEX_LICENSE_KEY", raising=False)
    idx = tmp_path / "i.json"
    journal = tmp_path / "j.jsonl"
    acl = tmp_path / "acl.json"
    doc = tmp_path / "d.txt"
    doc.write_text("alpha beacon paragraph")
    _run(idx, journal, "add", "fs:d", str(doc), "--at", "1.0")
    capsys.readouterr()

    assert _run_acl(idx, journal, acl, "acl", "grant", "alice", "fs:d") == 0
    capsys.readouterr()
    assert _run_acl(idx, journal, acl, "query", "beacon", "--principal", "alice") == 0
    captured = capsys.readouterr()
    assert "no hits" in captured.out
    assert "fail-closed" in captured.err


def test_query_principal_licensed_restricts(
    tmp_path, monkeypatch, capsys
) -> None:
    pytest.importorskip("ee.acl")
    monkeypatch.setenv("SORVEX_LICENSE_KEY", "svx_ent_" + "x" * 16)
    idx = tmp_path / "i.json"
    journal = tmp_path / "j.jsonl"
    acl = tmp_path / "acl.json"
    for name, text in [("a.txt", "alpha beacon a"), ("b.txt", "alpha beacon b")]:
        (tmp_path / name).write_text(text)
    _run(idx, journal, "add", "fs:a", str(tmp_path / "a.txt"), "--at", "1.0")
    _run(idx, journal, "add", "fs:b", str(tmp_path / "b.txt"), "--at", "2.0")
    _run_acl(idx, journal, acl, "acl", "grant", "alice", "fs:a")
    capsys.readouterr()

    assert _run_acl(idx, journal, acl, "query", "beacon", "--principal", "alice") == 0
    out = capsys.readouterr().out
    assert "fs:a" in out and "fs:b" not in out
