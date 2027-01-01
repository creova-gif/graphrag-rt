"""graphrag-rt command line interface.

Persistent state is two files, both integrity-checked on load:

- ``--index``   index snapshot JSON (``InMemoryIndex.dump`` + checksum)
- ``--journal`` audit journal JSONL (``AuditJournal.to_jsonl`` chain)

Commands:

- ``add    <doc-id> <file>``  ingest one document file (``--at`` stamps)
- ``sync   <dir>``            converge the index on a directory of documents
- ``query  <text>``           hybrid retrieve (``--top-k``, ``--at``,
                              ``--explain``, ``--channels``)
- ``history <sha256>``        full version timeline of one chunk
- ``diff --from/--to``        added/removed chunks between two times
- ``forget <doc-id>``         tombstone the doc's chunks (``--at`` stamps)
- ``compact --before``        destroy superseded history before a time
- ``docs``                    list indexed documents and live state
- ``stats``                   index and journal counters
- ``audit-verify``            verify the journal hash chain (exit 1 on break)
- ``verify``                  load the snapshot, verify its checksum
- ``acl <action>``            document ACLs — grant/revoke/assign/offboard
                              (requires the ``ee/`` governance layer)

Exit codes: 0 success, 1 error / broken chain, 2 usage (argparse).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import types
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING

from graphrag_rt import __version__
from graphrag_rt.audit import AuditJournal
from graphrag_rt.connectors import (
    ArchiveSource,
    DocumentSource,
    FilesystemSource,
    JsonlSource,
    sync_index,
)
from graphrag_rt.embeddings import (
    EmbeddingProvider,
    HashEmbedder,
    OpenAICompatibleEmbedder,
)
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import forget_document, ingest_document
from graphrag_rt.models import Chunk
from graphrag_rt.retrieve import ALL_CHANNELS, retrieve

if TYPE_CHECKING:
    from ee.acl import AclStore


def _load_index(path: Path) -> InMemoryIndex:
    if not path.exists():
        return InMemoryIndex()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return InMemoryIndex.load(payload)
    except (ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"error: index snapshot {path} failed integrity check: {exc}")


def _atomic_write(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` atomically: tmp file, fsync, rename.

    A crash mid-write must never leave a torn state file — the checksum
    is only meaningful if the last complete write survives.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _save_index(index: InMemoryIndex, path: Path) -> None:
    _atomic_write(path, json.dumps(index.dump(), sort_keys=True))


def _load_journal(path: Path) -> AuditJournal:
    if not path.exists():
        return AuditJournal()
    try:
        return AuditJournal.from_jsonl(path.read_text(encoding="utf-8"))
    except (ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"error: audit journal {path} failed chain check: {exc}")


def _save_journal(journal: AuditJournal, path: Path) -> None:
    _atomic_write(path, journal.to_jsonl())


def _emit_json(args: argparse.Namespace, obj: object) -> bool:
    if not args.json:
        return False
    print(json.dumps(obj, sort_keys=True))
    return True


def _embedder_for(args: argparse.Namespace) -> EmbeddingProvider:
    """Resolve the embedder. One index must stay on one embedder —
    mixing dims corrupts cosine retrieval."""
    if args.embedder == "openai":
        try:
            return OpenAICompatibleEmbedder.from_env()
        except ValueError as exc:
            raise SystemExit(f"error: {exc}")
    return HashEmbedder()


def _ee_acl() -> types.ModuleType:
    """Import ``ee.acl`` lazily — the open-core invariant requires core
    to work when ``ee/`` is absent, so this cannot be a top-level import
    (documented exception to the no-inline-imports rule)."""
    try:
        import ee.acl as mod
    except ImportError:
        raise SystemExit(
            "error: acl commands require the ee/ governance layer "
            "(available in the source repo, not the OSS wheel)"
        )
    return mod


def _acl_store(args: argparse.Namespace) -> tuple[AclStore, AuditJournal]:
    """Load (or start) the persisted ACL store at ``--acl``."""
    ee_acl = _ee_acl()
    journal = _load_journal(args.journal)
    path = Path(args.acl)
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            store = ee_acl.AclStore.from_dict(payload, journal=journal)
        except (ValueError, KeyError, TypeError) as exc:
            raise SystemExit(f"error: acl store {path} failed to load: {exc}")
    else:
        store = ee_acl.AclStore(journal=journal)
    return store, journal


def _cmd_add(args: argparse.Namespace) -> int:
    index = _load_index(args.index)
    journal = _load_journal(args.journal)
    text = Path(args.file).read_text(encoding="utf-8")
    at = args.at if args.at is not None else time.time()
    rep = ingest_document(index, _embedder_for(args), args.doc_id, text, at=at,
                          journal=journal)
    _save_index(index, args.index)
    _save_journal(journal, args.journal)
    if _emit_json(args, asdict(rep)):
        return 0
    print(
        f"ingested {args.doc_id}: +{rep.chunks_added} chunks, "
        f"{rep.chunks_reused} reused, {rep.chunks_superseded} superseded"
    )
    return 0


def _source_for(path: str) -> DocumentSource:
    p = Path(path)
    if p.is_file():
        if p.suffix == ".jsonl":
            return JsonlSource(p)
        return ArchiveSource(p)
    return FilesystemSource(p)


def _cmd_sync(args: argparse.Namespace) -> int:
    index = _load_index(args.index)
    journal = _load_journal(args.journal)
    report = sync_index(
        index,
        _embedder_for(args),
        _source_for(args.dir),
        at=args.at,
        journal=journal,
    )
    _save_index(index, args.index)
    _save_journal(journal, args.journal)
    if _emit_json(args, asdict(report)):
        return 0
    print(
        f"sync: {report.docs_seen} seen, {report.docs_changed} changed, "
        f"{report.docs_removed} removed, "
        f"+{report.chunks_added}/{report.chunks_superseded} chunks added/superseded"
    )
    for doc_id, err in report.errors:
        print(f"  error {doc_id}: {err}", file=sys.stderr)
    return 0


def _cmd_query(args: argparse.Namespace) -> int:
    index = _load_index(args.index)
    journal = _load_journal(args.journal)
    if args.principal:
        ee_acl = _ee_acl()
        store, journal = _acl_store(args)
        if not ee_acl.has_enterprise_license():
            print(
                "note: SORVEX_LICENSE_KEY unset — fail-closed, "
                f"{args.principal} sees nothing",
                file=sys.stderr,
            )
        index = ee_acl.acl_view(index, store, args.principal)
    channels = (
        tuple(args.channels.split(",")) if args.channels else ALL_CHANNELS
    )
    hits = retrieve(
        index,
        _embedder_for(args),
        args.text,
        top_k=args.top_k,
        at=args.at,
        channels=channels,
        explain=args.explain,
        expand=args.expand,
        journal=journal,
    )
    _save_journal(journal, args.journal)
    if _emit_json(
        args,
        {
            "query": args.text,
            "hits": [
                {
                    "rank": rank,
                    "doc_id": h.chunk.doc_id,
                    "sha256": h.chunk.sha256,
                    "score": h.score,
                    "channels": h.channels,
                    "text": h.chunk.text,
                    "witness_path": [
                        {"src": e.src, "dst": e.dst, "kind": str(e.kind)}
                        for e in h.witness_path
                    ],
                }
                for rank, h in enumerate(hits, 1)
            ],
        },
    ):
        return 0
    for rank, hit in enumerate(hits, 1):
        ch = {k: round(v, 4) for k, v in hit.channels.items() if v}
        print(f"{rank}. [{hit.chunk.doc_id}] score={hit.score:.4f} {ch}")
        print(f"   {hit.chunk.text[:160]}")
        for edge in hit.witness_path:
            print(f"   witness: {edge.src[:12]}→{edge.dst[:12]} {edge.kind}")
    if not hits:
        print("no hits")
    return 0


def _cmd_history(args: argparse.Namespace) -> int:
    index = _load_index(args.index)
    versions = index.chunk_versions(args.sha256)
    if not versions:
        print(f"no chunk {args.sha256}", file=sys.stderr)
        return 1
    if _emit_json(
        args,
        [
            {
                "sha256": c.sha256,
                "valid_from": c.valid_from,
                "valid_to": c.valid_to,
                "text": c.text,
            }
            for c in versions
        ],
    ):
        return 0
    for c in versions:
        to = "live" if c.valid_to is None else f"superseded@{c.valid_to}"
        print(f"{c.sha256[:16]} from={c.valid_from} {to}: {c.text[:100]}")
    return 0


def _cmd_docs(args: argparse.Namespace) -> int:
    index = _load_index(args.index)
    live_chunk_ids = {c.sha256 for c in index.chunks()}
    if _emit_json(
        args,
        [
            {
                "doc_id": d,
                "live_chunks": sum(
                    1 for c in index.doc_membership(d) if c in live_chunk_ids
                ),
            }
            for d in sorted(index.doc_ids())
        ],
    ):
        return 0
    for doc_id in sorted(index.doc_ids()):
        membership = index.doc_membership(doc_id)
        live = sum(1 for cid in membership if cid in live_chunk_ids)
        state = f"{live} live chunks" if live else "removed"
        print(f"{doc_id}: {state}")
    return 0


def _cmd_stats(args: argparse.Namespace) -> int:
    index = _load_index(args.index)
    journal = _load_journal(args.journal)
    docs = sum(1 for d in index.doc_ids() if index.doc_membership(d))
    if _emit_json(
        args,
        {
            "docs": docs,
            "chunks": len(index.chunks()),
            "edges": len(index.edges()),
            "audit_events": len(journal.events()),
        },
    ):
        return 0
    print(
        f"docs={docs} chunks={len(index.chunks())} edges={len(index.edges())} "
        f"audit_events={len(journal.events())}"
    )
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    index = _load_index(args.index)
    before = {c.sha256: c for c in index.chunks(at=args.from_at)}
    after = {c.sha256: c for c in index.chunks(at=args.to_at)}
    added = {cid: after[cid] for cid in after.keys() - before.keys()}
    removed = {cid: before[cid] for cid in before.keys() - after.keys()}

    per_doc: dict[str, dict[str, list[Chunk]]] = {}

    def _bucket(cid: str, chunk: Chunk, key: str) -> None:
        docs = index.referring_docs(cid) or {chunk.doc_id}
        for d in docs:
            if args.doc and d != args.doc:
                continue
            per_doc.setdefault(d, {"added": [], "removed": []})[key].append(
                chunk
            )

    for cid, chunk in sorted(added.items()):
        _bucket(cid, chunk, "added")
    for cid, chunk in sorted(removed.items()):
        _bucket(cid, chunk, "removed")

    if _emit_json(
        args,
        {
            "from": args.from_at,
            "to": args.to_at,
            "docs": [
                {
                    "doc_id": d,
                    "added": [
                        {"sha256": c.sha256, "text": c.text}
                        for c in v["added"]
                    ],
                    "removed": [
                        {"sha256": c.sha256, "text": c.text}
                        for c in v["removed"]
                    ],
                }
                for d, v in sorted(per_doc.items())
            ],
        },
    ):
        return 0
    if not per_doc:
        print("no changes")
        return 0
    print(f"diff {args.from_at} -> {args.to_at}")
    for doc_id, v in sorted(per_doc.items()):
        print(f"{doc_id}: +{len(v['added'])}/-{len(v['removed'])} chunks")
        for c in v["added"]:
            print(f"  + {c.text[:120]}")
        for c in v["removed"]:
            print(f"  - {c.text[:120]}")
    return 0


def _cmd_forget(args: argparse.Namespace) -> int:
    index = _load_index(args.index)
    journal = _load_journal(args.journal)
    at = args.at if args.at is not None else time.time()
    removed = forget_document(index, args.doc_id, at=at, journal=journal)
    _save_index(index, args.index)
    _save_journal(journal, args.journal)
    if _emit_json(args, {"doc_id": args.doc_id, "superseded": removed}):
        return 0
    print(f"forgot {args.doc_id}: {removed} chunks superseded at {at}")
    return 0


def _cmd_compact(args: argparse.Namespace) -> int:
    index = _load_index(args.index)
    journal = _load_journal(args.journal)
    removed = index.compact(args.before)
    journal.record(
        "compact", args.before, {"pruned_versions": str(removed)}
    )
    _save_index(index, args.index)
    _save_journal(journal, args.journal)
    if _emit_json(args, {"pruned_versions": removed}):
        return 0
    print(f"compact: pruned {removed} superseded versions before {args.before}")
    return 0


def _cmd_audit_verify(args: argparse.Namespace) -> int:
    journal = _load_journal(args.journal)
    if journal.verify():
        if _emit_json(args, {"ok": True}):
            return 0
        print("audit chain OK")
        return 0
    print("audit chain BROKEN", file=sys.stderr)
    return 1


def _cmd_verify(args: argparse.Namespace) -> int:
    _load_index(args.index)  # raises SystemExit on checksum mismatch
    if _emit_json(args, {"ok": True}):
        return 0
    print("snapshot checksum OK")
    return 0


def _cmd_acl(args: argparse.Namespace) -> int:
    store, journal = _acl_store(args)
    path = Path(args.acl)

    def _need(*names: str) -> list[str]:
        vals = [args.subject, args.object]
        if any(v is None for v in vals[: len(names)]):
            raise SystemExit(
                f"error: acl {args.action} requires "
                + " and ".join(names)
            )
        return vals[: len(names)]

    match args.action:
        case "grant":
            p, d = _need("PRINCIPAL", "DOC")
            store.grant(p, d)
        case "revoke":
            p, d = _need("PRINCIPAL", "DOC")
            store.revoke(p, d)
        case "assign":
            p, r = _need("PRINCIPAL", "ROLE")
            store.assign(p, r)
        case "unassign":
            p, r = _need("PRINCIPAL", "ROLE")
            store.unassign(p, r)
        case "grant-role":
            r, d = _need("ROLE", "DOC")
            store.grant_role(r, d)
        case "revoke-role":
            r, d = _need("ROLE", "DOC")
            store.revoke_role(r, d)
        case "offboard":
            (p,) = _need("PRINCIPAL")
            store.remove_principal(p)
        case "show":
            data = store.to_dict()
            if args.subject:
                data = {
                    "grants": {
                        args.subject: data["grants"].get(args.subject, [])
                    },
                    "roles": {
                        args.subject: data["roles"].get(args.subject, [])
                    },
                    "role_grants": data["role_grants"],
                }
            if _emit_json(args, data):
                return 0
            for p, docs in sorted(data["grants"].items()):
                for d in docs:
                    print(f"grant {p} {d}")
            for p, roles in sorted(data["roles"].items()):
                for r in roles:
                    print(f"assign {p} {r}")
            for r, docs in sorted(data["role_grants"].items()):
                for d in docs:
                    print(f"grant-role {r} {d}")
            return 0

    _atomic_write(path, json.dumps(store.to_dict(), sort_keys=True))
    _save_journal(journal, args.journal)
    if _emit_json(args, {"ok": True, "action": args.action,
                         "subject": args.subject, "object": args.object}):
        return 0
    rest = f" {args.object}" if args.object else ""
    print(f"acl {args.action} {args.subject}{rest} — journaled")
    return 0


def _banner(as_json: bool = False) -> str:
    """Welcome screen for bare ``graphrag-rt`` — brand law: name stays
    lowercase, verdigris accent lives in the top-right cell only."""
    if as_json:
        return json.dumps({"name": "graphrag-rt", "version": __version__,
                           "help": "graphrag-rt --help"})
    color = sys.stdout.isatty() and "NO_COLOR" not in os.environ
    ink = "\033[1m" if color else ""
    ver = "\033[38;5;71m" if color else ""
    lite = "\033[38;5;255m" if color else ""
    dim = "\033[2m" if color else ""
    rst = "\033[0m" if color else ""
    bl_cell = f"{lite}██{rst}" if color else "\u2591\u2591"
    return (
        f" {ink}██{rst} {ver}██{rst}   {ink}graphrag-rt{rst} {__version__}\n"
        f" {bl_cell} {ink}██{rst}   {dim}retrieval that keeps the edges intact{rst}\n"
        "\n"
        "  sync DIR              converge a directory into the index\n"
        "  add DOC FILE          ingest one document\n"
        '  query TEXT            hybrid retrieve (--explain, --top-k, --at)\n'
        "  docs · stats          inspect the index and journal\n"
        "  diff · history        what changed; one chunk's timeline\n"
        "  forget · compact      erasure path: tombstone, then destroy\n"
        "  verify · audit-verify integrity-check both state files\n"
        "  acl                   document ACLs (ee)\n"
        "\n"
        f"  {dim}graphrag-rt --help    full command reference{rst}\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="graphrag-rt", description=__doc__.splitlines()[0]
    )
    parser.add_argument("--index", type=Path,
                        default=Path(os.environ.get("GRAPHRAG_INDEX", "index.snapshot.json")),
                        help="index snapshot path (default: GRAPHRAG_INDEX or index.snapshot.json)")
    parser.add_argument("--journal", type=Path,
                        default=Path(os.environ.get("GRAPHRAG_JOURNAL", "audit.jsonl")),
                        help="audit journal path (default: GRAPHRAG_JOURNAL or audit.jsonl)")
    parser.add_argument("--json", action="store_true",
                        help="emit machine-readable JSON instead of text")
    parser.add_argument(
        "--embedder",
        choices=["hash", "openai"],
        default=os.environ.get("GRAPHRAG_EMBEDDER", "hash"),
        help="embedding provider (default: GRAPHRAG_EMBEDDER or 'hash'; "
        "'openai' = any OpenAI-compatible /embeddings API via OPENAI_API_KEY "
        "+ optional OPENAI_BASE_URL). One index must keep one embedder.",
    )
    parser.add_argument(
        "--acl",
        type=Path,
        default=Path(os.environ.get("GRAPHRAG_ACL", "acl.json")),
        help="ACL store path (default: GRAPHRAG_ACL or acl.json)",
    )
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("add", help="ingest a single document file")
    p.add_argument("doc_id")
    p.add_argument("file")
    p.add_argument("--at", type=float, default=None)
    p.set_defaults(func=_cmd_add)

    p = sub.add_parser("sync", help="converge the index on a directory")
    p.add_argument("dir")
    p.add_argument("--at", type=float, default=None)
    p.set_defaults(func=_cmd_sync)

    p = sub.add_parser("query", help="hybrid retrieve")
    p.add_argument("text")
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--at", type=float, default=None)
    p.add_argument("--channels", default=None,
                   help="comma-separated: bm25,cosine,graph")
    p.add_argument("--explain", action="store_true",
                   help="print witness paths for graph-carried hits")
    p.add_argument("--expand", action="store_true",
                   help="expand query terms over suffix variants (bm25 only)")
    p.add_argument("--principal", default=None,
                   help="enforce document ACLs for this principal (ee)")
    p.set_defaults(func=_cmd_query)

    p = sub.add_parser("acl",
                       help="document ACLs (ee): grant/revoke/assign/offboard")
    p.add_argument(
        "action",
        choices=[
            "grant", "revoke", "assign", "unassign",
            "grant-role", "revoke-role", "offboard", "show",
        ],
    )
    p.add_argument("subject", nargs="?", default=None,
                   help="principal, or role for grant-role/revoke-role")
    p.add_argument("object", nargs="?", default=None,
                   help="doc_id, or role for assign/unassign")
    p.set_defaults(func=_cmd_acl)

    p = sub.add_parser("diff", help="chunk changes between two timestamps")
    p.add_argument("--from", dest="from_at", type=float, required=True)
    p.add_argument("--to", dest="to_at", type=float, default=None)
    p.add_argument("--doc", default=None, help="restrict to one doc_id")
    p.set_defaults(func=_cmd_diff)

    p = sub.add_parser("forget", help="tombstone all of a document's chunks")
    p.add_argument("doc_id")
    p.add_argument("--at", type=float, default=None)
    p.set_defaults(func=_cmd_forget)

    p = sub.add_parser("compact",
                       help="drop versions superseded before a timestamp")
    p.add_argument("--before", type=float, required=True)
    p.set_defaults(func=_cmd_compact)

    p = sub.add_parser("history", help="version timeline of one chunk sha256")
    p.add_argument("sha256")
    p.set_defaults(func=_cmd_history)

    sub.add_parser("docs", help="list indexed documents and live state").set_defaults(func=_cmd_docs)
    sub.add_parser("stats", help="index and journal counters").set_defaults(func=_cmd_stats)

    sub.add_parser("audit-verify", help="verify the journal hash chain").set_defaults(func=_cmd_audit_verify)
    sub.add_parser("verify", help="verify the snapshot checksum").set_defaults(func=_cmd_verify)

    args = parser.parse_args(argv)
    if args.command is None:
        print(_banner(as_json=args.json), end="")
        return 0
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
