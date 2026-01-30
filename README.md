# 🌾 AgriGPT Maroc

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
