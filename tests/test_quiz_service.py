import pytest
from unittest.mock import patch, MagicMock
from app.database import db
from app.models.quiz import Quiz
from app.schemas.quiz_schema import QuizGenerationRequest, MCQQuestionSchema


def test_generate_quiz_service_flow(app, sample_document):
    quiz_service = app.extensions["quiz_service"]

    # Mock the LLMService generate_quiz method
    mock_questions = [
        MCQQuestionSchema(
            question="What is Artificial Intelligence?",
            options=["Simulation of human intelligence", "A hardware processor", "A networking protocol", "An SQL table"],
            correct_answer="Simulation of human intelligence",
            explanation="AI simulates human intelligence in computing machines.",
            difficulty="easy",
            source="ai_overview.txt",
        ),
        MCQQuestionSchema(
            question="What does Deep Learning rely on?",
            options=["Artificial neural networks", "Relational indexes", "Static memory registers", "HTML templates"],
            correct_answer="Artificial neural networks",
            explanation="Deep learning architectures are based on deep neural networks.",
            difficulty="medium",
            source="ai_overview.txt",
        ),
    ]

    with patch.object(quiz_service.llm_service, "generate_quiz", return_value=mock_questions):
        req = QuizGenerationRequest(
            document_id=sample_document,
            title="Generated Test Assessment",
            difficulty="medium",
            question_count=2,
        )

        with app.app_context():
            quiz = quiz_service.generate_quiz_from_document(
                document_id=sample_document,
                request_data=req,
            )

            assert quiz.id is not None
            assert quiz.title == "Generated Test Assessment"
            assert quiz.question_count == 2
            assert len(list(quiz.questions)) == 2
            assert quiz.questions[0].question_text == "What is Artificial Intelligence?"
