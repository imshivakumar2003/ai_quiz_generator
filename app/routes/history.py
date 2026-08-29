from flask import Blueprint, render_template, redirect, url_for, flash, current_app
from app.models.attempt import QuizAttempt
from app.models.quiz import Quiz

history_bp = Blueprint("history", __name__, url_prefix="/history")


@history_bp.route("")
def history_view():
    """Lists candidate assessment attempts and overall history."""
    attempts = QuizAttempt.query.order_by(QuizAttempt.created_at.desc()).all()
    quizzes = Quiz.query.order_by(Quiz.created_at.desc()).all()
    return render_template(
        "history.html",
        attempts=attempts,
        quizzes=quizzes,
        view_mode="attempts",
    )


@history_bp.route("/attempts/<attempt_id>/delete", methods=["POST"])
def delete_attempt_view(attempt_id):
    """Deletes a candidate attempt."""
    eval_service = current_app.extensions["evaluation_service"]
    success = eval_service.delete_attempt(attempt_id)
    if success:
        flash("Attempt history record deleted.", "success")
    else:
        flash("Attempt record not found.", "danger")
    return redirect(url_for("history.history_view"))
