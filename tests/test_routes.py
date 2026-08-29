import pytest
from io import BytesIO
from unittest.mock import patch
from app.schemas.quiz_schema import MCQQuestionSchema
from app.models.quiz import Quiz


def test_landing_page(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"AssessIQ" in resp.data


def test_dashboard_page(client):
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    assert b"Assessment Dashboard" in resp.data


def test_documents_list_page(client, sample_document):
    resp = client.get("/documents")
    assert resp.status_code == 200
    assert b"ai_overview.txt" in resp.data


def test_api_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "healthy"
    assert "ollama" in data
    assert "vector_store" in data


def test_api_documents_list(client, sample_document):
    resp = client.get("/api/documents")
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data["documents"]) >= 1
    assert data["documents"][0]["original_filename"] == "ai_overview.txt"


def test_upload_document_flow(client):
    data = {
        "file": (BytesIO(b"Cloud computing is the on-demand availability of computer system resources, especially data storage and computing power."), "cloud.txt")
    }
    resp = client.post("/documents/upload", data=data, content_type="multipart/form-data")
    assert resp.status_code in [200, 302]


def test_take_quiz_page(client, sample_quiz):
    resp = client.get(f"/quizzes/{sample_quiz}")
    assert resp.status_code == 200
    assert b"AI Foundations Quiz" in resp.data
    assert b"Candidate Name" in resp.data


def test_submit_quiz_and_view_results(client, sample_quiz, app):
    quiz_service = app.extensions["quiz_service"]
    quiz = quiz_service.get_quiz_by_id(sample_quiz)
    questions = list(quiz.questions)

    # Form submission
    form_data = {
        "candidate_name": "John Candidate",
        "time_taken_seconds": "45",
        f"q_{questions[0].id}": questions[0].correct_answer,
        f"q_{questions[1].id}": "Incorrect Guess",
    }

    resp = client.post(f"/quizzes/{sample_quiz}/submit", data=form_data, follow_redirects=True)
    assert resp.status_code == 200
    assert b"Assessment Result" in resp.data
    assert b"50%" in resp.data
    assert b"John Candidate" in resp.data


def test_history_page(client, sample_quiz):
    resp = client.get("/history")
    assert resp.status_code == 200
    assert b"Assessment History" in resp.data
