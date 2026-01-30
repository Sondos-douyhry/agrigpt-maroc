"""
Gestion de la base de données MySQL pour AgriGPT
Base: agrigpt_db

Ce fichier contient :
- fonctions d'initialisation de la base,
- authentification / enregistrement,
- gestion des sessions & conversations,
- contrôle d'accès serveur-side pour l'historique / messages (chaque utilisateur ne peut
  accéder qu'à ses propres conversations, sauf les administrateurs).
- conversions pour gérer decimal / collations.
"""
import mysql.connector
from mysql.connector import Error
from datetime import datetime
from typing import Optional, List, Dict
import hashlib
import json
import decimal

# Configuration de la base de données
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root',
    'database': 'agrigpt_db',
    'charset': 'utf8mb4',
    'collation': 'utf8mb4_unicode_ci'
}

def get_connection():
    """Créer une connexion à la base de données"""
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except mysql.connector.Error as e:
        print(f"❌ Erreur de connexion MySQL: {e}")
        raise

def init_database():
    """Créer toutes les tables nécessaires si elles n'existent pas"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        # Table users
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                role ENUM('user', 'admin') DEFAULT 'user',
                name VARCHAR(100),
                email VARCHAR(100),
                region VARCHAR(50),
                cultures JSON,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP NULL,
                is_active BOOLEAN DEFAULT TRUE,
                INDEX idx_username (username),
                INDEX idx_role (role)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        # Table conversations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INT AUTO_INCREMENT PRIMARY KEY,
                question TEXT NOT NULL,
                reponse TEXT NOT NULL,
                user_id VARCHAR(50),
                categorie VARCHAR(50),
                sources TEXT,
                date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                chat_id VARCHAR(50),
                role ENUM('user', 'assistant') DEFAULT 'user',
                INDEX idx_user_id (user_id),
                INDEX idx_chat_id (chat_id),
                INDEX idx_date (date_creation)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        # Table chat_sessions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chat_sessions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                chat_id VARCHAR(50) UNIQUE NOT NULL,
                user_id VARCHAR(50) NOT NULL,
                title VARCHAR(200),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                messages_count INT DEFAULT 0,
                INDEX idx_user_id (user_id),
                INDEX idx_chat_id (chat_id),
                INDEX idx_last_active (last_active)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        # Table analytics_events
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analytics_events (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id VARCHAR(50) NOT NULL,
                event_type VARCHAR(50) NOT NULL,
                event_data JSON,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_user_id (user_id),
                INDEX idx_event_type (event_type),
                INDEX idx_timestamp (timestamp)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        # Table user_statistics
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_statistics (
                user_id VARCHAR(50) PRIMARY KEY,
                total_questions INT DEFAULT 0,
                total_logins INT DEFAULT 0,
                total_sessions INT DEFAULT 0,
                first_activity TIMESTAMP,
                last_activity TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_last_activity (last_activity)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        # Utilisateurs par défaut
        cursor.execute("""
            INSERT IGNORE INTO users (username, password, role, name, email, region, cultures)
            VALUES (%s, %s, 'admin', 'Administrateur', 'admin@agrigpt.ma', 'National', '[]')
        """, ('admin', hashlib.sha256('admin123'.encode()).hexdigest()))
        
        cursor.execute("""
            INSERT IGNORE INTO users (username, password, role, name, email, region, cultures)
            VALUES (%s, %s, 'user', 'Agriculteur Test', 'test@agrigpt.ma', 'Souss-Massa', '["Tomate", "Olivier"]')
        """, ('agriculteur', hashlib.sha256('agri123'.encode()).hexdigest()))
        
        conn.commit()
        print("✅ Tables créées avec succès")
        
    except Error as e:
        print(f"❌ Erreur création tables: {e}")
    finally:
        cursor.close()
        conn.close()

# ============================================================================
# UTILITAIRES DE CONVERSION
# ============================================================================
def _coerce_scalar(value):
    """
    Convertit decimal.Decimal en int/float, laisse None tel quel.
    Retourne int quand possible (valeur entière), sinon float.
    """
    if value is None:
        return None
    if isinstance(value, decimal.Decimal):
        try:
            if value == value.to_integral_value():
                return int(value)
            return float(value)
        except Exception:
            return float(value)
    if isinstance(value, (bytes, bytearray)):
        try:
            return value.decode('utf-8')
        except Exception:
            return str(value)
    return value

def _coerce_dict_numeric(d: Dict) -> Dict:
    """Retourne une copie où les valeurs Decimal sont converties en int/float."""
    if not isinstance(d, dict):
        return d
    out = {}
    for k, v in d.items():
        out[k] = _coerce_scalar(v)
    return out

# ============================================================================
# AUTHENTIFICATION
# ============================================================================
def authenticate_user(username: str, password: str) -> Optional[Dict]:
    """Authentifie un utilisateur"""
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        cursor.execute("""
            SELECT id, username, role, name, email, region, cultures
            FROM users
            WHERE username = %s AND password = %s AND is_active = TRUE
        """, (username, password_hash))
        
        user = cursor.fetchone()
        
        if user:
            cursor.execute("UPDATE users SET last_login = NOW() WHERE username = %s", (username,))
            conn.commit()
            
            if user.get('cultures'):
                user['cultures'] = json.loads(user['cultures']) if isinstance(user['cultures'], str) else user['cultures']
        
        cursor.close()
        conn.close()
        return user
        
    except Exception as e:
        print(f"❌ Erreur authentification: {e}")
        return None

def register_user(username: str, password: str, name: str, email: str, 
                 region: str, cultures: List[str]) -> bool:
    """Enregistre un nouvel utilisateur"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        cultures_json = json.dumps(cultures)
        
        cursor.execute("""
            INSERT INTO users (username, password, role, name, email, region, cultures)
            VALUES (%s, %s, 'user', %s, %s, %s, %s)
        """, (username, password_hash, name, email, region, cultures_json))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True
        
    except mysql.connector.IntegrityError:
        return False
    except Exception as e:
        print(f"❌ Erreur enregistrement: {e}")
        return False

