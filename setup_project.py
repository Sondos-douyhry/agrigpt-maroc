#!/usr/bin/env python3
"""
Script de création automatique de la structure du projet AgriGPT Maroc
Exécutez: python setup_project.py
"""

import os
from pathlib import Path

def create_project_structure():
    """Crée toute la structure de fichiers et dossiers du projet AgriGPT"""
    
    # Nom du projet
    project_name = "agrigpt-maroc"
    
    # Structure des dossiers
    folders = [
        f"{project_name}/data/raw",
        f"{project_name}/data/processed",
        f"{project_name}/data/vectorstore",
        f"{project_name}/src",
        f"{project_name}/api",
        f"{project_name}/frontend",
        f"{project_name}/tests",
    ]
    
    # Créer tous les dossiers
    print("📁 Création de la structure des dossiers...")
    for folder in folders:
        Path(folder).mkdir(parents=True, exist_ok=True)
        print(f"   ✓ {folder}")
    
    # Fichiers à créer avec leur contenu
    files = {
        # .env
        f"{project_name}/.env": """# Clés API
OPENAI_API_KEY=votre_clé_openai_ici
# OU pour utiliser Ollama en local (Llama)
# OLLAMA_BASE_URL=http://localhost:11434

# Configuration
EMBEDDING_MODEL=text-embedding-ada-002
LLM_MODEL=gpt-3.5-turbo
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
""",
        
        # requirements.txt
        f"{project_name}/requirements.txt": """# Core LLM & RAG
langchain==0.1.0
langchain-community==0.0.10
langchain-openai==0.0.5

# Vector Store
faiss-cpu==1.7.4

# PDF Processing
pypdf==3.17.4
pdfplumber==0.10.3

# API
fastapi==0.109.0
uvicorn[standard]==0.27.0
python-multipart==0.0.6

# Frontend
streamlit==1.30.0

# Utilities
python-dotenv==1.0.0
requests==2.31.0
pandas==2.1.4

# Optional: Pour Llama local
# ollama==0.1.6
""",
        
        # src/ingestion.py
        f"{project_name}/src/ingestion.py": """\"\"\"
Module d'ingestion et de vectorisation des documents agricoles
\"\"\"

import os
from pathlib import Path
from typing import List
from langchain_community.document_loaders import PyPDFLoader, DirectoryLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from dotenv import load_dotenv

load_dotenv()


class DocumentIngestion:
    \"\"\"Classe pour gérer l'ingestion des documents PDF\"\"\"
    
    def __init__(self, 
                 data_path: str = "data/raw",
                 vectorstore_path: str = "data/vectorstore",
                 chunk_size: int = 1000,
                 chunk_overlap: int = 200):
        self.data_path = data_path
        self.vectorstore_path = vectorstore_path
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.embeddings = OpenAIEmbeddings()
    
    def load_documents(self) -> List:
        \"\"\"Charge tous les PDFs du dossier data/raw\"\"\"
        print(f"📄 Chargement des documents depuis {self.data_path}...")
        
        loader = DirectoryLoader(
            self.data_path,
            glob="**/*.pdf",
            loader_cls=PyPDFLoader,
            show_progress=True
        )
        
        documents = loader.load()
        print(f"   ✓ {len(documents)} pages chargées")
        return documents
    
    def split_documents(self, documents: List) -> List:
        \"\"\"Découpe les documents en chunks\"\"\"
        print(f"✂️  Découpage en chunks ({self.chunk_size} caractères)...")
        
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\\n\\n", "\\n", ".", " ", ""]
        )
        
        chunks = text_splitter.split_documents(documents)
        print(f"   ✓ {len(chunks)} chunks créés")
        return chunks
    
    def create_vectorstore(self, chunks: List) -> FAISS:
        \"\"\"Crée la base vectorielle FAISS\"\"\"
        print("🔢 Création des embeddings et de la base vectorielle...")
        
        vectorstore = FAISS.from_documents(
            documents=chunks,
            embedding=self.embeddings
        )
        
        print("   ✓ Base vectorielle créée")
        return vectorstore
    
    def save_vectorstore(self, vectorstore: FAISS):
        \"\"\"Sauvegarde la base vectorielle\"\"\"
        print(f"💾 Sauvegarde dans {self.vectorstore_path}...")
        
        Path(self.vectorstore_path).mkdir(parents=True, exist_ok=True)
        vectorstore.save_local(self.vectorstore_path)
        
        print("   ✓ Base vectorielle sauvegardée")
    
    def run_pipeline(self):
        \"\"\"Exécute tout le pipeline d'ingestion\"\"\"
        print("\\n🚀 Démarrage du pipeline d'ingestion AgriGPT\\n")
        
        # 1. Charger les documents
        documents = self.load_documents()
        
        if not documents:
            print("❌ Aucun document trouvé dans data/raw/")
            print("   Ajoutez des fichiers PDF avant de lancer l'ingestion")
            return
        
        # 2. Découper en chunks
        chunks = self.split_documents(documents)
        
        # 3. Créer la base vectorielle
        vectorstore = self.create_vectorstore(chunks)
        
        # 4. Sauvegarder
        self.save_vectorstore(vectorstore)
        
        print("\\n✅ Pipeline d'ingestion terminé avec succès!\\n")


if __name__ == "__main__":
    ingestion = DocumentIngestion()
    ingestion.run_pipeline()
""",
        
        # src/rag_pipeline.py
        f"{project_name}/src/rag_pipeline.py": """\"\"\"
Pipeline RAG (Retrieval-Augmented Generation) pour AgriGPT
\"\"\"

from typing import List, Dict
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_community.vectorstores import FAISS
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from dotenv import load_dotenv
import os

load_dotenv()


class AgriGPTRAG:
    \"\"\"Classe principale du pipeline RAG\"\"\"
    
    def __init__(self, vectorstore_path: str = "data/vectorstore"):
        self.vectorstore_path = vectorstore_path
        self.embeddings = OpenAIEmbeddings()
        self.llm = ChatOpenAI(
            model_name=os.getenv("LLM_MODEL", "gpt-3.5-turbo"),
            temperature=0.3
        )
        self.vectorstore = None
        self.qa_chain = None
        
        self._load_vectorstore()
        self._setup_qa_chain()
    
    def _load_vectorstore(self):
        \"\"\"Charge la base vectorielle FAISS\"\"\"
        print("📚 Chargement de la base vectorielle...")
        try:
            self.vectorstore = FAISS.load_local(
                self.vectorstore_path,
                self.embeddings,
                allow_dangerous_deserialization=True
            )
            print("   ✓ Base vectorielle chargée")
        except Exception as e:
            print(f"❌ Erreur: {e}")
            print("   Lancez d'abord: python src/ingestion.py")
            raise
    
    def _setup_qa_chain(self):
        \"\"\"Configure la chaîne de question-réponse\"\"\"
        
        # Prompt personnalisé pour l'agriculture marocaine
        prompt_template = \"\"\"Tu es AgriGPT, un assistant intelligent spécialisé dans l'agriculture marocaine.
Utilise les informations suivantes pour répondre à la question de l'agriculteur.

Si tu ne trouves pas l'information dans le contexte, dis-le clairement.
Réponds de manière claire, pratique et adaptée au contexte marocain.

Contexte:
{context}

Question: {question}

Réponse détaillée:\"\"\"
        
        PROMPT = PromptTemplate(
            template=prompt_template,
            input_variables=["context", "question"]
        )
        
        self.qa_chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=self.vectorstore.as_retriever(
                search_kwargs={"k": 4}  # Récupère les 4 documents les plus pertinents
            ),
            return_source_documents=True,
            chain_type_kwargs={"prompt": PROMPT}
        )
    
    def ask(self, question: str) -> Dict:
        \"\"\"
        Pose une question et récupère la réponse avec les sources
        
        Args:
            question: Question de l'utilisateur
            
        Returns:
            Dict avec 'answer' et 'sources'
        \"\"\"
        print(f"\\n💬 Question: {question}")
        
        response = self.qa_chain.invoke({"query": question})
        
        answer = response["result"]
        sources = response["source_documents"]
        
        return {
            "answer": answer,
            "sources": sources
        }
    
    def format_response(self, response: Dict) -> str:
        \"\"\"Formate la réponse pour l'affichage\"\"\"
        output = f"\\n🌾 Réponse AgriGPT:\\n{response['answer']}\\n"
        
        if response['sources']:
            output += "\\n📚 Sources:\\n"
            for i, doc in enumerate(response['sources'], 1):
                source = doc.metadata.get('source', 'Unknown')
                page = doc.metadata.get('page', 'N/A')
                output += f"   {i}. {source} (page {page})\\n"
        
        return output


if __name__ == "__main__":
    # Test du pipeline
    rag = AgriGPTRAG()
    
    # Question test
    question = "Comment cultiver les tomates au Maroc?"
    response = rag.ask(question)
    print(rag.format_response(response))
""",
        
        # src/llm_config.py
        f"{project_name}/src/llm_config.py": """\"\"\"
Configuration des modèles LLM pour AgriGPT
\"\"\"

import os
from dotenv import load_dotenv

load_dotenv()


class LLMConfig:
    \"\"\"Configuration centralisée des LLMs\"\"\"
    
    # OpenAI
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_MODEL = os.getenv("LLM_MODEL", "gpt-3.5-turbo")
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-ada-002")
    
    # Paramètres RAG
    CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 1000))
    CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 200))
    RETRIEVAL_K = 4  # Nombre de documents à récupérer
    
    # Paramètres LLM
    TEMPERATURE = 0.3  # Moins créatif = plus factuel
    MAX_TOKENS = 500
    
    @classmethod
    def validate(cls):
        \"\"\"Vérifie que la configuration est valide\"\"\"
        if not cls.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY manquante dans .env")
        
        print("✅ Configuration LLM validée")
        return True


if __name__ == "__main__":
    LLMConfig.validate()
    print(f"Modèle: {LLMConfig.OPENAI_MODEL}")
    print(f"Embeddings: {LLMConfig.EMBEDDING_MODEL}")
""",
        
        # src/utils.py
        f"{project_name}/src/utils.py": """\"\"\"
Fonctions utilitaires pour AgriGPT
\"\"\"

import os
from pathlib import Path


def check_pdf_files(data_path: str = "data/raw") -> bool:
    \"\"\"Vérifie la présence de fichiers PDF\"\"\"
    pdf_files = list(Path(data_path).glob("**/*.pdf"))
    
    if not pdf_files:
        print(f"❌ Aucun fichier PDF trouvé dans {data_path}")
        return False
    
    print(f"✅ {len(pdf_files)} fichier(s) PDF trouvé(s):")
    for pdf in pdf_files:
        print(f"   - {pdf.name}")
    
    return True


def check_vectorstore(vectorstore_path: str = "data/vectorstore") -> bool:
    \"\"\"Vérifie la présence de la base vectorielle\"\"\"
    index_file = Path(vectorstore_path) / "index.faiss"
    
    if not index_file.exists():
        print(f"❌ Base vectorielle non trouvée dans {vectorstore_path}")
        print("   Lancez: python src/ingestion.py")
        return False
    
    print(f"✅ Base vectorielle trouvée")
    return True


def get_project_stats():
    \"\"\"Affiche les statistiques du projet\"\"\"
    print("\\n📊 Statistiques AgriGPT\\n")
    
    # PDFs
    pdf_count = len(list(Path("data/raw").glob("**/*.pdf")))
    print(f"📄 Documents PDF: {pdf_count}")
    
    # Vectorstore
    has_vectorstore = Path("data/vectorstore/index.faiss").exists()
    print(f"🔢 Base vectorielle: {'✓ Oui' if has_vectorstore else '✗ Non'}")
    
    # Config
    has_env = Path(".env").exists()
    print(f"⚙️  Configuration .env: {'✓ Oui' if has_env else '✗ Non'}")
    
    print()


if __name__ == "__main__":
    get_project_stats()
""",
        
        # api/main.py
        f"{project_name}/api/main.py": """\"\"\"
API FastAPI pour AgriGPT
\"\"\"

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
""",
        
        # frontend/app.py
        f"{project_name}/frontend/app.py": """\"\"\"
Interface Streamlit pour AgriGPT
\"\"\"

import streamlit as st
import sys
from pathlib import Path

# Ajouter le dossier parent au path
sys.path.append(str(Path(__file__).parent.parent))

from src.rag_pipeline import AgriGPTRAG
from src.utils import check_vectorstore

# Configuration de la page
st.set_page_config(
    page_title="AgriGPT Maroc 🌾",
    page_icon="🌾",
    layout="wide"
)

# CSS personnalisé
st.markdown(\"\"\"
<style>
    .main-header {
        font-size: 3rem;
        color: #2E7D32;
        text-align: center;
        margin-bottom: 2rem;
    }
    .subtitle {
        text-align: center;
        color: #666;
        margin-bottom: 3rem;
    }
</style>
\"\"\", unsafe_allow_html=True)

# En-tête
st.markdown('<h1 class="main-header">🌾 AgriGPT Maroc</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Assistant intelligent pour agriculteurs marocains</p>', unsafe_allow_html=True)

# Initialisation du RAG
@st.cache_resource
def load_rag():
    try:
        return AgriGPTRAG()
    except Exception as e:
        st.error(f"❌ Erreur de chargement: {e}")
        st.info("💡 Lancez d'abord: `python src/ingestion.py`")
        return None

rag = load_rag()

# Sidebar
with st.sidebar:
    st.header("ℹ️ À propos")
    st.write("AgriGPT est un assistant basé sur l'IA générative pour aider les agriculteurs marocains.")
    
    st.header("📚 Fonctionnalités")
    st.write("- Questions en français")
    st.write("- Réponses basées sur documents officiels")
    st.write("- Citations des sources")
    
    if st.button("🗑️ Effacer l'historique"):
        st.session_state.messages = []
        st.rerun()

# Initialiser l'historique
if "messages" not in st.session_state:
    st.session_state.messages = []

# Afficher l'historique
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if "sources" in message:
            with st.expander("📚 Sources"):
                for i, source in enumerate(message["sources"], 1):
                    st.write(f"{i}. {source}")

# Input utilisateur
if prompt := st.chat_input("Posez votre question agricole..."):
    # Ajouter le message utilisateur
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Réponse de l'assistant
    with st.chat_message("assistant"):
        if rag is None:
            st.error("❌ Le système RAG n'est pas chargé. Lancez l'ingestion d'abord.")
        else:
            with st.spinner("🤔 Recherche en cours..."):
                try:
                    response = rag.ask(prompt)
                    st.markdown(response["answer"])
                    
                    # Sources
                    sources = []
                    with st.expander("📚 Sources"):
                        for i, doc in enumerate(response["sources"], 1):
                            source_text = f"{doc.metadata.get('source', 'Unknown')} (page {doc.metadata.get('page', 'N/A')})"
                            st.write(f"{i}. {source_text}")
                            sources.append(source_text)
                    
                    # Sauvegarder dans l'historique
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": response["answer"],
                        "sources": sources
                    })
                
                except Exception as e:
                    st.error(f"❌ Erreur: {e}")

# Footer
st.markdown("---")
st.markdown("Développé pour le PFA - EMSI 2025/2026 | Encadrant: Dr. Anass Deroussi")
""",
        
        # README.md
        f"{project_name}/README.md": """# 🌾 AgriGPT Maroc

Assistant intelligent pour agriculteurs marocains basé sur l'IA générative et les LLMs.

## 📋 Prérequis

- Python 3.10+
- Clé API OpenAI (ou Ollama pour utilisation locale)

## 🚀 Installation

### 1. Cloner et configurer

```bash
# Installer les dépendances
pip install -r requirements.txt

# Configurer les clés API
cp .env.example .env
# Éditer .env et ajouter votre OPENAI_API_KEY
```

### 2. Ajouter des documents

Placez vos PDFs agricoles dans `data/raw/`

### 3. Lancer l'ingestion

```bash
python src/ingestion.py
```

### 4. Lancer l'interface

```bash
streamlit run frontend/app.py
```

Ou lancer l'API:

```bash
uvicorn api.main:app --reload
```

## 📁 Structure

```
agrigpt-maroc/
├── data/              # Données et base vectorielle
├── src/               # Code source principal
├── api/               # API FastAPI
├── frontend/          # Interface Streamlit
└── tests/             # Tests unitaires
```

## 🎯 Utilisation

1. **Ingestion**: Vectoriser les documents PDF
2. **Interface**: Poser des questions via Streamlit
3. **API**: Intégrer via l'API REST

## 👥 Équipe

- **Encadrant**: Dr. Anass Deroussi
- **Étudiants**: [Vos noms] - 5IIR
- **Année**: 2025/2026

## 📝 Licence

Projet académique - EMSI
""",
        
        # tests/__init__.py
        f"{project_name}/tests/__init__.py": "# Tests unitaires AgriGPT\n",
        
        # .gitignore
        f"{project_name}/.gitignore": """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
*.egg-info/
dist/
build/

# Données
data/raw/*.pdf
data/vectorstore/
data/processed/

# Secrets
.env

# IDE
.vscode/
.idea/
*.swp

# OS
.DS_Store
Thumbs.db
""",
    }
    
    # Créer tous les fichiers
    print("\n📝 Création des fichiers...")
    for filepath, content in files.items():
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"   ✓ {filepath}")
    
    print(f"\n✅ Structure complète créée dans '{project_name}/'")
    print("\n🎯 Prochaines étapes:")
    print(f"   1. cd {project_name}")
    print("   2. python -m venv venv")
    print("   3. source venv/bin/activate  (ou venv\\Scripts\\activate sur Windows)")
    print("   4. pip install -r requirements.txt")
    print("   5. Éditez .env et ajoutez votre clé OpenAI")
    print("   6. Ajoutez des PDFs dans data/raw/")
    print("   7. python src/ingestion.py")
    print("   8. streamlit run frontend/app.py")
    print("\n🌾 Bon développement AgriGPT!\n")


if __name__ == "__main__":
    create_project_structure()