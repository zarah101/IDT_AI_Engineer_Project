# Different from the other .py files, while they were pure python scripts this file creates an HTTP server

from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# import my files
from ingest import load_all_documents, chunk_text
from agent import Agent
from observability import get_traces, get_stats, clear_traces

#FastAPI will auto check requests have the right fields and format responses correctly
class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
    sub_questions: list[str]
    chunks_used: int
    refined: bool
    latency: dict

#initialize agent
from typing import Optional
agent: Optional[Agent] = None

#opening routine - loads docs, chunks, builds agent - yield signals startup is done
@asynccontextmanager
async def lifespan(app: FastAPI):
    global agent
    print("[API] Loading knowledge base...")
    text = load_all_documents("data")
    chunks = chunk_text(text)
    agent = Agent(chunks)
    print(f"[API] Ready. {len(chunks)} chunks loaded.")
    yield

#create web server, bring in above lifespan
app = FastAPI(
    title="Agentic RAG API",
    description="A multi-step retrieval system over an internal knowledge base.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    if agent is None:
        raise HTTPException(status_code=503, detail="Agent not initialized yet.")

    result = agent.run(request.question)
    return result

#Get last 10 traces
@app.get("/traces")
def traces(last_n: int = 10):
    return {"traces": get_traces(last_n=last_n)}

#call get_stats from observability.py
@app.get("/stats")
def stats():
    return get_stats()

#ping to see if service is working
@app.get("/health")
def health():
    return {
        "status": "ok",
        "agent_ready": agent is not None,
    }