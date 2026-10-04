# app/main.py

from fastapi import FastAPI


app = FastAPI(
    title="Lincoln API",
    version="0.1.0",
    description=(
        "Secure procurement document analysis "
        "and compliance backend."
    ),
)


@app.get("/")
def root():
    return {
        "service": "Lincoln API",
        "status": "running",
    }


@app.get("/health")
def health():
    """
    Lightweight process health check.

    This deliberately does not contact:
    - Ollama
    - external LLM providers
    - Docling
    - databases
    - document parsers

    It only confirms that the API process is alive.
    """

    return {
        "status": "ok",
    }