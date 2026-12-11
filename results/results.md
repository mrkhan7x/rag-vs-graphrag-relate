# RAG vs GraphRAG — retrieval evaluation

Corpus: CS607 KR + Expert Systems slice (15 questions)

| # | Type | RAG | GraphRAG | RAG ms | Graph ms |
|---|------|-----|----------|--------|----------|
| L1 | lookup | 1.00 | 0.75 | 2 | 0 |
| L2 | lookup | 0.67 | 0.67 | 1 | 0 |
| L3 | lookup | 0.25 | 0.25 | 1 | 0 |
| L4 | lookup | 1.00 | 1.00 | 1 | 0 |
| L5 | lookup | 0.50 | 1.00 | 1 | 0 |
| R1 | relational | 1.00 | 1.00 | 1 | 0 |
| R2 | relational | 1.00 | 1.00 | 1 | 0 |
| R3 | relational | 0.75 | 1.00 | 1 | 0 |
| R4 | relational | 1.00 | 1.00 | 1 | 0 |
| R5 | relational | 1.00 | 1.00 | 1 | 0 |
| M1 | multi-hop | 1.00 | 0.80 | 1 | 0 |
| M2 | multi-hop | 1.00 | 1.00 | 1 | 0 |
| M3 | multi-hop | 0.00 | 0.20 | 1 | 0 |
| M4 | multi-hop | 1.00 | 1.00 | 1 | 0 |
| M5 | multi-hop | 1.00 | 1.00 | 1 | 0 |

## Averages

| System | Overall | lookup | multi-hop | relational |
|---|---|---|---|---|
| RAG | 0.81 | 0.68 | 0.80 | 0.95 |
| GraphRAG | 0.84 | 0.73 | 0.80 | 1.00 |
