import mysql.connector
from datetime import datetime

# Connexion à la base de données
def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="root",
        database="agrigpt_db"
    )

# Enregistrer une conversation
def save_conversation(question, reponse, user_id=None, categorie=None):
    conn = get_connection()
    cursor = conn.cursor()
    
    query = """
    INSERT INTO conversations (question, reponse, user_id, categorie)
    VALUES (%s, %s, %s, %s)
    """
    
    cursor.execute(query, (question, reponse, user_id, categorie))
    conn.commit()
    cursor.close()
    conn.close()

# Récupérer l'historique
def get_historique(user_id=None, limit=50):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    
    if user_id:
        query = """
        SELECT * FROM conversations 
        WHERE user_id = %s 
        ORDER BY date_creation DESC 
        LIMIT %s
        """
        cursor.execute(query, (user_id, limit))
    else:
        query = """
        SELECT * FROM conversations 
        ORDER BY date_creation DESC 
        LIMIT %s
        """
        cursor.execute(query, (limit,))
    
    result = cursor.fetchall()
    cursor.close()
    conn.close()
    return result