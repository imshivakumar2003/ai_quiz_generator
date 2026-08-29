import os
from pathlib import Path
from dotenv import load_dotenv

# Base Directory of the Project
BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env file from the project root
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application configuration loaded from environment variables."""

    # Flask Settings
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production-123456789")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"

    # Database
    DATA_DIR = BASE_DIR / "data"
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{DATA_DIR / 'app.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Uploads
    UPLOAD_FOLDER = BASE_DIR / os.getenv("UPLOAD_FOLDER", "data/uploads")
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 16 * 1024 * 1024))  # 16 MB
    ALLOWED_EXTENSIONS = set(
        ext.strip().lower()
        for ext in os.getenv("ALLOWED_EXTENSIONS", "pdf,docx,txt").split(",")
    )

    # Ollama LLM
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
    OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", 120))  # seconds

    # Embeddings & Chroma Vector Store
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-minilm")
    CHROMA_PERSIST_DIRECTORY = str(
        BASE_DIR / os.getenv("CHROMA_PERSIST_DIRECTORY", "data/chroma")
    )

    # Document Chunking
    CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 800))
    CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 150))

    # Quiz Assessment Defaults
    DEFAULT_QUESTION_COUNT = int(os.getenv("DEFAULT_QUESTION_COUNT", 5))
    DEFAULT_DIFFICULTY = os.getenv("DEFAULT_DIFFICULTY", "medium")
    PASSING_SCORE = int(os.getenv("PASSING_SCORE", 70))  # 70% threshold

    @classmethod
    def init_app(cls, app):
        """Ensure necessary directories exist on startup."""
        cls.DATA_DIR.mkdir(parents=True, exist_ok=True)
        cls.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
        Path(cls.CHROMA_PERSIST_DIRECTORY).mkdir(parents=True, exist_ok=True)


class TestConfig(Config):
    """Test configuration using in-memory database."""
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    UPLOAD_FOLDER = BASE_DIR / "data" / "test_uploads"
    CHROMA_PERSIST_DIRECTORY = str(BASE_DIR / "data" / "test_chroma")
