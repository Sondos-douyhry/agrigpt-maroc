"""
API FastAPI pour AgriGPT
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sys
from pathlib import Path

# Ajouter le dossier parent au path
sys.path.append(str(Path(__file__).parent.parent))

from src.rag_pipeline import AgriGPTRAG

app = FastAPI(
    title="AgriGPT API",
    description="API pour l'assistant agricole intelligent marocain",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialisation du RAG
try:
    rag = AgriGPTRAG()
except Exception as e:
    print(f"❌ Erreur initialisation RAG: {e}")
    rag = None


class Question(BaseModel):
    question: str


class Answer(BaseModel):
    answer: str
    sources: list


@app.get("/")
def root():
    return {
        "message": "Bienvenue sur AgriGPT API 🌾",
        "status": "active" if rag else "error",
        "endpoints": {
            "ask": "/ask",
            "health": "/health"
        }
    }


@app.get("/health")
def health():
    return {
        "status": "healthy" if rag else "unhealthy",
        "rag_loaded": rag is not None
    }


@app.post("/ask", response_model=Answer)
def ask_question(question: Question):
    if not rag:
        raise HTTPException(
            status_code=503,
            detail="RAG non initialisé. Lancez d'abord l'ingestion."
        )
    
    try:
        response = rag.ask(question.question)
        
        sources = [
            {
                "source": doc.metadata.get("source", "Unknown"),
                "page": doc.metadata.get("page", "N/A"),
                "content": doc.page_content[:200]
            }
            for doc in response["sources"]
        ]
        
        return Answer(
            answer=response["answer"],
            sources=sources
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
