"""ee/ ACL leak tests. Skips cleanly when ee/ is deleted (core invariant)."""
import pytest

ee_acl = pytest.importorskip("ee.acl", reason="ee/ not installed")

from graphrag_rt.embeddings import HashEmbedder
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import ingest_document
from graphrag_rt.retrieve import retrieve

_LICENSE = "svx_ent_" + "x" * 20


@pytest.fixture()
def licensed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SORVEX_LICENSE_KEY", _LICENSE)


def _corpus() -> tuple[InMemoryIndex, HashEmbedder]:
    idx, emb = InMemoryIndex(), HashEmbedder()
    ingest_document(
        idx,
        emb,
        "public",
        "the cafeteria menu lists quinoa bowls\n\n"
        "parking validation ends at five pm",
        at=1.0,
    )
    ingest_document(
        idx,
        emb,
        "secret",
        "project nightingale acquisition closes friday\n\n"
        "nightingale valuation stays confidential",
        at=1.0,
    )
    return idx, emb


@pytest.mark.usefixtures("licensed")
def test_unauthorized_chunks_never_ranked_even_when_they_outrank() -> None:
    """Adversarial: the restricted chunk matches every query term and
    would top all channels — it must still be invisible."""
    idx, emb = _corpus()
    store = ee_acl.AclStore({"analyst": ["public"]})
    view = ee_acl.acl_view(idx, store, "analyst")
    hits = retrieve(view, emb, "project nightingale acquisition", top_k=10)
    leaked = [h for h in hits if "nightingale" in h.chunk.text]
    assert leaked == []
    assert all("nightingale" not in h.chunk.text for h in hits)


@pytest.mark.usefixtures("licensed")
def test_allowed_docs_retrieve_normally() -> None:
    idx, emb = _corpus()
    store = ee_acl.AclStore({"analyst": ["public"]})
    view = ee_acl.acl_view(idx, store, "analyst")
    hits = retrieve(view, emb, "cafeteria quinoa menu", top_k=3)
    assert hits and "quinoa" in hits[0].chunk.text


@pytest.mark.usefixtures("licensed")
def test_principal_with_no_grants_sees_nothing() -> None:
    idx, emb = _corpus()
    store = ee_acl.AclStore()
    view = ee_acl.acl_view(idx, store, "ghost")
    assert retrieve(view, emb, "nightingale", top_k=10) == []


def test_unlicensed_denies_all(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SORVEX_LICENSE_KEY", raising=False)
    idx, emb = _corpus()
    store = ee_acl.AclStore({"admin": ["public", "secret"]})
    view = ee_acl.acl_view(idx, store, "admin")
    assert retrieve(view, emb, "nightingale", top_k=10) == []


@pytest.mark.usefixtures("licensed")
def test_graph_channel_cannot_walk_into_restricted_chunks() -> None:
    idx, emb = InMemoryIndex(), HashEmbedder()
    ingest_document(
        idx,
        emb,
        "public",
        "opennode alpha connects to relaynode through the mesh\n\n"
        "relaynode forwards toward targetnode",
        at=1.0,
    )
    # Restricted chunk shares a rare token with an allowed chunk, so a raw
    # graph walk would reach it. The filtered edge view must sever that.
    ingest_document(
        idx,
        emb,
        "secret",
        "targetnode terminates into nightingale vault records",
        at=1.0,
    )
    store = ee_acl.AclStore({"analyst": ["public"]})
    view = ee_acl.acl_view(idx, store, "analyst")
    hits = retrieve(view, emb, "opennode alpha", top_k=10)
    assert all("nightingale" not in h.chunk.text for h in hits)


@pytest.mark.usefixtures("licensed")
def test_shared_paragraph_allowed_via_allowed_doc() -> None:
    idx, emb = InMemoryIndex(), HashEmbedder()
    ingest_document(idx, emb, "A", "shared paragraph body\n\nA private", at=1.0)
    ingest_document(idx, emb, "B", "shared paragraph body", at=1.0)
    store = ee_acl.AclStore({"analyst": ["B"]})
    view = ee_acl.acl_view(idx, store, "analyst")
    hits = retrieve(view, emb, "shared paragraph body", top_k=5)
    assert any("shared paragraph" in h.chunk.text for h in hits)
    assert all("A private" not in h.chunk.text for h in hits)


@pytest.mark.usefixtures("licensed")
@pytest.mark.usefixtures("licensed")
def test_role_grants_reach_principal() -> None:
    idx, emb = _corpus()
    store = ee_acl.AclStore(
        roles={"analyst": ["readers"]},
        role_grants={"readers": ["secret"]},
    )
    view = ee_acl.acl_view(idx, store, "analyst")
    hits = retrieve(view, emb, "nightingale", top_k=5)
    assert any("secret" in h.chunk.doc_id for h in hits)


@pytest.mark.usefixtures("licensed")
def test_role_and_direct_grants_union() -> None:
    store = ee_acl.AclStore(
        {"analyst": ["public"]},
        roles={"analyst": ["execs"]},
        role_grants={"execs": ["secret"]},
    )
    assert store.allowed_docs("analyst") == {"public", "secret"}


@pytest.mark.usefixtures("licensed")
def test_unassign_drops_role_access() -> None:
    store = ee_acl.AclStore()
    store.assign("analyst", "readers")
    store.grant_role("readers", "secret")
    assert store.allowed_docs("analyst") == {"secret"}
    store.unassign("analyst", "readers")
    assert store.allowed_docs("analyst") == frozenset()


@pytest.mark.usefixtures("licensed")
def test_revoke_role_drops_access() -> None:
    store = ee_acl.AclStore(
        roles={"a": ["r"]}, role_grants={"r": ["d1", "d2"]}
    )
    store.revoke_role("r", "d1")
    assert store.allowed_docs("a") == {"d2"}


def test_roles_fail_closed_without_license(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SORVEX_LICENSE_KEY", raising=False)
    store = ee_acl.AclStore(
        roles={"a": ["r"]}, role_grants={"r": ["d"]}
    )
    assert store.allowed_docs("a") == frozenset()


def test_acl_applies_to_as_of_queries() -> None:
    idx, emb = InMemoryIndex(), HashEmbedder()
    ingest_document(idx, emb, "secret", "nightingale draft one", at=1.0)
    ingest_document(idx, emb, "secret", "nightingale draft two", at=2.0)
    store = ee_acl.AclStore({"analyst": ["public"]})
    view = ee_acl.acl_view(idx, store, "analyst")
    assert retrieve(view, emb, "nightingale", top_k=10, at=1.5) == []


@pytest.mark.usefixtures("licensed")
def test_history_restricted_like_reads() -> None:
    idx, _emb = _corpus()
    store = ee_acl.AclStore({"analyst": ["public"]})
    view = ee_acl.acl_view(idx, store, "analyst")
    secret_ids = {c.sha256 for c in idx.chunks() if c.doc_id == "secret"}
    assert all(view.chunk_versions(cid) == () for cid in secret_ids)
    public_ids = {c.sha256 for c in idx.chunks() if c.doc_id == "public"}
    assert all(view.chunk_versions(cid) for cid in public_ids)
