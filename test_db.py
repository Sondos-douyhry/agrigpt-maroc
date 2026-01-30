"""
Script de test pour vérifier la connexion MySQL et l'enregistrement
"""

import mysql.connector
from datetime import datetime

def test_connection():
    """Test de connexion à MySQL"""
    print("🔍 Test 1: Connexion à MySQL...")
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="root",
            database="agrigpt_db"
        )
        print("✅ Connexion réussie!")
        conn.close()
        return True
    except mysql.connector.Error as e:
        print(f"❌ Erreur de connexion: {e}")
        print("\n💡 Solutions possibles:")
        print("   - Vérifiez que MySQL est démarré")
        print("   - Vérifiez le mot de passe (actuellement 'root')")
        print("   - Vérifiez que la base 'agrigpt_db' existe")
        return False

def test_database_exists():
    """Vérifier que la base de données existe"""
    print("\n🔍 Test 2: Vérification de la base de données...")
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="root"
        )
        cursor = conn.cursor()
        cursor.execute("SHOW DATABASES LIKE 'agrigpt_db'")
        result = cursor.fetchone()
        
        if result:
            print("✅ Base de données 'agrigpt_db' existe")
            cursor.close()
            conn.close()
            return True
        else:
            print("❌ Base de données 'agrigpt_db' n'existe pas!")
            print("\n💡 Exécutez ce script SQL dans MySQL Workbench:")
            print("""
CREATE DATABASE IF NOT EXISTS agrigpt_db;
USE agrigpt_db;

CREATE TABLE IF NOT EXISTS conversations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    question TEXT NOT NULL,
    reponse TEXT NOT NULL,
    user_id VARCHAR(50),
    categorie VARCHAR(100),
    sources TEXT,
    date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_date (date_creation),
    INDEX idx_user (user_id)
);
            """)
            cursor.close()
            conn.close()
            return False
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False

def test_table_exists():
    """Vérifier que la table conversations existe"""
    print("\n🔍 Test 3: Vérification de la table 'conversations'...")
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="root",
            database="agrigpt_db"
        )
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES LIKE 'conversations'")
        result = cursor.fetchone()
        
        if result:
            print("✅ Table 'conversations' existe")
            
            # Afficher la structure
            cursor.execute("DESCRIBE conversations")
            columns = cursor.fetchall()
            print("\n📋 Structure de la table:")
            for col in columns:
                print(f"   - {col[0]}: {col[1]}")
            
            cursor.close()
            conn.close()
            return True
        else:
            print("❌ Table 'conversations' n'existe pas!")
            print("\n💡 Exécutez ce script dans MySQL Workbench:")
            print("""
USE agrigpt_db;

CREATE TABLE IF NOT EXISTS conversations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    question TEXT NOT NULL,
    reponse TEXT NOT NULL,
    user_id VARCHAR(50),
    categorie VARCHAR(100),
    sources TEXT,
    date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_date (date_creation),
    INDEX idx_user (user_id)
);
            """)
            cursor.close()
            conn.close()
            return False
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False

def test_insert():
    """Tester l'insertion d'une conversation"""
    print("\n🔍 Test 4: Test d'insertion...")
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="root",
            database="agrigpt_db"
        )
        cursor = conn.cursor()
        
        # Insérer une conversation de test
        query = """
        INSERT INTO conversations (question, reponse, user_id, categorie, sources)
        VALUES (%s, %s, %s, %s, %s)
        """
        
        test_data = (
            "Question de test",
            "Réponse de test",
            "test_user",
            "test",
            "source1, source2"
        )
        
        cursor.execute(query, test_data)
        conn.commit()
        
        print("✅ Insertion réussie!")
        print(f"   ID inséré: {cursor.lastrowid}")
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Erreur lors de l'insertion: {e}")
        print(f"   Type d'erreur: {type(e).__name__}")
        return False

def test_select():
    """Tester la lecture des conversations"""
    print("\n🔍 Test 5: Test de lecture...")
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="root",
            database="agrigpt_db"
        )
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT * FROM conversations ORDER BY date_creation DESC LIMIT 5")
        results = cursor.fetchall()
        
        print(f"✅ {len(results)} conversation(s) trouvée(s)")
        
        for i, row in enumerate(results, 1):
            print(f"\n📝 Conversation {i}:")
            print(f"   ID: {row['id']}")
            print(f"   Question: {row['question'][:50]}...")
            print(f"   User: {row.get('user_id', 'N/A')}")
            print(f"   Date: {row['date_creation']}")
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Erreur lors de la lecture: {e}")
        return False

def test_database_module():
    """Tester le module database.py"""
    print("\n🔍 Test 6: Test du module database.py...")
    try:
        from src.database import save_conversation, get_historique
        
        # Test d'enregistrement
        print("   Test save_conversation()...")
        success = save_conversation(
            question="Test depuis module",
            reponse="Réponse test",
            user_id="module_test",
            categorie="test",
            sources="source_test"
        )
        
        if success:
            print("   ✅ save_conversation() fonctionne")
        else:
            print("   ❌ save_conversation() a échoué")
            return False
        
        # Test de récupération
        print("   Test get_historique()...")
        historique = get_historique(limit=5)
        
        if historique:
            print(f"   ✅ get_historique() retourne {len(historique)} résultat(s)")
        else:
            print("   ⚠️ get_historique() retourne une liste vide")
        
        return True
        
    except ImportError as e:
        print(f"   ❌ Impossible d'importer le module: {e}")
        print("   💡 Vérifiez que src/database.py existe")
        return False
    except Exception as e:
        print(f"   ❌ Erreur: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("🧪 DIAGNOSTIC MySQL pour AgriGPT")
    print("=" * 60)
    
    tests_passed = 0
    tests_total = 6
    
    if test_connection():
        tests_passed += 1
    
    if test_database_exists():
        tests_passed += 1
    
    if test_table_exists():
        tests_passed += 1
    
    if test_insert():
        tests_passed += 1
    
    if test_select():
        tests_passed += 1
    
    if test_database_module():
        tests_passed += 1
    
    print("\n" + "=" * 60)
    print(f"📊 RÉSULTAT: {tests_passed}/{tests_total} tests réussis")
    print("=" * 60)
    
    if tests_passed == tests_total:
        print("\n✅ Tout fonctionne correctement!")
        print("💡 Si l'app Streamlit ne sauvegarde toujours pas:")
        print("   1. Vérifiez les messages d'erreur dans le terminal")
        print("   2. Regardez le bloc try/except dans app.py")
        print("   3. Ajoutez des print() pour déboguer")
    else:
        print("\n❌ Des problèmes ont été détectés.")
        print("💡 Corrigez les erreurs ci-dessus avant de continuer.")