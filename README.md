# Agentic RAG System

A production-adjacent question-answering system over an internal knowledge base. Instead of a single retrieval call, this system plans, retrieves iteratively, reasons, and refines — only answering when it has enough grounded context to do so.

---

## How to run

**1. Clone the repo and set up your environment**
```bash
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

**2. Add your API key**
```bash
cp .env.example .env
# Open .env and replace your_api_key_here with your real Anthropic API key
```

**3. Add documents to the data/ folder**

Drop `.pdf` or `.txt` files into the `data/` folder. These become your knowledge base.

**4. Start the API server**
```bash
uvicorn api:app --reload
```

**5. Open the interactive docs**

Visit `http://localhost:8000/docs` in your browser to test all endpoints.

---

## Endpoints

| Method | Path | What it does |
|--------|------|--------------|
| POST | `/ask` | Ask a question, get a grounded answer |
| GET | `/traces` | See recent run logs |
| GET | `/stats` | Summary statistics across all runs |
| GET | `/health` | Check if the service is running |

**Example request:**
```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How does the system handle failures?"}'
```

**Example response:**
```json
{
  "answer": "System X handles failures using retry logic...",
  "sub_questions": ["What retry logic is used?", "What fallback services exist?"],
  "chunks_used": 2,
  "refined": false,
  "latency": {"guardrail": 0.4, "plan": 0.6, "retrieve": 0.3, "reason": 0.8, "total": 2.1}
}
```

---

## Project structure

```
project/
├── api.py              # HTTP layer — FastAPI endpoints
├── agent.py            # Main pipeline orchestrator
├── planner.py          # Query decomposition
├── vector_store.py     # Embeddings and FAISS search
├── ingest.py           # Document loading and chunking
├── observability.py    # Structured trace logging
├── test_agent.py       # Local test runner
├── requirements.txt    # Dependencies
├── .env.example        # API key template
├── data/               # Put your documents here
└── traces.jsonl        # Auto-generated run logs (gitignored)
```

---

## Design choices

### Why agentic RAG instead of single-shot RAG?

The simpler approach would be to take the question, search for similar text, and immediately generate an answer. That works for simple questions but falls apart on complex ones. If someone asks something that has multiple parts to it, a single search pulls in different directions and might miss the best information for either part.

My system breaks the question down first, does a separate search for each part, checks whether the answer it got is actually good, and retries if it isn't. It's making decisions at each step rather than just blindly running through a fixed process.

### Why Claude for planning and answering instead of a local model?

The original code used a model called Flan-T5 running locally. The problem was it kept echoing back parts of the prompt, cutting answers short, and not following the formatting rules I gave it. It also loaded two large models at the same time which risks running out of memory.

Switching to Claude via the API fixed all of that. The output is reliable enough that the system rarely has to fall back to defaults, and there's no memory pressure since the model runs on Anthropic's servers, not my machine.

### Why FAISS with all-MiniLM-L6-v2 for embeddings?

The embedding model converts text into numbers that capture meaning — so two sentences that mean similar things end up close together mathematically. I used all-MiniLM-L6-v2 because it runs locally with no API cost, it's fast, and it's accurate enough for most knowledge base search tasks.

FAISS is the tool that stores those numbers and finds the closest matches when you search. It's purpose built for this kind of lookup and handles it very efficiently.

The tradeoff is that the index gets rebuilt from scratch every time the server restarts. For a small knowledge base that's fine, but at scale you'd want to save it to disk and reload it instead.

### Why a refinement loop?

The first retrieval pass doesn't always find enough useful information — especially on a small or sparse knowledge base. Rather than just returning a bad answer, the system checks whether the answer looks grounded. If it says it doesn't have enough information, or if fewer than two chunks were retrieved, it tries again with a broader search.

The cost is one extra API call when it fires. The benefit is catching cases where the first pass was too narrow and would have returned a useless answer.


### Why a guardrail before retrieval?

If someone asks something harmful or completely off topic, there's no point running the full pipeline — it wastes time and API credits. The guardrail is a quick classification call that happens first. It only needs to return yes or no so I set the token limit very low, which keeps it fast. If it returns no, the system rejects the question immediately without doing any retrieval.

### Why JSONL for trace logging?

Every question and answer gets saved to a log file so you can see what the system has been doing. I used JSONL format which means one record per line rather than one big file. The reason is that appending to a JSONL file is a single fast write — you just add a line at the end. If I'd used a regular JSON file I'd have to read the whole thing, add to it, and rewrite it every single time a question gets asked. For a log file that grows constantly, that gets slow fast.

### Why FastAPI?

FastAPI automatically generates interactive documentation from the code itself, so anyone can open a browser, go to /docs, and see exactly what each endpoint does and test it without any extra setup. It also validates incoming requests automatically — if someone sends the wrong data type, it gets rejected before reaching the pipeline. For a project that needs to demonstrate clear APIs, it makes the contract visible and testable immediately.

---

## Observability

Every run is logged to `traces.jsonl`. Each record contains:

- `timestamp` — when the question was asked (UTC)
- `question` — the original question
- `sub_questions` — what the planner broke it into
- `chunks_used` — how many chunks were retrieved after filtering
- `refined` — whether the refinement loop fired
- `answer` — the final answer
- `latency` — time in seconds for each pipeline step

The `/stats` endpoint summarizes these across all runs:

```json
{
  "total_runs": 10,
  "refined_count": 2,
  "refined_rate": "20%",
  "avg_chunks_used": 2.1,
  "avg_latency_seconds": 2.4
}
```

---

## Limitations and potential improvements

- **Index persistence** — Every time the server restarts it has to re-embed all documents and rebuild the search index from scratch. For a small knowledge base this is fine, but for a large one it could take minutes. The fix would be saving the index to disk and reloading it instead of rebuilding it every time.
- **Chunk size tuning** — The chunk size of 500 characters works fine for general documents but isn't tuned for any specific document type. If answers seem incomplete or irrelevant, adjusting the chunk size up or down and re-running ingestion would likely improve retrieval quality.
- **Re-ranking** — Chunks are ranked purely by how similar they are to the query as a whole. A re-ranker would re-score each chunk based on how well it actually answers the specific question, which would improve the quality of what gets passed to Claude for generation.
- **Multi-turn conversations** — Every question is treated independently with no memory of previous questions. A follow up like 'can you expand on that?' would fail because the system doesn't know what 'that' refers to. Adding conversation history would allow natural back and forth dialogue.
- **PDF text extraction** — `pypdf` extracts text from PDFs but cannot read content embedded in figures, images, or some table formats. Information contained in diagrams or figure captions in the source documents may not be retrievable. For production use, a more robust PDF parser or OCR pipeline would improve coverage.