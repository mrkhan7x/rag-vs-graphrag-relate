"""GraphRAG (v1, transparent — no LLM): build a concept graph from the corpus.

Nodes  = concepts (section headings + domain terms found in the text)
Edges  = MENTIONED_IN (concept -> section) and CO_OCCURS (concept <-> concept,
         weighted by how often two concepts appear in the same paragraph)

Retrieval: match query terms to concept nodes, then return the sections of
those concepts PLUS the sections of their strongest 1-hop neighbours.
That neighbour expansion is the whole point of GraphRAG: facts that are
connected in the graph but live in different parts of the book get
retrieved together — something chunk similarity cannot do.

Exports data/graph.json and data/neo4j_import.cypher for the Neo4j step
(the Relate hackathon runs on Neo4j; the same graph loads there unchanged).

Usage:  python src/graphrag.py --build
        python src/graphrag.py "How does backward chaining work?"
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Domain concepts for the KR corpus. Seeded from the book's own section
# titles (4.1-5.11) so every node is grounded in the text.
SEED_CONCEPTS = [
    "knowledge representation", "knowledge", "facts", "rules",
    "semantic network", "semantic networks", "frames", "logic",
    "propositional logic", "predicate logic", "reasoning",
    "deductive reasoning", "inductive reasoning", "abductive reasoning",
    "resolution", "conjunctive normal form", "de morgan",
    "expert system", "expert systems", "knowledge base",
    "inference engine", "working memory", "forward chaining",
    "backward chaining", "knowledge engineering", "inference",
    "clause", "literal", "implication", "negation", "premise",
    "conclusion", "goal", "sub-goal", "human expert", "explanation",
]

HEADING_RE = re.compile(r"^(\d+\.\d+)\s+([A-Z][^\n]{3,60})$", re.M)
# Sub-headings inside a section: a bare 3+-level number on its own line,
# blank line, then a title line, e.g. "4.12.7.4" / "Conjunctive normal form".
SUB_RE = re.compile(r"^(\d+\.\d+\.\d+(?:\.\d+)?)\s*$", re.M)


def _split_subsections(sec_id: str, title: str, body: str) -> list[dict]:
    """v3: split an oversized section at its sub-headings.

    Section 4.12 was one 2,170-word block, so the CNF conversion steps
    (4.12.7.4/4.12.7.5) could never surface as their own retrieval unit —
    L3/M1/M3 all need exactly that text. Tiny pieces (<30 words) are merged
    into the previous sub-section instead of dropped, so no text is lost;
    a bare number with no body (e.g. 4.10.2.1) produces nothing.
    """
    parts = SUB_RE.split(body)
    if len(parts) < 3:
        return [{"id": sec_id, "title": title, "text": body}]
    out: list[dict] = []

    def add(sec: dict) -> None:
        if len(sec["text"].split()) >= 30:
            out.append(sec)
        elif out:
            out[-1]["text"] += "\n\n" + sec["text"]
        else:
            # No previous section yet: hold it to prepend to the next one.
            out.append(sec)

    intro = parts[0].strip()
    if intro:
        add({"id": sec_id, "title": title, "text": intro})
    for i in range(1, len(parts) - 1, 2):
        num = parts[i]
        chunk = parts[i + 1].strip()
        if not chunk:
            continue
        lines = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
        first = lines[0] if lines else ""
        # Title line: short, capitalised, no sentence-ending period.
        if first and len(first) <= 60 and first[0].isupper() and not first.endswith("."):
            sub_title, sub_body = first, "\n".join(lines[1:]).strip()
        else:
            sub_title, sub_body = title, chunk
        add({"id": num, "title": sub_title, "text": sub_body})
    # A held short intro (first element, <30 words) gets prepended to the
    # first real sub-section instead of standing alone.
    if len(out) > 1 and len(out[0]["text"].split()) < 30 and out[0]["id"] == sec_id:
        first = out.pop(0)
        out[0]["text"] = first["text"] + "\n\n" + out[0]["text"]
    return out


def load_sections() -> list[dict]:
    text = (ROOT / "data" / "corpus_kr.txt").read_text(encoding="utf-8")
    parts = HEADING_RE.split(text)
    # parts: [pre, num, title, body, num, title, body, ...]
    sections = []
    for i in range(1, len(parts) - 2, 3):
        body = parts[i + 2].strip()
        if len(body.split()) < 30:
            continue
        sections.extend(
            _split_subsections(parts[i], parts[i + 1].strip(), body)
        )
    return sections


def build_graph() -> dict:
    sections = load_sections()
    concept_sections: dict[str, set] = defaultdict(set)
    co: Counter = Counter()
    for sec in sections:
        low = sec["text"].lower()
        present = [c for c in SEED_CONCEPTS if c in low]
        for c in present:
            concept_sections[c].add(sec["id"])
        for para in sec["text"].split("\n\n"):
            pl = para.lower()
            here = [c for c in SEED_CONCEPTS if c in pl]
            for a in here:
                for b in here:
                    if a < b:
                        co[(a, b)] += 1
    graph = {
        "sections": {s["id"]: {"title": s["title"], "text": s["text"]} for s in sections},
        "concept_sections": {c: sorted(v) for c, v in concept_sections.items()},
        "edges": [
            {"a": a, "b": b, "weight": w} for (a, b), w in co.most_common() if w >= 2
        ],
    }
    (ROOT / "data" / "graph.json").write_text(json.dumps(graph, indent=1), encoding="utf-8")
    _export_cypher(graph)
    return graph


def _export_cypher(graph: dict) -> None:
    def esc(s: str) -> str:
        return s.replace("\\", " ").replace("'", " ")[:400]
    lines = ["// Load in Neo4j Browser or cypher-shell. One-time import for the KR graph."]
    for cid, sec in graph["sections"].items():
        lines.append(
            f"CREATE (:Section {{id:'{cid}', title:'{esc(sec['title'])}'}});"
        )
    for c, sids in graph["concept_sections"].items():
        lines.append(f"CREATE (:Concept {{name:'{esc(c)}'}});")
        for sid in sids:
            lines.append(
                f"MATCH (c:Concept {{name:'{esc(c)}'}}), (s:Section {{id:'{sid}'}}) "
                f"CREATE (c)-[:MENTIONED_IN]->(s);"
            )
    for e in graph["edges"]:
        lines.append(
            f"MATCH (a:Concept {{name:'{esc(e['a'])}}}), (b:Concept {{name:'{esc(e['b'])}}}) "
            f"CREATE (a)-[:CO_OCCURS {{weight:{e['weight']}}}]->(b);"
        )
    (ROOT / "data" / "neo4j_import.cypher").write_text("\n".join(lines), encoding="utf-8")


class GraphIndex:
    def __init__(self):
        p = ROOT / "data" / "graph.json"
        self.graph = json.loads(p.read_text(encoding="utf-8")) if p.exists() else build_graph()
        self.neighbours: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for e in self.graph["edges"]:
            self.neighbours[e["a"]].append((e["b"], e["weight"]))
            self.neighbours[e["b"]].append((e["a"], e["weight"]))
        for k in self.neighbours:
            self.neighbours[k].sort(key=lambda x: -x[1])

    def retrieve(self, query: str, k: int = 4) -> list[tuple[float, str]]:
        # v2: rank sections instead of returning them in concept order.
        # v1 bug: generic concepts ('knowledge' -> 28/43 sections) flooded the
        # top-4 slots, so most questions returned the same sections
        # (4.1/4.10/4.11/4.12) and specific concepts never surfaced.
        # v3: load_sections now splits oversized sections at sub-headings,
        # so units like 4.12.7.4 (CNF) are retrievable on their own.
        import math
        q = query.lower()
        n_sections = max(1, len(self.graph["sections"]))

        def concept_in_query(c: str) -> bool:
            if c in q:
                return True
            # singular/plural: 'frame' should match seed concept 'frames'
            if c.endswith("s") and c[:-1] in q:
                return True
            return False

        matched = [c for c in self.graph["concept_sections"] if concept_in_query(c)]
        if not matched:  # fall back to single-word overlap (len > 3, not > 4)
            matched = [c for c in self.graph["concept_sections"]
                       if any(w in q for w in c.split() if len(w) > 3)][:2]
        # IDF-style weight: a concept in 28 sections says little;
        # one in 2 sections says a lot.
        def weight(c: str) -> float:
            n = len(self.graph["concept_sections"].get(c, []))
            return math.log(n_sections / max(1, n)) + 0.1
        scores: dict[str, float] = defaultdict(float)
        for c in matched:
            for sid in self.graph["concept_sections"][c]:
                scores[sid] += weight(c)
        # 1-hop expansion: neighbours contribute at half weight, ranked
        # in the same pool instead of appended after truncation.
        for c in matched:
            for nb, _w in self.neighbours[c][:2]:
                for sid in self.graph["concept_sections"].get(nb, [])[:2]:
                    scores[sid] += 0.5 * weight(nb)
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:k]
        out = []
        for sid, sc in ranked:
            sec = self.graph["sections"][sid]
            out.append((round(sc, 2), f"[{sid} {sec['title']}] " + sec["text"][:3000]))
        return out


if __name__ == "__main__":
    if "--build" in sys.argv:
        g = build_graph()
        print(f"graph: {len(g['sections'])} sections, "
              f"{len(g['concept_sections'])} concepts, {len(g['edges'])} co-occurrence edges")
    else:
        idx = GraphIndex()
        query = " ".join(sys.argv[1:]) or "How does backward chaining work?"
        for score, text in idx.retrieve(query):
            print(f"\n--- graph hit ---\n{text[:300]}...")
