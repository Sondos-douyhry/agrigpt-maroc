"""
Configuration des modèles LLM pour AgriGPT
"""

import os
from dotenv import load_dotenv

load_dotenv()


class LLMConfig:
    """Configuration centralisée des LLMs"""
    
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
        """Vérifie que la configuration est valide"""
        if not cls.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY manquante dans .env")
        
        print("✅ Configuration LLM validée")
        return True


if __name__ == "__main__":
    LLMConfig.validate()
    print(f"Modèle: {LLMConfig.OPENAI_MODEL}")
    print(f"Embeddings: {LLMConfig.EMBEDDING_MODEL}")
