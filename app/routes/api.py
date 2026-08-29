import logging
from flask import Blueprint, jsonify, request, current_app
from app.models.document import Document
from app.models.quiz import Quiz
from app.models.attempt import QuizAttempt
from app.schemas.quiz_schema import QuizGenerationRequest, QuizSubmissionRequest
from app.services.llm_service import OllamaUnavailableError, LLMGenerationError
from app.services.document_service import DocumentProcessingError

logger = logging.getLogger(__name__)
api_bp = Blueprint("api", __name__)


@api_bp.route("/health", methods=["GET"])
def health_check():
    """Returns overall application health and dependencies status."""
    llm_svc = current_app.extensions["llm_service"]
    vector_svc = current_app.extensions["vector_service"]

    ollama_health = llm_svc.check_health()
    vector_health = vector_svc.get_collection_stats()

    return jsonify({
        "status": "healthy",
        "app": "AI Quiz Generator",
        "ollama": ollama_health,
        "vector_store": vector_health,
        "documents_count": Document.query.count(),
        "quizzes_count": Quiz.query.count(),
        "attempts_count": QuizAttempt.query.count(),
    })


@api_bp.route("/ollama/status", methods=["GET"])
def ollama_status():
    """Checks real-time connection to the Ollama server."""
    llm_svc = current_app.extensions["llm_service"]
    return jsonify(llm_svc.check_health())


@api_bp.route("/documents", methods=["GET"])
def get_documents():
    """Returns a list of all documents."""
    docs = Document.query.order_by(Document.created_at.desc()).all()
    return jsonify({"documents": [d.to_dict() for d in docs]})


@api_bp.route("/documents/<doc_id>", methods=["GET"])
def get_document_detail(doc_id):
    """Returns details and chunks of a specific document."""
    doc = Document.query.get(doc_id)
    if not doc:
        return jsonify({"error": "Document not found"}), 404

    vector_svc = current_app.extensions["vector_service"]
    chunks = vector_svc.get_all_chunks_for_document(doc.id)

    data = doc.to_dict()
    data["chunks"] = chunks
    return jsonify(data)


@api_bp.route("/documents/<doc_id>", methods=["DELETE"])
def delete_document_api(doc_id):
    """Deletes a document and its vector embeddings."""
    doc = Document.query.get(doc_id)
    if not doc:
        return jsonify({"error": "Document not found"}), 404

    doc_svc = current_app.extensions["document_service"]
    vector_svc = current_app.extensions["vector_service"]

    try:
        f_path = doc_svc.upload_folder / doc.filename
        if f_path.exists():
            f_path.unlink()
    except Exception as e:
        logger.warning(f"Failed deleting file from disk: {e}")

    vector_svc.delete_document_chunks(doc.id)

    from app.database import db
    db.session.delete(doc)
    db.session.commit()

    return jsonify({"success": True, "message": "Document deleted successfully."})


@api_bp.route("/quizzes", methods=["GET"])
def get_quizzes():
    """Returns a list of all quizzes."""
    quizzes = Quiz.query.order_by(Quiz.created_at.desc()).all()
    return jsonify({"quizzes": [q.to_dict() for q in quizzes]})


@api_bp.route("/quizzes/<quiz_id>", methods=["GET"])
def get_quiz_detail(quiz_id):
    """Returns quiz details with full questions."""
    quiz_svc = current_app.extensions["quiz_service"]
    quiz = quiz_svc.get_quiz_by_id(quiz_id)
    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404
    return jsonify(quiz.to_dict(include_questions=True))


@api_bp.route("/quizzes/generate", methods=["POST"])
def generate_quiz_api():
    """Generates a quiz from document via JSON payload."""
    if not request.is_json:
        return jsonify({"error": "Request body must be JSON"}), 400

    try:
        payload = request.get_json()
        req_data = QuizGenerationRequest(**payload)
        if not req_data.document_id:
            return jsonify({"error": "document_id is required"}), 400

        quiz_svc = current_app.extensions["quiz_service"]
        quiz = quiz_svc.generate_quiz_from_document(
            document_id=req_data.document_id,
            request_data=req_data,
        )
        return jsonify({"success": True, "quiz": quiz.to_dict(include_questions=True)}), 201

    except OllamaUnavailableError as e:
        return jsonify({"error": str(e), "error_type": "ollama_unavailable"}), 503
    except (LLMGenerationError, ValueError) as e:
        return jsonify({"error": str(e), "error_type": "generation_failed"}), 400
    except Exception as e:
        logger.error(f"API generation error: {e}", exc_info=True)
        return jsonify({"error": f"Internal error: {str(e)}"}), 500


@api_bp.route("/quizzes/<quiz_id>/submit", methods=["POST"])
def submit_quiz_api(quiz_id):
    """Grades submitted candidate answers and returns evaluation report."""
    if not request.is_json:
        return jsonify({"error": "Request body must be JSON"}), 400

    try:
        payload = request.get_json()
        sub_req = QuizSubmissionRequest(**payload)

        eval_svc = current_app.extensions["evaluation_service"]
        attempt = eval_svc.evaluate_submission(
            quiz_id=quiz_id,
            answers=sub_req.answers,
            candidate_name=sub_req.candidate_name,
            time_taken_seconds=sub_req.time_taken_seconds,
        )
        return jsonify({"success": True, "attempt": attempt.to_dict(include_answers=True)})

    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        logger.error(f"API submission error: {e}", exc_info=True)
        return jsonify({"error": f"Internal error: {str(e)}"}), 500


@api_bp.route("/results/<attempt_id>", methods=["GET"])
def get_result_api(attempt_id):
    """Returns result data for a specific quiz attempt."""
    eval_svc = current_app.extensions["evaluation_service"]
    attempt = eval_svc.get_attempt_by_id(attempt_id)
    if not attempt:
        return jsonify({"error": "Attempt not found"}), 404
    return jsonify(attempt.to_dict(include_answers=True))
