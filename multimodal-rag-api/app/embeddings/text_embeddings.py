from langchain_huggingface import HuggingFaceEmbeddings
from langsmith import traceable


class TextEmbeddingService:

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.model = HuggingFaceEmbeddings(
            model_name=model_name
        )
        

    @traceable(name="embed_documents", run_type="embedding")
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.model.embed_documents(texts)

    @traceable(name="embed_query", run_type="embedding")
    def embed_query(self, query: str) -> list[float]:
        return self.model.embed_query(query)