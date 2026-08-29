import os
import logging
import requests
from typing import List, Optional
import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Provides embeddings for text chunks using:
    1. SentenceTransformers (local, fast, deterministic)
    2. Ollama Embeddings API (if model available)
    3. Chroma's Default / Fallback Deterministic Embedder
    """

    def __init__(self, model_name: str = "all-minilm", ollama_base_url: str = "http://localhost:11434"):
        self.model_name = model_name
        self.ollama_base_url = ollama_base_url.rstrip("/")
        self._st_model = None
        self._initialized = False

    def _ensure_model(self):
        """Lazy-loads local sentence-transformers model on first use."""
        if self._initialized:
            return
        self._initialized = True
        try:
            from sentence_transformers import SentenceTransformer
            try:
                self._st_model = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
                logger.info("Loaded cached SentenceTransformer 'all-MiniLM-L6-v2'.")
            except Exception:
                self._st_model = None
        except Exception:
            self._st_model = None

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embeds a list of document strings."""
        if not texts:
            return []

        self._ensure_model()
        # 1. Try local sentence-transformers if cached
        if self._st_model:
            try:
                embeddings = self._st_model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
                return embeddings.tolist()
            except Exception as e:
                logger.warning(f"SentenceTransformer embedding error: {e}. Trying Ollama...")

        # 2. Try Ollama embedding endpoint
        try:
            return self._embed_via_ollama(texts)
        except Exception as e:
            logger.warning(f"Ollama embedding unavailable ({e}). Using deterministic fallback.")

        # 3. Deterministic normalized hash vector fallback
        return [self._deterministic_text_vector(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        """Embeds a single query string."""
        docs = self.embed_documents([text])
        return docs[0] if docs else [0.0] * 384

    def _embed_via_ollama(self, texts: List[str]) -> List[List[float]]:
        """Calls Ollama /api/embeddings or /api/embed."""
        embeddings = []
        for t in texts:
            resp = requests.post(
                f"{self.ollama_base_url}/api/embeddings",
                json={"model": self.model_name, "prompt": t},
                timeout=10,
            )
            if resp.status_code == 200:
                data = resp.json()
                embeddings.append(data.get("embedding", []))
            else:
                raise RuntimeError(f"Ollama returned HTTP {resp.status_code}")
        return embeddings

    @staticmethod
    def _deterministic_text_vector(text: str, dim: int = 384) -> List[float]:
        """
        Creates a deterministic normalized vector based on character frequency
        and hashed n-grams. Used as a safe, crash-proof fallback.
        """
        vec = np.zeros(dim, dtype=np.float32)
        words = text.lower().split()
        for i, word in enumerate(words):
            h = hash(word) % dim
            vec[h] += 1.0 / (1.0 + np.log1p(i + 1))
        # Add char n-grams
        for i in range(len(text) - 2):
            trigram = text[i:i+3].lower()
            h = (hash(trigram) + 17) % dim
            vec[h] += 0.5
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm
        return vec.tolist()
