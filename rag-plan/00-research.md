# 00 - Domain Research

Research conducted May 2026. This document grounds every product and architecture decision
that follows. Where a claim drives a decision, the decision is named inline. Sources are
listed at the end.

---

## 1. The core thesis is correct (and now consensus)

The premise in `rag-idea.md` - that *chunking strategy and embedding model dominate
retrieval quality far more than the choice of vector DB* - is now the mainstream position
in practitioner writing and benchmarks:

- A Feb 2026 benchmark (Vecta, 50 academic papers) found **recursive 512-token splitting
  with 10–20% overlap** ranked first at ~69% end-to-end accuracy, beating more elaborate
  methods. Recursive splitting at 256–512 tokens is the benchmark-validated *default*.
- **Metadata enrichment** of chunks reportedly lifts QA accuracy from ~50–60% to ~72–75%
  *without changing retrieval architecture* (Microsoft Azure Architecture Center).
- Semantic chunking can win on accuracy but is fragile - one benchmark saw it emit ~43-token
  fragments that retrieve cleanly but starve the LLM of context.

**Implication for Assay:** the product's job is to make these tradeoffs *measurable per
corpus*, because the "best" strategy is corpus-dependent. There is no universal winner, which
is exactly why an experimentation bench has lasting value.

---

## 2. Chunking strategies to support

Ordered roughly by complexity / phase of introduction:

| Strategy | What it does | Notes for implementation |
|---|---|---|
| **Fixed-size (char/token)** | Split every N chars/tokens, optional overlap | Baseline, needs accurate tokenizer (tiktoken / HF) per model |
| **Recursive character** | Split on a priority list of separators (`\n\n`, `\n`, ` `…) down to size | The pragmatic default (LangChain `RecursiveCharacterTextSplitter`) |
| **Sentence / paragraph** | Split on sentence/paragraph boundaries | Needs a sentence segmenter (e.g. spaCy / pysbd / blingfire) |
| **Markdown / code-aware** | Split respecting headings / code structure | Preserve heading breadcrumb as metadata |
| **Semantic** | Embed sentences, cut where embedding distance spikes | More compute, tune breakpoint percentile, watch tiny-fragment failure mode |
| **Sentence-window** | Retrieve a sentence, expand to ±N neighbors for context | Decouples retrieval unit from context unit |
| **Parent-document / hierarchical** | Embed small children, return larger parents | Strong precision/context balance |
| **Late chunking** (2024–26) | Embed the *whole* document, then pool token vectors per chunk | Preserves doc-wide context in each chunk vector, needs long-context embedder + token-level output |
| **Contextual retrieval** (Anthropic, 2024) | LLM prepends a chunk-situating summary before embedding + BM25 | Best-in-class recall gains, costs LLM calls (mitigated by prompt caching) |

**Two emerging techniques worth first-class support** because they are the current
state-of-the-art for the exact pain (context loss across chunk boundaries):

- **Late chunking** - embed first, chunk the token embeddings after. Keeps each chunk's
  vector aware of the surrounding document.
- **Contextual retrieval** (Anthropic) - prepend a short LLM-generated context blurb to each
  chunk before embedding *and* before BM25 indexing. Reported failure-rate reductions:
  - Contextual embeddings alone: **−35%** top-20 retrieval failures
  - \+ Contextual BM25: **−49%**
  - \+ reranking: **−67%**

**Implication for Assay:** support fixed/recursive/sentence/markdown in the MVP, add
semantic, parent-doc, late chunking, and contextual retrieval as the "advanced" tier. The
fact that contextual retrieval and reranking compound is itself an argument for the
**experiment-matrix** design - users need to test combinations, not single knobs.

---

## 3. Embedding models

The MTEB leaderboard is the reference benchmark (8 task types incl. retrieval, 1000+
languages). State of the field as of early–mid 2026:

- **Commercial:** Cohere `embed-v4` (~65.2 MTEB), OpenAI `text-embedding-3-large` (~64.6),
  plus a new Google multimodal embedding model (~67.7 retrieval) embedding text/image/
  video/audio/PDF into one space.
