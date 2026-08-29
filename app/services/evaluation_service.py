import logging
from typing import Dict, Any, Optional
from app.database import db
from app.models.quiz import Quiz, Question
from app.models.attempt import QuizAttempt, AttemptAnswer

logger = logging.getLogger(__name__)


class EvaluationService:
    """Evaluates candidate quiz answers, scores performance, and stores attempt records."""

    def __init__(self, passing_score: int = 70):
        self.passing_score = passing_score

    def evaluate_submission(
        self,
        quiz_id: str,
        answers: Dict[str, str],
        candidate_name: str = "Candidate",
        time_taken_seconds: int = 0,
    ) -> QuizAttempt:
        """
        Grades submitted candidate answers against database question records.
        """
        quiz = db.session.get(Quiz, quiz_id)
        if not quiz:
            raise ValueError(f"Quiz with ID {quiz_id} not found.")

        questions = list(quiz.questions)
        total_questions = len(questions)
        if total_questions == 0:
            raise ValueError("This quiz has no questions to evaluate.")

        correct_count = 0
        attempt_answers = []

        for q in questions:
            selected = answers.get(str(q.id), "").strip()
            is_correct = self._check_answer(selected, q.correct_answer)

            if is_correct:
                correct_count += 1

            attempt_answer = AttemptAnswer(
                question_id=q.id,
                selected_answer=selected if selected else "(No answer selected)",
                correct_answer=q.correct_answer,
                is_correct=is_correct,
                explanation=q.explanation,
            )
            attempt_answers.append(attempt_answer)

        incorrect_count = total_questions - correct_count
        score_percentage = (correct_count / total_questions) * 100.0
        passed = score_percentage >= self.passing_score

        # Create QuizAttempt record
        attempt = QuizAttempt(
            quiz_id=quiz.id,
            candidate_name=candidate_name.strip() or "Candidate",
            score_percentage=score_percentage,
            total_questions=total_questions,
            correct_answers=correct_count,
            incorrect_answers=incorrect_count,
            passed=passed,
            time_taken_seconds=time_taken_seconds,
        )
        db.session.add(attempt)
        db.session.flush()

        for ans in attempt_answers:
            ans.attempt_id = attempt.id
            db.session.add(ans)

        db.session.commit()
        logger.info(
            f"Evaluated attempt {attempt.id} for Quiz {quiz.id}: Score {score_percentage:.1f}% (Passed: {passed})"
        )
        return attempt

    @staticmethod
    def _check_answer(selected: str, correct: str) -> bool:
        """Compares candidate selected answer with the official correct answer."""
        if not selected or not correct:
            return False

        s_clean = selected.strip().lower()
        c_clean = correct.strip().lower()

        if s_clean == c_clean:
            return True

        # Strip letter prefixes e.g., "A) Option text"
        prefixes = ["a)", "b)", "c)", "d)", "a.", "b.", "c.", "d."]
        for p in prefixes:
            if s_clean.startswith(p):
                s_clean = s_clean[len(p):].strip()
            if c_clean.startswith(p):
                c_clean = c_clean[len(p):].strip()

        return s_clean == c_clean

    def get_attempt_by_id(self, attempt_id: str) -> Optional[QuizAttempt]:
        """Retrieves a specific quiz attempt with answers."""
        return db.session.get(QuizAttempt, attempt_id)

    def delete_attempt(self, attempt_id: str) -> bool:
        """Deletes a quiz attempt."""
        attempt = db.session.get(QuizAttempt, attempt_id)
        if not attempt:
            return False
        db.session.delete(attempt)
        db.session.commit()
        return True
