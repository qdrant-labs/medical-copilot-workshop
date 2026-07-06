"""Build the full Qdrant collections for the workshop and snapshot them.

Run once, with Docker Qdrant running and OPENAI_API_KEY set:

    python scripts/build_collection.py

Creates two collections from the full dataset (data/pubmed_dataset.json):
    pubmed_dense   -- dense vectors only               (notebook 02)
    pubmed_hybrid  -- dense + BM25 sparse        (notebooks 03, 04, 05)

A snapshot of each collection is written to
scripts/snapshots/, ready for upload_snapshot.py to restore into a fresh Qdrant (so no re-embeddings needed).
"""
import os
import json
import time

import requests
from dotenv import load_dotenv
from openai import OpenAI
from qdrant_client import QdrantClient, models

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
load_dotenv(os.path.join(ROOT, ".env"))

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
EMBED_MODEL = "text-embedding-3-small"
EMBED_DIM = 1536
MAX_CHARS = 8191          # trying to strictly keep each abstract within the embedding context window, overly cautious
BATCH_SIZE = 100
DENSE = "pubmed_dense"
HYBRID = "pubmed_hybrid"
SNAP_DIR = os.path.join(HERE, "snapshots")

client = OpenAI()
qdrant = QdrantClient(url=QDRANT_URL)

with open(os.path.join(ROOT, "data", "pubmed_dataset.json")) as f:
    papers = [p for p in json.load(f)["papers"] if p.get("abstract")]
print(f"Full dataset: {len(papers)} papers with abstracts")


def payload(p):
    return {
        "pmid": p["pmid"],
        "title": p["title"],
        "abstract": p["abstract"],
        "authors": [a["name"] for a in p.get("authors", [])],
        "journal": p.get("journal", ""),
        "mesh_terms": [m["term"] for m in p.get("mesh_terms", [])],
    }


def recreate_collections():
    for name in (DENSE, HYBRID):
        if qdrant.collection_exists(name):
            qdrant.delete_collection(name)
    # 02 uses a single default dense vector; 03+ use named "dense" + "bm25".
    qdrant.create_collection(
        collection_name=DENSE,
        vectors_config=models.VectorParams(size=EMBED_DIM, distance=models.Distance.COSINE),
    )
    qdrant.create_collection(
        collection_name=HYBRID,
        vectors_config={"dense": models.VectorParams(size=EMBED_DIM, distance=models.Distance.COSINE)},
        sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )
    print(f"Created '{DENSE}' (dense) and '{HYBRID}' (dense + BM25)")


def ingest():
    start = time.time()
    for i in range(0, len(papers), BATCH_SIZE):
        batch = papers[i : i + BATCH_SIZE]
        texts = [p["abstract"][:MAX_CHARS] for p in batch]
        vectors = [e.embedding for e in client.embeddings.create(model=EMBED_MODEL, input=texts).data]

        dense_points, hybrid_points = [], []
        for p, vec in zip(batch, vectors):
            pid = int(p["pmid"])
            dense_points.append(models.PointStruct(id=pid, vector=vec, payload=payload(p)))
            hybrid_points.append(
                models.PointStruct(
                    id=pid,
                    vector={
                        "dense": vec,
                        # Qdrant tokenizes and weights BM25 server-side from this text.
                        "bm25": models.Document(text=p["abstract"], model="qdrant/bm25"),
                    },
                    payload=payload(p),
                )
            )
        qdrant.upsert(collection_name=DENSE, points=dense_points)
        qdrant.upsert(collection_name=HYBRID, points=hybrid_points)
        print(f"  {min(i + BATCH_SIZE, len(papers))}/{len(papers)} papers")
    print(f"Ingested in {time.time() - start:.1f}s")


def snapshot():
    os.makedirs(SNAP_DIR, exist_ok=True)
    for name in (DENSE, HYBRID):
        snap = qdrant.create_snapshot(collection_name=name)
        r = requests.get(f"{QDRANT_URL}/collections/{name}/snapshots/{snap.name}")
        r.raise_for_status()
        out = os.path.join(SNAP_DIR, f"{name}.snapshot")
        with open(out, "wb") as fh:
            fh.write(r.content)
        print(f"  {name}: {out} ({len(r.content) / 1e6:.1f} MB)")


if __name__ == "__main__":
    recreate_collections()
    ingest()
    snapshot()
    print("Done. Snapshots in scripts/snapshots/ -> restore with upload_snapshot.py")