- **Open-weight / self-hostable:** Qwen3-Embedding family (incl. 8B, Apache-2.0), NVIDIA's
  Llama-3.1-8B-based embedder (Oct 2025, strong multilingual), BGE-M3 (~63), and the small
  fast workhorses: `bge-small/base-en-v1.5`, `all-MiniLM-L6-v2`, `nomic-embed-text`,
  `mxbai-embed-large`, `gte`, E5 family.
- **Local inference paths:** `sentence-transformers` (torch), `fastembed` (ONNX, quantized,
  no torch - fast & light), and **Ollama** (`nomic-embed-text`, `mxbai-embed-large`,
  `bge-m3`, `snowflake-arctic-embed`, `qwen3-embedding`, `all-minilm`) for zero-key,
  offline, data-never-leaves-machine use.

**Decisions this drives:**
- Default local embedder = a small fast model via **fastembed** (low dependency footprint,
  no torch needed for the common path) with Ollama as the other local option.
- Treat embedding as a pluggable provider with a uniform interface, expose **dimensions,
  max sequence length, normalization, cost/1M tokens, and latency** as first-class metadata,
  because those are part of what the user is comparing.
- MTEB ranking ≠ best-on-your-corpus. Reinforces the per-corpus experimentation thesis.

---

## 4. Retrieval: dense, sparse, hybrid, rerank

The production-grade pattern, well-attested across 2025–26 sources:

```
BM25 (sparse) + dense ANN  →  fuse with RRF  →  cross-encoder rerank  →  generate
        (high recall, top-100)        (score scale)   (high precision, top-k)
```

Key facts:

- **Pure dense retrieval fails silently** on exact identifiers, error codes, IDs, version
  strings, rare tokens, code, legal clauses, and negation. BM25 rescues lexical recall.
- **Retrieval is a recall problem, reranking is a precision problem** - different models,
  different stages. Conflating them is a common architectural mistake.
- **RRF (Reciprocal Rank Fusion)** avoids score-scale mismatch when merging lexical + dense.
  Plain RRF added only ~1.3% nDCG in one Elasticsearch benchmark, while a term-match-tiered
  boost added ~7.5% - i.e. fusion tuning itself is worth experimenting on.
- **Cross-encoder rerankers** (e.g. `bge-reranker`, Cohere Rerank, Jina Reranker) jointly
  attend over query+candidate and substantially lift precision on the top-k.

**Implication for Assay:** dense-only in MVP, hybrid (BM25 + RRF) and reranking as a
first-class advanced tier. Crucially - **measure each stage's contribution** (dense only vs
+BM25 vs +rerank) since that decomposition is exactly what practitioners need and rarely get
visibility into.

### A subtle but important distinction: true recall vs ANN recall

There are two different "recalls" people conflate:
1. **Retrieval quality** - does the *right chunk* rank in top-k under exact similarity?
2. **ANN recall** - does the approximate index (HNSW/IVF) return the same neighbors that
   exact (brute-force) search would?

**Decision:** Assay uses **exact brute-force cosine by default** so quality metrics are not
polluted by ANN error. ANN is a separate, explicit toggle that reports its own recall vs the
exact baseline. No competing tool surfaces this cleanly.

---

## 5. Vector stores (embedded / local-first)

Because Assay is local-first and corpora are typically small-to-medium during testing:

- **NumPy brute force** - for small corpora, exact and dependency-free, the right default.
- **sqlite-vec** - single-file, zero external service, cross-platform, great for persistence
  with SQL filters at moderate scale.
- **LanceDB** - embedded, Rust-based, Apache-Arrow `Lance` columnar format, on-disk with
  near-in-memory speed, multimodal-ready, scales beyond Chroma comfortably. Good default for
  persisted experiments.
- **Chroma** - simple Apache-2.0 embedding DB (hnswlib under the hood), great for prototyping.

The point of the idea is that production DB choice (pgvector/Qdrant/Meilisearch/Weaviate/
Milvus/Pinecone) is *secondary* - so Assay doesn't need to be a DB, it needs an embedded
store plus a clear "your config exports to any of these" story.

**Decision:** in-memory NumPy for small/exact, **LanceDB** for persisted experiments, SQLite
for app metadata. Optionally add adapters later to *run the same experiment against* a real
pgvector/Qdrant so users can validate ANN behavior in their target DB.

---

## 6. Evaluation metrics

Two families, both needed:

