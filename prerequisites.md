# **Workshop Setup Guide**

Here are useful links:

* **Github repo:** [https://github.com/qdrant-labs/medical-copilot-workshop](https://github.com/qdrant-labs/medical-copilot-workshop)
* **Neo4J quickstart:** [https://neo4j.com/docs/getting-started/](https://neo4j.com/docs/getting-started/)  
* **Qdrant quickstart:** [https://qdrant.tech/documentation/quickstart/](https://qdrant.tech/documentation/quickstart/)  
* **Docker installation:** [https://docs.docker.com/engine/install/](https://docs.docker.com/engine/install/)  
* **Git installation:** [https://git-scm.com/install/](https://git-scm.com/install/)

---

## **Prerequisite software and API keys**

* Python 3.13  
* [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Mac/Linux) or Docker \+ WSL2 (Windows)  
* An OpenAI API key, [platform.openai.com](https://platform.openai.com/)  
* git  
* ~5 GB free disk space (Docker images ~1.3 GB, the Python environment, and the pre-populated databases and their snapshots)

---

## **1\. Clone the Repo**

```shell
git clone https://github.com/qdrant-labs/medical-copilot-workshop
cd medical-copilot-workshop
```

---

## **2\. Python Environment**

```shell
python3 -m venv .venv
source .venv/bin/activate  # Windows (WSL): same command

# optional: use `uv`
pip install --upgrade pip
pip install -r requirements.txt
```

---

## **3\. Pull Docker Images**

```shell
docker pull qdrant/qdrant:latest
docker pull neo4j:5-community
```

You can verify they pulled correctly:

```shell
docker images | grep -E "qdrant|neo4j"
```

---

## **4\. Start the Containers**

```shell
docker compose up -d
```

This spins up:

* **Qdrant** on `http://localhost:6333` — UI available at `http://localhost:6333/dashboard`  
* **Neo4j** on `http://localhost:7474` — browser UI, credentials `neo4j / workshop123`

Verify both are running:

```shell
docker compose ps
```

Both should show `running`. If anything looks off:

```shell
docker compose logs qdrant
docker compose logs neo4j
```

---

## **5\. OpenAI API Key**

Copy the example env file and add your key:

```shell
cp .env.example .env
```

Open `.env` and set your key:

```
OPENAI_API_KEY=sk-...
```

The notebooks load this file automatically. Alternatively, export it in your shell:

```shell
export OPENAI_API_KEY="sk-..."
```

---

## **6\. Sanity Check**

Run this python to confirm everything is talking to each other:

```py
from dotenv import load_dotenv
from qdrant_client import QdrantClient
from neo4j import GraphDatabase
from openai import OpenAI

load_dotenv()  # load OPENAI_API_KEY from .env (run this from the repo root)

# Qdrant
q = QdrantClient(url='http://localhost:6333')
print('Qdrant:', q.get_collections())

# Neo4j
driver = GraphDatabase.driver('bolt://localhost:7687', auth=('neo4j', 'workshop123'))
driver.verify_connectivity()
print('Neo4j: connected')
driver.close()

# OpenAI
client = OpenAI()
print('OpenAI: key loaded')
print('All good.')

```

If you see `All good.` you are set.

---

## **7\. Pre-populate the Databases**

The notebooks use a full `data/pubmed_dataset.json` corpus. Populate Qdrant and Neo4j once before running them.
 With the containers running (step 4), the venv active (step 2), and your key set (step 5):

```shell
python scripts/build_collection.py   # embeds the full dataset into Qdrant, creating 2 collections: pubmed_dense + pubmed_hybrid
python scripts/build_graph.py         # builds the citation / authorship / MeSH graph in Neo4j
```

`build_collection.py` calls the OpenAI embeddings API (a few minutes and a few cents for the full corpus); `build_graph.py` runs local Cypher.

Once the collections are built, `build_collection.py` also writes a snapshot of each (`pubmed_dense.snapshot`, `pubmed_hybrid.snapshot`, ~270 MB total) to `scripts/snapshots/`. This is a convenience: `python scripts/upload_snapshot.py` restores those snapshots straight into a fresh Qdrant, so you (or another attendee) can re-provision the collections without re-embedding, no OpenAI calls or network needed.

Verify:

* **Qdrant** — `pubmed_dense` and `pubmed_hybrid` appear at `http://localhost:6333/dashboard`
* **Neo4j** — the graph has nodes: run `MATCH (n) RETURN count(n)` in the browser at `http://localhost:7474`

---

## **Troubleshooting**

**Port already in use** Something else on your machine is occupying `6333` or `7474`. Either stop that process or change the ports in `docker-compose.yml`.  
**Docker Desktop not running** Start Docker Desktop first, then re-run `docker compose up -d`.  
**Blank Qdrant dashboard** The dashboard is a static UI served by Qdrant, a white screen is almost always cached assets. Hard-refresh (**Cmd+Shift+R**) or open it in a private window.  
**Neo4j asks you to change the password on first login** The `docker-compose.yml` sets the password to `workshop123` via `NEO4J_AUTH`. If you see a password prompt in the Neo4j browser UI, use `neo4j / workshop123`. If you started Neo4j without the compose file, the default is `neo4j / neo4j` and it will ask you to change it — update `.env` accordingly.  
**OpenAI key not found** Make sure your `.env` file exists in the repo root with `OPENAI_API_KEY=sk-...`. The notebooks load it automatically. If running scripts outside notebooks, export it in your shell.  
**WSL2 / Windows** All commands above work in a WSL2 terminal. Make sure Docker Desktop has WSL2 integration enabled under Settings → Resources → WSL Integration.  
