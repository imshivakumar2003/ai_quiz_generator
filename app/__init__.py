import logging
from flask import Flask, render_template, jsonify, request
from app.config import Config
from app.database import db
from app.services.document_service import DocumentService
from app.services.chunking_service import ChunkingService
from app.services.embedding_service import EmbeddingService
from app.services.vector_service import VectorService
from app.services.llm_service import LLMService
from app.services.quiz_service import QuizService
from app.services.evaluation_service import EvaluationService

# Set up root logging format
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_app(config_class=Config) -> Flask:
    """Application factory for AI Quiz Generator."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize configuration and directories
    config_class.init_app(app)

    # Initialize Database
    db.init_app(app)

    # Initialize Core Services
    embedding_service = EmbeddingService(
        model_name=app.config["EMBEDDING_MODEL"],
        ollama_base_url=app.config["OLLAMA_BASE_URL"],
    )
    vector_service = VectorService(
        persist_directory=app.config["CHROMA_PERSIST_DIRECTORY"],
        embedding_service=embedding_service,
    )
    document_service = DocumentService(
        upload_folder=app.config["UPLOAD_FOLDER"],
        allowed_extensions=app.config["ALLOWED_EXTENSIONS"],
        max_size_bytes=app.config["MAX_CONTENT_LENGTH"],
    )
    chunking_service = ChunkingService(
        chunk_size=app.config["CHUNK_SIZE"],
        chunk_overlap=app.config["CHUNK_OVERLAP"],
    )
    llm_service = LLMService(
        base_url=app.config["OLLAMA_BASE_URL"],
        model=app.config["OLLAMA_MODEL"],
        timeout=app.config["OLLAMA_TIMEOUT"],
    )
    quiz_service = QuizService(
        vector_service=vector_service,
        llm_service=llm_service,
        document_service=document_service,
        chunking_service=chunking_service,
    )
    evaluation_service = EvaluationService(
        passing_score=app.config["PASSING_SCORE"],
    )

    # Attach services to app.extensions for access inside views/blueprints
    app.extensions["document_service"] = document_service
    app.extensions["chunking_service"] = chunking_service
    app.extensions["embedding_service"] = embedding_service
    app.extensions["vector_service"] = vector_service
    app.extensions["llm_service"] = llm_service
    app.extensions["quiz_service"] = quiz_service
    app.extensions["evaluation_service"] = evaluation_service

    # Register Blueprints
    from app.routes.main import main_bp
    from app.routes.documents import documents_bp
    from app.routes.quizzes import quizzes_bp
    from app.routes.results import results_bp
    from app.routes.history import history_bp
    from app.routes.api import api_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(documents_bp)
    app.register_blueprint(quizzes_bp)
    app.register_blueprint(results_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    # Context processors for all Jinja templates
    @app.context_processor
    def inject_global_context():
        llm_svc = app.extensions.get("llm_service")
        health = llm_svc.check_health() if llm_svc else {"available": False}
        return {
            "ollama_health": health,
            "configured_model": app.config.get("OLLAMA_MODEL", "llama3.2"),
            "passing_score": app.config.get("PASSING_SCORE", 70),
        }

    # Error handlers
    @app.errorhandler(404)
    def handle_404(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found"}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def handle_413(e):
        msg = f"File is too large. Maximum allowed size is {app.config['MAX_CONTENT_LENGTH'] // (1024 * 1024)} MB."
        if request.path.startswith("/api/"):
            return jsonify({"error": msg}), 413
        return render_template("errors/500.html", error_title="File Too Large", error_message=msg), 413

    @app.errorhandler(500)
    def handle_500(e):
        logger.error(f"Internal server error: {e}", exc_info=True)
        if request.path.startswith("/api/"):
            return jsonify({"error": "An internal server error occurred."}), 500
        return render_template("errors/500.html", error_title="Internal Server Error", error_message="An unexpected error occurred. Please try again."), 500

    # Auto-create database tables
    with app.app_context():
        db.create_all()

    return app
