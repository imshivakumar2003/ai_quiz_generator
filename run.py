import os
from app import create_app
from app.config import Config

app = create_app(Config)

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    host = os.getenv("HOST", "0.0.0.0")
    debug = os.getenv("FLASK_DEBUG", "1") == "1"

    print("==================================================")
    print("      AssessIQ - AI-Powered Quiz Generator        ")
    print("==================================================")
    print(f" * Server running on: http://127.0.0.1:{port}")
    print(f" * Ollama Endpoint:   {Config.OLLAMA_BASE_URL}")
    print(f" * Configured Model:  {Config.OLLAMA_MODEL}")
    print(f" * Vector DB (Chroma):{Config.CHROMA_PERSIST_DIRECTORY}")
    print("==================================================")

    app.run(host=host, port=port, debug=debug)
