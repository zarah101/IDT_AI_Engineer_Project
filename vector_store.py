"""
#TAKE CHUNKS -> CONVERT TO EMBEDDINGS -> STORE IN FAISS -> ALLOW SIMILARITY SEARCH

#Embeddings turn text into vectors that are readable to the machine

- Use similarity scores
= Note: for production level agent, utilize a larger model
"""

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS


class VectorStore:
    def __init__(self):
        self.embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
        self.db = None

    def build(self, chunks: list[str]):
        # no empty input
        if not chunks:
            raise ValueError("Cannot build VectorStore from empty chunk list.")
        self.db = FAISS.from_texts(chunks, self.embeddings)
        print(f"[VectorStore] Built index with {len(chunks)} chunks.")

    def search(self, query: str, k: int = 3) -> list[str]:
        # top k-chunks for query
        if self.db is None:
            raise RuntimeError("VectorStore not built yet. Call build() first.")
        results = self.db.similarity_search(query, k=k)
        return [r.page_content for r in results]

    def search_with_scores(self, query: str, k: int = 3) -> list[tuple[str, float]]:
        # use this for score based filtering
        if self.db is None:
            raise RuntimeError("VectorStore not built yet. Call build() first.")
        results = self.db.similarity_search_with_score(query, k=k)
        return [(doc.page_content, score) for doc, score in results]