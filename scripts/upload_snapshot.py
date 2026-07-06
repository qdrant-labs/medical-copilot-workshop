"""Restore the workshop Qdrant collections from snapshots into a fresh Qdrant.

Expects the snapshot files produced by build_collection.py in
scripts/snapshots/. Run with Docker Qdrant running:

    python scripts/upload_snapshot.py
"""
import os

import requests
from dotenv import load_dotenv

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
load_dotenv(os.path.join(ROOT, ".env"))

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
SNAP_DIR = os.path.join(HERE, "snapshots")
COLLECTIONS = ["pubmed_dense", "pubmed_hybrid"]

for name in COLLECTIONS:
    path = os.path.join(SNAP_DIR, f"{name}.snapshot")
    if not os.path.exists(path):
        raise SystemExit(f"Missing snapshot: {path}  (run build_collection.py first)")
    print(f"Restoring '{name}' from {path} ...")
    with open(path, "rb") as fh:
        r = requests.post(
            f"{QDRANT_URL}/collections/{name}/snapshots/upload?priority=snapshot",
            files={"snapshot": (f"{name}.snapshot", fh)},
        )
    r.raise_for_status()
    print(f"  {name}: {r.json()}")

print("Done. Collections restored.")
