import os
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings
from app.services.embedding_service import EmbeddingService

logger = logging.getLogger(__name__)


class VectorService:
    """Manages persistent ChromaDB collections, vector embeddings, and RAG retrieval."""

    def __init__(
        self,
        persist_directory: str,
        embedding_service: Optional[EmbeddingService] = None,
    ):
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.embedding_service = embedding_service or EmbeddingService()

        # Initialize ChromaDB persistent client
        self.client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=Settings(anonymized_telemetry=False, is_persistent=True),
        )
        self.collection_name = "quiz_documents"
        self._get_or_create_collection()

    def _get_or_create_collection(self):
        """Gets or creates the master Chroma collection."""
        try:
            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as e:
            logger.error(f"Error creating Chroma collection: {e}")
            raise

    def store_document_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        """
        Generates embeddings and saves document chunks into ChromaDB.
        
        Args:
            chunks: List of chunk dictionaries from ChunkingService
        
        Returns:
            Number of chunks stored
        """
        if not chunks:
            return 0

        # Remove existing chunks for this document if re-indexing
        doc_id = chunks[0]["document_id"]
        self.delete_document_chunks(doc_id)

        texts = [c["text"] for c in chunks]
        ids = [c["id"] for c in chunks]
        metadatas = [
            {
                "document_id": str(c["document_id"]),
                "filename": str(c.get("filename", "")),
                "chunk_index": int(c.get("chunk_index", 0)),
                "page": int(c.get("page", 1)),
                "section": str(c.get("section", "")),
                "word_count": int(c.get("word_count", 0)),
            }
            for c in chunks
        ]

        # Generate embeddings
        embeddings = self.embedding_service.embed_documents(texts)

        # Batch insert into Chroma (chunks of 100)
        batch_size = 100
        for i in range(0, len(ids), batch_size):
            end = i + batch_size
            self.collection.add(
                ids=ids[i:end],
                embeddings=embeddings[i:end],
                documents=texts[i:end],
                metadatas=metadatas[i:end],
            )

        logger.info(f"Successfully stored {len(chunks)} chunks for document {doc_id} in ChromaDB.")
        return len(chunks)

    def retrieve_relevant_chunks(
        self,
        query: str,
        document_id: Optional[str] = None,
        top_k: int = 6,
    ) -> List[Dict[str, Any]]:
        """
        Retrieves the top_k most semantically relevant chunks for a given query,
        optionally filtered to a specific document.
        """
        where_filter = {"document_id": str(document_id)} if document_id else None
        query_embedding = self.embedding_service.embed_query(query)

        try:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, max(1, self.collection.count())),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as e:
            logger.warning(f"Error during vector query ({e}). Attempting unconditional retrieval.")
            try:
                results = self.collection.query(
                    query_embeddings=[query_embedding],
                    n_results=min(top_k, max(1, self.collection.count())),
                    include=["documents", "metadatas", "distances"],
                )
            except Exception as e2:
                logger.error(f"Vector search failed completely: {e2}")
                return []

        chunks = []
        if results and results.get("documents") and len(results["documents"]) > 0:
            docs = results["documents"][0]
            metas = results.get("metadatas", [[]])[0]
            dists = results.get("distances", [[]])[0]
            ids = results.get("ids", [[]])[0]

            for doc_text, meta, dist, chunk_id in zip(docs, metas, dists, ids):
                chunks.append({
                    "id": chunk_id,
                    "text": doc_text,
                    "metadata": meta,
                    "distance": dist,
                    "relevance_score": round(1.0 - (dist if dist is not None else 0.5), 3),
                })

        return chunks

    def get_all_chunks_for_document(self, document_id: str) -> List[Dict[str, Any]]:
        """Retrieves all chunks belonging to a document ordered by chunk_index."""
        try:
            results = self.collection.get(
                where={"document_id": str(document_id)},
                include=["documents", "metadatas"],
            )
            chunks = []
            if results and results.get("documents"):
                for doc_text, meta, chunk_id in zip(
                    results["documents"], results["metadatas"], results["ids"]
                ):
                    chunks.append({
                        "id": chunk_id,
                        "text": doc_text,
                        "metadata": meta,
                        "chunk_index": meta.get("chunk_index", 0),
                    })
                # Sort by chunk_index
                chunks.sort(key=lambda x: x["chunk_index"])
            return chunks
        except Exception as e:
            logger.error(f"Error fetching chunks for doc {document_id}: {e}")
            return []

    def delete_document_chunks(self, document_id: str) -> int:
        """Deletes all chunks associated with a document."""
        try:
            # Check existing count
            existing = self.collection.get(where={"document_id": str(document_id)})
            if existing and existing.get("ids"):
                self.collection.delete(ids=existing["ids"])
                logger.info(f"Deleted {len(existing['ids'])} chunks for document {document_id}")
                return len(existing["ids"])
        except Exception as e:
            logger.warning(f"Error deleting chunks for doc {document_id}: {e}")
        return 0

    def get_collection_stats(self) -> Dict[str, Any]:
        """Returns diagnostic statistics about the Chroma vector store."""
        try:
            count = self.collection.count()
            return {"status": "healthy", "total_chunks": count, "persist_dir": str(self.persist_directory)}
        except Exception as e:
            return {"status": "error", "error": str(e), "total_chunks": 0}
