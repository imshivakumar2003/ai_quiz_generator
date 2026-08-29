import uuid
from datetime import datetime, timezone
from app.database import db


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    quiz_id = db.Column(
        db.String(36), db.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_name = db.Column(db.String(100), default="Candidate")
    score_percentage = db.Column(db.Float, nullable=False, default=0.0)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    correct_answers = db.Column(db.Integer, nullable=False, default=0)
    incorrect_answers = db.Column(db.Integer, nullable=False, default=0)
    passed = db.Column(db.Boolean, default=False)
    time_taken_seconds = db.Column(db.Integer, default=0)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), index=True
    )

    # Relationships
    quiz = db.relationship("Quiz", back_populates="attempts")
    answers = db.relationship(
        "AttemptAnswer",
        back_populates="attempt",
        cascade="all, delete-orphan",
        lazy="joined",
    )

    def to_dict(self, include_answers=False):
        data = {
            "id": self.id,
            "quiz_id": self.quiz_id,
            "quiz_title": self.quiz.title if self.quiz else "Quiz",
            "candidate_name": self.candidate_name,
            "score_percentage": round(self.score_percentage, 1),
            "total_questions": self.total_questions,
            "correct_answers": self.correct_answers,
            "incorrect_answers": self.incorrect_answers,
            "passed": self.passed,
            "time_taken_seconds": self.time_taken_seconds,
            "time_taken_formatted": self.time_taken_formatted,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }
        if include_answers:
            data["answers"] = [a.to_dict() for a in self.answers]
        return data

    @property
    def time_taken_formatted(self):
        """Format seconds into MM:SS or HH:MM:SS."""
        if not self.time_taken_seconds:
            return "N/A"
        mins, secs = divmod(self.time_taken_seconds, 60)
        hours, mins = divmod(mins, 60)
        if hours > 0:
            return f"{hours}h {mins}m {secs}s"
        return f"{mins}m {secs}s"


class AttemptAnswer(db.Model):
    __tablename__ = "attempt_answers"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    attempt_id = db.Column(
        db.String(36), db.ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id = db.Column(
        db.String(36), db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    selected_answer = db.Column(db.Text, nullable=True)
    correct_answer = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    explanation = db.Column(db.Text, nullable=True)

    # Relationships
    attempt = db.relationship("QuizAttempt", back_populates="answers")
    question = db.relationship("Question")

    def to_dict(self):
        return {
            "id": self.id,
            "question_id": self.question_id,
            "question_text": self.question.question_text if self.question else "",
            "options": self.question.options if self.question else [],
            "selected_answer": self.selected_answer,
            "correct_answer": self.correct_answer,
            "is_correct": self.is_correct,
            "explanation": self.explanation,
            "source": self.question.source if self.question else "",
        }