def get_all_users() -> List[Dict]:
    """Récupère tous les utilisateurs (admin)"""
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT id, username, role, name, email, region, created_at, last_login
            FROM users
            WHERE is_active = TRUE
            ORDER BY created_at DESC
        """)
        
        users = cursor.fetchall()
        cursor.close()
        conn.close()
        return users
        
    except Exception as e:
        print(f"❌ Erreur récupération users: {e}")
        return []

def delete_user(username: str) -> bool:
    """Désactive un utilisateur (soft delete).
    Protège le compte 'admin' et dissocie les sessions/conversations pour que l'utilisateur "disparaisse" de l'UI.
    """
    try:
        uname = (username or "").strip()
        if not uname:
            return False
        if uname.lower() == 'admin':
            # Ne jamais désactiver le compte admin principal
            print("❌ Tentative de suppression du compte admin bloquée.")
            return False

        conn = get_connection()
        cursor = conn.cursor()

        # Soft-delete: marque is_active = FALSE
        cursor.execute("""
            UPDATE users
            SET is_active = FALSE
            WHERE username = %s
        """, (uname,))

        # Si aucun row n'a été affecté, l'utilisateur n'existe pas / mismatch
        if cursor.rowcount == 0:
            conn.commit()
            cursor.close()
            conn.close()
            print(f"ℹ️ Aucun utilisateur trouvé pour username='{uname}'")
            return False

        # Dissocier l'utilisateur des sessions/conversations (optionnel)
        try:
            cursor.execute("UPDATE chat_sessions SET user_id = NULL WHERE user_id = %s", (uname,))
            cursor.execute("UPDATE conversations SET user_id = NULL WHERE user_id = %s", (uname,))
        except Exception as e:
            # ne pas bloquer la suppression principale si ces updates échouent
            print(f"⚠️ Warning: problème lors de la dissociation des données liées: {e}")

        conn.commit()
        cursor.close()
        conn.close()
        print(f"✅ Utilisateur '{uname}' désactivé.")
        return True

    except Exception as e:
        print(f"❌ Erreur suppression user: {e}")
        return False

# ============================================================================
# SÉCURITÉ - Vérifications
# ============================================================================
def verify_chat_ownership(chat_id: str, user_id: str) -> bool:
    """Vérifie qu'un chat appartient bien à l'utilisateur (utilise COLLATE pour éviter conflit de collation)"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM chat_sessions
            WHERE chat_id COLLATE utf8mb4_unicode_ci = %s COLLATE utf8mb4_unicode_ci
              AND user_id COLLATE utf8mb4_unicode_ci = %s COLLATE utf8mb4_unicode_ci
        """, (chat_id, user_id))
        
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not result:
            return False
        count_val = result[0]
        count_val = _coerce_scalar(count_val)
        return int(count_val) > 0
        
    except Exception as e:
        print(f"❌ Erreur vérification ownership: {e}")
        return False

# ============================================================================
# SESSIONS DE CHAT
# ============================================================================
def create_chat_session(chat_id: str, user_id: str, title: str = "🌱 Nouvelle conversation") -> bool:
    """Crée une nouvelle session de chat"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO chat_sessions (chat_id, user_id, title)
            VALUES (%s, %s, %s)
        """, (chat_id, user_id, title))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Erreur création session: {e}")
        return False

def get_user_sessions(user_id: str, limit: int = 50) -> List[Dict]:
    """Récupère toutes les sessions d'un utilisateur (accessible uniquement pour ce user ou admin côté appelant)."""
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT chat_id, title, created_at, last_active, messages_count
            FROM chat_sessions
            WHERE user_id = %s
            ORDER BY last_active DESC
            LIMIT %s
        """, (user_id, limit))
        
        sessions = cursor.fetchall()
        cursor.close()
        conn.close()
        return sessions
        
    except Exception as e:
        print(f"❌ Erreur récupération sessions: {e}")
        return []

def update_chat_session(chat_id: str, title: Optional[str] = None) -> bool:
    """Met à jour une session de chat"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        if title:
            cursor.execute("""
                UPDATE chat_sessions SET title = %s WHERE chat_id = %s
            """, (title, chat_id))
            conn.commit()
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Erreur mise à jour session: {e}")
        return False

