"""GraphRAG on Relate by Neo4j — the concept graph as a real graph database.

Same retrieval logic as graphrag.py (v3), but the graph no longer lives in
a JSON dict: it lives in a persistent Relate store (a single directory on
disk) and every retrieval step is a Cypher query.

Graph model:
  (:Concept {name})-[:MENTIONED_IN]->(:Section {id, title, text})
  (:Concept)-[:CO_OCCURS {weight}]->(:Concept)

Retrieval (identical scoring to the JSON version, so numbers reproduce):
  1. match query terms to Concept nodes
  2. Cypher: sections those concepts are MENTIONED_IN
  3. Cypher: top-2 CO_OCCURS neighbours per matched concept (1-hop expansion)
  4. rank sections by IDF-weighted concept matches; neighbours count half

Why Relate: embedded, no server to run, the store is one directory a judge
can clone and inspect, and Cypher makes the traversal explicit and auditable
instead of hidden in Python dicts.

Usage:
  python src/relate_graph.py --build          # graph.json -> store/kr_graph
  python src/relate_graph.py "How does backward chaining work?"
  python src/relate_graph.py --stats          # graph size + sample traversal
"""
import json
import math
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import relate

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "store" / "kr_graph"


def build_store(graph: dict, store_path: Path = STORE) -> None:
    """Load the concept graph into a fresh persistent Relate store."""
    if store_path.exists():
        shutil.rmtree(store_path)
    store_path.parent.mkdir(parents=True, exist_ok=True)
    db = relate.connect(str(store_path))

    sections = [
        {"id": sid, "title": s["title"], "text": s["text"]}
        for sid, s in graph["sections"].items()
    ]
    db.execute(
        "UNWIND $rows AS r CREATE (:Section {id: r.id, title: r.title, text: r.text})",
        {"rows": sections},
    )
    concepts = [{"name": c} for c in graph["concept_sections"]]
    db.execute("UNWIND $rows AS r CREATE (:Concept {name: r.name})", {"rows": concepts})

    mentions = [
        {"concept": c, "section": sid}
        for c, sids in graph["concept_sections"].items()
        for sid in sids
    ]
    db.execute(
        """
        UNWIND $rows AS r
        MATCH (c:Concept {name: r.concept}), (s:Section {id: r.section})
        CREATE (c)-[:MENTIONED_IN]->(s)
        """,
        {"rows": mentions},
    )
    db.execute(
        """
        UNWIND $rows AS r
        MATCH (a:Concept {name: r.a}), (b:Concept {name: r.b})
        CREATE (a)-[:CO_OCCURS {weight: r.weight}]->(b)
        """,
        {"rows": graph["edges"]},
    )


class RelateIndex:
    """GraphRAG retrieval where every step is a Cypher query on Relate."""

    def __init__(self, store_path: Path = STORE):
        self.db = relate.connect(str(store_path))
        # Concept catalogue + document frequency, straight from the graph.
        self.concept_counts: dict[str, int] = {}
        for row in self.db.execute(
            "MATCH (c:Concept)-[:MENTIONED_IN]->(s:Section) "
            "RETURN c.name AS name, count(s) AS n"
        ):
            self.concept_counts[row["name"]] = row["n"]
        row = next(iter(self.db.execute("MATCH (s:Section) RETURN count(s) AS n")))
        self.n_sections = max(1, row["n"])

    def _sections_of(self, concept: str) -> list[str]:
        return [
            row["id"]
            for row in self.db.execute(
                "MATCH (c:Concept {name: $name})-[:MENTIONED_IN]->(s:Section) "
                "RETURN s.id AS id ORDER BY s.id",
                {"name": concept},
            )
        ]

    def _neighbours(self, concept: str, limit: int = 2) -> list[str]:
        # CO_OCCURS is stored once per pair; traverse it undirected.
        return [
            row["name"]
            for row in self.db.execute(
                "MATCH (c:Concept {name: $name})-[r:CO_OCCURS]-(nb:Concept) "
                "RETURN nb.name AS name ORDER BY r.weight DESC LIMIT $limit",
                {"name": concept, "limit": limit},
            )
        ]

    def retrieve(self, query: str, k: int = 4) -> list[tuple[float, str]]:
        q = query.lower()

        def concept_in_query(c: str) -> bool:
            if c in q:
                return True
            if c.endswith("s") and c[:-1] in q:  # 'frame' -> 'frames'
                return True
            return False

        matched = [c for c in self.concept_counts if concept_in_query(c)]
        if not matched:  # fall back to single-word overlap
            matched = [c for c in self.concept_counts
                       if any(w in q for w in c.split() if len(w) > 3)][:2]

        def weight(c: str) -> float:
            # IDF-style: a concept in 28 sections says little; one in 2 says a lot.
            return math.log(self.n_sections / max(1, self.concept_counts.get(c, 0))) + 0.1

        scores: dict[str, float] = defaultdict(float)
        for c in matched:
            for sid in self._sections_of(c):
                scores[sid] += weight(c)
        # 1-hop expansion: neighbours contribute at half weight, same pool.
        for c in matched:
            for nb in self._neighbours(c, limit=2):
                for sid in self._sections_of(nb)[:2]:
                    scores[sid] += 0.5 * weight(nb)

        ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:k]
        out = []
        for sid, sc in ranked:
            row = next(iter(self.db.execute(
                "MATCH (s:Section {id: $id}) RETURN s.title AS title, s.text AS text",
                {"id": sid},
            )))
            out.append((round(sc, 2), f"[{sid} {row['title']}] " + row["text"][:3000]))
        return out

    def stats(self) -> str:
        lines = []
        for label in ("Concept", "Section"):
            row = next(iter(self.db.execute(
                f"MATCH (n:{label}) RETURN count(n) AS n")))
            lines.append(f"{label} nodes: {row['n']}")
        for rel in ("MENTIONED_IN", "CO_OCCURS"):
            row = next(iter(self.db.execute(
                f"MATCH ()-[r:{rel}]->() RETURN count(r) AS n")))
            lines.append(f"{rel} edges: {row['n']}")
        lines.append("\nStrongest concept connections:")
        for row in self.db.execute(
            "MATCH (a:Concept)-[r:CO_OCCURS]->(b:Concept) "
            "RETURN a.name AS a, b.name AS b, r.weight AS w "
            "ORDER BY r.weight DESC LIMIT 5"
        ):
            lines.append(f"  {row['a']} --({row['w']})-- {row['b']}")
        return "\n".join(lines)


if __name__ == "__main__":
    if "--build" in sys.argv:
        graph = json.loads((ROOT / "data" / "graph.json").read_text(encoding="utf-8"))
        build_store(graph)
        print(f"Relate store built -> {STORE}")
        print(RelateIndex().stats())
    elif "--stats" in sys.argv:
        print(RelateIndex().stats())
    else:
        idx = RelateIndex()
        query = " ".join(sys.argv[1:]) or "How does backward chaining work?"
        for score, text in idx.retrieve(query):
            print(f"\n--- relate hit (score {score}) ---\n{text[:300]}...")
