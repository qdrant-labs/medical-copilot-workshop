"""Build the full Neo4j graph for the workshop.

Run once before the session, with Docker Neo4j running:

    python scripts/build_graph.py

Ingests the full dataset (data/pubmed_dataset.json) into a
citation / authorship / MeSH graph.
"""
import os
import json
import time

from dotenv import load_dotenv
from neo4j import GraphDatabase

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
load_dotenv(os.path.join(ROOT, ".env"))

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI", "bolt://localhost:7687"),
    auth=(os.getenv("NEO4J_USERNAME", "neo4j"), os.getenv("NEO4J_PASSWORD", "workshop123")),
)


def run_cypher(query, params=None):
    with driver.session() as session:
        return [dict(r) for r in session.run(query, params or {})]


with open(os.path.join(ROOT, "data", "pubmed_dataset.json")) as f:
    dataset = json.load(f)
papers = [p for p in dataset["papers"] if p.get("abstract")]
citation_network = dataset["citation_network"]
paper_pmids = {p["pmid"] for p in papers}

print(f"Papers: {len(papers)}, Citation entries: {len(citation_network)}")


def constraints():
    for c in [
        "CREATE CONSTRAINT IF NOT EXISTS FOR (p:Paper) REQUIRE p.pmid IS UNIQUE",
        "CREATE CONSTRAINT IF NOT EXISTS FOR (a:Author) REQUIRE a.name IS UNIQUE",
        "CREATE CONSTRAINT IF NOT EXISTS FOR (m:MeshTerm) REQUIRE m.ui IS UNIQUE",
    ]:
        run_cypher(c)


def ingest_papers():
    for i in range(0, len(papers), 100):
        run_cypher(
            """
            UNWIND $batch AS row
            MERGE (p:Paper {pmid: row.pmid})
            SET p.title = row.title, p.abstract = row.abstract,
                p.publication_date = row.publication_date, p.doi = row.doi
            """,
            {"batch": papers[i : i + 100]},
        )


def ingest_authors():
    rows = [{"pmid": p["pmid"], "name": a["name"]} for p in papers for a in p.get("authors", [])]
    for i in range(0, len(rows), 1000):
        run_cypher(
            """
            UNWIND $batch AS row
            MERGE (a:Author {name: row.name})
            WITH a, row
            MATCH (p:Paper {pmid: row.pmid})
            MERGE (a)-[:WROTE]->(p)
            """,
            {"batch": rows[i : i + 1000]},
        )


def ingest_mesh():
    rows = [
        {"ui": m["ui"], "term": m["term"], "pmid": p["pmid"], "major": m.get("major_topic", False)}
        for p in papers
        for m in p.get("mesh_terms", [])
    ]
    for i in range(0, len(rows), 1000):
        run_cypher(
            """
            UNWIND $batch AS row
            MERGE (m:MeshTerm {ui: row.ui})
            SET m.term = row.term
            WITH m, row
            MATCH (p:Paper {pmid: row.pmid})
            MERGE (p)-[:HAS_MESH_TERM {major_topic: row.major}]->(m)
            """,
            {"batch": rows[i : i + 1000]},
        )


def ingest_citations():
    count = 0
    for pmid, cinfo in citation_network.items():
        if pmid not in paper_pmids:
            continue
        refs = [r for r in cinfo.get("references", []) if r in paper_pmids]
        if not refs:
            continue
        run_cypher(
            """
            MATCH (p1:Paper {pmid: $citing})
            UNWIND $refs AS ref
            MATCH (p2:Paper {pmid: ref})
            MERGE (p1)-[:CITES]->(p2)
            """,
            {"citing": pmid, "refs": refs},
        )
        count += len(refs)
    return count


if __name__ == "__main__":
    t0 = time.time()
    constraints(); print("Constraints created.")
    ingest_papers(); print("Papers ingested.")
    ingest_authors(); print("Authors ingested.")
    ingest_mesh(); print("MeSH terms ingested.")
    print(f"{ingest_citations()} citation edges created.")

    nodes = run_cypher("MATCH (n) RETURN labels(n)[0] AS label, count(n) AS count ORDER BY count DESC")
    print("\nNodes:", {n["label"]: n["count"] for n in nodes})
    edges = run_cypher("MATCH ()-[r]->() RETURN type(r) AS t, count(r) AS c ORDER BY c DESC")
    print("Edges:", {e["t"]: e["c"] for e in edges})

    driver.close()
    print(f"\nDone in {time.time() - t0:.1f}s")
