"""
Système d'authentification pour AgriGPT (MySQL)
"""
import streamlit as st
from src.database import authenticate_user, register_user, track_event

def init_session_state():
    """Initialise les variables de session Streamlit (idempotent)."""
    # Flags d'auth
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'user' not in st.session_state:
        st.session_state.user = None

    # Chat-related keys (initialiser à des valeurs "propres")
    if 'sessions_loaded' not in st.session_state:
        st.session_state.sessions_loaded = False
    if 'chat_sessions' not in st.session_state:
        st.session_state.chat_sessions = {}
    if 'current_chat_id' not in st.session_state:
        st.session_state.current_chat_id = None

def _clear_chat_state():
    """Supprime/ réinitialise uniquement les données liées aux conversations en session."""
    if 'chat_sessions' in st.session_state:
        del st.session_state['chat_sessions']
    if 'current_chat_id' in st.session_state:
        del st.session_state['current_chat_id']
    # marque comme non chargé pour forcer rechargement au prochain login
    st.session_state['sessions_loaded'] = False

def login_page():
    """Page de connexion"""
    st.markdown('<h2 style="text-align: center; color: #2e7d32;">🔐 Connexion</h2>', unsafe_allow_html=True)
    
    tab1, tab2 = st.tabs(["Se connecter", "S'inscrire"])
    
    with tab1:
        with st.form("login_form"):
            st.subheader("Connexion")
            username = st.text_input("Nom d'utilisateur")
            password = st.text_input("Mot de passe", type="password")
            
            submitted = st.form_submit_button("Se connecter", type="primary", use_container_width=True)
            
            if submitted:
                user = authenticate_user(username, password)
                if user:
                    # Avant d'assigner le nouvel utilisateur, nettoyer tout état lié à l'ancienne session
                    _clear_chat_state()
                    
                    st.session_state.authenticated = True
                    st.session_state.user = user
                    
                    # marquer sessions_loaded False pour forcer le rechargement des sessions de ce user
                    st.session_state.sessions_loaded = False

                    # Track login
                    track_event(username, 'login')
                    
                    st.success(f"✅ Bienvenue {user['name']} !")
                    st.rerun()
                else:
                    st.error("❌ Identifiants incorrects")
        
        # Comptes de démo
        with st.expander("🔑 Comptes de démonstration"):
            st.markdown("""
            **Compte Admin:**
            - Username: `admin`
            - Password: `admin123`
            
            **Compte Agriculteur:**
            - Username: `agriculteur`
            - Password: `agri123`
            """)
    
    with tab2:
        with st.form("register_form"):
            st.subheader("Créer un compte")
            
            new_username = st.text_input("Nom d'utilisateur*")
            new_password = st.text_input("Mot de passe*", type="password")
            new_name = st.text_input("Nom complet*")
            new_email = st.text_input("Email*")
            
            regions = ["Souss-Massa", "Gharb", "Saïss", "Haouz", "Tadla", 
                      "Loukkos", "Doukkala", "Oriental", "Autre"]
            new_region = st.selectbox("Région*", regions)
            
            cultures = ["Tomate", "Olivier", "Agrumes", "Palmier dattier", 
                       "Blé", "Orge", "Pastèque", "Poivron", "Concombre", "Autre"]
            new_cultures = st.multiselect("Cultures pratiquées", cultures)
            
            submitted = st.form_submit_button("S'inscrire", type="primary", use_container_width=True)
            
            if submitted:
                if new_username and new_password and new_name and new_email:
                    success = register_user(
                        new_username, new_password, new_name, 
                        new_email, new_region, new_cultures
                    )
                    if success:
                        st.success("✅ Compte créé ! Vous pouvez vous connecter.")
                    else:
                        st.error("❌ Ce nom d'utilisateur existe déjà")
                else:
                    st.warning("⚠️ Veuillez remplir tous les champs obligatoires (*)")

def logout():
    """Déconnexion complète : réinitialise l'état de session pertinent puis rerun."""
    # Déconnecte l'utilisateur
    st.session_state.authenticated = False
    st.session_state.user = None

    # Réinitialiser le chargement des sessions et les données de chat
    # Supprime clés si présentes pour s'assurer d'un état propre
    keys_to_remove = ['sessions_loaded', 'chat_sessions', 'current_chat_id']
    for k in keys_to_remove:
        if k in st.session_state:
            del st.session_state[k]

    # Forcer rerun pour afficher la page de login propre
    st.rerun()

def require_auth(func):
    """Décorateur pour protéger les pages"""
    def wrapper(*args, **kwargs):
        if not st.session_state.get('authenticated', False):
            login_page()
            return
        return func(*args, **kwargs)
    return wrapper

def require_admin(func):
    """Décorateur pour les fonctions admin uniquement"""
    def wrapper(*args, **kwargs):
        if not st.session_state.get('authenticated', False):
            login_page()
            return
        if not st.session_state.user or st.session_state.user.get('role') != 'admin':
            st.error("⛔ Accès réservé aux administrateurs")
            return
        return func(*args, **kwargs)
    return wrapper