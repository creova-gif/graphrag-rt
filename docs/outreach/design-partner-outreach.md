# Design Partner Outreach — Assets

Goal: 2–3 pilots per `docs/DESIGN_PARTNERS.md`. Everything below is a
draft — personalize before sending. Never claim traction we don't have.

## Channels, ranked

1. **GitHub (warmest).** Maintainers and contributors on adjacent OSS:
   agent-memory projects, RAG frameworks, compliance/regtech repos.
   Engagement = comment on a relevant issue or a targeted Discussion
   post, not a cold issue on someone's repo.
2. **Show HN.** One well-timed post; the tamper-evident audit journal +
   temporal queries are the differentiators worth leading with.
3. **Direct email** to eng leads at companies whose public surface
   implies the ICP shapes (policy docs that version, standards that
   amend, runbooks that churn).
4. **Niche communities:** MLOps/RAG Discords, LangChain and LlamaIndex
   forums — answer real reindexing/provenance questions, mention the
   project only where it genuinely fits.

## Draft 1 — cold email (eng lead, compliance-adjacent)

> Subject: retrieval audit trail
>
> Saw {company} ships {product} — products where a wrong citation costs
> a customer usually end up hand-rolling provenance on top of their
> vector store.
>
> We built an embeddable engine that makes provenance structural:
> paragraph-diff reindexing (edits don't trigger full rebuilds),
> retrieval that returns a witness path for why each chunk surfaced,
> and a hash-chained audit journal over every ingest and query.
>
> It's MIT-licensed and on PyPI (graphrag-rt). We're taking 2–3 design
> partners for a ~3-week pilot before freezing the 1.0 API — you'd get
> direct eng attention and a say in the API shape.
>
> Worth a look, or is retrieval provenance not a problem for you?

## Draft 2 — GitHub/community reply (reindexing pain)

> This exact problem (full reindex on every doc edit) is what we built
> graphrag-rt for — it diffs at paragraph granularity so edits only
> re-chunk what changed, and superseded versions stay queryable by
> time. MIT, `pip install graphrag-rt`. If your corpus also edits
> itself daily we'd love a pilot partner — details in the repo under
> docs/DESIGN_PARTNERS.md.

## Draft 3 — Show HN skeleton

> **Show HN: GraphRAG-RT – incremental graph-vector RAG with temporal
> queries and a tamper-evident audit journal**
>
> Embeddable Python engine for corpora that change. Edits re-index
> only the paragraphs that changed (~0.5ms p95 on the seeded bench);
> `retrieve(at=t)` answers as the corpus was at t; every answer carries
> a witness path and a hash-chained audit entry.
>
> Numbers are from the committed benchmark (seed=7, 20 queries):
> recall@5 0.95 hybrid vs 0.5 vector-only. Gate runs in CI.
> `pip install graphrag-rt`. Looking for design partners with live,
> self-editing corpora.

## Guardrails

- One CTA per message. Reply-first, not call-first.
- No fake urgency, no fabricated users, no "trusted by".
- Track sends/replies in the tracker; pilot asks go to Discussions.
