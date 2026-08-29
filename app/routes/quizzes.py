import logging
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    current_app,
)
from app.database import db
from app.models.document import Document
from app.models.quiz import Quiz
from app.schemas.quiz_schema import QuizGenerationRequest, QuizSubmissionRequest
from app.services.llm_service import OllamaUnavailableError, LLMGenerationError

logger = logging.getLogger(__name__)
quizzes_bp = Blueprint("quizzes", __name__, url_prefix="/quizzes")


@quizzes_bp.route("")
def list_quizzes():
    """Lists all generated quizzes."""
    quizzes = Quiz.query.order_by(Quiz.created_at.desc()).all()
    return render_template("history.html", quizzes=quizzes, view_mode="quizzes")


@quizzes_bp.route("/generate", methods=["GET", "POST"])
def generate_quiz_view():
    """Renders quiz configuration form and orchestrates RAG generation."""
    if request.method == "GET":
        preselected_doc_id = request.args.get("doc_id")
        documents = Document.query.filter_by(processing_status="indexed").order_by(Document.created_at.desc()).all()
        return render_template(
            "generate.html",
            documents=documents,
            preselected_doc_id=preselected_doc_id,
        )

    # Process POST Generation Request
    quiz_service = current_app.extensions["quiz_service"]

    # Support JSON or form data
    if request.is_json:
        data = request.get_json()
    else:
        data = {
            "document_id": request.form.get("document_id"),
            "title": request.form.get("title") or None,
            "topic": request.form.get("topic") or None,
            "difficulty": request.form.get("difficulty", "medium"),
            "question_count": int(request.form.get("question_count", 5)),
            "options_count": int(request.form.get("options_count", 4)),
            "custom_instructions": request.form.get("custom_instructions") or None,
        }

    try:
        req_obj = QuizGenerationRequest(**data)
        if not req_obj.document_id:
            raise ValueError("Please select a document to generate questions from.")

        quiz = quiz_service.generate_quiz_from_document(
            document_id=req_obj.document_id,
            request_data=req_obj,
        )

        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({
                "success": True,
                "quiz_id": quiz.id,
                "redirect_url": url_for("quizzes.take_quiz", quiz_id=quiz.id),
            })

        flash(f"Successfully generated '{quiz.title}' with {quiz.question_count} questions!", "success")
        return redirect(url_for("quizzes.take_quiz", quiz_id=quiz.id))

    except OllamaUnavailableError as e:
        logger.error(f"Ollama unavailable: {e}")
        err_msg = str(e)
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "error": err_msg, "error_type": "ollama_unavailable"}), 503
        flash(err_msg, "danger")
        return redirect(url_for("quizzes.generate_quiz_view", doc_id=data.get("document_id")))

    except (LLMGenerationError, ValueError) as e:
        logger.error(f"Quiz generation failed: {e}")
        err_msg = str(e)
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "error": err_msg, "error_type": "generation_failed"}), 400
        flash(err_msg, "danger")
        return redirect(url_for("quizzes.generate_quiz_view", doc_id=data.get("document_id")))

    except Exception as e:
        logger.error(f"Unexpected generation error: {e}", exc_info=True)
        err_msg = f"Unexpected error during quiz generation: {str(e)}"
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "error": err_msg, "error_type": "server_error"}), 500
        flash(err_msg, "danger")
        return redirect(url_for("quizzes.generate_quiz_view"))


@quizzes_bp.route("/<quiz_id>")
def take_quiz(quiz_id):
    """Interactive quiz taking UI."""
    quiz_service = current_app.extensions["quiz_service"]
    quiz = quiz_service.get_quiz_by_id(quiz_id)
    if not quiz:
        flash("Quiz not found.", "danger")
        return redirect(url_for("main.dashboard"))

    return render_template("quiz.html", quiz=quiz)


@quizzes_bp.route("/<quiz_id>/submit", methods=["POST"])
def submit_quiz(quiz_id):
    """Handles candidate quiz submission and redirects to results."""
    eval_service = current_app.extensions["evaluation_service"]

    # Check if JSON submission or Form submission
    if request.is_json:
        data = request.get_json()
        candidate_name = data.get("candidate_name", "Candidate")
        answers = data.get("answers", {})
        time_taken = int(data.get("time_taken_seconds", 0))
    else:
        candidate_name = request.form.get("candidate_name", "Candidate")
        time_taken = int(request.form.get("time_taken_seconds", 0))
        # Form inputs named 'q_<question_id>'
        answers = {}
        for key, val in request.form.items():
            if key.startswith("q_"):
                q_id = key[2:]
                answers[q_id] = val

    try:
        attempt = eval_service.evaluate_submission(
            quiz_id=quiz_id,
            answers=answers,
            candidate_name=candidate_name,
            time_taken_seconds=time_taken,
        )

        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({
                "success": True,
                "attempt_id": attempt.id,
                "redirect_url": url_for("results.view_result", attempt_id=attempt.id),
            })

        return redirect(url_for("results.view_result", attempt_id=attempt.id))

    except Exception as e:
        logger.error(f"Submission error: {e}", exc_info=True)
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "error": str(e)}), 400
        flash(f"Error evaluating quiz submission: {str(e)}", "danger")
        return redirect(url_for("quizzes.take_quiz", quiz_id=quiz_id))


@quizzes_bp.route("/<quiz_id>/delete", methods=["POST"])
def delete_quiz_view(quiz_id):
    """Deletes a quiz and all associated attempts."""
    quiz_service = current_app.extensions["quiz_service"]
    success = quiz_service.delete_quiz(quiz_id)
    if success:
        flash("Quiz deleted successfully.", "success")
    else:
        flash("Quiz not found.", "danger")
    return redirect(url_for("quizzes.list_quizzes"))
