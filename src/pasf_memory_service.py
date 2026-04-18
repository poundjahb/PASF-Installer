import os
from mem0 import Memory


class MemoryService:
    """PASF Knowledge Management Service for soft-agency."""

    def __init__(self, collection_name="agency_core"):
        pc1_url = "http://192.168.10.102:11434"
        os.environ["OLLAMA_HOST"] = pc1_url
        os.environ["OPENAI_API_KEY"] = "sk-no-key-required"

        current_dir = os.path.dirname(__file__)
        self.storage_path = os.path.join(current_dir, "vector_store")

        self.config = {
            "vector_store": {
                "provider": "chroma",
                "config": {"path": self.storage_path, "collection_name": collection_name},
            },
            "llm": {
                "provider": "ollama",
                "config": {"model": "llama3.2:3b"},
            },
            "embedder": {
                "provider": "ollama",
                "config": {"model": "nomic-embed-text"},
            },
        }
        self.client = Memory.from_config(self.config)

    def learn(self, text: str, user_id: str):
        clean_user_id = str(user_id)
        try:
            return self.client.add(text, user_id=clean_user_id)
        except Exception as e:
            raise Exception(f"Memory Write Failure: {str(e)}")

    def recall(self, query: str, user_id: str):
        results = self.client.search(query, filters={"user_id": user_id})
        if isinstance(results, list) and len(results) > 0:
            return results[0].get("memory", results[0])
        if isinstance(results, dict) and "results" in results and len(results["results"]) > 0:
            return results["results"][0].get("memory", results["results"][0])
        return None