- **Order-unaware:** Hit@k, Recall@k, Precision@k, F1@k. *Recall@k* is the headline metric -
  "for queries whose answer is in the corpus, how often is a relevant chunk in the top-k?"
- **Order-aware:** MRR (is the first relevant result near the top?), nDCG@k (are the most
  useful results ranked highest, with graded relevance?), MAP.

Plus operational metrics the user is implicitly trading against: **embed time, index time,
query latency, $ cost, chunk count, average chunk length**.

End-to-end answer quality (faithfulness, answer relevance, context precision/recall) via
RAGAS-style LLM-as-judge is a *later* layer - the MVP is retrieval-first.

**Ground truth is the hard part.** Two established approaches, both adopted:
1. **Manual labeling** of relevant passages.
2. **Synthetic Q&A generation** - LlamaIndex `generate_question_context_pairs`
   (`num_questions_per_chunk=N`) and RAGAS's Evol-Instruct-style evolution to diversify
   questions. Caveat from the literature: naive LLM-generated questions lack diversity and
   over-lexically-overlap the source, which **inflates recall optimistically** - mitigate
   with question evolution/paraphrase and manual spot checks.

**Decision / core IP:** anchor relevance to **source character spans**, not chunks, so a
single labeling/synthesis effort is reusable across every chunking experiment. See
[`04-evaluation-methodology.md`](04-evaluation-methodology.md).

---

## 7. Document parsing (the "messy PDF" requirement)

The idea explicitly calls out messy PDFs. 2025–26 parser landscape:

- **Docling** (IBM, MIT) - layout-aware, strong tables + OCR, exports clean Markdown/JSON
  the recommended open default for complex/enterprise docs. Weaker on forms/handwriting.
- **PyMuPDF** - fast, reliable plain-text extraction, the cheap fast path.
- **Marker-PDF** - high-quality Markdown, `--use_llm` cleans up messy scans.
- **Unstructured** - broad format coverage, element-typed output.
- **LlamaParse / Reducto / cloud parsers** - strongest on gnarly tables/forms, but cloud
  (privacy + cost tradeoff).

Table extraction (merged cells, missing borders, multi-level headers) is the hardest part
and a frequent source of RAG "hallucination at the source."

**Decision:** Docling as the default loader (privacy-friendly, MIT, good structure), PyMuPDF
as a fast fallback, pluggable cloud parsers as opt-in. Parsing quality is itself a variable
worth surfacing - Assay should show the parsed/structured text so users can *see* when bad
extraction (not bad chunking) is the real culprit.

---

## 8. Competitive / prior-art landscape

| Tool | What it does | Gap Assay fills |
|---|---|---|
| **ChunkViz** (G. Kamradt) | Visualizes how text splits by splitter/size/overlap | No embeddings, no retrieval, **no recall measurement**, single doc |
| **HF "Chunk Visualizer"** | Same idea on HF Spaces | Same gaps |
| **RAG Visualizer** (gh: gzguevara) | 3D embedding-space + DBSCAN + LLM prompting | Exploratory viz, not config A/B testing with metrics |
| **Elastic Playground** | Experiment with RAG on Elasticsearch | Tied to Elastic, not chunking/embedding A/B bench |
| **pgai Vectorizer** | Automates embeddings in Postgres | Infra automation, not interactive recall testing |
| **RAGAS / TruLens / DeepEval** | Eval libraries / scorecards (often answer-quality) | Code-first, CI-oriented, not an interactive retrieval bench |
| **LangSmith / Arize Phoenix / Langfuse** | LLM observability + eval/tracing | Production tracing, not pre-production chunk/embed experimentation |

**Conclusion:** There is a clear, unoccupied niche: an **interactive, visual,
retrieval-first, comparison-driven, local** bench. ChunkViz proved the appetite for the
visual half, nobody has paired it with measured recall and side-by-side experiments. That is
the wedge.

---

## Sources

