
import os
from pathlib import Path
from typing import List
from langchain_community.document_loaders import PyPDFLoader, DirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from dotenv import load_dotenv

load_dotenv()


class DocumentIngestion:
    
    def __init__(self, 
                 data_path: str = "data/raw",
                 vectorstore_path: str = "data/vectorstore",
                 chunk_size: int = 1000,
                 chunk_overlap: int = 200):
        self.data_path = data_path
        self.vectorstore_path = vectorstore_path
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    
    def load_documents(self) -> List:
        print(f"Chargement des documents depuis {self.data_path}...")
        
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
        print(f"  Découpage en chunks ({self.chunk_size} caractères)...")
        
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", ".", " ", ""]
        )
        
        chunks = text_splitter.split_documents(documents)
        print(f"   ✓ {len(chunks)} chunks créés")
        return chunks
    
    def create_vectorstore(self, chunks: List) -> FAISS:
        
        print("Création des embeddings et de la base vectorielle...")
        
        vectorstore = FAISS.from_documents(
            documents=chunks,
            embedding=self.embeddings
        )
        
        print(" Base vectorielle créée")
        return vectorstore
    
    def save_vectorstore(self, vectorstore: FAISS):
        
        print(f"Sauvegarde dans {self.vectorstore_path}...")
        
        Path(self.vectorstore_path).mkdir(parents=True, exist_ok=True)
        vectorstore.save_local(self.vectorstore_path)
        
        print("  Base vectorielle sauvegardée")
    
    def run_pipeline(self):
       
        print("\n Démarrage du pipeline d'ingestion AgriGPT\n")
        
        documents = self.load_documents()
        
        if not documents:
            print(" Aucun document trouvé dans data/raw/")
            print("   Ajoutez des fichiers PDF avant de lancer l'ingestion")
            return
        
        chunks = self.split_documents(documents)
        
        vectorstore = self.create_vectorstore(chunks)
        
        self.save_vectorstore(vectorstore)
        
        print("\nPipeline d'ingestion terminé avec succès!\n")


if __name__ == "__main__":
    ingestion = DocumentIngestion()
    ingestion.run_pipeline()