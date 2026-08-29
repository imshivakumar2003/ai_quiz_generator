import os
import shutil
import tempfile
import pytest
from pathlib import Path
from app import create_app
from app.config import Config
from app.database import db
from app.models.document import Document
from app.models.quiz import Quiz, Question


class TestingConfig(Config):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    OLLAMA_BASE_URL = "http://localhost:11434"
    OLLAMA_MODEL = "llama3.2"


@pytest.fixture(scope="session")
def temp_dirs():
    """Create and cleanup temporary directories for testing uploads and chroma."""
    upload_dir = tempfile.mkdtemp(prefix="test_uploads_")
    chroma_dir = tempfile.mkdtemp(prefix="test_chroma_")
    yield Path(upload_dir), Path(chroma_dir)
    shutil.rmtree(upload_dir, ignore_errors=True)
    shutil.rmtree(chroma_dir, ignore_errors=True)


@pytest.fixture
def app(temp_dirs):
    """Creates a configured Flask app instance with an in-memory SQLite database."""
    upload_dir, chroma_dir = temp_dirs

    class DynamicTestConfig(TestingConfig):
        UPLOAD_FOLDER = upload_dir
        CHROMA_PERSIST_DIRECTORY = str(chroma_dir)

    app = create_app(DynamicTestConfig)

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Test client for simulating HTTP requests."""
    return app.test_client()


@pytest.fixture
def sample_document(app, temp_dirs):
    """Creates a sample indexed Document in DB and filesystem."""
    upload_dir, _ = temp_dirs
    filename = "test_doc_sample.txt"
    file_path = upload_dir / filename
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(
            "Artificial Intelligence is the simulation of human intelligence by machines. "
            "Machine learning is a subset of AI that focuses on building applications that learn from data. "
            "Deep learning is a subset of machine learning based on neural networks."
        )

    with app.app_context():
        doc = Document(
            filename=filename,
            original_filename="ai_overview.txt",
            file_type="txt",
            file_size=file_path.stat().st_size,
            file_hash="dummyhash123",
            chunk_count=3,
            processing_status="indexed",
        )
        db.session.add(doc)
        db.session.commit()
        doc_id = doc.id

    return doc_id


@pytest.fixture
def sample_quiz(app, sample_document):
    """Creates a sample Quiz with questions in the database."""
    with app.app_context():
        quiz = Quiz(
            document_id=sample_document,
            title="AI Foundations Quiz",
            topic="Artificial Intelligence",
            difficulty="medium",
            question_count=2,
            model_used="llama3.2",
        )
        db.session.add(quiz)
        db.session.flush()

        q1 = Question(
            quiz_id=quiz.id,
            order_num=1,
            question_text="What is Machine Learning a subset of?",
            options=["Artificial Intelligence", "Database Management", "Quantum Physics", "Computer Hardware"],
            correct_answer="Artificial Intelligence",
            explanation="Machine Learning is explicitly described as a subset of Artificial Intelligence.",
            difficulty="easy",
            source="ai_overview.txt",
        )
        q2 = Question(
            quiz_id=quiz.id,
            order_num=2,
            question_text="What is Deep Learning based on?",
            options=["Neural networks", "Relational tables", "Linear regressions", "Heuristic trees"],
            correct_answer="Neural networks",
            explanation="Deep learning uses artificial neural networks to learn representations from data.",
            difficulty="medium",
            source="ai_overview.txt",
        )
        db.session.add_all([q1, q2])
        db.session.commit()
        quiz_id = quiz.id

    return quiz_id
