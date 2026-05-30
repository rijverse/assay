# 06 - Risks, Open Questions & Future

## Risks & mitigations

| # | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| R1 | **Synthetic ground truth is optimistic / low-diversity**, inflating recall and misleading users | High | High | Evolution operators + lexical-overlap stripping + verifier gate + "synthetic, review recommended" badge, lean on *relative* comparison (valid even when absolute is soft), make human labeling easy, validate synthetic-vs-human rankings during M4 (see [`05`](05-implementation-roadmap.md) early validation) |
| R2 | **Scope creep into a full RAG framework / eval platform** (RAGAS+LangSmith+builder) | High | High | Hard non-goals in [`01`](01-product-spec.md), the wedge is *interactive, retrieval-first, comparison* - answer-quality eval and DB adapters are explicitly *later* tiers |
| R3 | **"Just a script" perception** - devs think they can hand-roll it | Med | Med | Lead with the things that are annoying to hand-roll: span-anchored reusable ground truth, side-by-side diff, per-stage attribution, exact-vs-ANN, cost/latency in one view, export-to-code |
| R4 | **Python packaging / native deps** (torch, Docling models, tantivy) fragile across OSes | Med | High | Light base install, heavy bits behind extras (`[local]`,`[docling]`), fastembed (ONNX, no torch) as default, PyInstaller binary for non-Python users, CI matrix on macOS/Linux/Windows |
| R5 | **Embedding cost/latency on large corpora** surprises users | Med | Med | Persistent embedding cache, batching + concurrency, live token/cost meter with pre-run estimate, sampling mode for huge docs |
| R6 | **Parse quality dominates results** - users blame chunking for bad extraction | Med | Med | Always show parsed text, M7 parser comparison + parse-quality warnings, make "is this a parsing problem?" a first-class question |
| R7 | **Model/provider/version drift** changes results over time | Med | Med | Pin model + library versions into the run fingerprint, show versions on every result, warn when a re-run used a different version |
| R8 | **ANN-recall vs true-recall confusion** | Med | Med | Exact by default, ANN clearly a separate, separately-reported toggle ([`04` §4](04-evaluation-methodology.md)) |
| R9 | **Crowded narrative space** (everyone blogs RAG eval) | Low | Med | The interactive+visual+local+compare combination is unoccupied, ChunkViz proves appetite for the visual half |
| R10 | **WebGL scatter / huge query matrices** hit FE perf limits | Low | Med | WebGL plotter + point sampling, virtualized tables, stream partial run results over WS |

## Key open questions (decide before/within MVP)

1. **Default overlap rule** for "chunk is relevant" - `any` vs `coverage≥50%`? Affects every
   headline number. *Leaning:* default `any` (most intuitive), prominently switchable.
2. **Default local embedder** - `bge-small-en-v1.5` vs `all-MiniLM-L6-v2` vs `nomic-embed-text`?
   Tradeoff: speed/size vs quality. *Leaning:* a small BGE via fastembed, benchmark on the demo
   corpora during M2.
3. **In-memory vs LanceDB threshold** - at what chunk count do we switch from NumPy exact to
   LanceDB/HNSW automatically? Needs a quick benchmark, pick a default and expose an override.
4. **Synthetic-gen LLM default** - require a key, or ship usable with a local Ollama model
   (lower quality questions)? *Leaning:* support both, if no key, offer Ollama + a manual path.
5. **~~Naming.~~** ✅ Resolved: **Assay** — a precise, controlled quality test. Distinctive,
   zero SEO collision, and accurately names what the tool *is* (an instrument) rather than
   what it measures (a metric).
6. **License & OSS posture** - MIT/Apache OSS with an optional paid hosted/team tier, or source-
   available? Affects contribution and monetization (below).
7. **End-to-end answer eval** - is RAGAS-style faithfulness in scope at all, or do we stay
   strictly retrieval-first? *Leaning:* later optional layer, never the core.
8. **TUI** - worth a thin companion for SSH/headless humans, or is `assay run` (CLI) enough?
   *Leaning:* CLI covers headless, skip TUI unless users ask.

## Assumptions to validate with users
- Testing corpora are typically **small–medium** (handful to a few hundred docs), making exact
  search and local models viable defaults. If users routinely test on millions of chunks, the
  in-memory/exact default and the whole "local-first" framing need revisiting.
- Developers will **label or accept synthetic ground truth** rather than demand fully automatic
  magic. If not, Mode C (known-answer) and synthetic-only become the primary path.
- The audience values **comparison + numbers** over a prettier single-doc visualizer. (ChunkViz's
  popularity suggests appetite for the visual, the bet is that measured comparison deepens it.)

## Future / roadmap beyond v1
- **DB adapters** - run the same experiment against a real pgvector/Qdrant/Weaviate to validate
  ANN behavior and filters in the user's target store.
- **Regression tracking over time** - keep run history, chart Recall@k across config/version
  changes, alert on regressions (pairs with the CI gate).
- **End-to-end answer quality** - optional RAGAS-style faithfulness / answer-relevance /
  context-precision layer on top of retrieval.
- **Multimodal** - image/table/PDF-region embeddings (the new multimodal embedders make this
  timely), test retrieval over figures and tables, not just text.
- **Query-set intelligence** - cluster real query logs to build representative test sets
  detect query types (lookup vs synthesis) and recommend retrieval configs per type.
- **Collaboration / hosted tier** - optional cloud sync of projects, shareable reports, team
  benchmarks, the natural monetization without compromising the local-first core.

## Monetization sketch (if pursued)
- **OSS core** (local tool) - adoption + credibility, the wedge.
- **Paid:** hosted/team version (shared projects, CI integration, regression dashboards,
  SSO), and/or managed large-corpus runs. Classic open-core. Keep the single-developer local
  experience fully free forever - that is the trust and distribution engine.

## What would make this fail
1. Synthetic ground truth that nobody trusts and labeling that's too tedious → no usable
   metrics (R1). *This is the #1 risk, validate it first.*
2. Becoming a worse version of five things instead of the best version of one (R2).
3. A flaky install that doesn't survive first contact (R4).

If R1's validation (M4 early check) fails - i.e. synthetic rankings don't track human
rankings - pivot toward making **manual labeling delightfully fast** and position as
"the fastest way to build and reuse a retrieval test set," with synthetic as an assistant
rather than the headline.
