import pytest
from pydantic import ValidationError
from app.schemas.quiz_schema import MCQQuestionSchema, QuizSchema, QuizGenerationRequest


def test_valid_mcq_question():
    data = {
        "question": "What is the primary function of an operating system kernel?",
        "options": [
            "Managing hardware resources and process execution",
            "Designing graphic user interfaces",
            "Compiling high-level source code to binary",
            "Formatting external optical storage disks",
        ],
        "correct_answer": "Managing hardware resources and process execution",
        "explanation": "The kernel is the core component that manages CPU, memory, and I/O devices.",
        "difficulty": "medium",
        "source": "OS Chapter 1",
    }
    q = MCQQuestionSchema(**data)
    assert q.question == data["question"]
    assert q.correct_answer == data["correct_answer"]
    assert len(q.options) == 4


def test_correct_answer_not_in_options_raises_error():
    data = {
        "question": "Which protocol is used for secure web browsing?",
        "options": ["HTTP", "FTP", "SMTP", "Telnet"],
        "correct_answer": "HTTPS",  # not in options
        "explanation": "HTTPS encrypts communications over TLS.",
        "difficulty": "easy",
    }
    with pytest.raises(ValidationError):
        MCQQuestionSchema(**data)


def test_duplicate_options_raises_error():
    data = {
        "question": "Which language is primarily used for Android apps?",
        "options": ["Kotlin", "Java", "kotlin", "Swift"],  # Duplicate Kotlin
        "correct_answer": "Kotlin",
        "explanation": "Kotlin is the preferred language for Android development.",
    }
    with pytest.raises(ValidationError):
        MCQQuestionSchema(**data)


def test_quiz_schema_unique_questions():
    q1 = MCQQuestionSchema(
        question="What does SQL stand for?",
        options=["Structured Query Language", "Simple Query Logic", "Standard Quick Link", "Server Quality Layer"],
        correct_answer="Structured Query Language",
        explanation="SQL is the standard language for relational database management.",
    )
    quiz = QuizSchema(questions=[q1, q1])  # Duplicate question
    assert len(quiz.questions) == 1  # Deduplicated


def test_quiz_generation_request_defaults():
    req = QuizGenerationRequest(document_id="doc-uuid")
    assert req.question_count == 5
    assert req.difficulty == "medium"
    assert req.options_count == 4
