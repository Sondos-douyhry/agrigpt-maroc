"""
AgriGPT Maroc - Application complète avec visualisations avancées (app.py)

Version améliorée avec :
- Graphiques et diagrammes pour les statistiques (Plotly)
- Design moderne pour login/register avec images agricoles
- Palette de couleurs douce pour les yeux
- Données réelles depuis MySQL
"""
import streamlit as st
import sys
from pathlib import Path
from datetime import datetime, timedelta
import uuid
import json
import io
import re
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd

# PDF & Arabic support
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.lib.utils import simpleSplit
import arabic_reshaper
from bidi.algorithm import get_display

sys.path.append(str(Path(__file__).parent.parent))

from src.rag_pipeline import AgriGPTRAG
from src.database import (
    save_conversation, get_historique, get_statistics, get_global_stats,
    create_chat_session, get_user_sessions, update_chat_session,
    delete_chat_session, get_chat_messages, track_event, search_conversations,
    get_all_users, delete_user, verify_chat_ownership
)
from src.auth import init_session_state, login_page, logout

# ---------------------------
# Utilities: Arabic shaping + PDF export
# ---------------------------
def prepare_arabic(text: str) -> str:
    if not text:
        return ""
    try:
        reshaped = arabic_reshaper.reshape(text)
        bidi_text = get_display(reshaped)
        return bidi_text
    except Exception:
        return text

def _register_font(font_name="ArabicFont", font_path=None):
    if font_path and Path(font_path).exists():
        try:
            pdfmetrics.registerFont(TTFont(font_name, font_path))
            return font_name
        except Exception as e:
            st.warning(f"Impossible d'enregistrer la police {font_path}: {e}")
    default_dejavu = Path("fonts/DejaVuSans.ttf")
    if default_dejavu.exists():
        try:
            pdfmetrics.registerFont(TTFont("DejaVu", str(default_dejavu)))
            return "DejaVu"
        except Exception:
            pass
    return "Helvetica"

def export_chat_to_pdf_reportlab(chat_data: dict, font_path: str = "fonts/Amiri-Regular.ttf") -> io.BytesIO:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    font_internal_name = _register_font("ArabicFont", font_path)

    title_font_size = 16
    body_font_size = 12
    margin = 50
    leading = body_font_size + 6
    max_width = width - 2 * margin

    title = prepare_arabic(chat_data.get("title", ""))
    c.setFont(font_internal_name, title_font_size)
    try:
        title_width = pdfmetrics.stringWidth(title, font_internal_name, title_font_size)
    except Exception:
        title_width = pdfmetrics.stringWidth(chat_data.get("title", ""), font_internal_name, title_font_size)
    c.drawString((width - title_width) / 2, height - margin, title)
    y = height - margin - 2 * leading

    c.setFont(font_internal_name, body_font_size)

    for msg in chat_data.get("messages", []):
        role = "Utilisateur" if msg.get("role") == "user" else "AgriGPT"
        content = f"{role}: {msg.get('content', '')}"
        if msg.get("sources"):
            content += f"\nSources: {', '.join(msg.get('sources'))}"

        prepared = prepare_arabic(content)

        for paragraph in prepared.split("\n"):
            lines = simpleSplit(paragraph, font_internal_name, body_font_size, max_width)
            for line in lines:
                try:
                    text_width = pdfmetrics.stringWidth(line, font_internal_name, body_font_size)
                except Exception:
                    text_width = pdfmetrics.stringWidth(line, font_internal_name, body_font_size)
                x = width - margin - text_width
                c.drawString(x, y, line)
                y -= leading
                if y < margin:
                    c.showPage()
                    c.setFont(font_internal_name, body_font_size)
                    y = height - margin

        y -= leading / 2
        if y < margin:
            c.showPage()
            c.setFont(font_internal_name, body_font_size)
            y = height - margin

    c.save()
    buffer.seek(0)
    return buffer

def remove_emojis(text):
    return re.sub(r'[^\x00-\x7F]+','', text)

