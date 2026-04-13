"""
observability.py — trace logging for pipeline

every call to run() produces line in jsonl file

Usage:
    from observability import log_trace, get_traces, clear_traces

    # At the end of agent.run(), call:
    log_trace(
        question="How does the system handle failures?",
        sub_questions=["What retry logic...", "What fallback..."],
        chunks_used=2,
        refined=False,
        answer="System X handles failures using...",
        latency={"guardrail": 0.4, "plan": 0.6, "retrieve": 0.3, "reason": 0.8, "total": 2.1}
    )
"""

import json
import os
from datetime import datetime, timezone

# where traces are written
TRACE_LOG_PATH = "traces.jsonl"


def log_trace(
    question: str,
    sub_questions: list[str],
    chunks_used: int,
    refined: bool,
    answer: str,
    latency: dict,
) -> dict:
    """
    trace dict
    """
    trace = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "question": question,
        "sub_questions": sub_questions,
        "chunks_used": chunks_used,
        "refined": refined,
        "answer": answer,
        "latency": latency,
    }

    # append to the log file — "a" mode adds to the end without overwriting
    with open(TRACE_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(trace) + "\n")

    return trace


def get_traces(last_n: int = None) -> list[dict]:
    """
    read all traces from the log file and return them as a list of dicts

    if last_n is provided, return only the most recent N traces
    returns an empty list if the log file doesn't exist yet
    """
    if not os.path.exists(TRACE_LOG_PATH):
        return []

    traces = []
    with open(TRACE_LOG_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                traces.append(json.loads(line))

    if last_n is not None:
        return traces[-last_n:]

    return traces


def get_stats() -> dict:
    traces = get_traces()

    if not traces:
        return {"total_runs": 0}

    total = len(traces)
    refined_count = sum(1 for t in traces if t.get("refined"))
    avg_chunks = round(sum(t.get("chunks_used", 0) for t in traces) / total, 2)
    avg_latency = round(
        sum(t.get("latency", {}).get("total", 0) for t in traces) / total, 2
    )

    return {
        "total_runs": total,
        "refined_count": refined_count,
        "refined_rate": f"{round(refined_count / total * 100, 1)}%",
        "avg_chunks_used": avg_chunks,
        "avg_latency_seconds": avg_latency,
    }


def clear_traces() -> None:
    """
    wipe trace log, reset for runs
    """
    if os.path.exists(TRACE_LOG_PATH):
        os.remove(TRACE_LOG_PATH)
        print(f"[Observability] Cleared trace log: {TRACE_LOG_PATH}")