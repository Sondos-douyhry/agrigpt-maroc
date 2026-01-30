"""
Admin UI complet pour AgriGPT

Modifié : les fichiers uploadés sont maintenant stockés dans data/raw/
L'index des documents est stocké dans data/raw/docs_index.json
"""
from pathlib import Path
import streamlit as st
import uuid
import json
from datetime import datetime, timedelta
import threading
import traceback

# Essentiels du projet (database & ingestion)
from src.database import get_all_users, delete_user, get_global_stats
try:
    from src import ingestion
except Exception:
    ingestion = None

# Paths (changed to raw/)
DATA_DIR = Path("data")
RAW_DIR = DATA_DIR / "raw"
INDEX_FILE = RAW_DIR / "docs_index.json"
SHARES_FILE = DATA_DIR / "shares.json"

# Ensure dirs/files
DATA_DIR.mkdir(parents=True, exist_ok=True)
RAW_DIR.mkdir(parents=True, exist_ok=True)
if not INDEX_FILE.exists():
    INDEX_FILE.write_text("{}", encoding="utf-8")
if not SHARES_FILE.exists():
    SHARES_FILE.write_text("{}", encoding="utf-8")


# -------------------------
# Helpers: index file
# -------------------------
def _load_index() -> dict:
    try:
        return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_index(index: dict):
    INDEX_FILE.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")


def _add_doc_entry(doc_id: str, filename: str, uploaded_by: str, source: str = "", description: str = ""):
    index = _load_index()
    index[doc_id] = {
        "id": doc_id,
        "filename": filename,
        "path": str((RAW_DIR / filename).resolve()),
        "uploaded_by": uploaded_by,
        "source": source,
        "description": description,
        "uploaded_at": datetime.utcnow().isoformat(),
        "status": "uploaded",
        "last_indexed_at": None,
        "last_error": None
    }
    _save_index(index)


def _remove_doc_entry(doc_id: str):
    index = _load_index()
    if doc_id in index:
        try:
            p = Path(index[doc_id]["path"])
            if p.exists():
                p.unlink()
        except Exception:
            pass
        del index[doc_id]
        _save_index(index)


def _update_doc_status(doc_id: str, status: str, last_indexed_at=None, last_error=None):
    index = _load_index()
    if doc_id not in index:
        return
    index[doc_id]["status"] = status
    if last_indexed_at:
        index[doc_id]["last_indexed_at"] = last_indexed_at
    if last_error is not None:
        index[doc_id]["last_error"] = last_error
    _save_index(index)


