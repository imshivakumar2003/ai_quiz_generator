from flask import Blueprint, render_template, redirect, url_for, flash, current_app
from app.models.attempt import QuizAttempt

results_bp = Blueprint("results", __name__, url_prefix="/results")


@results_bp.route("/<attempt_id>")
def view_result(attempt_id):
    """Displays detailed candidate performance report and answer analysis."""
    eval_service = current_app.extensions["evaluation_service"]
    attempt = eval_service.get_attempt_by_id(attempt_id)

    if not attempt:
        flash("Quiz attempt result not found.", "danger")
        return redirect(url_for("main.dashboard"))

    return render_template("result.html", attempt=attempt)
