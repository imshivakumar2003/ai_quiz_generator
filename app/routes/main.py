from flask import Blueprint, render_template, current_app
from app.models.document import Document
from app.models.quiz import Quiz
from app.models.attempt import QuizAttempt
from app.database import db

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Landing and Welcome page."""
    return render_template("index.html")


@main_bp.route("/favicon.ico")
def favicon():
    """Handles browser favicon requests gracefully."""
    return "", 204


@main_bp.route("/dashboard")
def dashboard():
    """Main SaaS Analytics & Overview Dashboard."""
    total_docs = Document.query.count()
    total_quizzes = Quiz.query.count()
    total_attempts = QuizAttempt.query.count()

    # Calculate average score across all attempts
    avg_score = 0.0
    if total_attempts > 0:
        total_score_sum = db.session.query(db.func.sum(QuizAttempt.score_percentage)).scalar() or 0.0
        avg_score = round(total_score_sum / total_attempts, 1)

    recent_documents = Document.query.order_by(Document.created_at.desc()).limit(5).all()
    recent_quizzes = Quiz.query.order_by(Quiz.created_at.desc()).limit(5).all()
    recent_attempts = QuizAttempt.query.order_by(QuizAttempt.created_at.desc()).limit(5).all()

    # Vector store status
    vector_svc = current_app.extensions.get("vector_service")
    vector_stats = vector_svc.get_collection_stats() if vector_svc else {}

    return render_template(
        "dashboard.html",
        total_docs=total_docs,
        total_quizzes=total_quizzes,
        total_attempts=total_attempts,
        avg_score=avg_score,
        recent_documents=recent_documents,
        recent_quizzes=recent_quizzes,
        recent_attempts=recent_attempts,
        vector_stats=vector_stats,
    )
