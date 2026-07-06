# The Retrieval Layer in Context Engineering (Qdrant + Neo4j)

A hands-on workshop that builds a small biomedical research copilot one capability at a time, from a vanilla LLM to a tool-routing retrieval layer over a vector search engine and a knowledge graph.

## Setup

```bash
cp .env.example .env          # add your OpenAI API key
docker compose up -d          # start local Qdrant + Neo4j
pip install -r requirements.txt
```

The notebooks connect to a **pre-populated local Qdrant (Vector Search Engine) + Neo4j (Graph database)**. 
Full setup (Docker images, sanity check, prepopulating scripts, troubleshooting) is in [`prerequisites.md`](prerequisites.md).

## Notebooks

Run them in order. Each adds a context provisioning tool that is capable of answering a new specific kind of question.

| #  | Stage                     | Capability                      | Question Retrieved Context Answers           |
|----|---------------------------|---------------------------------|----------------------------------------------|
| 00 | Setup                     | connect + preview data          | —                                            |
| 01 | Vanilla LLM               | vanilla LLM Q&A                 | -                                            |
| 02 | Vector Search             | dense semantic search           | "find papers about X" (grounded, real PMIDs) |
| 03 | Hybrid + Recommendations  | dense + BM25 (hybrid); recommend| "…with this exact term"; "like this not that"|
| 04 | Graph Retrieval           | traverse citations, authors,... | "…and who / how are these connected"         |
| 05 | Context Engineering       | route + compose the tools       | all above → the copilot picks the tools      |

## Architecture of a Copilot

```
   → [Qdrant: dense + BM25 (hybrid) · recommendations]   → relevant papers
   → [Neo4j: citations · authors · MeSH]                 → graph enrichment
   → [LLM: route the tools, fuse context]                → grounded in context answer
```
