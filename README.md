# RAG vs GraphRAG on Relate — an honest head-to-head

**Relate by Neo4j Hackathon entry** · Muhammad Roman Khan, BS Artificial
Intelligence (5th semester), University of Malakand, Pakistan

## The idea in one line

Take one real textbook corpus, answer the same 15 questions with plain RAG
(chunk similarity) and with GraphRAG (a concept graph in **Relate**), and
publish the numbers — including where GraphRAG *loses*.

**Result: GraphRAG 0.84 vs RAG 0.81 overall; on relational questions
("how do X and Y work together?") GraphRAG scores a perfect 1.00.**

## How Relate is used, and why

The concept graph lives in a **persistent Relate store** (directory mode:
`store/kr_graph`, Parquet checkpoints + write-ahead log). No server, no
infrastructure — `pip install relate-db` and the graph is queryable in
process from Python.

Graph model:

```
(:Concept {name})-[:MENTIONED_IN]->(:Section {id, title, text})
(:Concept)-[:CO_OCCURS {weight}]->(:Concept)
```

- **35 Concept nodes** — domain terms (frames, backward chaining, inference
  engine, …) seeded from the book's own section titles.
- **86 Section nodes** — the textbook split at its numbered headings
  (oversized sections split further at sub-headings).
- **271 MENTIONED_IN edges** — every section a concept appears in.
- **125 CO_OCCURS edges** — concepts that share a paragraph, weighted by
  how often. This is the "connected context": facts that live in different
  chapters but belong together.

Every retrieval step is a Cypher query (see `src/relate_graph.py`):

1. Match query terms to Concept nodes.
2. `MATCH (c:Concept)-[:MENTIONED_IN]->(s:Section)` — sections for those concepts.
3. `MATCH (c:Concept)-[r:CO_OCCURS]-(nb:Concept) ... ORDER BY r.weight DESC LIMIT 2`
   — 1-hop neighbour expansion: pull in sections of the strongest connected
   concepts, at half weight.
4. Rank sections by IDF-weighted concept matches (a concept in 28 sections
   says little; one in 2 sections says a lot), return top 4.

Why Relate instead of a JSON dict (the first version) or a Neo4j server:
the traversal becomes explicit and auditable Cypher instead of hidden
Python, the store is one directory a judge can clone and inspect, and
there is no database server to install or keep running. The port is
verified: the Relate column reproduces the JSON column exactly on all 15
questions (`results/results_relate.md`), at ~4 ms per query.

## Results (real corpus, 15 questions)

Score = fraction of gold keywords present in the retrieved context
(retrieval quality; no LLM in the loop, so the comparison is purely
about what each system *finds*).

| System | Overall | lookup | multi-hop | relational | avg ms/query |
|---|---|---|---|---|---|
| RAG (TF-IDF chunks) | 0.81 | 0.68 | 0.80 | 0.95 | 2.3 |
| GraphRAG (JSON graph) | 0.84 | 0.73 | 0.80 | 1.00 | 0.1 |
| **GraphRAG (Relate)** | **0.84** | **0.73** | **0.80** | **1.00** | 4.3 |

Full per-question table: `results/results_relate.md`.
Eval history (v1 GraphRAG scored 0.25 — the ranking bug and the fix) is
documented in `src/graphrag.py`.

Where GraphRAG still loses: lookup L1 (semantic network definition, 0.75
vs RAG 1.00) and multi-hop M3 (0.20) — the CNF conversion steps live in
one dense sub-section that concept matching under-ranks. Published as-is;
that is the point of an honest head-to-head.

## Corpus note (please read)

The evaluation ran on a private test corpus: the Knowledge Representation
+ Expert Systems chapters of my university course handouts (~29k words,
86 sections). That text is **not in this repo** — it is not mine to
publish. Instead the repo ships `data/sample_corpus.txt`: a small
original text I wrote on the same concepts, in the same numbered-heading
format, so the full pipeline runs end-to-end for anyone. Sample scores
are near-perfect because the sample is small; the headline numbers above
are from the real corpus. To run on your own text, drop it in as
`data/corpus_kr.txt` with numbered headings (`4.1 Title`) and re-run.

## Run it

```bash
pip install -r requirements.txt

# use the bundled sample corpus (or replace with your own text)
cp data/sample_corpus.txt data/corpus_kr.txt

python src/graphrag.py --build        # corpus -> concept graph (data/graph.json)
python src/relate_graph.py --build    # graph -> persistent Relate store (store/kr_graph)
python src/relate_graph.py --stats    # inspect the graph: nodes, edges, strongest links
python src/evaluate_relate.py         # RAG vs GraphRAG (JSON) vs GraphRAG (Relate)

python src/relate_graph.py "How does backward chaining work in an expert system?"
python src/rag.py "What is a semantic network?"
```


Inspect the store yourself with Cypher, e.g. in Python:

```python
import relate
db = relate.connect("store/kr_graph")
for row in db.execute("""
    MATCH (a:Concept)-[r:CO_OCCURS]->(b:Concept)
    RETURN a.name, r.weight, b.name ORDER BY r.weight DESC LIMIT 5
"""):
    print(dict(row))
```

## Layout

| File | What |
|---|---|
| `src/rag.py` | Baseline RAG: 180-word chunks, TF-IDF, cosine retrieval |
| `src/graphrag.py` | Concept-graph builder + JSON-graph retrieval (v3) |
| `src/relate_graph.py` | **Relate store build + Cypher retrieval** |
| `src/evaluate.py` | Original head-to-head (RAG vs GraphRAG) |
| `src/evaluate_relate.py` | Three-way eval incl. the Relate port proof |
| `eval/questions.json` | 15 questions: 5 lookup, 5 relational, 5 multi-hop |
| `data/sample_corpus.txt` | Original sample text so the pipeline runs anywhere |
| `data/neo4j_import.cypher` | Same graph as Cypher for Neo4j Browser |
| `results/` | Per-question scores and averages |

## Tools statement

Built with Python, scikit-learn (TF-IDF baseline) and Relate by Neo4j
(`relate-db` 1.6.0, embedded directory store). No LLM or paid service is
used at runtime. AI assistance (Muse) was used for code, evaluation
design and documentation during the contest period; the project was
started 4 Dec 2026, inside the contest window.
