"""
test_agent.py — test out pipeline on sample questions + provided idt docs
"""

from ingest import load_all_documents, chunk_text
from agent import Agent
import json


if __name__ == "__main__":
    # Load and chunk documents
    text = load_all_documents("data")
    chunks = chunk_text(text)
    print(f"Loaded {len(chunks)} chunks from knowledge base.\n")

    agent = Agent(chunks)

    # write test questions here
    questions = [
        "What is a unified mission ontology?",
        "What is mission engineering?",
        "How many songs has Justin Bieber produced?",  # should not work, fallback logic should activate
    ]

    for question in questions:
        result = agent.run(question)
        print("\n" + "="*60)
        print(f"RESULT SUMMARY")
        print("="*60)
        print(json.dumps({
            "question": question,
            "answer": result["answer"],
            "sub_questions": result["sub_questions"],
            "chunks_used": result["chunks_used"],
            "refined": result["refined"],
            "latency_total_s": result["latency"].get("total"),
        }, indent=2))