"""Three-way evaluation: RAG vs GraphRAG (JSON) vs GraphRAG (Relate).

The Relate column must reproduce the JSON column exactly — same scoring,
same graph, only the storage/traversal layer changed (dicts -> Cypher).
That is the port proof.

Run:  python src/evaluate_relate.py
Out:  results/results_relate.md  (+ printed table)
"""
import json
import time
from pathlib import Path

from evaluate import score
from graphrag import GraphIndex
from rag import RagIndex
from relate_graph import RelateIndex

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    systems = {
        "RAG": RagIndex(),
        "GraphRAG (JSON)": GraphIndex(),
        "GraphRAG (Relate)": RelateIndex(),
    }
    rows = []
    totals = {name: 0.0 for name in systems}
    by_type: dict[str, dict[str, float]] = {}
    counts: dict[str, int] = {}
    latency = {name: 0.0 for name in systems}
    for q in questions:
        row = [q["id"], q["type"]]
        counts[q["type"]] = counts.get(q["type"], 0) + 1
        bt = by_type.setdefault(q["type"], {name: 0.0 for name in systems})
        for name, idx in systems.items():
            t0 = time.perf_counter()
            hits = idx.retrieve(q["question"])
            latency[name] += (time.perf_counter() - t0) * 1000
            s = score(hits, q["gold_keywords"])
            totals[name] += s
            bt[name] += s
            row.append(s)
        rows.append(row)
    n = len(questions)
    types = sorted(by_type)
    lines = ["# RAG vs GraphRAG — JSON graph vs Relate graph", "",
             f"Corpus: CS607 KR + Expert Systems slice ({n} questions)", "",
             "| # | Type | RAG | GraphRAG (JSON) | GraphRAG (Relate) |",
             "|---|------|-----|-----------------|-------------------|"]
    for qid, typ, rs, js, ls in rows:
        lines.append(f"| {qid} | {typ} | {rs:.2f} | {js:.2f} | {ls:.2f} |")
    lines += ["", "## Averages", "",
              "| System | Overall | " + " | ".join(types) + " | avg ms/query |",
              "|---|---|" + "---|" * len(types) + "---|"]
    for name in systems:
        lines.append("| %s | %.2f | %s | %.1f |" % (
            name, totals[name] / n,
            " | ".join(f"{by_type[t][name] / counts[t]:.2f}" for t in types),
            latency[name] / n))
    out = ROOT / "results" / "results_relate.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nsaved -> {out}")


if __name__ == "__main__":
    main()