# ---------------------------
# Streamlit config & CSS amélioré
# ---------------------------
st.set_page_config(
    page_title="AgriGPT Maroc 🌾",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
    
    * { 
        font-family: 'Inter', sans-serif; 
    }
    
    /* Fond principal - tons doux */
    [data-testid="stAppViewContainer"] { 
        background: linear-gradient(135deg, #f0f9f4 0%, #e6f7ed 50%, #d9f2e6 100%);
    }
    
    /* Sidebar - vert nature apaisant */
    [data-testid="stSidebar"] { 
        background: linear-gradient(180deg, #10b981 0%, #059669 100%);
        box-shadow: 2px 0 15px rgba(16, 185, 129, 0.2);
    }
    [data-testid="stSidebar"] * { 
        color: white !important; 
    }
    
    /* Titres */
    .main-title { 
        font-size: 2.8rem; 
        font-weight: 700; 
        background: linear-gradient(135deg, #059669 0%, #10b981 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center; 
        margin: 2rem 0 1rem 0;
        text-shadow: 0 2px 10px rgba(16, 185, 129, 0.1);
    }
    
    .subtitle { 
        text-align: center; 
        color: #047857; 
        font-size: 1.2rem; 
        font-weight: 400; 
        margin-bottom: 2rem;
        opacity: 0.9;
    }
    
    /* Badge utilisateur */
    .user-badge { 
        background: linear-gradient(135deg, #10b981 0%, #34d399 100%);
        color: white; 
        padding: 1.5rem; 
        border-radius: 16px; 
        margin: 1rem 0; 
        text-align: center; 
        box-shadow: 0 8px 16px rgba(16, 185, 129, 0.3);
        transition: transform 0.3s;
    }
    .user-badge:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 24px rgba(16, 185, 129, 0.4);
    }
    
    .admin-badge { 
        background: linear-gradient(135deg, #f59e0b 0%, #fbbf24 100%);
        box-shadow: 0 8px 16px rgba(245, 158, 11, 0.3);
    }
    
    /* Messages chat */
    .stChatMessage { 
        background: white; 
        border-radius: 16px; 
        padding: 1.5rem; 
        margin: 1rem 0; 
        box-shadow: 0 2px 12px rgba(16, 185, 129, 0.08);
        border: 1px solid #d1fae5;
        transition: all 0.3s;
    }
    .stChatMessage:hover {
        box-shadow: 0 4px 20px rgba(16, 185, 129, 0.15);
        transform: translateY(-1px);
    }
    
    /* Boutons */
    .stButton button { 
        background: linear-gradient(135deg, #10b981 0%, #34d399 100%);
        color: white; 
        border: none; 
        border-radius: 12px; 
        padding: 0.7rem 1.2rem; 
        font-weight: 500; 
        transition: all 0.3s; 
        box-shadow: 0 4px 12px rgba(16, 185, 129, 0.3);
        border: 2px solid transparent;
    }
    .stButton button:hover { 
        transform: translateY(-2px); 
        box-shadow: 0 6px 20px rgba(16, 185, 129, 0.4);
        background: linear-gradient(135deg, #059669 0%, #10b981 100%);
    }
    
    .stButton button[kind="primary"] { 
        background: linear-gradient(135deg, #fbbf24 0%, #f59e0b 100%);
        box-shadow: 0 4px 12px rgba(251, 191, 36, 0.3);
    }
    .stButton button[kind="primary"]:hover {
        background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
        box-shadow: 0 6px 20px rgba(251, 191, 36, 0.4);
    }
    
    /* Input chat */
    .stChatInputContainer { 
        border: 2px solid #a7f3d0; 
        border-radius: 16px; 
        background: white;
        box-shadow: 0 2px 12px rgba(16, 185, 129, 0.1);
    }
    
    /* Cards */
    .stat-card { 
        background: white; 
        padding: 1.5rem; 
        border-radius: 16px; 
        border: 1px solid #d1fae5; 
        box-shadow: 0 4px 12px rgba(16, 185, 129, 0.08);
        transition: all 0.3s;
    }
    .stat-card:hover {
        box-shadow: 0 8px 20px rgba(16, 185, 129, 0.15);
        transform: translateY(-2px);
    }
    
    /* Welcome card */
    .welcome-card { 
        background: linear-gradient(135deg, white 0%, #f0fdf4 100%);
        padding: 2.5rem; 
        border-radius: 20px; 
        border: 2px solid #d1fae5; 
        box-shadow: 0 8px 24px rgba(16, 185, 129, 0.12);
        margin: 2rem 0;
    }
    
    /* Feature cards */
    .feature-card { 
        background: linear-gradient(135deg, #f0fdf4 0%, white 100%);
        padding: 1.5rem; 
        border-radius: 16px; 
        text-align: center; 
        border: 1px solid #d1fae5; 
        transition: all 0.3s;
    }
    .feature-card:hover { 
        transform: translateY(-4px); 
        box-shadow: 0 8px 20px rgba(16, 185, 129, 0.15);
        border-color: #10b981;
    }
    
    /* Metrics */
    [data-testid="stMetricValue"] { 
        font-size: 2.2rem; 
        font-weight: 700; 
        background: linear-gradient(135deg, #059669 0%, #10b981 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    
    /* Expander */
    .streamlit-expanderHeader { 
        background: linear-gradient(135deg, #f0fdf4 0%, #d1fae5 100%);
        border-radius: 12px; 
        padding: 1rem; 
        font-weight: 500;
        border: 1px solid #a7f3d0;
    }
    
    /* Scrollbar */
    ::-webkit-scrollbar { 
        width: 10px; 
        height: 10px; 
    }
    ::-webkit-scrollbar-track { 
        background: #f0fdf4; 
    }
    ::-webkit-scrollbar-thumb { 
        background: linear-gradient(180deg, #10b981 0%, #059669 100%);
        border-radius: 5px; 
    }
    ::-webkit-scrollbar-thumb:hover {
        background: linear-gradient(180deg, #059669 0%, #047857 100%);
    }
    
    /* Hide menu */
    #MainMenu {visibility: hidden;} 
    footer {visibility: hidden;}
    
    /* Animations */
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(20px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    .stat-card, .feature-card, .welcome-card {
        animation: fadeIn 0.6s ease-out;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------
# Fonctions de visualisation avec données réelles
# ---------------------------
def create_questions_chart(stats_data):
    """Graphique des questions par jour (données réelles)"""
    if not stats_data.get('questions_by_day'):
        return None
    
    df = pd.DataFrame([
        {'Date': date, 'Questions': count} 
        for date, count in stats_data['questions_by_day'].items()
    ])
    
    if df.empty:
        return None
    
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values('Date')
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=df['Date'],
        y=df['Questions'],
        mode='lines+markers',
        name='Questions',
        line=dict(color='#10b981', width=3, shape='spline'),
        marker=dict(size=10, color='#10b981', line=dict(color='white', width=2)),
        fill='tozeroy',
        fillcolor='rgba(16, 185, 129, 0.1)'
    ))
    
    fig.update_layout(
        title={
            'text': '📊 Questions par jour',
            'font': {'size': 20, 'color': '#059669', 'family': 'Inter'}
        },
        xaxis_title='Date',
        yaxis_title='Nombre de questions',
        plot_bgcolor='rgba(240, 253, 244, 0.5)',
        paper_bgcolor='white',
        font=dict(family='Inter', color='#047857'),
        hovermode='x unified',
        height=400,
        margin=dict(l=20, r=20, t=60, b=20)
    )
    
    return fig

def create_user_stats_chart(user_stats):
    """Diagramme circulaire des statistiques utilisateur"""
    if not user_stats:
        return None
    
    labels = ['Questions', 'Connexions', 'Sessions']
    values = [
        user_stats.get('total_questions', 0),
        user_stats.get('total_logins', 0),
        user_stats.get('total_sessions', 0)
    ]
    
    colors = ['#10b981', '#3b82f6', '#8b5cf6']
    
    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=values,
        hole=0.4,
        marker=dict(colors=colors, line=dict(color='white', width=2)),
        textinfo='label+percent',
        textfont=dict(size=14, color='white', family='Inter')
    )])
    
    fig.update_layout(
        title={
            'text': '📈 Répartition des activités',
            'font': {'size': 20, 'color': '#059669', 'family': 'Inter'}
        },
        paper_bgcolor='white',
        height=400,
        showlegend=True,
        legend=dict(font=dict(family='Inter', size=12))
    )
    
    return fig

def create_global_stats_charts(global_stats):
    """Graphiques pour les statistiques globales (admin)"""
    if not global_stats:
        return None
    
    # Graphique à barres des métriques principales
    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=('Métriques Globales', 'Questions par jour'),
        specs=[[{"type": "bar"}, {"type": "scatter"}]]
    )
    
    # Barres pour les métriques
    metrics = ['Utilisateurs', 'Questions', 'Connexions', 'Sessions']
    values = [
        global_stats.get('total_users', 0),
        global_stats.get('total_questions', 0),
        global_stats.get('total_logins', 0),
        global_stats.get('total_sessions', 0)
    ]
    colors = ['#10b981', '#3b82f6', '#f59e0b', '#8b5cf6']
    
    fig.add_trace(
        go.Bar(
            x=metrics,
            y=values,
            marker=dict(color=colors, line=dict(color='white', width=1)),
            text=values,
            textposition='outside',
            name='Métriques'
        ),
        row=1, col=1
    )
    
    # Courbe pour questions par jour
    if global_stats.get('questions_by_day'):
        dates = list(global_stats['questions_by_day'].keys())
        counts = list(global_stats['questions_by_day'].values())
        
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=counts,
                mode='lines+markers',
                line=dict(color='#10b981', width=3),
                marker=dict(size=8, color='#10b981'),
                name='Questions'
            ),
            row=1, col=2
        )
    
    fig.update_layout(
        height=500,
        showlegend=False,
        paper_bgcolor='white',
        plot_bgcolor='rgba(240, 253, 244, 0.5)',
        font=dict(family='Inter', color='#047857'),
        title={
            'text': '📊 Tableau de bord administrateur',
            'font': {'size': 24, 'color': '#059669'}
        }
    )
    
    return fig

def create_regions_chart(all_users):
    """Graphique des utilisateurs par région"""
    if not all_users:
        return None
    
    regions_count = {}
    for user in all_users:
        region = user.get('region', 'Non spécifié')
        regions_count[region] = regions_count.get(region, 0) + 1
    
    df = pd.DataFrame([
        {'Région': region, 'Utilisateurs': count}
        for region, count in regions_count.items()
    ]).sort_values('Utilisateurs', ascending=False)
    
    fig = go.Figure(data=[
        go.Bar(
            x=df['Région'],
            y=df['Utilisateurs'],
            marker=dict(
                color=df['Utilisateurs'],
                colorscale='Emrld',
                line=dict(color='white', width=1)
            ),
            text=df['Utilisateurs'],
            textposition='outside'
        )
    ])
    
    fig.update_layout(
        title={
            'text': '🗺️ Utilisateurs par région',
            'font': {'size': 20, 'color': '#059669', 'family': 'Inter'}
        },
        xaxis_title='Région',
        yaxis_title='Nombre d\'utilisateurs',
        plot_bgcolor='rgba(240, 253, 244, 0.5)',
        paper_bgcolor='white',
        font=dict(family='Inter', color='#047857'),
        height=400
    )
    
    return fig

# ---------------------------
# Login page améliorée
# ---------------------------
def enhanced_login_page():
    """Page de connexion améliorée avec images agricoles"""
    
    col_left, col_center, col_right = st.columns([1, 3, 1])
    
    with col_center:
        st.markdown("""
        <div style='text-align: center; margin-bottom: 2rem;'>
            <h1 style='font-size: 3.5rem; margin-bottom: 0.5rem;'>🌾</h1>
            <h1 class="main-title">AgriGPT Maroc</h1>
            <p class="subtitle">Assistant agricole intelligent multilingue</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Image d'illustration
        st.markdown("""
        <div style='text-align: center; margin: 2rem 0;'>
            <div style='background: linear-gradient(135deg, #10b981 0%, #34d399 100%); 
                        padding: 3rem; border-radius: 20px; 
                        box-shadow: 0 10px 30px rgba(16, 185, 129, 0.3);'>
                <p style='font-size: 4rem; margin: 0;'>🌱🚜🌾</p>
                <p style='color: white; font-size: 1.2rem; margin-top: 1rem; font-weight: 500;'>
                    Cultivez l'avenir avec l'IA
                </p>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        tab1, tab2 = st.tabs(["🔐 Se connecter", "✨ S'inscrire"])
        
        with tab1:
            with st.form("login_form"):
                st.markdown("#### Connexion à votre compte")
                username = st.text_input("👤 Nom d'utilisateur", placeholder="Entrez votre nom d'utilisateur")
                password = st.text_input("🔒 Mot de passe", type="password", placeholder="••••••••")
                
                col1, col2, col3 = st.columns([1, 2, 1])
                with col2:
                    submitted = st.form_submit_button("🚀 Se connecter", use_container_width=True, type="primary")
                
                if submitted:
                    from src.database import authenticate_user
                    from src.auth import track_event
                    
                    user = authenticate_user(username, password)
                    if user:
                        st.session_state.authenticated = True
                        st.session_state.user = user
                        st.session_state.sessions_loaded = False
                        track_event(username, 'login')
                        st.success(f"✅ Bienvenue {user['name']} !")
                        st.rerun()
                    else:
                        st.error("❌ Identifiants incorrects")
            
            with st.expander("🔑 Comptes de démonstration"):
                col_a, col_b = st.columns(2)
                with col_a:
                    st.markdown("""
                    **🔐 Compte Admin**
                    - Username: `admin`
                    - Password: `admin123`
                    """)
                with col_b:
                    st.markdown("""
                    **👨‍🌾 Compte Agriculteur**
                    - Username: `agriculteur`
                    - Password: `agri123`
                    """)
        
        with tab2:
            with st.form("register_form"):
                st.markdown("#### Créer un nouveau compte")
                
                col1, col2 = st.columns(2)
                with col1:
                    new_username = st.text_input("👤 Nom d'utilisateur*", placeholder="nom_utilisateur")
                    new_name = st.text_input("📝 Nom complet*", placeholder="Mohamed Alami")
                with col2:
                    new_password = st.text_input("🔒 Mot de passe*", type="password", placeholder="••••••••")
                    new_email = st.text_input("📧 Email*", placeholder="email@example.com")
                
                regions = ["Souss-Massa", "Gharb", "Saïss", "Haouz", "Tadla", 
                          "Loukkos", "Doukkala", "Oriental", "Autre"]
                new_region = st.selectbox("🗺️ Région*", regions)
                
                cultures = ["Tomate", "Olivier", "Agrumes", "Palmier dattier", 
                           "Blé", "Orge", "Pastèque", "Poivron", "Concombre", "Autre"]
                new_cultures = st.multiselect("🌱 Cultures pratiquées", cultures)
                
                col1, col2, col3 = st.columns([1, 2, 1])
                with col2:
                    submitted = st.form_submit_button("✨ Créer mon compte", use_container_width=True, type="primary")
                
                if submitted:
                    from src.database import register_user
                    
                    if new_username and new_password and new_name and new_email:
                        success = register_user(
                            new_username, new_password, new_name, 
                            new_email, new_region, new_cultures
                        )
                        if success:
                            st.success("✅ Compte créé avec succès ! Vous pouvez maintenant vous connecter.")
                        else:
                            st.error("❌ Ce nom d'utilisateur existe déjà")
                    else:
                        st.warning("⚠️ Veuillez remplir tous les champs obligatoires (*)")
        
        st.markdown("---")
        st.markdown("""
        <div style='text-align: center; color: #6b7280; padding: 1rem;'>
            <p style='margin: 0;'><b>EMSI 2025/2026</b> • Encadré par Dr. Anass Deroussi</p>
            <p style='margin: 0.5rem 0 0 0;'>🇲🇦 Fait avec passion pour l'agriculture marocaine</p>
        </div>
        """, unsafe_allow_html=True)

# ---------------------------
# Init session state & auth
# ---------------------------
init_session_state()

if not st.session_state.get("authenticated", False):
    enhanced_login_page()
    st.stop()

# After authentication
user = st.session_state.user
user_id = user['username']
is_admin = (user.get('role') == 'admin')

# Load RAG
@st.cache_resource
def load_rag():
    try:
        return AgriGPTRAG()
    except Exception as e:
        st.error(f"❌ Erreur lors du chargement du RAG: {e}")
        return None

rag = load_rag()

# Load user sessions
if 'chat_sessions' not in st.session_state or not isinstance(st.session_state.get('chat_sessions'), dict):
    st.session_state.chat_sessions = {}
if 'current_chat_id' not in st.session_state:
    st.session_state.current_chat_id = None

if not st.session_state.get("sessions_loaded", False):
    st.session_state.chat_sessions = {}
    st.session_state.current_chat_id = None

    try:
        saved_sessions = get_user_sessions(user_id) or []
    except Exception as e:
        st.error(f"Erreur lors du chargement des sessions: {e}")
        saved_sessions = []

    default_chat_id = str(uuid.uuid4())
    st.session_state.chat_sessions[default_chat_id] = {
        "title": "🌱 Nouvelle conversation",
        "messages": [],
        "created_at": datetime.now()
    }
    st.session_state.current_chat_id = default_chat_id
    try:
        create_chat_session(default_chat_id, user_id, "🌱 Nouvelle conversation")
    except Exception:
        pass

    for session in saved_sessions:
        try:
            old_chat_id = session.get('chat_id')
            if not old_chat_id:
                continue
            messages = get_chat_messages(old_chat_id, requester=user_id, requester_is_admin=is_admin)
            formatted_messages = []
            for msg in messages:
                formatted_messages.append({
                    "role": msg.get('role'),
                    "content": msg.get('content'),
                    "sources": msg.get('sources').split(' | ') if msg.get('sources') else [],
                    "timestamp": str(msg.get('timestamp'))
                })
            st.session_state.chat_sessions[old_chat_id] = {
                "title": session.get('title', "🌱 Conversation"),
                "messages": formatted_messages,
                "created_at": session.get('created_at')
            }
        except Exception as e:
            print(f"Warning: failed to load session {session}: {e}")
            continue

    saved_ids = [s.get('chat_id') for s in saved_sessions if s.get('chat_id') in st.session_state.chat_sessions]
    if saved_ids:
        st.session_state.current_chat_id = saved_ids[0]

    st.session_state.sessions_loaded = True
    try:
        track_event(user_id, 'login')
    except Exception:
        pass

# Continuation du fichier app.py principal

# Safe retrieval of current chat
cur_chat_id = st.session_state.get('current_chat_id')
if not cur_chat_id or cur_chat_id not in st.session_state.get('chat_sessions', {}):
    sessions = st.session_state.get('chat_sessions', {})
    if sessions:
        cur_chat_id = next(iter(sessions.keys()))
        st.session_state['current_chat_id'] = cur_chat_id
    else:
        new_chat_id = str(uuid.uuid4())
        st.session_state.chat_sessions[new_chat_id] = {
            "title": "🌱 Nouvelle conversation",
            "messages": [],
            "created_at": datetime.now()
        }
        st.session_state['current_chat_id'] = new_chat_id
        try:
            create_chat_session(new_chat_id, user_id, "🌱 Nouvelle conversation")
        except Exception:
            pass

current_chat = st.session_state.chat_sessions[st.session_state.current_chat_id]

# ---------------------------
# Helper functions
# ---------------------------
def create_new_chat():
    chat_id = str(uuid.uuid4())
    st.session_state.current_chat_id = chat_id
    st.session_state.chat_sessions[chat_id] = {
        "title": "🌱 Nouvelle conversation",
        "messages": [],
        "created_at": datetime.now()
    }
    create_chat_session(chat_id, user_id, "🌱 Nouvelle conversation")
    st.rerun()

def generate_chat_title(question):
    words = question.split()[:5]
    title = " ".join(words)
    if len(question.split()) > 5:
        title += "..."
    emojis = {
        "tomate": "🍅", "طماطم": "🍅", "maïs": "🌽", "blé": "🌾", "قمح": "🌾",
        "irrigation": "💧", "ماء": "💧", "engrais": "🧪", "maladie": "🦠",
        "culture": "🌱", "زراعة": "🌱", "récolte": "🚜"
    }
    for keyword, emoji in emojis.items():
        if keyword in question.lower():
            return f"{emoji} {title}"
    return f"🌾 {title}"

# ---------------------------
# Sidebar
# ---------------------------
with st.sidebar:
    st.markdown("### 🌾 AgriGPT")

    role_class = "admin-badge" if is_admin else ""
    role_icon = "👑" if is_admin else "👨‍🌾"
    st.markdown(f"""
    <div class='user-badge {role_class}'>
        <div style='font-size: 2rem; margin-bottom: 0.5rem;'>{role_icon}</div>
        <div style='font-size: 1.1rem; font-weight: 600;'>{user['name']}</div>
        <div style='font-size: 0.85rem; opacity: 0.9;'>{user['role'].upper()}</div>
    </div>
    """, unsafe_allow_html=True)

    st.caption(f"📧 {user.get('email', '')}")
    st.caption(f"📍 {user.get('region', '')}")
    if user.get('cultures'):
        st.caption(f"🌱 {', '.join(user['cultures'][:2])}")

    st.divider()

    pages = ["💬 Chat", "📊 Profil", "📚 Historique"]
    if is_admin:
        pages.append("⚙️ Admin")

    page = st.radio("Navigation", pages, label_visibility="collapsed")
    st.divider()

    if page == "💬 Chat" and st.button("➕ Nouveau Chat", use_container_width=True, type="primary"):
        create_new_chat()

    try:
        user_sessions = get_user_sessions(user_id) or []
    except Exception as e:
        st.error(f"Erreur chargement sessions: {e}")
        user_sessions = []

    if page == "💬 Chat":
        st.markdown("##### 💬 Conversations")
        if not user_sessions:
            st.info("Aucune conversation")
        else:
            for sess in user_sessions[:50]:
                chat_id_iter = sess['chat_id']
                title = sess.get('title') or "🌱 Conversation"
                col1, col2 = st.columns([4, 1])
                with col1:
                    is_active = chat_id_iter == st.session_state.get('current_chat_id')
                    if st.button(title[:25], key=f"chat_{chat_id_iter}", use_container_width=True,
                                 type="primary" if is_active else "secondary"):
                        messages = get_chat_messages(chat_id_iter, requester=user_id, requester_is_admin=is_admin)
                        formatted_messages = []
                        for msg in messages:
                            formatted_messages.append({
                                "role": msg.get('role'),
                                "content": msg.get('content'),
                                "sources": msg.get('sources').split(' | ') if msg.get('sources') else [],
                                "timestamp": str(msg.get('timestamp'))
                            })
                        st.session_state.chat_sessions[chat_id_iter] = {
                            "title": title,
                            "messages": formatted_messages,
                            "created_at": sess.get('created_at')
                        }
                        st.session_state.current_chat_id = chat_id_iter
                        st.rerun()
                with col2:
                    if (verify_chat_ownership(chat_id_iter, user_id) or is_admin) and len(user_sessions) > 1:
                        if st.button("🗑️", key=f"del_{chat_id_iter}"):
                            if delete_chat_session(chat_id_iter, user_id) or is_admin:
                                if chat_id_iter in st.session_state.get('chat_sessions', {}):
                                    del st.session_state.chat_sessions[chat_id_iter]
                                st.success("✅ Supprimé")
                                st.rerun()

    st.divider()
    if st.button("🚪 Déconnexion", use_container_width=True):
        logout()

    st.markdown("---")
    st.caption("EMSI 2025/2026")
    st.caption("Dr. Anass Deroussi")

# ---------------------------
# Pages principales
# ---------------------------
if page == "💬 Chat":
    current_chat = st.session_state.chat_sessions[st.session_state.current_chat_id]
    chat_id = st.session_state.current_chat_id

    st.markdown(f'<h1 class="main-title">🌾 AgriGPT Maroc</h1>', unsafe_allow_html=True)
    st.markdown('<p class="subtitle">Assistant agricole intelligent • Darija, Français, Arabe</p>', unsafe_allow_html=True)

    if len(current_chat["messages"]) == 0:
        st.markdown(f"""
        <div class="welcome-card">
            <h2 style='color: #059669; text-align: center; margin-bottom: 1.5rem;'>
                👋 Marhaba {user['name']} !
            </h2>
            <p style='text-align: center; color: #047857; margin-bottom: 2rem; font-size: 1.1rem;'>
                Posez vos questions sur l'agriculture marocaine en darija, français ou arabe
            </p>
            <div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-top: 2rem;'>
                <div class='feature-card'>
                    <div style='font-size: 2rem; margin-bottom: 0.5rem;'>💧</div>
                    <div style='color: #047857; font-weight: 500;'>Irrigation</div>
                </div>
                <div class='feature-card'>
                    <div style='font-size: 2rem; margin-bottom: 0.5rem;'>🌱</div>
                    <div style='color: #047857; font-weight: 500;'>Cultures</div>
                </div>
                <div class='feature-card'>
                    <div style='font-size: 2rem; margin-bottom: 0.5rem;'>🦠</div>
                    <div style='color: #047857; font-weight: 500;'>Maladies</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    for message in current_chat["messages"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("sources"):
                with st.expander("📚 Sources"):
                    for i, source in enumerate(message["sources"], 1):
                        st.caption(f"{i}. {source}")

    if prompt := st.chat_input("💬 Posez votre question..."):
        if len(current_chat["messages"]) == 0:
            current_chat["title"] = generate_chat_title(prompt)
            update_chat_session(chat_id, title=current_chat["title"])

        user_message = {
            "role": "user",
            "content": prompt,
            "timestamp": datetime.now().isoformat()
        }
        current_chat["messages"].append(user_message)

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            if rag is None:
                st.error("❌ Système non prêt")
            else:
                with st.spinner("🤔 Réflexion..."):
                    try:
                        response = rag.ask(prompt)
                        answer = response.get("answer", "Désolé, aucune réponse.")
                        st.markdown(answer)

                        sources = []
                        sources_text = ""
                        if response.get("sources"):
                            with st.expander("📚 Sources"):
                                for i, doc in enumerate(response["sources"], 1):
                                    source_text = f"{doc.metadata.get('source', 'Doc')} (p.{doc.metadata.get('page', 'N/A')})"
                                    st.caption(f"{i}. {source_text}")
                                    sources.append(source_text)
                                sources_text = " | ".join(sources)

                        assistant_message = {
                            "role": "assistant",
                            "content": answer,
                            "sources": sources,
                            "timestamp": datetime.now().isoformat()
                        }
                        current_chat["messages"].append(assistant_message)

                        save_conversation(prompt, answer, user_id, None, sources_text, chat_id)
                        track_event(user_id, 'question', {'length': len(prompt)})
                        st.success("✅ Sauvegardé !")

                    except Exception as e:
                        st.error(f"❌ Erreur: {e}")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("📥 Exporter PDF", key=f"export_{chat_id}"):
            try:
                preferred_font = "fonts/Amiri-Regular.ttf"
                if not Path(preferred_font).exists():
                    preferred_font = "fonts/NotoNaskhArabic-Regular.ttf" if Path("fonts/NotoNaskhArabic-Regular.ttf").exists() else preferred_font
                pdf_file = export_chat_to_pdf_reportlab(current_chat, font_path=preferred_font)
                st.download_button(
                    "💾 Télécharger",
                    pdf_file,
                    file_name=f"{current_chat['title'][:20].replace(' ', '_')}.pdf",
                    mime="application/pdf"
                )
            except Exception as e:
                st.error(f"Erreur: {e}")

elif page == "📊 Profil":
    st.markdown('<h1 class="main-title">📊 Mon Profil</h1>', unsafe_allow_html=True)
    
    # Récupération des statistiques réelles
    user_stats = get_statistics(user_id)
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown(f"""
        <div class='stat-card'>
            <h3 style='color: #059669; margin-bottom: 1rem;'>👤 {user['name']}</h3>
            <p style='margin: 0.5rem 0;'><b>Rôle:</b> {user['role'].upper()}</p>
            <p style='margin: 0.5rem 0;'><b>Email:</b> {user['email']}</p>
            <p style='margin: 0.5rem 0;'><b>Région:</b> {user['region']}</p>
        </div>
        """, unsafe_allow_html=True)
        
        if user.get('cultures'):
            st.markdown("##### 🌱 Mes Cultures")
            for culture in user['cultures']:
                st.success(f"✓ {culture}")
    
    with col2:
        st.markdown("##### 📈 Mes Statistiques")
        if user_stats:
            col_a, col_b, col_c = st.columns(3)
            col_a.metric("Questions", user_stats.get('total_questions', 0), delta="Total")
            col_b.metric("Connexions", user_stats.get('total_logins', 0), delta="Total")
            col_c.metric("Sessions", len(st.session_state.chat_sessions), delta="Actives")
            
            # Graphique circulaire des statistiques
            fig_stats = create_user_stats_chart(user_stats)
            if fig_stats:
                st.plotly_chart(fig_stats, use_container_width=True)
            
            if user_stats.get('first_activity'):
                try:
                    if hasattr(user_stats['first_activity'], 'strftime'):
                        st.info(f"📅 Membre depuis: {user_stats['first_activity'].strftime('%d/%m/%Y')}")
                    else:
                        st.info(f"📅 Membre depuis: {user_stats['first_activity']}")
                except Exception:
                    st.info(f"📅 Membre depuis: {user_stats['first_activity']}")

        with st.expander("📥 Exporter mes données"):
            if st.button("💾 Télécharger JSON"):
                historique = get_historique(target_user_id=user_id, requester=user_id, requester_is_admin=is_admin, limit=1000)
                export_data = {
                    'user': user,
                    'conversations': [dict(h) for h in historique],
                    'stats': user_stats,
                    'export_date': datetime.now().isoformat()
                }
                st.download_button(
                    "📥 Télécharger",
                    json.dumps(export_data, indent=2, default=str, ensure_ascii=False),
                    file_name=f"agrigpt_export_{user_id}_{datetime.now().strftime('%Y%m%d')}.json",
                    mime="application/json"
                )

elif page == "📚 Historique":
    st.markdown('<h1 class="main-title">📚 Historique</h1>', unsafe_allow_html=True)
    
    col1, col2 = st.columns([3, 1])
    with col1:
        search = st.text_input("🔍 Rechercher", placeholder="Mots-clés...")
    with col2:
        if st.button("🗑️ Tout effacer", use_container_width=True):
            st.warning("Fonctionnalité à venir")

    if search and len(search) >= 3:
        results = search_conversations(keyword=search, target_user_id=user_id, requester=user_id, requester_is_admin=is_admin)
        st.info(f"**{len(results)} résultat(s) trouvé(s)**")
        for conv in results[:20]:
            with st.expander(f"💬 {conv.get('title', 'Conversation')} - {conv.get('question','')[:60]}..."):
                st.markdown(f"**Question:** {conv.get('question')}")
                st.markdown(f"**Réponse:** {conv.get('reponse')}")
                st.caption(f"📅 {conv.get('date_creation')}")
    else:
        historique = get_historique(target_user_id=user_id, requester=user_id, requester_is_admin=is_admin, limit=50)
        for conv in historique:
            if conv.get('question'):
                with st.expander(f"💬 {conv['question'][:60]}..."):
                    st.markdown(f"**Question:** {conv['question']}")
                    if conv.get('reponse'):
                        st.markdown(f"**Réponse:** {conv['reponse']}")
                    if conv.get('sources'):
                        st.caption(f"📚 {conv['sources']}")
                    st.caption(f"📅 {conv['date_creation']}")

elif page == "⚙️ Admin" and is_admin:
    st.markdown('<h1 class="main-title">⚙️ Administration</h1>', unsafe_allow_html=True)
    
    # Récupération des statistiques globales RÉELLES
    global_stats = get_global_stats()
    all_users = get_all_users()
    
    # Métriques principales
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("👥 Utilisateurs", global_stats.get('total_users', 0))
    col2.metric("💬 Questions", global_stats.get('total_questions', 0))
    col3.metric("🔐 Connexions", global_stats.get('total_logins', 0))
    col4.metric("📊 Sessions", global_stats.get('total_sessions', 0))
    
    st.markdown("---")
    
    # Graphiques avec données réelles
    col_left, col_right = st.columns(2)
    
    with col_left:
        # Graphique des questions par jour
        fig_questions = create_questions_chart(global_stats)
        if fig_questions:
            st.plotly_chart(fig_questions, use_container_width=True)
        else:
            st.info("Aucune donnée de questions disponible")
    
    with col_right:
        # Graphique des utilisateurs par région
        fig_regions = create_regions_chart(all_users)
        if fig_regions:
            st.plotly_chart(fig_regions, use_container_width=True)
        else:
            st.info("Aucune donnée régionale disponible")
    
    # Graphiques globaux détaillés
    fig_global = create_global_stats_charts(global_stats)
    if fig_global:
        st.plotly_chart(fig_global, use_container_width=True)
    
    st.markdown("---")
    
    # Section admin complète (importée depuis src.admin)
    from src.admin import render_admin_tab
    render_admin_tab(current_user=user)