# -------------------------
# Shares (file-based simple storage)
# -------------------------
def _load_shares() -> dict:
    try:
        return json.loads(SHARES_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_shares(shares: dict):
    SHARES_FILE.write_text(json.dumps(shares, ensure_ascii=False, indent=2), encoding="utf-8")


def create_share_for_chat(chat_data: dict, created_by: str, hours_valid: int = 24) -> str:
    shares = _load_shares()
    token = uuid.uuid4().hex
    expires_at = (datetime.utcnow() + timedelta(hours=hours_valid)).isoformat()
    shares[token] = {
        "type": "chat",
        "payload": chat_data,
        "created_by": created_by,
        "created_at": datetime.utcnow().isoformat(),
        "expires_at": expires_at
    }
    _save_shares(shares)
    return token


def revoke_share(token: str) -> bool:
    shares = _load_shares()
    if token in shares:
        del shares[token]
        _save_shares(shares)
        return True
    return False


# -------------------------
# Background tasks
# -------------------------
def _run_ingest_background(doc_id: str):
    index = _load_index()
    doc = index.get(doc_id)
    if not doc:
        return
    try:
        _update_doc_status(doc_id, "indexing", last_error=None)
        if ingestion is None:
            _update_doc_status(doc_id, "error", last_error="Module ingestion introuvable")
            return
        ingestion.reindex_document(doc_id, Path(doc["path"]))
        _update_doc_status(doc_id, "ingested", last_indexed_at=datetime.utcnow().isoformat(), last_error=None)
    except Exception as e:
        _update_doc_status(doc_id, "error", last_error=str(e))


def _run_reindex_all_background():
    index = _load_index()
    if ingestion is None:
        # set error on all
        for doc_id in index.keys():
            _update_doc_status(doc_id, "error", last_error="Module ingestion introuvable")
        return

    for doc_id, doc in index.items():
        try:
            _update_doc_status(doc_id, "indexing", last_error=None)
            ingestion.reindex_document(doc_id, Path(doc["path"]))
            _update_doc_status(doc_id, "ingested", last_indexed_at=datetime.utcnow().isoformat(), last_error=None)
        except Exception as e:
            _update_doc_status(doc_id, "error", last_error=str(e))


# -------------------------
# UI: render admin tab
# -------------------------
def render_admin_tab(current_user: dict):
    st.header("⚙️ Administration - AgriGPT")

    # 1. Users management
    st.subheader("Utilisateurs")
    try:
        users = get_all_users()
    except Exception as e:
        st.error(f"Impossible de charger les utilisateurs: {e}")
        users = []

    if users:
        for u in users:
            col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
            with col1:
                icon = "👑" if u.get('role') == 'admin' else "👤"
                st.markdown(f"{icon} **{u.get('name')}** ({u.get('username')})")
                st.caption(f"{u.get('email')} • {u.get('region')}")
            with col2:
                st.caption(u.get('role', '').upper())
            with col3:
                created = u.get('created_at')
                try:
                    if isinstance(created, str):
                        created_display = created.split(".")[0]
                    else:
                        created_display = created.strftime("%d/%m/%Y")
                except Exception:
                    created_display = str(created)
                st.caption(created_display)
            with col4:
                if u.get('username') not in ['admin', current_user.get('username')]:
                    if st.button("🗑️", key=f"del_user_{u.get('username')}"):
                        if delete_user(u.get('username')):
                            st.success("Utilisateur désactivé")
                            st.experimental_rerun()
                        else:
                            st.error("Impossible de supprimer l'utilisateur")
    else:
        st.info("Aucun utilisateur trouvé.")

    st.markdown("---")

    # 2. Documents management
    st.subheader("Documents & Base de connaissances")

    with st.expander("Ajouter un document (PDF / DOCX / TXT)"):
        uploaded_file = st.file_uploader("Déposer un fichier", type=["pdf", "docx", "txt"], accept_multiple_files=False)
        source = st.text_input("Source / URL (optionnel)")
        description = st.text_area("Description courte (optionnel)")
        if uploaded_file:
            filename_safe = f"{uuid.uuid4().hex}_{uploaded_file.name}"
            dest = RAW_DIR / filename_safe
            try:
                dest.write_bytes(uploaded_file.getvalue())
                doc_id = uuid.uuid4().hex
                _add_doc_entry(doc_id, filename_safe, current_user.get("username"), source=source, description=description)
                st.success("Document enregistré dans data/raw.")
                st.info("L'indexation peut être lancée manuellement (bouton Indexer) ou via 'Régénérer la base vectorielle'.")
            except Exception as e:
                st.error(f"Erreur sauvegarde fichier: {e}")
    st.markdown("---")

    index = _load_index()
    if not index:
        st.info("Aucun document indexé. Utilisez l'upload ci‑dessus.")
    else:
        for doc_id, meta in sorted(index.items(), key=lambda t: t[1].get("uploaded_at", ""), reverse=True):
            st.markdown(f"**{Path(meta['filename']).name}** — uploaded by: `{meta.get('uploaded_by')}`")
            cols = st.columns([3, 1, 1, 1, 1])
            with cols[0]:
                st.caption(f"Source: {meta.get('source', '') or '—'}")
                if meta.get("description"):
                    st.write(meta["description"])
                st.caption(f"Uploaded: {meta.get('uploaded_at')}")
                st.caption(f"Status: {meta.get('status')} • Last indexed: {meta.get('last_indexed_at') or '—'}")
                if meta.get('last_error'):
                    st.error(f"Last error: {meta.get('last_error')}")
            with cols[1]:
                if st.button("Indexer", key=f"index_{doc_id}"):
                    threading.Thread(target=_run_ingest_background, args=(doc_id,), daemon=True).start()
                    st.success("Indexation lancée en tâche de fond.")
            with cols[2]:
                if st.button("Voir chunks", key=f"view_chunks_{doc_id}"):
                    try:
                        if ingestion is None:
                            st.warning("Module ingestion indisponible.")
                        else:
                            chunks = ingestion.load_chunks_for_doc(doc_id)
                            st.write(f"Chunks pour {doc_id} — total: {len(chunks)}")
                            for i, c in enumerate(chunks[:10], 1):
                                text_preview = c.get('text', '')[:400].replace("\n", " ")
                                st.markdown(f"{i}. {text_preview}...")
                    except FileNotFoundError:
                        st.warning("Aucun chunk trouvé — index non généré.")
                    except Exception as e:
                        st.error(f"Erreur lecture chunks: {e}")
            with cols[3]:
                if st.button("Supprimer", key=f"del_{doc_id}"):
                    _remove_doc_entry(doc_id)
                    st.success("Document supprimé (métadonnées & fichier local).")
                    st.experimental_rerun()
            with cols[4]:
                if st.button("Export JSON", key=f"export_{doc_id}"):
                    try:
                        chunks = ingestion.load_chunks_for_doc(doc_id) if ingestion else []
                        export = {"meta": meta, "chunks": chunks}
                        st.download_button(
                            "Télécharger JSON",
                            json.dumps(export, ensure_ascii=False, indent=2),
                            file_name=f"doc_{doc_id}.json",
                            mime="application/json"
                        )
                    except FileNotFoundError:
                        st.warning("Aucun chunk disponible à exporter.")
                    except Exception as e:
                        st.error(f"Erreur export: {e}")
            st.markdown("---")

    # 3. Global actions
    st.subheader("Actions globales (documents)")
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("Régénérer toute la base vectorielle"):
            if ingestion is None:
                st.error("Module ingestion non disponible — impossible de reindexer.")
            else:
                st.warning("L'opération peut prendre du temps. Lancée en tâche de fond.")
                threading.Thread(target=_run_reindex_all_background, daemon=True).start()
                st.success("Reindexation globale lancée en tâche de fond.")
    with col_b:
        if st.button("Nettoyage: supprimer fichiers orphelins"):
            if ingestion is None:
                st.error("Module ingestion non disponible.")
            else:
                deleted = ingestion.cleanup_orphan_files(index)
                st.success(f"Nettoyage terminé. {deleted} fichiers supprimés.")

    # Try to provide a "Regenerate vectorstore" if there's a pipeline class available
    try:
        from src.ingestion import DocumentIngestion  # type: ignore
    except Exception:
        DocumentIngestion = None

    if DocumentIngestion:
        if st.button("Régénérer base vectorielle (pipeline complet)"):
            def _run_pipeline():
                try:
                    di = DocumentIngestion()
                    di.run_pipeline()
                except Exception:
                    traceback.print_exc()
            threading.Thread(target=_run_pipeline, daemon=True).start()
            st.success("Pipeline d'ingestion lancé en tâche de fond.")

    st.markdown("---")

    # 4. Shares management
    st.subheader("Partage de conversations (liens temporaires)")
    shares = _load_shares()
    if shares:
        for token, info in shares.items():
            cols = st.columns([4, 1, 1])
            with cols[0]:
                created_by = info.get("created_by")
                created_at = info.get("created_at")
                expires_at = info.get("expires_at")
                st.markdown(f"**Token:** `{token}` — créé par `{created_by}`")
                st.caption(f"Créé: {created_at} • Expire: {expires_at}")
                if info.get("type") == "chat":
                    payload = info.get("payload", {})
                    title = payload.get("title", "") if isinstance(payload, dict) else ""
                    st.write(f"Chat title: {title}")
            with cols[1]:
                if st.button("Télécharger", key=f"dl_share_{token}"):
                    st.download_button(
                        "Télécharger JSON du partage",
                        json.dumps(info, ensure_ascii=False, indent=2),
                        file_name=f"share_{token}.json",
                        mime="application/json"
                    )
            with cols[2]:
                if st.button("Révoquer", key=f"revoke_{token}"):
                    revoke_share(token)
                    st.success("Partage révoqué")
                    st.experimental_rerun()
    else:
        st.info("Aucun partage actif.")

    st.markdown("---")

    # 5. Statistics
    st.subheader("Statistiques Globales")
    try:
        stats = get_global_stats()
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Utilisateurs", stats.get('total_users', 0))
        col2.metric("Questions", stats.get('total_questions', 0))
        col3.metric("Connexions", stats.get('total_logins', 0))
        col4.metric("Sessions", stats.get('total_sessions', 0))
        if stats.get('questions_by_day'):
            import pandas as pd
            df = pd.DataFrame([{'Date': d, 'Questions': c} for d, c in stats['questions_by_day'].items()])
            st.line_chart(df.set_index('Date'))
    except Exception as e:
        st.error(f"Impossible de récupérer les statistiques: {e}")

    st.markdown("---")
    st.info("Conseils: pour la production, migrez le stockage des documents vers S3, utilisez un broker (Celery/RQ) pour l'indexation asynchrone et une base de données relationnelle pour les métadonnées.")