def delete_chat_session(chat_id: str, user_id: str) -> bool:
    """Supprime une session et ses messages (vérifie propriétaire côté appelant)"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM conversations WHERE chat_id = %s AND user_id = %s", (chat_id, user_id))
        cursor.execute("DELETE FROM chat_sessions WHERE chat_id = %s AND user_id = %s", (chat_id, user_id))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Erreur suppression session: {e}")
        return False

# ============================================================================
# CONVERSATIONS
# ============================================================================
def save_conversation(question: str, reponse: str, user_id: Optional[str] = None, 
                     categorie: Optional[str] = None, sources: Optional[str] = None,
                     chat_id: Optional[str] = None) -> bool:
    """Enregistrer une conversation

    NOTE: On insère désormais chaque message séparément (role = 'user' ou 'assistant')
    pour éviter confusion et faciliter la recherche.
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Insert user message
        cursor.execute("""
            INSERT INTO conversations (question, reponse, user_id, categorie, sources, chat_id, role)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (question or '', '', user_id, categorie or '', '', chat_id or '', 'user'))
        
        # Insert assistant message
        cursor.execute("""
            INSERT INTO conversations (question, reponse, user_id, categorie, sources, chat_id, role)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, ('', reponse or '', user_id, categorie or '', sources or '', chat_id or '', 'assistant'))
        
        if chat_id:
            cursor.execute("UPDATE chat_sessions SET messages_count = messages_count + 2 WHERE chat_id = %s", (chat_id,))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Erreur enregistrement: {e}")
        return False

def get_chat_messages(chat_id: str, requester: str, requester_is_admin: bool) -> List[Dict]:
    """Récupère tous les messages d'une conversation.
    Seul le propriétaire (user_id == requester) ou un admin peut accéder.
    """
    try:
        # contrôle d'accès serveur-side
        if not requester_is_admin:
            if not verify_chat_ownership(chat_id, requester):
                print(f"Accès refusé: {requester} n'est pas propriétaire du chat {chat_id}")
                return []

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT role,
                   CASE WHEN role = 'user' THEN question ELSE reponse END as content,
                   sources, date_creation as timestamp
            FROM conversations
            WHERE chat_id COLLATE utf8mb4_unicode_ci = %s COLLATE utf8mb4_unicode_ci
              AND (user_id COLLATE utf8mb4_unicode_ci = %s COLLATE utf8mb4_unicode_ci OR %s = %s)
            ORDER BY date_creation ASC
        """, (chat_id, requester, requester if requester_is_admin else '', requester))

        messages = cursor.fetchall()
        cursor.close()
        conn.close()
        return messages

    except Exception as e:
        print(f"❌ Erreur récupération messages: {e}")
        return []

def get_historique(target_user_id: str, requester: str, requester_is_admin: bool, limit: int = 50) -> List[Dict]:
    """Récupérer l'historique d'un utilisateur.
    Seul le propriétaire ou un admin peut récupérer l'historique.
    """
    try:
        if not requester_is_admin and requester != target_user_id:
            print(f"Accès non autorisé : {requester} tente d'accéder à l'historique de {target_user_id}")
            return []

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT c.*, s.title
            FROM conversations c
            LEFT JOIN chat_sessions s
              ON c.chat_id COLLATE utf8mb4_unicode_ci = s.chat_id COLLATE utf8mb4_unicode_ci
            WHERE c.user_id COLLATE utf8mb4_unicode_ci = %s COLLATE utf8mb4_unicode_ci
            ORDER BY c.date_creation DESC 
            LIMIT %s
        """, (target_user_id, limit))

        result = cursor.fetchall()
        cursor.close()
        conn.close()
        return result

    except Exception as e:
        print(f"❌ Erreur récupération historique: {e}")
        return []