Chunking:
- [Best Chunking Strategies for RAG (and LLMs) in 2026 - Firecrawl](https://www.firecrawl.dev/blog/best-chunking-strategies-rag)
- [Document Chunking for RAG: 9 Strategies Tested - langcopilot](https://langcopilot.com/posts/2025-10-11-document-chunking-for-rag-practical-guide)
- [RAG Chunking Strategies & Embeddings Optimization: 2026 Benchmark Guide](https://nandigamharikrishna.substack.com/p/rag-chunking-strategies-and-embeddings)
- [Ultimate Guide to Chunking Strategies - Databricks](https://community.databricks.com/t5/technical-blog/the-ultimate-guide-to-chunking-strategies-for-rag-applications/ba-p/113089)
- [Develop a RAG Solution – Chunking Phase - Microsoft Azure](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-chunking-phase)

Contextual retrieval / late chunking:
- [Contextual Retrieval - Anthropic](https://www.anthropic.com/news/contextual-retrieval)
- [Enhancing RAG with contextual retrieval - Claude Cookbook](https://platform.claude.com/cookbook/capabilities-contextual-embeddings-guide)
- [Late Chunking vs Contextual Retrieval - KX Systems / Medium](https://medium.com/kx-systems/late-chunking-vs-contextual-retrieval-the-math-behind-rags-context-problem-d5a26b9bbd38)

Embedding models:
- [Top embedding models on the MTEB leaderboard - Modal](https://modal.com/blog/mteb-leaderboard-article)
- [Best Embedding Models 2025: MTEB Scores - Ailog](https://app.ailog.fr/en/blog/guides/choosing-embedding-models)
- [MTEB on Hugging Face](https://huggingface.co/mteb)
- [Embedding models - Ollama](https://ollama.com/search?c=embedding)

Retrieval / hybrid / rerank:
- [Hybrid Search in Production: Why BM25 Still Wins - TianPan](https://tianpan.co/blog/2026-04-12-hybrid-search-production-bm25-dense-embeddings)
- [Hybrid Search + Reranking Playbook - OptyxStack](https://optyxstack.com/rag-reliability/hybrid-search-reranking-playbook)
- [Optimizing RAG with Hybrid Search & Reranking - Superlinked VectorHub](https://superlinked.com/vectorhub/articles/optimizing-rag-with-hybrid-search-reranking)

Evaluation:
- [RAG Evaluation Metrics: Recall@K, MRR, Faithfulness & RAGAS - langcopilot](https://langcopilot.com/posts/2025-09-17-rag-evaluation-101-from-recall-k-to-answer-faithfulness)
- [Evaluation Metrics for Search and Recommendation - Weaviate](https://weaviate.io/blog/retrieval-evaluation-metrics)
- [Evaluate RAG with LlamaIndex - OpenAI Cookbook](https://cookbook.openai.com/examples/evaluation/evaluate_rag_with_llamaindex)
- [Evaluating RAG with RAGAS: Synthetic Test Data - Medium](https://pydeepak.medium.com/evaluating-rag-systems-with-ragas-a-complete-guide-to-synthetic-test-data-generation-3328c9bcf869)
- [Can we Evaluate RAGs with Synthetic Data? - arXiv 2508.11758](https://arxiv.org/html/2508.11758)

Vector stores:
- [Choosing an embeddable vector DB (sqlite-vec/LanceDB/Chroma) - shaharia.com](https://shaharia.com/blog/choosing-embeddable-vector-database-go-application/)
- [Vector DB Comparison 2026 - 4xxi](https://4xxi.com/articles/vector-database-comparison/)
- [Embedded Intelligence: sqlite-vec - DEV](https://dev.to/aairom/embedded-intelligence-how-sqlite-vec-delivers-fast-local-vector-search-for-ai-3dpb)

PDF parsing:
- [PDF Data Extraction Benchmark 2025: Docling/Unstructured/LlamaParse - Procycons](https://procycons.com/en/blogs/pdf-data-extraction-benchmark/)
- [Best PDF Parsers for AI and RAG Workflows in 2026 - Firecrawl](https://www.firecrawl.dev/blog/best-pdf-parsers)
- [Document Parser Comparison - Reducto](https://llms.reducto.ai/document-parser-comparison)

Prior art:
- [ChunkViz](https://chunkviz.up.railway.app/)
- [Chunk Visualizer - HF Space (m-ric)](https://huggingface.co/spaces/m-ric/chunk_visualizer)
- [rag-visualizer - GitHub (gzguevara)](https://github.com/gzguevara/rag-visualizer)
- [Elastic RAG Playground](https://www.elastic.co/search-labs/blog/rag-playground-introduction)
- [RAG Playground (systematic eval framework) - arXiv 2412.12322](https://arxiv.org/pdf/2412.12322)
