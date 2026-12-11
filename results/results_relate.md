# RAG vs GraphRAG — JSON graph vs Relate graph

Corpus: CS607 KR + Expert Systems slice (15 questions)

| # | Type | RAG | GraphRAG (JSON) | GraphRAG (Relate) |
|---|------|-----|-----------------|-------------------|
| L1 | lookup | 1.00 | 0.75 | 0.75 |
| L2 | lookup | 0.67 | 0.67 | 0.67 |
| L3 | lookup | 0.25 | 0.25 | 0.25 |
| L4 | lookup | 1.00 | 1.00 | 1.00 |
| L5 | lookup | 0.50 | 1.00 | 1.00 |
| R1 | relational | 1.00 | 1.00 | 1.00 |
| R2 | relational | 1.00 | 1.00 | 1.00 |
| R3 | relational | 0.75 | 1.00 | 1.00 |
| R4 | relational | 1.00 | 1.00 | 1.00 |
| R5 | relational | 1.00 | 1.00 | 1.00 |
| M1 | multi-hop | 1.00 | 0.80 | 0.80 |
| M2 | multi-hop | 1.00 | 1.00 | 1.00 |
| M3 | multi-hop | 0.00 | 0.20 | 0.20 |
| M4 | multi-hop | 1.00 | 1.00 | 1.00 |
| M5 | multi-hop | 1.00 | 1.00 | 1.00 |

## Averages

| System | Overall | lookup | multi-hop | relational | avg ms/query |
|---|---|---|---|---|---|
| RAG | 0.81 | 0.68 | 0.80 | 0.95 | 2.3 |
| GraphRAG (JSON) | 0.84 | 0.73 | 0.80 | 1.00 | 0.1 |
| GraphRAG (Relate) | 0.84 | 0.73 | 0.80 | 1.00 | 4.3 |
