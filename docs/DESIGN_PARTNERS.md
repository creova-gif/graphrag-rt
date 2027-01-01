# Design Partner Program

graphrag-rt is looking for 2–3 design partners to validate it against a
real corpus before 1.0. This is the M4 gate in
`docs/strategy/moat_register.yaml` — moats only advance on real usage
evidence, not internal benchmarks.

## Who this is for

You are a fit if your retrieval problem has at least one of these shapes:

- **Your corpus edits itself.** Docs, policies, runbooks, specs or code
  change daily and full re-indexing is too slow or too expensive.
  (Paragraph-diff incremental indexing is the core moat.)
- **Wrong answers have a cost.** You need to know *why* a chunk was
  returned — a witness path, not a similarity score. Regulated,
  audited, or safety-adjacent domains.
- **"What did we know then?" is a real question.** Incident reviews,
  compliance audits, contractual as-of dates. Temporal versioning is
  built in, not bolted on.
- **You need multi-hop retrieval.** Answers that require following
  entity relationships across documents, where vector-only recall
  falls over.

Explicitly *not* a fit yet: corpora that never change, products that
need a managed hosted service (graphrag-rt is an embeddable engine,
no server), or teams that can't spare an engineer for ~1 week of
integration.

## What a pilot looks like

1. **Kickoff (30 min):** your corpus shape, update rate, and the one
   retrieval workflow that matters most to you.
2. **Integration (~1 week):** you embed the engine (Python API or CLI)
   on a real subset of your corpus. We pair on it.
3. **Operation (2–4 weeks):** real queries against live edits.
   You file issues as they surface — friction counts as signal.
4. **Retro:** does it beat your baseline on the workflow that matters?

## What you get

- Direct engineering attention — your issues are the roadmap.
- Influence over API surface before 1.0 freezes it.
- `ee/` access for the pilot period — set `SORVEX_LICENSE_KEY` to a
  value starting `svx_ent_` (24+ chars). Plain disclosure: the gate is
  an honor-system boundary marker, not cryptography — the real pilot
  value is the fail-closed ACL enforcement behind it
  features: pre-retrieval document ACLs.
- A named deployment in the changelog if you want the publicity
  (opt-in only, never claimed without consent).

## What we ask

- A real corpus and a real retrieval problem — not a synthetic eval.
- One engineer who can integrate and file honest issues.
- A short written case note at the end (what worked, what didn't)
  that we may publish with your approval.

## What counts as M4 evidence (honest bar)

- ≥1 partner running on a non-synthetic corpus with live edits.
- Documented workflow comparison vs their baseline (any baseline,
  including "we couldn't do this before").
- Issues filed and closed during the pilot — tracked in the repo.

## How to raise your hand

Open a Discussion in the
[Design Partners category](https://github.com/creova-gif/graphrag-rt/discussions)
describing your corpus shape and the workflow you care about, or file
an issue tagged `design-partner`. No deck, no forms.
