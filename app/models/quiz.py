import uuid
import json
from datetime import datetime, timezone
from app.database import db


class Quiz(db.Model):
    __tablename__ = "quizzes"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id = db.Column(
        db.String(36), db.ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    title = db.Column(db.String(255), nullable=False)
    topic = db.Column(db.String(255), nullable=True)
    difficulty = db.Column(db.String(20), default="medium")  # easy, medium, hard, mixed
    question_count = db.Column(db.Integer, nullable=False, default=5)
    model_used = db.Column(db.String(100), nullable=True)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), index=True
    )

    # Relationships
    document = db.relationship("Document", back_populates="quizzes")
    questions = db.relationship(
        "Question",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="Question.order_num",
        lazy="joined",
    )
    attempts = db.relationship(
        "QuizAttempt",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizAttempt.created_at.desc()",
        lazy="dynamic",
    )

    def to_dict(self, include_questions=False):
        data = {
            "id": self.id,
            "document_id": self.document_id,
            "document_name": self.document.original_filename if self.document else "Custom Document",
            "title": self.title,
            "topic": self.topic,
            "difficulty": self.difficulty,
            "question_count": self.question_count,
            "model_used": self.model_used,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
            "attempt_count": self.attempts.count(),
        }
        if include_questions:
            data["questions"] = [q.to_dict() for q in self.questions]
        return data


class Question(db.Model):
    __tablename__ = "questions"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    quiz_id = db.Column(
        db.String(36), db.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_num = db.Column(db.Integer, default=1)
    question_text = db.Column(db.Text, nullable=False)
    _options = db.Column("options", db.Text, nullable=False)  # Stored as JSON string
    correct_answer = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(20), default="medium")
    source = db.Column(db.String(255), nullable=True)

    # Relationships
    quiz = db.relationship("Quiz", back_populates="questions")

    @property
    def options(self):
        try:
            return json.loads(self._options)
        except (ValueError, TypeError):
            return []

    @options.setter
    def options(self, val):
        if isinstance(val, list):
            self._options = json.dumps(val)
        else:
            self._options = str(val)

    def to_dict(self, include_answer=True):
        data = {
            "id": self.id,
            "quiz_id": self.quiz_id,
            "order_num": self.order_num,
            "question_text": self.question_text,
            "options": self.options,
            "difficulty": self.difficulty,
            "source": self.source,
        }
        if include_answer:
            data["correct_answer"] = self.correct_answer
            data["explanation"] = self.explanation
        return data
