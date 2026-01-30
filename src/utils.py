"""
Fonctions utilitaires pour AgriGPT
"""

import os
from pathlib import Path


def check_pdf_files(data_path: str = "data/raw") -> bool:
    """Vérifie la présence de fichiers PDF"""
    pdf_files = list(Path(data_path).glob("**/*.pdf"))
    
    if not pdf_files:
        print(f"❌ Aucun fichier PDF trouvé dans {data_path}")
        return False
    
    print(f"✅ {len(pdf_files)} fichier(s) PDF trouvé(s):")
    for pdf in pdf_files:
        print(f"   - {pdf.name}")
    
    return True


def check_vectorstore(vectorstore_path: str = "data/vectorstore") -> bool:
    """Vérifie la présence de la base vectorielle"""
    index_file = Path(vectorstore_path) / "index.faiss"
    
    if not index_file.exists():
        print(f"❌ Base vectorielle non trouvée dans {vectorstore_path}")
        print("   Lancez: python src/ingestion.py")
        return False
    
    print(f"✅ Base vectorielle trouvée")
    return True


def get_project_stats():
    """Affiche les statistiques du projet"""
    print("\n📊 Statistiques AgriGPT\n")
    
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
