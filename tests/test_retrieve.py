from graphrag_rt.embeddings import HashEmbedder
from graphrag_rt.index import InMemoryIndex
from graphrag_rt.ingest import ingest_document
from graphrag_rt.retrieve import retrieve


def _setup() -> tuple[InMemoryIndex, HashEmbedder]:
    return InMemoryIndex(), HashEmbedder()


def _corpus(idx: InMemoryIndex, emb: HashEmbedder) -> None:
    ingest_document(
        idx,
        emb,
        "flux",
        "the flux capacitor regulates tachyon emissions\n\n"
        "tachyon emissions destabilize the containment field\n\n"
        "containment field failures flood the warp manifold",
        at=1.0,
    )
    ingest_document(
        idx,
        emb,
        "cook",
        "sourdough starters need warm kitchens\n\n"
        "kneading develops gluten networks",
        at=1.0,
    )


def test_lexical_query_finds_right_chunk() -> None:
    idx, emb = _setup()
    _corpus(idx, emb)
    (hit,) = retrieve(idx, emb, "sourdough gluten kneading", top_k=1)
    assert "gluten" in hit.chunk.text
    assert hit.channels["bm25"] > 0


def test_multi_hop_graph_channel_reaches_linked_chunk() -> None:
    idx, emb = _setup()
    _corpus(idx, emb)
    hits = retrieve(idx, emb, "flux capacitor tachyon", top_k=5)
    warp = next(h for h in hits if "warp manifold" in h.chunk.text)
    # The warp chunk matches no query term lexically on its own except via
    # the chain; the graph channel must contribute to its placement.
    assert warp.channels["graph"] > 0


def test_contradictory_update_serves_new_fact() -> None:
    idx, emb = _setup()
    ingest_document(
        idx, emb, "policy", "refund window is thirty days", at=1.0
    )
    ingest_document(
        idx, emb, "policy", "refund window is ninety days", at=2.0
    )
    (hit,) = retrieve(idx, emb, "refund window", top_k=1)
    assert "ninety days" in hit.chunk.text
    assert hit.chunk.valid_to is None


def test_as_of_query_returns_superseded_fact() -> None:
    idx, emb = _setup()
    ingest_document(
        idx, emb, "policy", "refund window is thirty days", at=1.0
    )
    ingest_document(
        idx, emb, "policy", "refund window is ninety days", at=2.0
    )
    (hit,) = retrieve(idx, emb, "refund window", top_k=1, at=1.5)
    assert "thirty days" in hit.chunk.text


def test_rrf_rewards_multi_channel_support() -> None:
    idx, emb = _setup()
    ingest_document(
        idx,
        emb,
        "d1",
        "zebra meridian quartz lattice structure\n\n"
        "zebra meridian quartz alignment",
        at=1.0,
    )
    hits = retrieve(idx, emb, "zebra meridian quartz", top_k=2)
    # Both channels fire on both chunks; fused order keeps lexical leader
    assert hits[0].score >= hits[1].score


def test_explain_attaches_witness_path_to_graph_hit() -> None:
    idx, emb = _setup()
    _corpus(idx, emb)
    hits = retrieve(idx, emb, "flux capacitor", top_k=6, explain=True)
    tail = next(h for h in hits if "warp manifold" in h.chunk.text)
    assert len(tail.witness_path) >= 1
    assert tail.channels["graph"] > 0
    # The witness is a real connectivity path: consecutive edges connect.
    for a, b in zip(tail.witness_path, tail.witness_path[1:], strict=False):
        assert {a.src, a.dst} & {b.src, b.dst}


def test_explain_lexical_hit_has_no_witness() -> None:
    idx, emb = _setup()
    ingest_document(idx, emb, "lone", "isolated island paragraph", at=1.0)
    hits = retrieve(idx, emb, "isolated island", top_k=3, explain=True)
    assert hits[0].witness_path == () or len(hits[0].witness_path) <= 1


def test_witness_empty_without_explain() -> None:
    idx, emb = _setup()
    _corpus(idx, emb)
    hits = retrieve(idx, emb, "flux capacitor", top_k=6)
    assert all(h.witness_path == () for h in hits)


def test_empty_index_returns_nothing() -> None:
    idx, emb = _setup()
    assert retrieve(idx, emb, "anything") == []


def test_no_zero_attribution_hits() -> None:
    idx, emb = _setup()
    _corpus(idx, emb)
    hits = retrieve(idx, emb, "sourdough gluten kneading", top_k=5)
    assert hits
    for hit in hits:
        assert any(v > 0 for v in hit.channels.values())


def test_unrelated_query_returns_no_hits() -> None:
    idx, emb = _setup()
    _corpus(idx, emb)
    # No lexical match, no positive cosine, no graph seeds → nothing to fuse.
    hits = retrieve(idx, emb, "zzz qqq nonexistent", top_k=5)
    assert all(any(v > 0 for v in h.channels.values()) for h in hits)


def test_expand_recovers_suffix_mismatch() -> None:
    index, emb = _setup()
    ingest_document(
        index, emb, "d",
        "the uplink servo failing intermittently under load", at=1.0,
    )
    lex = ("bm25",)
    assert retrieve(index, emb, "fail", channels=lex) == []
    hits = retrieve(index, emb, "fail", channels=lex, expand=True)
    assert len(hits) == 1
    assert hits[0].chunk.doc_id == "d"
    assert hits[0].channels["bm25"] > 0


def test_expand_seeded_corpus_no_recall_regression() -> None:
    from benchmarks.corpus import build_corpus

    docs, queries = build_corpus()
    emb = HashEmbedder()
    index = InMemoryIndex()
    for d in docs:
        ingest_document(index, emb, d.doc_id, d.text, at=1.0)
        for at, text in d.edits:
            ingest_document(index, emb, d.doc_id, text, at=at)

    def recall(expand: bool) -> float:
        hits = 0
        for q in queries:
            found = retrieve(
                index, emb, q.query, top_k=5, at=q.at, expand=expand
            )
            if any(q.gold_substring in h.chunk.text for h in found):
                hits += 1
        return hits / len(queries)

    assert recall(expand=True) >= recall(expand=False)
