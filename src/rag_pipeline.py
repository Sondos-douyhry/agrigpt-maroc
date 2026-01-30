from typing import List, Dict
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_core.prompts import PromptTemplate
from langchain_ollama import OllamaLLM
from dotenv import load_dotenv
import os
import re

load_dotenv()

class AgriGPTRAG:
    
    def __init__(self, vectorstore_path: str = "data/vectorstore"):
        self.vectorstore_path = vectorstore_path
        
        # Embeddings multilingues (excellent pour arabe/français)
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True, 'batch_size': 32}
        )
        
        # Aya - Modèle multilingue spécialisé
        self.llm = OllamaLLM(
            model=os.getenv("LLM_MODEL", "aya:8b"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            temperature=0.4,
            num_predict=450,
            num_ctx=3072,  # Contexte plus large pour Aya
            top_k=30,
            top_p=0.9,
            repeat_penalty=1.2
        )
        
        self.vectorstore = None
        self.retriever = None
        self.prompt = self._build_prompt()
        self._load_vectorstore()
    
    def _load_vectorstore(self):
        print("🔄 Chargement de la base vectorielle / تحميل قاعدة البيانات...")
        try:
            self.vectorstore = FAISS.load_local(
                self.vectorstore_path,
                self.embeddings,
                allow_dangerous_deserialization=True
            )
            print("   ✓ Base chargée avec succès / تم التحميل بنجاح")
            self.retriever = self.vectorstore.as_retriever(
                search_kwargs={"k": 5, "fetch_k": 15}
            )
        except Exception as e:
            print(f"❌ Erreur / خطأ: {e}")
            print("   Lancez d'abord / شغل أولا: python src/ingestion.py")
            raise

    def detect_language(self, text: str) -> str:
        """Détecte la langue de la question"""
        # Arabe/Darija (détection de caractères arabes)
        if re.search(r'[\u0600-\u06FF]', text):
            # Darija si contient des mots typiques
            darija_words = ['كيفاش', 'واش', 'شنو', 'بزاف', 'غادي', 'خصك', 'ديال', 'لي', 'فين', 'علاش']
            if any(word in text for word in darija_words):
                return 'darija'
            return 'arabic'
        # Français par défaut
        return 'french'

    def _build_prompt(self):
        # Prompt MULTILINGUE intelligent
        prompt_template = """Tu es un expert agricole marocain trilingue (darija/français/arabe).

RÈGLE IMPORTANTE: Réponds dans la MÊME LANGUE que la question:
- Si question en DARIJA → réponds en DARIJA (استعمل: خصك، غادي، بزاف، مزيان، دابا، هاكا، ديال)
- Si question en FRANÇAIS → réponds en FRANÇAIS
- Si question en ARABE CLASSIQUE → réponds en ARABE CLASSIQUE

EXEMPLE DARIJA:
Question: كيفاش نزرع الطماطم؟
Réponse: باش تزرع الطماطم، خصك تحضر الأرض مزيان. دير السماد العضوي و قلب التربة. الطماطم كتحب الشمس و الما بزاف. زرعها فالربيع و سقيها كل يوم.

EXEMPLE FRANÇAIS:
Question: Comment cultiver les tomates?
Réponse: Pour cultiver les tomates, préparez bien le sol avec du compost. Les tomates aiment le soleil et l'eau. Plantez au printemps et arrosez régulièrement.

INFORMATIONS DISPONIBLES:
{context}

QUESTION:
{question}

RÉPONSE (dans la même langue que la question, 4-5 phrases pratiques):"""
        
        return PromptTemplate(
            template=prompt_template,
            input_variables=["context", "question"]
        )
    
    def translate_for_search(self, text: str) -> str:
        """Enrichit la recherche avec synonymes multilingues"""
        # Dictionnaire darija/arabe → français (pour recherche vectorielle)
        keywords = {
            # Cultures
            "الطماطم": "tomate tomates",
            "الخيار": "concombre",
            "الفلفلة": "poivron piment",
            "الزيتون": "olivier olive",
            "النخيل": "palmier dattier",
            "القمح": "blé",
            "الشعير": "orge",
            "الليمون": "citron agrume",
            "البرتقال": "orange agrume",
            
            # Actions
            "كيفاش نزرع": "comment cultiver planter",
            "شنو هي أمراض": "maladies symptômes",
            "كيفاش نسقي": "irrigation arrosage eau",
            "كيفاش نحارب": "traitement lutte protection",
            "كيفاش نسمد": "fertilisation engrais",
            "واش خصني": "est-ce que besoin",
            
            # Autres
            "فالمغرب": "Maroc marocain",
            "الأرض": "sol terre",
            "الما": "eau irrigation"
        }
        
        enriched = text
        for ar_word, fr_words in keywords.items():
            if ar_word in text:
                enriched += f" {fr_words}"
        
        return enriched
        
    def ask(self, question: str) -> Dict:
        lang = self.detect_language(question)
        lang_emoji = {"darija": "🇲🇦", "arabic": "🇸🇦", "french": "🇫🇷"}
        
        print(f"\n{lang_emoji.get(lang, '🌍')} Question ({lang}): {question}")
        
        # Gestion des salutations multilingues
        greetings = {
            'darija': ["السلام", "سلام", "صباح", "مساء", "كيداير", "لاباس", "واش"],
            'arabic': ["السلام عليكم", "مرحبا", "أهلا"],
            'french': ["bonjour", "salut", "hello", "bonsoir"]
        }
        
        question_lower = question.lower().strip()
        is_greeting = False
        for greets in greetings.values():
            if any(g in question_lower for g in greets) and len(question_lower) < 50:
                is_greeting = True
                break
        
        if is_greeting:
            responses = {
                'darija': """السلام عليكم! مرحبا بيك فـ AgriGPT 🌾

أنا مساعد ديالك فالفلاحة المغربية. نقدر نعاونك فـ:

✅ الخضراوات (الطماطم، الفلفلة، الخيار...)
✅ الأشجار (الزيتون، الليمون، النخيل...)
✅ القمح و الشعير و القطاني
✅ أمراض النباتات و العلاج ديالهم
✅ السقي و التسميد

سولني على أي حاجة فالفلاحة! 🇲🇦""",
                
                'french': """Bonjour ! Bienvenue sur AgriGPT 🌾

Je suis votre assistant agricole pour le Maroc. Je peux vous aider avec:

✅ Cultures maraîchères (tomates, poivrons, concombres...)
✅ Arboriculture (olivier, agrumes, palmier dattier...)
✅ Céréales et légumineuses
✅ Maladies des plantes et traitements
✅ Irrigation et fertilisation

Posez-moi vos questions agricoles ! 🇫🇷""",
                
                'arabic': """السلام عليكم! مرحبا بكم في AgriGPT 🌾

أنا مساعدكم في الزراعة المغربية. أستطيع مساعدتكم في:

✅ زراعة الخضروات (الطماطم، الفلفل، الخيار...)
✅ أشجار الفاكهة (الزيتون، الحمضيات، النخيل...)
✅ الحبوب والبقوليات
✅ أمراض النباتات وعلاجها
✅ الري والتسميد

اسألوني عن أي شيء في الزراعة! 🇸🇦"""
            }
            return {"answer": responses.get(lang, responses['french']), "sources": []}
        
        # Questions trop courtes
        if len(question.strip()) < 3:
            short_responses = {
                'darija': "السؤال قصير بزاف. عاود صاغو بتفاصيل أكثر؟",
                'french': "Question trop courte. Pouvez-vous la reformuler avec plus de détails?",
                'arabic': "السؤال قصير جداً. هل يمكنك إعادة صياغته بتفاصيل أكثر؟"
            }
            return {"answer": short_responses.get(lang, short_responses['french']), "sources": []}
        
        # Recherche enrichie
        search_query = self.translate_for_search(question)
        print(f"   🔍 Recherche enrichie: {search_query[:100]}...")
        
        docs = self.retriever.invoke(search_query)
        
        # Préparation du contexte
        context_parts = []
        total_chars = 0
        max_chars = 2500  # Plus large pour Aya
        
        for doc in docs:
            content = doc.page_content[:600]
            if total_chars + len(content) <= max_chars:
                source_name = os.path.basename(doc.metadata.get('source', 'Document'))
                context_parts.append(f"[Source: {source_name}]\n{content}")
                total_chars += len(content)
            else:
                break
        
        context = "\n\n---\n\n".join(context_parts)
        
        # Si contexte insuffisant
        if total_chars < 100:
            no_info_responses = {
                'darija': f"ما لقيتش معلومات كافية على '{question}'. واش تقدر تعاود تصاغ السؤال؟",
                'french': f"Je n'ai pas trouvé assez d'informations sur '{question}'. Pouvez-vous reformuler?",
                'arabic': f"لم أجد معلومات كافية عن '{question}'. هل يمكنك إعادة صياغة السؤال؟"
            }
            return {"answer": no_info_responses.get(lang, no_info_responses['french']), "sources": docs[:2]}
        
        formatted_prompt = self.prompt.format(context=context, question=question)
        
        print("⏳ Génération... (15-20s avec Aya)")
        
        # Génération avec Aya
        answer = self.llm.invoke(formatted_prompt)
        answer = answer.strip()
        
        # Nettoyage
        for artifact in ["Solution:", "Explanation:", "Context:", "Question:", "Note:"]:
            if artifact in answer:
                answer = answer.split(artifact)[0].strip()
        
        return {
            "answer": answer if answer else "Désolé, impossible de générer une réponse / سمح ليا، ما قدرتش نجاوب",
            "sources": docs[:5]
        }
    
    def format_response(self, response: Dict) -> str:
        output = f"\n{'='*70}\n✅ AgriGPT Maroc / أجري جي بي تي المغرب\n{'='*70}\n"
        output += f"{response['answer']}\n"
        output += f"{'='*70}\n"
        
        if response['sources']:
            output += "\n📚 Sources / المصادر:\n"
            for i, doc in enumerate(response['sources'], 1):
                source = os.path.basename(doc.metadata.get('source', 'Unknown'))
                page = doc.metadata.get('page', 'N/A')
                preview = doc.page_content[:100].replace('\n', ' ').strip() + "..."
                output += f"\n   [{i}] {source} - p.{page}\n"
                output += f"       {preview}\n"
        
        return output

if __name__ == "__main__":
    rag = AgriGPTRAG()
    
    # Tests multilingues
    questions = [
        # Darija
        "السلام عليكم",
        "كيفاش نزرع الطماطم فالمغرب؟",
        "شنو هي أمراض الطماطم؟",
        
        # Français
        "Bonjour",
        "Comment cultiver les tomates au Maroc?",
        "Quelles sont les maladies de la tomate?",
        
        # Arabe classique
        "كيف أزرع الطماطم في المغرب؟",
    ]
    
    for question in questions:
        response = rag.ask(question)
        print(rag.format_response(response))
        print("\n")