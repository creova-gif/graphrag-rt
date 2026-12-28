# Brand — graphrag-rt

Source of truth: Paper file **"graphrag-rt — Brand Identity & Product Kit"**
(`01M9S067JEH17A1E1VDG5C4303` — Logo System p.03, Design Tokens p.06,
Social & Launch p.12, Engineering Handoff p.13). This file mirrors the laws
that matter for the repo; when in doubt, the Paper file wins.

## Naming

- Always `graphrag-rt` — lowercase, hyphenated. Never "GraphRAG RT".
- Latency claims must cite the benchmark config (`benchmarks/results.json`).

## Mark — 2×2 lattice

Adjacency implies the edge; cells are never connected by lines.

| Rule | Value |
|---|---|
| Geometry | 2×2 grid · cell = 1× · gap = 0.2× · radius = 0.2× of cell |
| Accent cell | Verdigris `#3E7C4F`, top-right **only** — the retrieved node |
| Clearspace | ≥ 1 cell on all sides |
| Min size | 20px icon · 110px lockup · mark only (no wordmark) under 40px |
| Prohibited | Moving the accent cell · two accent cells · connecting cells with lines · stretching to 3×3 |

Variants in `docs/assets/brand/`:

| File | Use | Cells TL/TR/BL/BR |
|---|---|---|
| `logo-mark.svg` | light surfaces | ink `#1A2420` / verdigris / rest `#D7E2D3` / ink |
| `logo-mark-dark.svg` | dark surfaces | paper `#EEF4EA` / verdigris / slate `#3A424D` / paper |
| `logo-mark-mono.svg` | print only | ink / ink / rest / ink |
| `logo-mark.png` | raster app mark (176px) | light variant |
| `og-card.png` | social / OG card, 1200×630 | dark lockup + strapline |

## Type

- Display / wordmark: **Space Grotesk**, weight 700, tracking −0.03em
- UI: **Inter** · Code / labels / strapline: **JetBrains Mono**
- OG strapline: "RETRIEVAL THAT KEEPS THE EDGES INTACT" (JetBrains Mono, `#7BA3E8`)

## Core palette

| Token | Value | Role |
|---|---|---|
| `--ar-paper` / `--ar-paper-2` | `#FFFFFF` / `#EEF4EA` | surfaces |
| `--ar-ink` / `--ar-ink-2` | `#1A2420` / `#5A6B60` | text |
| `--ar-accent` (= `--ar-ok`) | `#3E7C4F` | verdigris accent |
| `--ar-dark` / `--ar-dark-2` | `#12251F` / `#1B332A` | dark surfaces |
| `--ar-rule` | `#D7E2D3` | borders, rest cell |
| `--ar-warn` / `--ar-err` / `--ar-info` | `#B96F05` / `#B3261E` / `#11698A` | status |

## Voice

- Approved line: *"Your RAG knows documents. Ours knows relationships."*
- Verb set: QUERY · TRAVERSE · RANK · STREAM. Never say "search", "smart", "magic".
- Voice law: talk like the product works — precise, measurable, under-a-second.
  Show the path, never promise magic. No unmeasurable adjectives.
