"""
agent.py — agentic RAG system: plan → retrieve → reason → refine → answer

adjustments:
- put in claude API
- added in proper guardrail
"""

import time
import anthropic
from planner import plan
from vector_store import VectorStore
from observability import log_trace

client = anthropic.Anthropic()

# placing thresholds at top of file for easy tuning
# no distance larger than 1.5
SCORE_THRESHOLD = 1.5

# need at least 2 chunks before trusting answer
MIN_CHUNKS_FOR_CONFIDENCE = 2


class Agent:
    def __init__(self, chunks: list[str]):
        self.store = VectorStore()
        self.store.build(chunks)


# run will return answer and metadata about how run went
    def run(self, question: str) -> dict:
        timings = {}
        print(f"\n{'='*60}")
        print(f"[Agent] Question: {question}")
        print('='*60)

        # GUARDRAIL

        t0 = time.time()
        if not self._is_on_topic(question):
            return {
                "answer": "I can only answer questions related to the provided data."
                          "This question appears to be outside that scope.",
                "sub_questions": [],
                "chunks_used": 0,
                "refined": False,
                "latency": {"guardrail": round(time.time() - t0, 2)}
            }
        timings["guardrail"] = round(time.time() - t0, 2)

        # STEP 1: PLAN from planner.py
        t1 = time.time()
        sub_questions = plan(question)
        timings["plan"] = round(time.time() - t1, 2)
        print(f"\n[Planner] Sub-questions ({len(sub_questions)}):")
        for sq in sub_questions:
            print(f"  · {sq}")

        # STEP 2: RETRIEVE (multi-step)
	# underscore indicates that it is internally called "_retrieve"
        t2 = time.time()
        all_context = self._retrieve(sub_questions, k=3)
        timings["retrieve"] = round(time.time() - t2, 2)
        print(f"\n[Retriever] Unique chunks after dedup + score filter: {len(all_context)}")

        # STEP 3: REASON 
	# use og question to generate answer, sub-questions are utilized only for retrieval
        t3 = time.time()
        answer = self._generate_answer(question, all_context)
        timings["reason"] = round(time.time() - t3, 2)
        refined = False

        # STEP 4: REFINE 
	# created a boolean insufficient, will broaden search if TRUE
        insufficient = (
            "not enough information" in answer.lower()
            or "cannot answer" in answer.lower()
            or len(all_context) < MIN_CHUNKS_FOR_CONFIDENCE
        )
        if insufficient:
            print("\n[Agent] Insufficient context detected — triggering refinement...")
            t4 = time.time()
            broader_context = self._retrieve([question], k=5)  # broader, direct search
            if len(broader_context) > len(all_context):
                answer = self._generate_answer(question, broader_context)
                all_context = broader_context
                refined = True
            timings["refine"] = round(time.time() - t4, 2)

        # OBSERVABILITY REPORT 
        total = round(sum(timings.values()), 2)
        latency = {**timings, "total": total}

        print(f"\n[Observability]")
        print(f"  Chunks used : {len(all_context)}")
        print(f"  Refined     : {refined}")
        print(f"  Latency (s) : {latency}")
        print(f"\n[Final Answer]:\n{answer}\n")

        log_trace(
            question=question,
            sub_questions=sub_questions,
            chunks_used=len(all_context),
            refined=refined,
            answer=answer,
            latency=latency,
        )

        return {
            "answer": answer,
            "sub_questions": sub_questions,
            "chunks_used": len(all_context),
            "refined": refined,
            "latency": latency,
        }


    # define extra functions

    def _retrieve(self, queries: list[str], k: int = 3) -> list[str]:
        """
        retrieve top-k chunks for each query, filter for score threshold, deduplicate.
	seen returns only unique values
        """

        seen = set()
        results = []

        for q in queries:
            scored = self.store.search_with_scores(q, k=k)
            for chunk, score in scored:
                # lower score = better
                if score > SCORE_THRESHOLD:
                    continue
                key = " ".join(chunk.lower().split())  # normalize 
                if key not in seen:
                    seen.add(key)
                    results.append(chunk)
                    print(f"  [chunk score={score:.3f}] {chunk[:80]}…")

        return results

    def _generate_answer(self, question: str, context_chunks: list[str]) -> str:
        """CAN ONLY USE PROVIDED CONTEXT, NOT TRAINING DATA"""
        if not context_chunks:
            context_text = "(No relevant context found.)"
        else:
            context_text = "\n\n---\n\n".join(context_chunks)

        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=600,
            system=(
                "You are a precise Q&A assistant. Answer questions using ONLY "
                "the provided context. If the context is insufficient, say "
                "'Not enough information in the knowledge base to answer this.' "
                "Do not make up facts. Be concise (3-6 sentences)."
            ),
            messages=[{
                "role": "user",
                "content": f"Context:\n{context_text}\n\nQuestion: {question}"
            }]
        )
        return response.content[0].text.strip()

    def _is_on_topic(self, question: str) -> bool:
        """
        yes or no if the question is reasonable

        use max_tokens = 10, a very small prompt to keep latency low.
        """
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=10,
            system=(
                "You are a question classifier. Reply with only 'yes' or 'no'. "
                "Answer 'yes' if the question is a reasonable information-seeking question "
                "that a document Q&A system should answer. "
                "Answer 'no' if it is harmful, abusive, or completely unrelated to any "
                "possible business/technical knowledge base."
            ),
            messages=[{"role": "user", "content": question}]
        )
        verdict = response.content[0].text.strip().lower()
        if verdict != "yes":
            print(f"[Guardrail] Rejected question (verdict='{verdict}'): {question}")
        return verdict == "yes"