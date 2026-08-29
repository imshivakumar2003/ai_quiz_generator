import logging
from typing import Optional, List, Dict, Any
from app.database import db
from app.models.document import Document
from app.models.quiz import Quiz, Question
from app.schemas.quiz_schema import QuizGenerationRequest, MCQQuestionSchema
from app.services.vector_service import VectorService
from app.services.llm_service import LLMService, OllamaUnavailableError, LLMGenerationError
from app.services.document_service import DocumentService
from app.services.chunking_service import ChunkingService

logger = logging.getLogger(__name__)


class QuizService:
    """Orchestrates RAG context retrieval, prompt construction, LLM generation, and persistence."""

    def __init__(
        self,
        vector_service: VectorService,
        llm_service: LLMService,
        document_service: DocumentService,
        chunking_service: ChunkingService,
    ):
        self.vector_service = vector_service
        self.llm_service = llm_service
        self.document_service = document_service
        self.chunking_service = chunking_service

    def generate_quiz_from_document(
        self,
        document_id: str,
        request_data: QuizGenerationRequest,
    ) -> Quiz:
        """
        Executes full RAG workflow to generate a quiz from an uploaded document.
        """
        document = db.session.get(Document, document_id)
        if not document:
            raise ValueError(f"Document with ID {document_id} not found.")

        # Ensure document is indexed
        if document.processing_status != "indexed" or document.chunk_count == 0:
            self._index_document_if_needed(document)

        # Retrieve relevant context chunks
        context_chunks = self._retrieve_context(document, request_data)
        if not context_chunks:
            raise ValueError("No readable text chunks found for this document to generate questions.")

        # Call LLM with RAG context
        validated_questions = self.llm_service.generate_quiz(
            context_chunks=context_chunks,
            question_count=request_data.question_count,
            difficulty=request_data.difficulty,
            options_count=request_data.options_count,
            topic=request_data.topic,
            custom_instructions=request_data.custom_instructions,
        )

        # Determine quiz title
        quiz_title = request_data.title
        if not quiz_title:
            doc_base = document.original_filename.rsplit(".", 1)[0]
            topic_suffix = f" - {request_data.topic}" if request_data.topic else ""
            quiz_title = f"{doc_base}{topic_suffix} Assessment"

        # Persist Quiz and Questions
        quiz = Quiz(
            document_id=document.id,
            title=quiz_title,
            topic=request_data.topic,
            difficulty=request_data.difficulty,
            question_count=len(validated_questions),
            model_used=self.llm_service.model,
        )
        db.session.add(quiz)
        db.session.flush()  # get quiz.id

        for idx, q in enumerate(validated_questions, start=1):
            question_record = Question(
                quiz_id=quiz.id,
                order_num=idx,
                question_text=q.question,
                options=q.options,
                correct_answer=q.correct_answer,
                explanation=q.explanation,
                difficulty=q.difficulty or request_data.difficulty,
                source=q.source or document.original_filename,
            )
            db.session.add(question_record)

        db.session.commit()
        logger.info(f"Created Quiz {quiz.id} with {len(validated_questions)} questions.")
        return quiz

    def _index_document_if_needed(self, document: Document):
        """Extracts and indexes document text into ChromaDB if not already done."""
        file_path = self.document_service.upload_folder / document.filename
        pages = self.document_service.extract_text_and_metadata(file_path, document.file_type)
        chunks = self.chunking_service.chunk_document_pages(
            pages, document.id, document.original_filename
        )
        if not chunks:
            raise ValueError("Document contains no indexable content.")

        stored_count = self.vector_service.store_document_chunks(chunks)
        document.chunk_count = stored_count
        document.processing_status = "indexed"
        document.error_message = None
        db.session.commit()

    def _retrieve_context(
        self, document: Document, request_data: QuizGenerationRequest
    ) -> List[str]:
        """
        Retrieves context chunks. If a specific topic is specified, performs semantic search;
        otherwise, pulls diverse chunks distributed across the document.
        """
        if request_data.topic and request_data.topic.strip():
            # Query-based RAG search
            results = self.vector_service.retrieve_relevant_chunks(
                query=request_data.topic.strip(),
                document_id=document.id,
                top_k=min(12, max(6, request_data.question_count * 2)),
            )
            return [r["text"] for r in results]

        # General retrieval: get all chunks or evenly sampled chunks
        all_chunks = self.vector_service.get_all_chunks_for_document(document.id)
        if not all_chunks:
            # Fallback to direct document text if Chroma has no cached vectors
            try:
                file_path = self.document_service.upload_folder / document.filename
                pages = self.document_service.extract_text_and_metadata(file_path, document.file_type)
                return [p["text"] for p in pages if p.get("text")]
            except Exception:
                return []

        # If document is under 15 chunks, include all
        if len(all_chunks) <= 15:
            return [c["text"] for c in all_chunks]

        # Otherwise sample evenly across beginning, middle, and end
        step = max(1, len(all_chunks) // 12)
        sampled = [all_chunks[i]["text"] for i in range(0, len(all_chunks), step)]
        return sampled[:15]

    def get_quiz_by_id(self, quiz_id: str) -> Optional[Quiz]:
        """Retrieves a quiz by UUID."""
        return db.session.get(Quiz, quiz_id)

    def delete_quiz(self, quiz_id: str) -> bool:
        """Deletes a quiz and associated questions/attempts."""
        quiz = db.session.get(Quiz, quiz_id)
        if not quiz:
            return False
        db.session.delete(quiz)
        db.session.commit()
        return True
