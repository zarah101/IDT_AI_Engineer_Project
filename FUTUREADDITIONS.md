# Future additions

These are features I would build out given more time. The pseudocode below outlines how each one would work and why I think it would improve the system.

---

## 1. Observability analysis agent

Right now the system logs every run to `traces.jsonl` but nothing actively looks at those logs. I'd want to add a second agent that reads through the traces, spots patterns that indicate something is off, and suggests specific fixes.

For example if the refinement loop is firing on most questions, that's a signal the chunks are too small or the planner is decomposing too aggressively. A human would have to notice that manually today — this agent would flag it automatically.

```
function run_observability_agent():

    traces = get_traces()

    if not enough data:
        return "Not enough runs yet to analyse"

    # calculate key metrics
    refined_rate        = how often the refinement loop fired
    avg_chunks          = average chunks retrieved per question
    avg_latency         = average total time per run
    low_chunk_runs      = runs where chunks_used < 2
    slow_runs           = runs that took over 10 seconds
    unanswered_runs     = runs where answer contains "not enough information"

    # build a summary and send to Claude
    prompt = """
        You are a RAG system diagnostic agent.
        Here are recent performance stats: {summary}

        Identify any issues and suggest specific fixes.
        Consider chunk size, overlap, score threshold,
        planner behaviour, retrieval k value, and
        knowledge base coverage.
    """

    diagnosis = call Claude API with prompt
    return diagnosis
```

This would plug into the API as a new endpoint:

```
GET /diagnose
    runs the observability agent
    returns { "issues": [...], "suggestions": [...] }
```

---

## 2. FAISS index persistence

Every time the server restarts it rebuilds the FAISS index from scratch — re-embedding all documents. For a small knowledge base that's fine but for anything larger it would be too slow.

The fix is straightforward: save the index to disk after building it the first time, then reload it on startup instead of rebuilding.

```
function build(chunks):
    if index already exists on disk:
        load it                   # fast
    else:
        embed all chunks
        build FAISS index
        save to disk              # so next startup skips this step
```

---

## 3. Re-ranking retrieved chunks

At the moment chunks are ranked purely by how similar their embedding is to the query. That's fast but not always accurate — a chunk can be topically related without actually answering the specific question.

A re-ranker would take the top candidates from FAISS and re-score each one by reading the question and chunk together, which gives a much more precise relevance score.

```
function retrieve_and_rerank(query, k=10):

    # get more candidates than we need
    candidates = faiss_search(query, k=10)

    # re-score each one against the actual question
    scores = cross_encoder.predict([(query, chunk) for chunk in candidates])

    # return only the top 3 after re-ranking
    ranked = sort candidates by scores descending
    return ranked[:3]
```

---

## 4. Conversation memory

Right now every question is treated independently. If you ask "How does the system handle failures?" and follow up with "Can you expand on the retry logic?", the second question fails because the system has no memory of what was just discussed.

Adding conversation history would fix this — each new question gets the context of what was asked before.

```
function run(question, conversation_history=[]):

    if conversation_history is not empty:
        context_question = recent history + question
    else:
        context_question = question

    result = existing pipeline with context_question

    conversation_history.append({
        "question": question,
        "answer": result.answer
    })

    return result, conversation_history
```