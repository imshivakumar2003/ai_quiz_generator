# AssessIQ: AI-Powered Candidate Assessment & Quiz Generator

AssessIQ is an enterprise-grade, production-ready AI assessment platform that automatically transforms knowledge documents (**PDF**, **DOCX**, **TXT**) into high-quality, psychometrically validated **Multiple Choice Questions (MCQs)** using **Retrieval-Augmented Generation (RAG)** with **ChromaDB** and local LLM inference via **Ollama**.

---

## 🌟 Key Features

- **Multi-Format Document Ingestion**: 
  - Extraction from PDF (page-by-page), Microsoft Word DOCX (headings, paragraphs, tables), and TXT (multi-encoding support).
  - Normalization of whitespace, artifact stripping, and structure preservation.
- **Persistent RAG Architecture (ChromaDB)**:
  - Recursive semantic chunking with configurable chunk sizes and overlap.
  - Document-isolated vector embeddings preventing cross-document contamination.
  - Fast vector similarity search and relevance ranking.
- **Grounded AI Inference (Ollama LLM)**:
  - Zero hallucination prompt engineering strictly grounding questions in source material.
  - Plausible distractors with exactly one unambiguous correct answer.
  - Pedagogical explanations and context pointers for each question.
- **Pydantic Validation & Repair Layer**:
  - Strict JSON schema validation ensuring non-empty questions, unique options, correct answer presence, and valid difficulty levels.
  - Multi-tier regex and formatting repair engine handling edge-case LLM outputs without crashing.
- **Modern Interactive Candidate Interface**:
  - Timed single-question paginated runner or full review view.
  - Question jump palette, live progress percentage, and submission confirmation guards.
- **Instant Scoring & Detailed Review**:
  - Score percentage, pass/fail evaluation based on configurable passing threshold (default 70%).
  - In-depth question-by-question breakdown showing candidate's choice, correct answer, and explanation.
- **Complete Audit Trail & History (SQLite)**:
  - Persistent storage for uploaded documents, chunk metadata, quizzes, and candidate attempts.
  - Unlimited re-attempts and history management.
- **Production Security & Standards**:
  - Secure filename handling, MIME validation, 16 MB upload limits, path traversal protection, and error handling.
  - RESTful API endpoints alongside responsive Jinja2 templates.

---

## 🏗️ System Architecture

```
User / Browser
      ↓
[Upload Document (PDF / DOCX / TXT)]
      ↓
[Validation & SHA256 Checksum]
      ↓
[Text Extraction & Normalization]
      ↓
[Recursive Semantic Chunking]
      ↓
[Generate Vector Embeddings]
      ↓
[ChromaDB Vector Store]
      ↓
[Retrieve Relevant Context Chunks]
      ↓
[Ollama Local LLM (llama3.2 / mistral)]
      ↓
[Pydantic Schema Validation & Repair]
      ↓
[SQLite Database Persistence]
      ↓
[Interactive Candidate Quiz Runner]
      ↓
[Evaluation & Scoring Engine]
      ↓
[Score Report & Explanation Review]
```

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python 3.11+, Flask 3.0, Werkzeug, SQLAlchemy, Gunicorn |
| **Data Validation** | Pydantic v2 |
| **Vector DB & RAG** | ChromaDB, LangChain Text Splitters, SentenceTransformers |
| **Local LLM Inference** | Ollama API (`llama3.2`, `mistral`, `gemma2`, `phi3`) |
| **Relational Database** | SQLite |
| **Frontend** | HTML5, CSS3 (Modern SaaS Design System), Vanilla JS, FontAwesome 6 |
| **Testing** | Pytest |
| **Containerization** | Docker, Docker Compose |

---

## 📋 Prerequisites

