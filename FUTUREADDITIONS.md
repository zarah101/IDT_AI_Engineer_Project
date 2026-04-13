# Future additions

This file outlines planned improvements that would be added given more time.
Each section includes the motivation, pseudocode, and expected impact.

---

## 1. Observability analysis agent

### Motivation

The current observability system passively logs traces to `traces.jsonl`.
A second agent could actively read those traces, detect patterns that indicate
problems, and suggest concrete fixes — turning logs from a record into actionable intelligence.

For example: if the refinement loop fires on 80% of questions, that suggests
the chunk size is too small or the planner is decomposing too aggressively.
A human would have to notice this manually today. An agent could flag it automatically.

### Pseudocode

```
function run_observability_agent():

    # 1. Load all traces from traces.jsonl
    traces = get_traces()

    if not enough traces to analyse:
        return "Not enough data yet — ask more questions first"

    # 2. Compute metrics
    refined_rate        = count of traces where refined=True / total traces
    avg_chunks          = average chunks_used across all traces
    avg_latency         = average latency.total across all traces
    low_chunk_runs      = traces where chunks_used < 2
    slow_runs           = traces where latency.total > 10 seconds
    unanswered_runs     = traces where answer contains "not enough information"

    # 3. Build a summary to send to Claude
    summary = {
        total_runs,
        refined_rate,
        avg_chunks,
        avg_latency,
        example_low_chunk_questions,   # the actual questions that got < 2 chunks
        example_unanswered_questions,  # questions the system couldn't answer
        example_slow_questions,        # questions that took longest
    }

    # 4. Ask Claude to diagnose issues and suggest fixes
    prompt = """
        You are a RAG system diagnostic agent.
        Here are the performance statistics from recent runs: {summary}

        Identify any issues and suggest specific, actionable fixes.
        Consider: chunk size, overlap, score threshold, planner behaviour,
        retrieval k value, and knowledge base coverage.
    """

    diagnosis = call Claude API with prompt

    # 5. Return the diagnosis
    return diagnosis


# Example output the agent might produce:
#
# ISSUES FOUND:
#
# 1. High refinement rate (78%)
#    The refinement loop is firing on most questions, which means the first
#    retrieval pass is regularly failing. Likely cause: chunk_size=500 is too
#    small for your documents, splitting related content across too many chunks.
#    Suggestion: increase chunk_size to 800-1000 and re-run ingestion.
#
# 2. Three questions returned "not enough information"
#    Questions about "deployment process" and "authentication flow" found no
#    relevant chunks. The knowledge base may not cover these topics.
#    Suggestion: add documents covering deployment and authentication to data/.
#
# 3. Average latency 6.2 seconds
#    The guardrail step is taking 1.8s on average — unusually high.
#    Suggestion: switch the guardrail model to claude-haiku for faster classification.
```

### Where it fits in the project

```
observability_agent.py    # new file — the diagnostic agent
api.py                    # add a GET /diagnose endpoint that runs it
```

### New endpoint

```
GET /diagnose
    calls run_observability_agent()
    returns { "issues": [...], "suggestions": [...] }
```

---

## 2. FAISS index persistence

### Motivation

Currently the FAISS index is rebuilt from scratch every time the server starts.
For a large knowledge base this could take minutes. Saving the index to disk
means startup is instant after the first run.

### Pseudocode

```
# In vector_store.py

function build(chunks):
    if index file already exists on disk:
        load index from disk          # fast — skips re-embedding
    else:
        embed all chunks
        build FAISS index
        save index to disk            # so next startup is fast

function save():
    db.save_local("faiss_index")

function load():
    db = FAISS.load_local("faiss_index", embeddings)
```

---

## 3. Re-ranking retrieved chunks

### Motivation

FAISS ranks chunks by embedding similarity to the query. This is fast but
imprecise — the embedding captures general topic similarity, not whether the
chunk actually answers the specific question. A cross-encoder re-ranker reads
the question and each chunk together and produces a more accurate relevance score.

### Pseudocode

```
# In vector_store.py or agent.py

function retrieve_and_rerank(query, k=10):

    # Step 1: retrieve more candidates than we need
    candidates = faiss_search(query, k=10)

    # Step 2: re-score each candidate with a cross-encoder
    # cross-encoder reads (query, chunk) together — more accurate than embeddings
    scores = cross_encoder.predict([(query, chunk) for chunk in candidates])

    # Step 3: sort by re-ranker score and keep top 3
    ranked = sort candidates by scores descending
    return ranked[:3]
```

---

## 4. Conversation memory

### Motivation

Every question is currently treated independently. A follow-up like
"can you expand on the retry logic?" fails because the agent has no memory
of what was just discussed.

### Pseudocode

```
# In agent.py

function run(question, conversation_history=[]):

    # Prepend recent history to the question for context
    if conversation_history is not empty:
        context_question = summarise_history(conversation_history) + question
    else:
        context_question = question

    # Run normal pipeline with context-aware question
    result = existing pipeline with context_question

    # Append this turn to history for next call
    conversation_history.append({
        "question": question,
        "answer": result.answer
    })

    return result, conversation_history
```