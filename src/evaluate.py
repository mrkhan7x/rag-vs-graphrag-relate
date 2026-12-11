"""Head-to-head evaluation: plain RAG vs GraphRAG on the same questions.

Scoring (retrieval-level, no LLM needed): for each question, gold_keywords
are the terms a correct answer must contain. Score = fraction of gold
keywords found in the retrieved text. Also records latency per query.

Run:  python src/evaluate.py
Out:  results/results.md  (+ printed table)
"""
import json
import time
from pathlib import Path

from graphrag import GraphIndex
from rag import RagIndex

ROOT = Path(__file__).resolve().parent.parent


def score(retrieved: list[tuple[float, str]], gold: list[str]) -> float:
    blob = " ".join(t for _s, t in retrieved).lower()
    return sum(1 for g in gold if g.lower() in blob) / len(gold)


def main() -> None:
    questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    rag, graph = RagIndex(), GraphIndex()
    rows, tot = [], {"rag": 0.0, "graph": 0.0}
    by_type: dict[str, dict[str, float]] = {}
    counts: dict[str, int] = {}
    for q in questions:
        t0 = time.perf_counter(); r_hits = rag.retrieve(q["question"]); t_r = time.perf_counter() - t0
        t0 = time.perf_counter(); g_hits = graph.retrieve(q["question"]); t_g = time.perf_counter() - t0
        rs, gs = score(r_hits, q["gold_keywords"]), score(g_hits, q["gold_keywords"])
        tot["rag"] += rs; tot["graph"] += gs
        counts[q["type"]] = counts.get(q["type"], 0) + 1
        bt = by_type.setdefault(q["type"], {"rag": 0.0, "graph": 0.0})
        bt["rag"] += rs; bt["graph"] += gs
        rows.append((q["id"], q["type"], rs, gs, t_r * 1000, t_g * 1000))
    n = len(questions)
    lines = ["# RAG vs GraphRAG — retrieval evaluation", "",
             f"Corpus: CS607 KR + Expert Systems slice ({n} questions)", "",
             "| # | Type | RAG | GraphRAG | RAG ms | Graph ms |",
             "|---|------|-----|----------|--------|----------|"]
    for qid, typ, rs, gs, tr, tg in rows:
        lines.append(f"| {qid} | {typ} | {rs:.2f} | {gs:.2f} | {tr:.0f} | {tg:.0f} |")
    lines += ["", "## Averages", "", "| System | Overall | " +
              " | ".join(sorted(by_type)) + " |", "|---|---|" + "---|" * len(by_type)]
    lines.append("| RAG | %.2f | %s |" % (tot["rag"] / n,
                 " | ".join(f"{by_type[t]['rag'] / counts[t]:.2f}" for t in sorted(by_type))))
    lines.append("| GraphRAG | %.2f | %s |" % (tot["graph"] / n,
                 " | ".join(f"{by_type[t]['graph'] / counts[t]:.2f}" for t in sorted(by_type))))
    out = ROOT / "results" / "results.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nsaved -> {out}")


if __name__ == "__main__":
    main()
