import pytest
from app.services.evaluation_service import EvaluationService
from app.database import db
from app.models.quiz import Quiz, Question
from app.models.attempt import QuizAttempt


def test_score_calculation(app, sample_quiz):
    eval_svc = EvaluationService(passing_score=70)

    with app.app_context():
        quiz = db.session.get(Quiz, sample_quiz)
        questions = list(quiz.questions)

        # Submit 1 correct and 1 incorrect answer
        answers = {
            str(questions[0].id): questions[0].correct_answer,
            str(questions[1].id): "Wrong Answer Choice",
        }

        attempt = eval_svc.evaluate_submission(
            quiz_id=sample_quiz,
            answers=answers,
            candidate_name="Alice Dev",
            time_taken_seconds=45,
        )

        assert attempt.total_questions == 2
        assert attempt.correct_answers == 1
        assert attempt.incorrect_answers == 1
        assert attempt.score_percentage == 50.0
        assert attempt.passed is False
        assert attempt.candidate_name == "Alice Dev"
        assert len(attempt.answers) == 2


def test_passing_score(app, sample_quiz):
    eval_svc = EvaluationService(passing_score=70)

    with app.app_context():
        quiz = db.session.get(Quiz, sample_quiz)
        questions = list(quiz.questions)

        # Submit 2 correct answers
        answers = {
            str(questions[0].id): questions[0].correct_answer,
            str(questions[1].id): questions[1].correct_answer,
        }

        attempt = eval_svc.evaluate_submission(
            quiz_id=sample_quiz,
            answers=answers,
            candidate_name="Bob Engineer",
            time_taken_seconds=30,
        )

        assert attempt.score_percentage == 100.0
        assert attempt.passed is True