1. **Python 3.11+** installed on your system.
2. **Ollama** installed for local LLM inference. Download from [https://ollama.com](https://ollama.com).

---

## 🚀 Quick Start Guide

### 1. Install & Start Ollama
Ensure the Ollama background daemon is running:
```bash
# Start Ollama (if not already running)
ollama serve

# Pull your preferred model (default: llama3.2)
ollama pull llama3.2
```

### 2. Clone & Setup Python Environment
```bash
cd ai_quiz_generator

# Create a virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
.\venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
# Windows:
copy .env.example .env
# Linux/macOS:
cp .env.example .env
```

Review default settings in `.env`:
```ini
FLASK_ENV=development
FLASK_DEBUG=1
SECRET_KEY=dev-secret-key-change-in-production-123456789

# Ollama LLM Configuration
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
OLLAMA_TIMEOUT=120

# Vector Database
EMBEDDING_MODEL=all-minilm
CHROMA_PERSIST_DIRECTORY=data/chroma

# Limits & Defaults
UPLOAD_FOLDER=data/uploads
MAX_CONTENT_LENGTH=16777216
PASSING_SCORE=70
DEFAULT_QUESTION_COUNT=5
DEFAULT_DIFFICULTY=medium
```

### 4. Run the Application
```bash
python run.py
```
Open your browser and navigate to: **`http://localhost:5000`**

---

## 🐳 Docker Deployment

To launch the full stack (Flask App + ChromaDB + Ollama) using Docker Compose:

```bash
# Build and run containers in background
docker compose up -d

# Pull model inside the Ollama container
docker exec -it assessiq_ollama ollama pull llama3.2
```
Access the application at **`http://localhost:5000`**.

---

## 🧪 Running Automated Tests

Run the comprehensive unit and integration test suite:

```bash
python -m pytest tests/ -v
```

---

## 📡 REST API Documentation

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | System health check (DB, Vector Store, Ollama) |
| `GET` | `/api/ollama/status` | Real-time Ollama connectivity and model list |
| `GET` | `/api/documents` | List all uploaded documents with chunk stats |
| `GET` | `/api/documents/<id>` | Get document details and vector chunks |
| `DELETE`| `/api/documents/<id>` | Delete document and remove ChromaDB vectors |
| `POST`| `/api/quizzes/generate` | Generate quiz via JSON request |
| `GET` | `/api/quizzes` | List all generated quizzes |
| `GET` | `/api/quizzes/<id>` | Get quiz details with questions & options |
| `POST`| `/api/quizzes/<id>/submit` | Submit candidate answers and receive score report |
| `GET` | `/api/results/<attempt_id>` | Get evaluation breakdown for an attempt |

### Example: Generate Quiz via API
```bash
curl -X POST http://localhost:5000/api/quizzes/generate \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "<document_id>",
    "question_count": 5,
    "difficulty": "medium",
    "topic": "Neural Networks"
  }'
```

---

## 📁 Project Directory Layout

```
ai_quiz_generator/
├── app/
│   ├── __init__.py                # Flask application factory
│   ├── config.py                  # Application configuration & env loader
│   ├── database.py                # SQLAlchemy DB setup
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── document.py            # Document model (metadata, status, hash)
│   │   ├── quiz.py                # Quiz & Question models
│   │   └── attempt.py             # QuizAttempt & AttemptAnswer models
│   │
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── quiz_schema.py         # Pydantic validation schemas
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── document_service.py    # Multi-format parser (PDF, DOCX, TXT)
│   │   ├── chunking_service.py    # Recursive character text chunking
│   │   ├── embedding_service.py   # Embeddings & local transformer vectors
│   │   ├── vector_service.py      # ChromaDB persistent collection manager
│   │   ├── llm_service.py         # Ollama inference & JSON repair engine
│   │   ├── quiz_service.py        # RAG context retrieval & quiz generation
│   │   └── evaluation_service.py  # Answer scoring & performance metrics
│   │
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── main.py                # Landing, Dashboard, Stats
│   │   ├── documents.py           # Document upload, detail, reindex, delete
│   │   ├── quizzes.py             # Quiz creation, test runner, submission
│   │   ├── results.py             # Performance report & explanations
│   │   ├── history.py             # Candidate assessment audit history
│   │   └── api.py                 # REST API endpoints
│   │
│   ├── templates/
│   │   ├── base.html              # Core SaaS layout & navigation
│   │   ├── index.html             # Landing page
│   │   ├── dashboard.html         # Analytics dashboard
│   │   ├── upload.html            # Drag-and-drop upload interface
│   │   ├── documents.html         # Document library table
│   │   ├── document_detail.html   # Vector chunk viewer
│   │   ├── generate.html          # Quiz setup & customization
│   │   ├── quiz.html              # Interactive candidate test runner
│   │   ├── result.html            # Score report with explanations
│   │   ├── history.html           # Past attempts archive
│   │   └── errors/
│   │       ├── 404.html
│   │       └── 500.html
│   │
│   └── static/
│       ├── css/
│       │   └── style.css          # Design system & responsive layout
│       └── js/
│           ├── app.js             # Global utilities & toast notifications
│           ├── upload.js          # Drag & drop upload handler
│           ├── generate.js        # Generation modal loader
│           └── quiz.js            # Timed quiz runner with navigation
│
├── data/
│   ├── uploads/                   # Uploaded document files
│   ├── chroma/                    # Persistent ChromaDB vector data
│   └── app.db                     # SQLite database file
│
├── tests/
│   ├── conftest.py                # Test fixtures & in-memory DB setup
│   ├── test_document_service.py   # Parser & cleaner unit tests
│   ├── test_chunking_service.py   # Chunking unit tests
│   ├── test_schema_validation.py  # Pydantic schema tests
│   ├── test_llm_service.py        # LLM parsing & mock health tests
│   ├── test_quiz_service.py       # RAG flow tests
│   ├── test_evaluation_service.py # Scoring logic tests
│   └── test_routes.py             # Flask route integration tests
│
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── README.md
└── run.py                         # Application entrypoint
```

---

## 🔧 Troubleshooting

1. **"Ollama server is not accessible"**:
   - Run `ollama serve` in a terminal window.
   - Verify by navigating to `http://localhost:11434` in your browser.
2. **"Model not found"**:
   - Run `ollama pull llama3.2` (or the model set in `OLLAMA_MODEL` in your `.env`).
3. **"Document contains insufficient readable text"**:
   - Ensure the uploaded PDF contains selectable text and is not an un-OCR'd image scan.
4. **"File exceeds maximum allowed size"**:
   - Default limit is 16 MB. Adjust `MAX_CONTENT_LENGTH` in `.env` if larger documents are required.

---

## 📄 License
MIT License. Built for production candidate assessment automation.