def search_conversations(keyword: str, target_user_id: str, requester: str, requester_is_admin: bool, limit: int = 20) -> List[Dict]:
    """Rechercher dans l'historique d'un utilisateur (requiert propriétaire ou admin)."""
    try:
        if not requester_is_admin and requester != target_user_id:
            print(f"Accès non autorisé : {requester} tente de rechercher pour {target_user_id}")
            return []

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        search_term = f"%{keyword}%"

        cursor.execute("""
            SELECT c.*, s.title
            FROM conversations c
            LEFT JOIN chat_sessions s
              ON c.chat_id COLLATE utf8mb4_unicode_ci = s.chat_id COLLATE utf8mb4_unicode_ci
            WHERE c.user_id COLLATE utf8mb4_unicode_ci = %s COLLATE utf8mb4_unicode_ci
              AND (c.question LIKE %s COLLATE utf8mb4_unicode_ci OR c.reponse LIKE %s COLLATE utf8mb4_unicode_ci)
            ORDER BY c.date_creation DESC 
            LIMIT %s
        """, (target_user_id, search_term, search_term, limit))

        result = cursor.fetchall()
        cursor.close()
        conn.close()
        return result

    except Exception as e:
        print(f"❌ Erreur recherche: {e}")
        return []

def delete_conversation(conversation_id: int) -> bool:
    """Supprimer une conversation"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM conversations WHERE id = %s", (conversation_id,))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Erreur suppression: {e}")
        return False

# ============================================================================
# ANALYTICS
# ============================================================================
def track_event(user_id: str, event_type: str, event_data: Optional[Dict] = None) -> bool:
    """Enregistre un événement analytics"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        event_data_json = json.dumps(event_data) if event_data else None
        
        cursor.execute("""
            INSERT INTO analytics_events (user_id, event_type, event_data)
            VALUES (%s, %s, %s)
        """, (user_id, event_type, event_data_json))
        
        if event_type == 'question':
            cursor.execute("""
                INSERT INTO user_statistics (user_id, total_questions, first_activity, last_activity)
                VALUES (%s, 1, NOW(), NOW())
                ON DUPLICATE KEY UPDATE total_questions = total_questions + 1, last_activity = NOW()
            """, (user_id,))
        elif event_type == 'login':
            cursor.execute("""
                INSERT INTO user_statistics (user_id, total_logins, first_activity, last_activity)
                VALUES (%s, 1, NOW(), NOW())
                ON DUPLICATE KEY UPDATE total_logins = total_logins + 1, last_activity = NOW()
            """, (user_id,))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Erreur tracking: {e}")
        return False

def get_statistics(user_id: str) -> Dict:
    """Statistiques utilisateur"""
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT * FROM user_statistics WHERE user_id = %s", (user_id,))
        stats = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        if not stats:
            return {
                'total_questions': 0,
                'total_logins': 0,
                'total_sessions': 0
            }
        # Coerce decimals to int/float
        return _coerce_dict_numeric(stats)
        
    except Exception as e:
        print(f"❌ Erreur statistiques: {e}")
        return {}

def get_global_stats() -> Dict:
    """Statistiques globales (admin)"""
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT
                COUNT(DISTINCT user_id) as total_users,
                SUM(total_questions) as total_questions,
                SUM(total_logins) as total_logins
            FROM user_statistics
        """)
        general = cursor.fetchone() or {}
        
        cursor.execute("SELECT COUNT(*) as total_sessions FROM chat_sessions")
        sessions = cursor.fetchone() or {}
        
        cursor.execute("""
            SELECT DATE(date_creation) as date, COUNT(*) as count
            FROM conversations
            WHERE role = 'user' AND date_creation >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            GROUP BY DATE(date_creation)
            ORDER BY date
        """)
        questions_rows = cursor.fetchall()
        questions_by_day = {}
        for row in questions_rows:
            # row['count'] may be Decimal
            questions_by_day[str(row['date'])] = _coerce_scalar(row.get('count'))
        
        cursor.close()
        conn.close()
        
        # Coerce numeric values in 'general' and 'sessions'
        total_users = _coerce_scalar(general.get('total_users')) if general else 0
        total_questions = _coerce_scalar(general.get('total_questions')) if general else 0
        total_logins = _coerce_scalar(general.get('total_logins')) if general else 0
        total_sessions = _coerce_scalar(sessions.get('total_sessions')) if sessions else 0

        return {
            'total_users': total_users or 0,
            'total_questions': total_questions or 0,
            'total_logins': total_logins or 0,
            'total_sessions': total_sessions or 0,
            'questions_by_day': questions_by_day
        }
        
    except Exception as e:
        print(f"❌ Erreur stats globales: {e}")
        return {}

# Initialiser au chargement
if __name__ != "__main__":
    try:
        init_database()
    except Exception:
        pass