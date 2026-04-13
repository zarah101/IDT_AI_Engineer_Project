"""
planner.py 

want to create a query decomposition 
	- a single search for a full query might be too broad, multiple focused searches helps retrieve the 	  most relevant information

model="claude-sonnet-4-20250514" - general medium sized model, can replace with whatever you need
"""

import anthropic

client = anthropic.Anthropic()


def plan(question: str) -> list[str]:
    """
    break down a question into 2-4 questions
    fall back to [question] if decomp fails
    """
    prompt = f"""You are a query decomposition system for a RAG pipeline.

Break this question into 2 to 4 focused sub-questions that together cover all aspects needed to answer it.

Rules:
- Output ONLY the sub-questions, one per line
- Each sub-question must end with a ?
- No numbering, labels, or extra text
- No repeating the original question verbatim

Question: {question}"""

    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}]
        )

        raw = response.content[0].text.strip()

        # only accept lines that end with "?" and look like questions
        sub_questions = [
            line.strip()
            for line in raw.split("\n")
            if line.strip().endswith("?") and len(line.strip()) > 10
        ]

        # return og question if sub-questions not valid
        if not sub_questions:
            print("[Planner] Warning: decomposition returned no valid sub-questions. Using original.")
            return [question]

        # max questions is 4
        return sub_questions[:4]

    except Exception as e:
        print(f"[Planner] Error during planning: {e}. Falling back to original question.")
        return [question]