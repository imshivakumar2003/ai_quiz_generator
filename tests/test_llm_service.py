import pytest
from unittest.mock import patch, MagicMock
from app.services.llm_service import (
    LLMService,
    OllamaUnavailableError,
    LLMGenerationError,
)
from app.schemas.quiz_schema import MCQQuestionSchema


def test_clean_llm_json():
    raw_markdown = """```json
    [
        {
            "question": "What is Python?",
            "options": ["A programming language", "A snake only", "A web browser", "An OS"],
            "correct_answer": "A programming language",
            "explanation": "Python is a high-level interpreted programming language.",
            "difficulty": "easy",
            "source": "Intro"
        }
    ]
    ```"""
    cleaned = LLMService._clean_llm_json(raw_markdown)
    assert cleaned.startswith("[")
    assert cleaned.endswith("]")


def test_parse_and_validate_response_success():
    svc = LLMService()
    raw_json = """
    [
        {
            "question": "What is Docker used for?",
            "options": ["Containerization", "Audio editing", "Video streaming", "Compiling C++"],
            "correct_answer": "Containerization",
            "explanation": "Docker automates application deployment inside lightweight containers.",
            "difficulty": "medium",
            "source": "DevOps Guide"
        }
    ]
    """
    questions = svc._parse_and_validate_response(raw_json, expected_count=1)
    assert len(questions) == 1
    assert isinstance(questions[0], MCQQuestionSchema)
    assert questions[0].question == "What is Docker used for?"


def test_parse_malformed_json_raises_error():
    svc = LLMService()
    broken_text = "I cannot generate JSON for you today."
    with pytest.raises(ValueError):
        svc._parse_and_validate_response(broken_text)


@patch("requests.get")
def test_check_health_online(mock_get):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"models": [{"name": "llama3.2:latest"}]}
    mock_get.return_value = mock_resp

    svc = LLMService(model="llama3.2")
    health = svc.check_health()
    assert health["available"] is True
    assert health["model_found"] is True


@patch("requests.get")
def test_check_health_offline(mock_get):
    mock_get.side_effect = Exception("Connection refused")
    svc = LLMService()
    health = svc.check_health()
    assert health["available"] is False
