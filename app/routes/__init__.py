from app.routes.main import main_bp
from app.routes.documents import documents_bp
from app.routes.quizzes import quizzes_bp
from app.routes.results import results_bp
from app.routes.history import history_bp
from app.routes.api import api_bp

__all__ = [
    "main_bp",
    "documents_bp",
    "quizzes_bp",
    "results_bp",
    "history_bp",
    "api_bp",
]
